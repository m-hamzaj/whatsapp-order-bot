"""Conversation logic for the order bot.

Pure Python with no network calls, so every path is unit-tested. What the shop
sells comes in as a Shop (shop.py): the demo bakery's JSON file or a cafe-os
menu. Placing an order is a callback, so the same conversation can save to
SQLite or send the order to cafe-os.

The core rule: every price, total and business fact in a reply comes from the
Shop, and every sentence comes from texts.py. The optional AI step only
*classifies* what the customer wants, and its output is checked against the
menu before use. The AI never writes the reply.

Replies come in English, Roman Urdu or Urdu, picked from how the customer
writes (or a command such as URDU) and remembered per chat.

Order of a checkout: items (with any option questions) -> DONE -> name ->
address -> special instructions -> confirm. The address is typed, or shared
as a map pin followed by an optional house number / landmark.
"""

from __future__ import annotations

import re
import threading
import uuid
from dataclasses import dataclass, field
from typing import Callable, Optional

from .shop import Shop, has_phrase
from .texts import t

MAX_QTY = 20  # per item; bigger orders go to a human
INFO_INTENTS = ("menu", "hours", "location", "delivery", "payment")
ALL_INTENTS = ("greeting", *INFO_INTENTS, "order", "human", "cancel", "yes", "no")

# Matching is on whole words, so "hi" never matches "chahiye".
KEYWORDS = {
    "human": ["human", "agent", "owner", "person", "insaan", "real person", "baat karni", "انسان", "مالک"],
    "cancel": ["cancel", "reset", "nahi chahiye", "start over", "کینسل", "منسوخ"],
    "menu": ["menu", "price", "prices", "rate", "rates", "list", "qeemat", "kitne ka", "kitnay ka",
             "مینو", "قیمت", "ریٹ"],
    "hours": ["timing", "timings", "hours", "open", "close", "kab tak", "kab khulta", "ٹائم", "اوقات", "ٹائمنگ"],
    "location": ["address", "location", "where", "kahan", "shop", "پتہ", "کہاں", "ایڈریس", "دکان"],
    "delivery": ["delivery", "deliver", "delivery charges", "ڈیلیوری"],
    "payment": ["payment", "pay", "cod", "cash", "jazzcash", "easypaisa", "ادائیگی", "پیمنٹ", "کیش"],
    "order": ["order", "chahiye", "want", "buy", "lena", "send me", "آرڈر", "چاہیے"],
    "greeting": ["hi", "hello", "hey", "salam", "assalam", "assalam o alaikum", "aoa", "سلام", "السلام علیکم", "ہیلو"],
}
YES = {"yes", "y", "haan", "han", "ji", "confirm", "ok", "okay", "theek", "done", "checkout", "bas",
       "جی", "ہاں", "ٹھیک", "کنفرم", "بس"}
NO = {"no", "n", "nahi", "nahin", "na", "نہیں", "نہ"}
SKIP = {"skip", "no", "none", "nothing", "no thanks", "nahi", "nahin", "na", "kuch nahi", "-", "0",
        "نہیں", "نہ", "کچھ نہیں"}
NONE_CHOICE = {"0", "none", "no", "no thanks", "skip", "nahi", "nahin", "kuch nahi", "نہیں", "کچھ نہیں"}

LANG_COMMANDS = {"english": "en", "eng": "en", "roman": "roman", "roman urdu": "roman",
                 "urdu": "ur", "اردو": "ur"}
ROMAN_MARKERS = {"aur", "chahiye", "kya", "hai", "hain", "bhejo", "bhejein", "kitne", "kitnay", "kahan", "kab",
                 "mujhe", "hum", "aap", "ka", "ki", "ke", "ko", "se", "mein", "nahi", "haan", "shukriya",
                 "acha", "theek", "karo", "dein", "wala", "bhai", "kuch", "bhi", "dena", "batao"}
ENGLISH_MARKERS = {"the", "what", "how", "please", "want", "is", "are", "you", "your", "can", "would",
                   "like", "need", "much", "when", "where", "thanks"}
_URDU_SCRIPT = re.compile(r"[؀-ۿ]")


