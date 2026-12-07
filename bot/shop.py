"""What the bot sells and how it talks about it: the menu (items, options,
prices), delivery rules, money format, and the shop's info texts.

A Shop comes from one of two places:
- a JSON file (bot/business.json): a standalone business like the demo bakery
- cafe-os: the live menu from the cafe's own system (see cafeos.py), with the
  shop's info texts still from a small JSON profile (bot/cafe.json)

Prices are in the shop's minor unit: whole rupees for the bakery (decimals 0),
cents for cafe-os (decimals 2).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

NUMBER_WORDS = {"one": 1, "ek": 1, "two": 2, "do": 2, "three": 3, "teen": 3, "four": 4, "char": 4,
                "five": 5, "paanch": 5, "six": 6, "chay": 6,
                "ایک": 1, "دو": 2, "تین": 3, "چار": 4, "پانچ": 5, "چھ": 6}
_QTY = r"(?:(?<!\w)(\d+|" + "|".join(NUMBER_WORDS) + r")\s*(?:x\s*)?)?"

# A message made only of menu numbers: "3", "1, 6", "#2 and 5", "6 x 3" (three of item 6).
_NUMBERS_ONLY = re.compile(r"(?:\s*(?:#|item\s*|no\.?\s*)?\d+(?:\s*[x×]\s*\d+)?\s*(?:,|and|aur|اور|&|\+)?)+\s*")
_NUMBER_PICK = re.compile(r"(?:#|item\s*|no\.?\s*)?(\d+)(?:\s*[x×]\s*(\d+))?")


def has_phrase(text: str, phrase: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text) is not None


@dataclass(frozen=True)
class Option:
    id: str
    name: str
    price: int  # change to the item's price; can be negative


@dataclass(frozen=True)
class Group:
    id: str
    name: str
    required: bool
    multiple: bool
    options: tuple


@dataclass(frozen=True)
class Item:
    id: str
    name: str
    price: int
    aliases: tuple
    groups: tuple = ()


@dataclass
class Shop:
    name: str
    items: list
    delivery_fee: int
    free_delivery_above: Optional[int]
    currency_prefix: str
    decimals: int
    info: dict  # "hours" | "location" | "delivery" | "payment" -> {lang: text}
    voice: dict = field(default_factory=dict)
    # Reply languages this shop offers, first one is the default. ("en",) = English only.
    languages: tuple = ("en", "roman", "ur")
    emoji: str = "🍰"

    def __post_init__(self) -> None:
        self.by_id = {item.id: item for item in self.items}
        # Longest alias first, so "chocolate cake" is matched before "chocolate".
        self._aliases = sorted(((alias, item.id) for item in self.items for alias in item.aliases),
                               key=lambda pair: -len(pair[0]))

    # ---- money ----

    def money(self, amount: int) -> str:
        value = amount / (10 ** self.decimals)
        return f"{self.currency_prefix}{value:,.{self.decimals}f}"

    def option_map(self, item_id: str) -> dict:
        return {o.id: o for g in self.by_id[item_id].groups for o in g.options}

    def unit_price(self, item_id: str, option_ids: tuple) -> int:
        options = self.option_map(item_id)
        price = self.by_id[item_id].price + sum(options[o].price for o in option_ids if o in options)
        return max(0, price)  # a discount option can't make it free-plus

    def option_names(self, item_id: str, option_ids: tuple) -> list:
        options = self.option_map(item_id)
        return [options[o].name for o in option_ids if o in options]

    def delivery_for(self, subtotal: int) -> int:
        if self.free_delivery_above is not None and subtotal >= self.free_delivery_above:
            return 0
        return self.delivery_fee

    def totals(self, cart: list) -> dict:
        subtotal = sum(self.unit_price(line["item"], line["options"]) * line["qty"] for line in cart)
        delivery = self.delivery_for(subtotal)
        return {"subtotal": subtotal, "delivery": delivery, "total": subtotal + delivery}

    # ---- understanding messages ----

    def find_items(self, text: str) -> dict:
        """'2 brownies and one red velvet' -> {'brownies': 2, 'red_velvet': 1}."""
        found: dict = {}
        for alias, item_id in self._aliases:
            pattern = re.compile(_QTY + r"(?<!\w)" + re.escape(alias) + r"(?!\w)")
            while (match := pattern.search(text)):
                raw = match.group(1)
                qty = int(raw) if raw and raw.isdigit() else NUMBER_WORDS.get(raw or "", 1)
                found[item_id] = found.get(item_id, 0) + qty
                # Blank out the match so a shorter alias can't count it again.
                text = text[:match.start()] + " " * (match.end() - match.start()) + text[match.end():]
        return found

    def menu_numbers(self, text: str) -> Optional[tuple]:
        """For a numbers-only message, return (items, bad_numbers); otherwise None."""
        if not _NUMBERS_ONLY.fullmatch(text):
            return None
        items, bad = {}, []
        for number, qty in _NUMBER_PICK.findall(text):
            n, q = int(number), int(qty) if qty else 1
            if 1 <= n <= len(self.items) and q > 0:
                item_id = self.items[n - 1].id
                items[item_id] = items.get(item_id, 0) + q
            else:
                bad.append(n)
        return items, bad


# ---- building shops ----

def load_profile(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _groups_from_json(raw: list) -> tuple:
    return tuple(Group(id=str(g["id"]), name=g["name"], required=bool(g.get("required")),
                       multiple=bool(g.get("multiple")),
                       options=tuple(Option(id=str(o["id"]), name=o["name"], price=int(o.get("price", 0)))
                                     for o in g["options"]))
                 for g in raw)


def shop_from_file(path: Path) -> Shop:
    """A standalone business whose menu lives in its JSON file."""
    data = load_profile(path)
    items = [Item(id=str(m["id"]), name=m["name"], price=int(m["price"]),
                  aliases=tuple(a.lower() for a in m.get("aliases", [m["name"]])),
                  groups=_groups_from_json(m.get("groups", [])))
             for m in data["menu"]]
    currency = data.get("currency", {})
    return Shop(name=data["name"], items=items, delivery_fee=int(data["delivery_charge"]),
                free_delivery_above=data.get("free_delivery_above"),
                currency_prefix=currency.get("prefix", "PKR "), decimals=int(currency.get("decimals", 0)),
                info={k: data[k] for k in ("hours", "location", "delivery", "payment")},
                voice=data.get("voice", {}), **profile_extras(data))


def profile_extras(data: dict) -> dict:
    """Optional profile settings: which reply languages, and the greeting emoji."""
    extras = {}
    if data.get("languages"):
        extras["languages"] = tuple(data["languages"])
    if data.get("emoji"):
        extras["emoji"] = data["emoji"]
    return extras


def auto_aliases(items: list) -> dict:
    """Aliases for menu items that only have a name (cafe-os): the full name, its
    plural, and the last word when no other item shares it ("muffin")."""
    last_words: dict = {}
    for name in items:
        last = name.lower().split()[-1]
        last_words[last] = last_words.get(last, 0) + 1
    result = {}
    for name in items:
        full = name.lower()
        aliases = {full, full + "s"}
        last = full.split()[-1]
        if last_words[last] == 1 and len(last) > 3:
            aliases |= {last, last + "s"}
        # The name itself first: it's what example messages use.
        result[name] = (full, *sorted(aliases - {full}, key=len, reverse=True))
    return result