@dataclass
class Session:
    stage: str = "idle"  # idle | cart | options | name | address | address_detail | note | confirm | human
    cart: list = field(default_factory=list)  # [{"item": id, "qty": n, "options": (ids...)}]
    queue: list = field(default_factory=list)  # items waiting for option answers: [{"item", "qty"}]
    chosen: list = field(default_factory=list)  # options picked so far for queue[0]
    group_index: int = 0
    name: str = ""
    address: str = ""
    location: Optional[dict] = None  # a shared map pin {"lat", "lng", "label"}, until the address is done
    note: str = ""
    order_ref: str = ""  # one id per checkout, so a retried order isn't placed twice
    lang: str = "en"  # kept across orders: a customer's language doesn't change
    # Two messages from the same customer can arrive at once; handle them one at a time.
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def reset(self) -> None:
        self.stage, self.cart, self.queue, self.chosen, self.group_index = "idle", [], [], [], 0
        self.name = self.address = self.note = self.order_ref = ""
        self.location = None


@dataclass
class Reply:
    text: str  # empty means "send nothing" (a human has taken over the chat)
    order: Optional[dict] = None
    handoff: bool = False
    voice: Optional[str] = None  # a clip name from the shop profile, sent as a voice note before the text
    # Offer a "send location" button with this message (WhatsApp shows its own; the demo page draws one).
    ask_location: bool = False


# Addresses go to cafe-os too, which takes at most 200 characters.
ADDRESS_MAX = 200
DETAIL_MAX = 120


def clean_location(location: Optional[dict]) -> Optional[dict]:
    """A shared pin as {"lat", "lng", "label"}, or None if it isn't a real place on Earth."""
    if not isinstance(location, dict):
        return None
    try:
        lat, lng = float(location.get("lat")), float(location.get("lng"))
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180) or (lat == 0 and lng == 0):
        return None
    label = " ".join(str(location.get("label") or "").split())[:80]
    return {"lat": round(lat, 6), "lng": round(lng, 6), "label": label}


def maps_link(location: dict) -> str:
    return f"https://maps.google.com/?q={location['lat']},{location['lng']}"


def address_from_location(location: dict, detail: str) -> str:
    """The delivery address as one line: what the customer added (or the place's
    name from WhatsApp), then the map link, which is always kept whole."""
    link = f"📍 {maps_link(location)}"
    words = detail or location.get("label") or ""
    room = ADDRESS_MAX - len(link) - 3
    return f"{words[:room]} · {link}" if words else link


class OrderRejected(Exception):
    """Raised by place_order. retryable=True: try again later (system down);
    False: the order itself is no longer valid (e.g. an item sold out)."""

    def __init__(self, message: str, retryable: bool):
        super().__init__(message)
        self.retryable = retryable


# A classifier takes the customer's text and returns {"intents": [...], "items": [{"id", "qty"}]}.
Classifier = Callable[[str], Optional[dict]]
# Saves an order and returns {"number", "subtotal", "delivery", "total"} (the place's own totals).
PlaceOrder = Callable[[dict], dict]


def detect_language(text: str, words: set) -> Optional[str]:
    """Return the language this message is written in, or None if it's unclear (e.g. "2 brownies")."""
    if _URDU_SCRIPT.search(text):
        return "ur"
    if words & ROMAN_MARKERS:
        return "roman"
    if words & ENGLISH_MARKERS:
        return "en"
    return None


def find_intents(text: str) -> list:
    return [intent for intent, words in KEYWORDS.items() if any(has_phrase(text, w) for w in words)]


def _validated(shop: Shop, ai: Optional[dict]) -> tuple:
    """Keep only intents and menu items that really exist; drop everything else."""
    if not isinstance(ai, dict):
        return [], {}
    intents = [i for i in ai.get("intents", []) if i in ALL_INTENTS]
    items: dict = {}
    for entry in ai.get("items", []) if isinstance(ai.get("items"), list) else []:
        if not isinstance(entry, dict) or str(entry.get("id")) not in shop.by_id:
            continue
        qty = entry.get("qty", 1)
        if isinstance(qty, int) and not isinstance(qty, bool) and qty > 0:
            item_id = str(entry["id"])
            items[item_id] = items.get(item_id, 0) + qty
    return intents, items


# ---- formatting ----

def _line_name(shop: Shop, line: dict) -> str:
    names = shop.option_names(line["item"], line["options"])
    return shop.by_id[line["item"]].name + (f" ({', '.join(names)})" if names else "")


def cart_text(shop: Shop, cart: list, lang: str, tot: Optional[dict] = None) -> str:
    lines = [f"• {line['qty']} × {_line_name(shop, line)} = "
             f"{shop.money(shop.unit_price(line['item'], line['options']) * line['qty'])}" for line in cart]
    tot = tot or shop.totals(cart)
    delivery = t("free", lang) if tot["delivery"] == 0 else shop.money(tot["delivery"])
    lines += [f"{t('delivery_label', lang)}: {delivery}", f"*{t('total_label', lang)}: {shop.money(tot['total'])}*"]
    return "\n".join(lines)


def examples(shop: Shop) -> dict:
    """Example orders for the help texts, made from this shop's own menu."""
    first = shop.items[0].aliases[0] if shop.items else "..."
    second = shop.items[1].aliases[0] if len(shop.items) > 1 else first
    return {"example": f"2 {first}", "example2": f"2 {first} and 1 {second}",
            "example2_roman": f"2 {first} aur 1 {second}", "example2_ur": f"2 {first} اور 1 {second}"}


def greeting(shop: Shop, lang: str) -> str:
    text = t("greeting", lang, name=shop.name, emoji=shop.emoji, **examples(shop))
    if lang == "en" and len(shop.languages) > 1:  # tell English readers other languages exist
        text += "\n" + t("lang_hint", "en")
    return text


def menu_text(shop: Shop, lang: str) -> str:
    lines = [t("menu_title", lang, name=shop.name)]
    lines += [f"{n}. {item.name} - {shop.money(item.price)}" for n, item in enumerate(shop.items, 1)]
    lines.append("\n" + t("menu_hint", lang, **examples(shop)))
    return "\n".join(lines)


def info_text(shop: Shop, intent: str, lang: str) -> str:
    if intent == "menu":
        return menu_text(shop, lang)
    icon = {"hours": "🕙", "location": "📍", "delivery": "🛵", "payment": "💵"}[intent]
    text = shop.info[intent].get(lang, shop.info[intent]["en"])
    if intent == "delivery":  # the charge always comes from the numbers the totals use
        if shop.delivery_fee == 0:
            text += " " + t("delivery_free", lang)
        else:
            text += " " + t("delivery_fee", lang, fee=shop.money(shop.delivery_fee))
            if shop.free_delivery_above is not None:
                text += " " + t("delivery_free_above", lang, free=shop.money(shop.free_delivery_above))
    return f"{icon} {text}"


def voice_for(shop: Shop, clip: str, lang: str) -> Optional[str]:
    """The owner's recorded clip for this moment, if this language gets voice notes."""
    return clip if lang in shop.voice.get("languages", []) and clip in shop.voice.get("clips", {}) else None


def _option_question(shop: Shop, session: Session, lang: str) -> str:
    pending = session.queue[0]
    item = shop.by_id[pending["item"]]
    group = item.groups[session.group_index]
    hint = {(False, True): "choose_one", (False, False): "choose_one_optional",
            (True, True): "choose_many", (True, False): "choose_many_optional"}[(group.multiple, group.required)]
    lines = [f"*{item.name}* ×{pending['qty']} · *{group.name}*", t(hint, lang)]
    for n, option in enumerate(group.options, 1):
        delta = ""
        if option.price:
            delta = f" ({'+' if option.price > 0 else '−'}{shop.money(abs(option.price))})"
        lines.append(f"{n}. {option.name}{delta}")
    if not group.required:
        lines.append(f"0. {t('no_thanks', lang)}")
    return "\n".join(lines)


def _add_line(cart: list, item_id: str, qty: int, options: tuple) -> None:
    for line in cart:
        if line["item"] == item_id and line["options"] == options:
            line["qty"] += qty
            return
    cart.append({"item": item_id, "qty": qty, "options": options})


def _after_items(shop: Shop, session: Session, lang: str, added_text: Optional[str]) -> str:
    """What to say once items were added: the next option question, or the cart."""
    if session.queue:
        session.stage = "options"
        return (added_text + "\n\n" if added_text else "") + _option_question(shop, session, lang)
    session.stage = "cart"
    return f"{t('added', lang)}\n{cart_text(shop, session.cart, lang)}\n\n{t('cart_prompt', lang)}"


def _answer_option(shop: Shop, session: Session, text: str, lang: str) -> str:
    pending = session.queue[0]
    item = shop.by_id[pending["item"]]
    group = item.groups[session.group_index]

    picks: list = []
    if text in NONE_CHOICE and not group.required:
        picks = []
    else:
        numbers = [int(n) for n in re.findall(r"\d+", text)]
        if numbers:
            if any(not 1 <= n <= len(group.options) for n in numbers):
                return t("bad_choice", lang) + "\n\n" + _option_question(shop, session, lang)
            picks = [group.options[n - 1].id for n in dict.fromkeys(numbers)]
        else:  # "oat", "extra shot": the option's name works too
            picks = [o.id for o in group.options if has_phrase(text, o.name.lower())]
        if not picks or (len(picks) > 1 and not group.multiple):
            return t("bad_choice", lang) + "\n\n" + _option_question(shop, session, lang)

    session.chosen += picks
    session.group_index += 1
    if session.group_index < len(item.groups):
        return _option_question(shop, session, lang)

    _add_line(session.cart, pending["item"], pending["qty"], tuple(session.chosen))
    session.queue.pop(0)
    session.chosen, session.group_index = [], 0
    return _after_items(shop, session, lang, None)


def handle(session: Session, raw: str, shop: Shop, place_order: PlaceOrder,
           classify: Optional[Classifier] = None, location: Optional[dict] = None) -> Reply:
    """One customer message. `location` is a map pin the customer shared
    ({"lat", "lng", "label"}); raw is then usually empty."""
    text = " ".join(raw.lower().split())[:1000]
    words = set(re.findall(r"\w+", text))
    if session.lang not in shop.languages:  # e.g. a shop that replies in English only
        session.lang = shop.languages[0]

    # A person has taken over: stay silent until the customer asks for the bot back.
    if session.stage == "human":
        if location is None and text in {"bot", "menu", "مینو"}:
            session.stage = "idle"
            return Reply(greeting(shop, session.lang), voice=voice_for(shop, "greeting", session.lang))
        return Reply("")

    # A shared map pin. It only means something as the delivery address.
    if location is not None:
        lang = session.lang
        if session.stage != "address":
            return Reply(t("location_not_now", lang))
        pin = clean_location(location)
        if pin is None:
            return Reply(t("need_address", lang), ask_location=True)
        session.location, session.stage = pin, "address_detail"
        return Reply(t("ask_address_detail", lang))

    if text in LANG_COMMANDS:
        if LANG_COMMANDS[text] not in shop.languages:
            return Reply(t("english_only", "en") + "\n\n" + greeting(shop, session.lang))
        session.lang = LANG_COMMANDS[text]
        return Reply(t("lang_set", session.lang) + "\n\n" + greeting(shop, session.lang),
                     voice=voice_for(shop, "greeting", session.lang))

    # Steps where the customer types free text (a name, an address, a note, an
    # option answer): words like "shop" or "owner" are part of the answer, so only
    # a message that is exactly a command (e.g. "cancel", "human") counts as one.
    if session.stage in ("name", "address", "address_detail", "note", "options"):
        intents, items = [i for i in ("human", "cancel") if text in KEYWORDS[i]], {}
    else:
        intents, items = find_intents(text), shop.find_items(text)
        detected = detect_language(text, words)
        if detected in shop.languages:  # Urdu words are still understood; the reply language stays
            session.lang = detected
    lang = session.lang

    if "human" in intents:
        session.stage = "human"
        return Reply(t("handoff", lang), handoff=True)
    if "cancel" in intents:
        had_order = bool(session.cart or session.queue) or session.stage != "idle"
        session.reset()
        return Reply(t("cancelled" if had_order else "nothing_cancel", lang))

    if session.stage == "options":
        if not session.queue or session.queue[0]["item"] not in shop.by_id:
            session.reset()  # the item left the menu mid-question
            return Reply(t("order_failed", lang))
        return Reply(_answer_option(shop, session, text, lang))
    if session.stage == "name":
        name = raw.strip()[:60]
        if len(name) < 2:
            return Reply(t("need_name", lang))
        session.name, session.stage = name, "address"
        return Reply(t("ask_address", lang, name=name), ask_location=True)
    if session.stage == "address":
        address = raw.strip()[:ADDRESS_MAX]
        if len(address) < 10:
            return Reply(t("need_address", lang), ask_location=True)
        session.address, session.stage = address, "note"
        return Reply(t("ask_note", lang))
    if session.stage == "address_detail":
        detail = "" if text in SKIP else " ".join(raw.split())[:DETAIL_MAX]
        session.address = address_from_location(session.location, detail)
        session.stage = "note"
        return Reply(t("ask_note", lang))
    if session.stage == "note":
        session.note = "" if text in SKIP else raw.strip()[:300]
        session.stage, session.order_ref = "confirm", uuid.uuid4().hex
        note = f"\n{t('note_label', lang)}: {session.note}" if session.note else ""
        return Reply(f"{t('check', lang)}\n{cart_text(shop, session.cart, lang)}\n"
                     f"{t('name_label', lang)}: {session.name}\n{t('address_label', lang)}: {session.address}"
                     f"{note}\n{t('payment_line', lang)}\n\n{t('confirm_q', lang)}")
    if session.stage == "confirm":
        if words & YES:
            if any(line["item"] not in shop.by_id for line in session.cart):
                session.reset()
                return Reply(t("order_failed", lang))
            order = {"ref": session.order_ref, "lines": [dict(line) for line in session.cart],
                     "items": [{"name": shop.by_id[line["item"]].name, "qty": line["qty"],
                                "options": shop.option_names(line["item"], line["options"]),
                                "price": shop.unit_price(line["item"], line["options"])} for line in session.cart],
                     "name": session.name, "address": session.address, "note": session.note,
                     "location": session.location,
                     **shop.totals(session.cart)}
            try:
                placed = place_order(order)
            except OrderRejected as error:
                if error.retryable:
                    return Reply(t("order_failed_retry", lang))  # keep everything; YES tries again
                session.reset()
                return Reply(t("order_failed", lang))
            session.reset()
            order.update(placed)  # the place's own number and totals are the ones that count
            order["total_text"] = shop.money(order["total"])
            return Reply(t("confirmed", lang, number=placed["number"], total=shop.money(placed["total"])),
                         order=order, voice=voice_for(shop, "order_confirmed", lang))
        if words & NO:
            session.reset()
            return Reply(t("not_placed", lang))
        return Reply(t("confirm_remind", lang))

    # Item numbers from the menu ("3", "1, 6", "6 x 3").
    picked = shop.menu_numbers(text)
    if picked is not None:
        items, bad = picked
        if bad:
            return Reply(t("bad_number", lang, numbers=", ".join(map(str, bad)), last=len(shop.items)))

    # Nothing recognised by keywords: let the optional AI classifier have a go.
    if not intents and not items and not (words & YES) and classify is not None:
        intents, items = _validated(shop, classify(text))

    # "How much is the red velvet?" is a price question, not an order.
    if items and "menu" in intents and "order" not in intents:
        prices = "\n".join(f"• {shop.by_id[i].name} - {shop.money(shop.by_id[i].price)}" for i in items)
        alias = shop.by_id[next(iter(items))].aliases[0]
        return Reply(f"{prices}\n\n{t('price_hint', lang, alias=alias)}")

    if items:
        in_cart = {}
        for line in session.cart + session.queue:
            in_cart[line["item"]] = in_cart.get(line["item"], 0) + line["qty"]
        too_many = [shop.by_id[i].name for i, q in items.items() if in_cart.get(i, 0) + q > MAX_QTY]
        if too_many:
            return Reply(t("bulk", lang, max=MAX_QTY, items=", ".join(too_many)))
        direct = []
        for item_id, qty in items.items():
            if shop.by_id[item_id].groups:
                session.queue.append({"item": item_id, "qty": qty})
            else:
                _add_line(session.cart, item_id, qty, ())
                direct.append(item_id)
        added = None
        if direct and session.queue:  # say what went in before asking about the rest
            added = f"{t('added', lang)}\n{cart_text(shop, session.cart, lang)}"
        info = [info_text(shop, i, lang) for i in INFO_INTENTS if i in intents]
        reply = _after_items(shop, session, lang, added)
        return Reply("\n\n".join([*info, reply]))

    replies = [info_text(shop, i, lang) for i in INFO_INTENTS if i in intents]

    if session.stage == "cart" and words & YES:
        session.stage = "name"
        return Reply(t("ask_name", lang))

    if not replies:
        if "order" in intents or session.stage == "cart":
            replies.append(t("what_like", lang) + ("" if session.cart else " " + t("see_menu", lang)))
        elif "greeting" in intents:
            return Reply(greeting(shop, lang), voice=voice_for(shop, "greeting", lang))
        else:
            return Reply(t("unknown", lang, **examples(shop)))

    if session.stage == "cart":
        replies.append(t("cart_prompt", lang))
    # A voice note goes with the menu only when the menu is the whole answer.
    voice = voice_for(shop, "menu", lang) if intents == ["menu"] else None
    return Reply("\n\n".join(r.strip() for r in replies), voice=voice)
