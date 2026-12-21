"""Conversation logic: no network, no database."""

import dataclasses
from pathlib import Path

from bot.engine import OrderRejected, Session, handle
from bot.shop import Group, Item, Option, Shop, auto_aliases, shop_from_file

BAKERY = shop_from_file(Path(__file__).resolve().parent.parent / "bot" / "business.json")

# A cafe like the cafe-os demo: options with prices, one required group, cents.
CAFE = Shop(
    name="Test Cafe",
    items=[
        Item("1", "Latte", 400, ("latte", "lattes"), (
            Group("10", "Milk", True, False, (Option("101", "Whole", 0), Option("102", "Oat", 50))),
            Group("11", "Extras", False, True, (Option("111", "Extra shot", 75), Option("112", "Vanilla", 60))),
        )),
        Item("2", "Croissant", 300, ("croissant", "croissants")),
    ],
    delivery_fee=150, free_delivery_above=2000, currency_prefix="$", decimals=2,
    info={k: {"en": f"{k} info"} for k in ("hours", "location", "delivery", "payment")},
)

placed = []


def place(order):
    placed.append(order)
    return {"number": f"SC-{len(placed):04d}", "subtotal": order["subtotal"],
            "delivery": order["delivery"], "total": order["total"]}


def say(session, text, classify=None, shop=BAKERY, place_order=place):
    return handle(session, text, shop, place_order=place_order, classify=classify)


def checkout(s, shop=BAKERY, name="Sara", address="House 1, Gulberg III, Lahore", note="skip"):
    say(s, "done", shop=shop); say(s, name, shop=shop); say(s, address, shop=shop)
    return say(s, note, shop=shop)


def test_greeting_and_menu_use_real_prices():
    s = Session()
    assert "Welcome to Sweet Crumbs Bakery" in say(s, "Assalam o Alaikum").text
    menu = say(s, "menu please").text
    for item in BAKERY.items:
        assert item.name in menu and f"PKR {item.price:,}" in menu


def test_keywords_match_whole_words_only():
    # "chahiye" contains "hi" but is not a greeting.
    assert BAKERY.find_items("mujhe brownies chahiye") == {"brownies": 1}
    assert "Welcome" not in say(Session(), "mujhe kuch chahiye").text


def test_several_questions_in_one_message_are_all_answered():
    text = say(Session(), "what are your timings and delivery charges?").text
    assert "10:00 AM" in text and "Delivery charge PKR 200" in text and "PKR 3,000 or more" in text


def test_quantities_in_digits_words_and_roman_urdu():
    assert BAKERY.find_items("2 brownies and one red velvet cake") == {"brownies": 2, "red_velvet": 1}
    assert BAKERY.find_items("do cupcakes aur teen cookies") == {"cupcakes": 2, "cookies": 3}
    assert BAKERY.find_items("4x croissant") == {"croissant": 4}
    assert BAKERY.find_items("undo brownies") == {"brownies": 1}  # "do" inside a word is not a number


def test_longer_names_are_not_counted_twice():
    assert BAKERY.find_items("2 chocolate chip cookies") == {"cookies": 2}
    assert BAKERY.find_items("1 chocolate fudge cake") == {"choc_cake": 1}


def test_price_question_does_not_add_to_cart():
    s = Session()
    reply = say(s, "how much is the red velvet price?")
    assert "PKR 2,800" in reply.text
    assert s.cart == [] and s.stage == "idle"


def test_full_order_with_delivery_charge():
    placed.clear()
    s = Session()
    reply = say(s, "2 brownies")
    assert "PKR 2,400" in reply.text and "Delivery: PKR 200" in reply.text and "*Total: PKR 2,600*" in reply.text
    assert "name" in say(s, "done").text.lower()
    assert "address" in say(s, "Ali Raza").text.lower()
    assert "special instructions" in say(s, "House 5, Street 2, Johar Town, Lahore").text
    confirm = say(s, "skip").text
    assert "Ali Raza" in confirm and "Johar Town" in confirm and "YES" in confirm and "Note" not in confirm
    final = say(s, "yes")
    assert "SC-0001" in final.text and final.order["total"] == 2600
    assert placed[0]["items"] == [{"name": "Brownie Box (6 pcs)", "qty": 2, "options": [], "price": 1200}]
    assert placed[0]["lines"] == [{"item": "brownies", "qty": 2, "options": ()}]
    assert s.stage == "idle" and s.cart == []


def test_special_instructions_reach_the_order():
    placed.clear()
    s = Session()
    say(s, "1 cupcakes")
    confirm = checkout(s, note="Please write Happy Birthday Ali").text
    assert "Note: Please write Happy Birthday Ali" in confirm
    assert say(s, "yes").order["note"] == "Please write Happy Birthday Ali"


def test_free_delivery_above_threshold():
    t = BAKERY.totals([{"item": "red_velvet", "qty": 1, "options": ()}, {"item": "cookies", "qty": 1, "options": ()}])
    assert t == {"subtotal": 3700, "delivery": 0, "total": 3700}


def test_items_add_up_across_messages():
    s = Session()
    say(s, "1 cupcakes")
    reply = say(s, "2 cupcakes and 1 croissant")
    assert s.cart == [{"item": "cupcakes", "qty": 3, "options": ()}, {"item": "croissant", "qty": 1, "options": ()}]
    assert "3 × Cupcakes" in reply.text and "DONE" in reply.text


def test_name_and_address_can_contain_keyword_words():
    s = Session()
    say(s, "1 cookies"); say(s, "done")
    assert "address" in say(s, "Owner Shop Person").text.lower()  # keyword words, but a name
    assert s.name == "Owner Shop Person"
    say(s, "Shop 4, near the person who sells cash registers, Model Town")
    assert s.stage == "note" and "Model Town" in s.address


def test_short_address_is_rejected():
    s = Session()
    say(s, "1 cookies"); say(s, "done"); say(s, "Sara")
    assert "full address" in say(s, "Lahore").text
    assert s.stage == "address"


def test_no_at_confirmation_cancels_without_placing():
    placed.clear()
    s = Session()
    say(s, "1 cookies"); checkout(s)
    assert "not placed" in say(s, "no").text
    assert placed == [] and s.cart == []


def test_cancel_works_mid_checkout():
    s = Session()
    say(s, "1 cookies"); say(s, "done")
    assert "cancelled" in say(s, "cancel").text
    assert s.stage == "idle" and s.cart == []


def test_human_handoff_pauses_the_bot_until_bot_is_sent():
    s = Session()
    reply = say(s, "I want to talk to a human")
    assert reply.handoff and s.stage == "human"
    assert say(s, "hello?").text == ""          # the owner is answering now
    assert "Welcome" in say(s, "bot").text and s.stage == "idle"


def test_bulk_orders_go_to_a_person():
    s = Session()
    assert "HUMAN" in say(s, "50 cupcakes").text
    assert s.cart == []


def test_unknown_message_without_ai_gets_help_text():
    assert "didn't understand" in say(Session(), "asdfgh").text


def test_ai_is_used_only_when_keywords_find_nothing():
    calls = []
    say(Session(), "menu", classify=lambda t: calls.append(t))
    assert calls == []
    s = Session()
    reply = say(s, "kuch meetha birthday ke liye", classify=lambda t: {"intents": ["order"], "items": [{"id": "choc_cake", "qty": 1}]})
    assert s.cart == [{"item": "choc_cake", "qty": 1, "options": ()}] and "PKR 2,400" in reply.text


def test_ai_output_is_validated_against_the_menu():
    s = Session()
    bad = {"intents": ["refund", "menu"], "items": [{"id": "free_cake", "qty": 1}, {"id": "cookies", "qty": -3},
                                                    {"id": "cookies", "qty": True}, "junk"]}
    reply = say(s, "kuch bhi", classify=lambda t: bad)
    assert s.cart == []                           # invented item and bad quantities ignored
    assert "Sweet Crumbs Bakery ka menu" in reply.text  # the one real intent still answered (in Roman Urdu)


def test_ai_failure_falls_back_to_help_text():
    assert "samajh nahi aaya" in say(Session(), "kuch bhi", classify=lambda t: None).text
    assert "didn't understand" in say(Session(), "zzzz", classify=lambda t: None).text


# ---- Ordering by menu number ----

def test_menu_numbers_pick_items():
    s = Session()
    say(s, "menu")
    reply = say(s, "1")
    assert s.cart == [{"item": "choc_cake", "qty": 1, "options": ()}]
    assert "Chocolate Fudge Cake" in reply.text and "DONE" in reply.text
    say(s, "6")
    assert [line["item"] for line in s.cart] == ["choc_cake", "croissant"]


def test_several_numbers_and_quantities_in_one_message():
    s = Session(); say(s, "1, 6")
    assert {line["item"] for line in s.cart} == {"choc_cake", "croissant"}
    s = Session(); say(s, "#3 and 5 x 2")
    assert s.cart == [{"item": "brownies", "qty": 1, "options": ()}, {"item": "cookies", "qty": 2, "options": ()}]
    s = Session(); say(s, "6 x 3")
    assert s.cart == [{"item": "croissant", "qty": 3, "options": ()}]


def test_urdu_digits_pick_items_too():
    s = Session(); say(s, "۴")
    assert s.cart == [{"item": "cupcakes", "qty": 1, "options": ()}]


def test_number_not_on_the_menu_is_explained():
    s = Session()
    reply = say(s, "9")
    assert "no item number 9" in reply.text and "1 to 6" in reply.text and s.cart == []
    say(s, "2, 0")                                   # one good, one bad: nothing added
    assert s.cart == []


def test_numbers_are_not_menu_picks_during_checkout():
    s = Session()
    say(s, "1"); say(s, "done"); say(s, "Sara")
    say(s, "House 12, Street 4, Gulberg, Lahore")  # address with numbers
    assert s.stage == "note" and len(s.cart) == 1


def test_menu_tells_customers_they_can_send_numbers():
    assert "*3 x 2*" in say(Session(), "menu").text


# ---- Options (Milk: Whole / Oat, Extras) ----

def test_item_with_options_asks_each_group_in_turn():
    s = Session()
    reply = say(s, "2 lattes", shop=CAFE)
    assert s.stage == "options"
    assert "*Latte* ×2 · *Milk*" in reply.text and "2. Oat (+$0.50)" in reply.text
    assert "\n0. " not in reply.text                 # Milk is required: no "none" choice
    reply = say(s, "2", shop=CAFE)
    assert "*Extras*" in reply.text and "0. No thanks" in reply.text and "1. Extra shot (+$0.75)" in reply.text
    reply = say(s, "1, 2", shop=CAFE)                # extras allow several
    assert s.stage == "cart"
    assert s.cart == [{"item": "1", "qty": 2, "options": ("102", "111", "112")}]
    # 4.00 + 0.50 + 0.75 + 0.60 = 5.85 × 2 = 11.70, + 1.50 delivery
    assert "2 × Latte (Oat, Extra shot, Vanilla) = $11.70" in reply.text and "*Total: $13.20*" in reply.text


def test_option_names_work_as_answers():
    s = Session()
    say(s, "1 latte", shop=CAFE)
    say(s, "oat please", shop=CAFE)
    say(s, "no thanks", shop=CAFE)
    assert s.cart == [{"item": "1", "qty": 1, "options": ("102",)}]


def test_required_choice_cannot_be_skipped_and_bad_answers_ask_again():
    s = Session()
    say(s, "1 latte", shop=CAFE)
    for answer in ("0", "5", "skip", "1, 2"):         # none, out of range, skip, two for a one-choice group
        reply = say(s, answer, shop=CAFE)
        assert "please reply with one of the numbers" in reply.text and "*Milk*" in reply.text
    assert s.stage == "options" and s.cart == []


def test_items_without_options_go_straight_in_while_others_are_asked():
    s = Session()
    reply = say(s, "1 croissant and 1 latte", shop=CAFE)
    assert "1 × Croissant" in reply.text and "*Milk*" in reply.text
    say(s, "1", shop=CAFE); say(s, "0", shop=CAFE)
    assert s.cart == [{"item": "2", "qty": 1, "options": ()}, {"item": "1", "qty": 1, "options": ("101",)}]


def test_same_item_with_different_options_stays_separate():
    s = Session()
    say(s, "1 latte", shop=CAFE); say(s, "1", shop=CAFE); say(s, "0", shop=CAFE)
    say(s, "1 latte", shop=CAFE); say(s, "2", shop=CAFE); say(s, "0", shop=CAFE)
    say(s, "1 latte", shop=CAFE); say(s, "1", shop=CAFE); say(s, "0", shop=CAFE)
    assert s.cart == [{"item": "1", "qty": 2, "options": ("101",)}, {"item": "1", "qty": 1, "options": ("102",)}]


def test_cancel_and_human_still_work_while_choosing_options():
    s = Session()
    say(s, "1 latte", shop=CAFE)
    assert "cancelled" in say(s, "cancel", shop=CAFE).text and s.queue == []
    s = Session()
    say(s, "1 latte", shop=CAFE)
    assert say(s, "human", shop=CAFE).handoff


def test_cafe_order_sends_lines_with_options_and_uses_the_returned_total():
    sent = []

    def cafe_place(order):
        sent.append(order)
        return {"number": "#41", "subtotal": 999, "delivery": 0, "total": 999}  # the cafe's word is final

    s = Session()
    say(s, "1 latte", shop=CAFE); say(s, "2", shop=CAFE); say(s, "1", shop=CAFE)
    checkout(s, shop=CAFE, note="extra hot")
    reply = say(s, "yes", shop=CAFE, place_order=cafe_place)
    assert sent[0]["lines"] == [{"item": "1", "qty": 1, "options": ("102", "111")}]
    assert sent[0]["note"] == "extra hot" and len(sent[0]["ref"]) == 32
    assert "#41" in reply.text and "$9.99" in reply.text and reply.order["total_text"] == "$9.99"


def test_system_down_keeps_the_order_so_yes_can_retry_with_the_same_ref():
    attempts = []

    def flaky(order):
        attempts.append(order["ref"])
        if len(attempts) == 1:
            raise OrderRejected("down", retryable=True)
        return {"number": "#7", "subtotal": order["subtotal"], "delivery": order["delivery"], "total": order["total"]}

    s = Session()
    say(s, "1 croissant", shop=CAFE); checkout(s, shop=CAFE)
    assert "try again" in say(s, "yes", shop=CAFE, place_order=flaky).text and s.stage == "confirm"
    assert "#7" in say(s, "yes", shop=CAFE, place_order=flaky).text
    assert attempts[0] == attempts[1]                # same ref: the cafe can't create it twice


def test_rejected_order_is_explained_and_cleared():
    def reject(order):
        raise OrderRejected("Latte needs a choice for Milk.", retryable=False)

    s = Session()
    say(s, "1 croissant", shop=CAFE); checkout(s, shop=CAFE)
    assert "wasn't placed" in say(s, "yes", shop=CAFE, place_order=reject).text
    assert s.stage == "idle" and s.cart == []


def test_item_removed_from_menu_before_confirming():
    s = Session()
    say(s, "1 croissant", shop=CAFE); checkout(s, shop=CAFE)
    smaller = Shop(name="Test Cafe", items=[CAFE.items[0]], delivery_fee=150, free_delivery_above=2000,
                   currency_prefix="$", decimals=2, info=CAFE.info)
    assert "wasn't placed" in say(s, "yes", shop=smaller).text


def test_cafe_delivery_text_uses_the_cafe_fee():
    text = say(Session(), "delivery?", shop=CAFE).text
    assert "Delivery charge $1.50" in text and "$20.00 or more" in text


def test_help_examples_come_from_the_shops_own_menu():
    greeting = say(Session(), "hello", shop=CAFE).text
    assert '"2 latte"' in greeting and "cupcake" not in greeting
    menu = say(Session(), "menu", shop=CAFE).text
    assert '"2 latte and 1 croissant"' in menu and "brownie" not in menu
    assert '"2 chocolate cake and 1 red velvet"' in say(Session(), "menu").text  # the bakery's own


def test_auto_aliases_for_cafe_os_names():
    a = auto_aliases(["Latte", "Chai Latte", "Blueberry Muffin", "Cold Brew"])
    assert "chai latte" in a["Chai Latte"] and "latte" not in a["Chai Latte"]  # "latte" is shared
    assert "muffin" in a["Blueberry Muffin"] and "muffins" in a["Blueberry Muffin"]
    assert "lattes" in a["Latte"] and a["Blueberry Muffin"][0] == "blueberry muffin"  # name first


# ---- English-only shops (RUST Coffee Shop) ----

ENGLISH_CAFE = Shop(name="RUST Coffee Shop", items=CAFE.items, delivery_fee=150, free_delivery_above=2000,
                    currency_prefix="$", decimals=2, info=CAFE.info, languages=("en",), emoji="☕",
                    voice={"languages": ["roman", "ur"], "clips": {"greeting": "greeting.ogg"}})


def test_english_only_shop_greets_in_english_without_a_language_hint():
    text = say(Session(), "hello", shop=ENGLISH_CAFE).text
    assert "Welcome to RUST Coffee Shop ☕" in text and "ROMAN" not in text and "اردو" not in text


def test_english_only_shop_replies_in_english_to_urdu_and_roman_urdu():
    s = Session()
    reply = say(s, "مینو بھیجیں", shop=ENGLISH_CAFE)       # Urdu is understood...
    assert "RUST Coffee Shop menu" in reply.text and s.lang == "en"  # ...but the answer is English
    reply = say(s, "2 latte chahiye", shop=ENGLISH_CAFE)
    assert "Choose one" in reply.text and s.lang == "en"


def test_english_only_shop_refuses_language_switch_politely():
    s = Session()
    reply = say(s, "urdu", shop=ENGLISH_CAFE)
    assert "only chat in English" in reply.text and s.lang == "en"


def test_customer_who_spoke_urdu_elsewhere_gets_english_here():
    s = Session(lang="ur")
    assert "Welcome to RUST Coffee Shop" in say(s, "hello", shop=ENGLISH_CAFE).text and s.lang == "en"


def test_english_only_shop_sends_no_urdu_voice_notes():
    assert say(Session(), "salam", shop=ENGLISH_CAFE).voice is None


def test_bakery_still_offers_all_three_languages():
    assert "*ROMAN* likhein" in say(Session(), "hello").text


# ---- Languages ----

def test_roman_urdu_is_detected_and_remembered():
    s = Session()
    assert "Rozana subah 10 baje" in say(s, "timings kya hain?").text
    assert s.lang == "roman"
    reply = say(s, "2 brownies")                  # no language clues: stays Roman Urdu
    assert "Aap ke order mein shamil kar diya" in reply.text and "DONE" in reply.text


def test_urdu_script_is_detected_and_understood():
    s = Session()
    reply = say(s, "مینو بھیجیں")
    assert s.lang == "ur" and "Sweet Crumbs Bakery کا مینو" in reply.text and "PKR 2,400" in reply.text
    reply = say(s, "دو براؤنی اور ایک ریڈ ویلوٹ")
    assert {(line["item"], line["qty"]) for line in s.cart} == {("brownies", 2), ("red_velvet", 1)}
    assert "آپ کے آرڈر میں شامل کر دیا" in reply.text and "مفت" in reply.text  # 5,200 > 3,000


def test_full_order_in_urdu():
    placed.clear()
    s = Session()
    say(s, "۲ کپ کیک")                            # Urdu digits work too
    assert s.cart == [{"item": "cupcakes", "qty": 2, "options": ()}]
    assert "نام" in say(s, "بس").text
    assert "پتہ" in say(s, "حنا").text
    assert "خاص ہدایت" in say(s, "مکان 5، گلی 3، جوہر ٹاؤن، لاہور").text
    assert "تصدیق" in say(s, "نہیں").text         # "no" here means no special instructions
    final = say(s, "جی")
    assert "کنفرم ہو گیا" in final.text and final.order["total"] == 2200


def test_language_commands_switch_and_greet():
    s = Session()
    reply = say(s, "اردو")
    assert s.lang == "ur" and "اردو میں جواب" in reply.text and "خوش آمدید" in reply.text
    assert say(s, "english").text.startswith("Okay, I'll reply in English.")
    assert s.lang == "en"
    say(s, "roman")
    assert s.lang == "roman"


def test_name_and_address_do_not_change_the_language():
    s = Session(lang="roman")
    say(s, "1 cookies"); say(s, "done")
    say(s, "Please Call Me Sara")                 # English words in a name
    assert s.lang == "roman"


# ---- Shared location (map pin) as the delivery address ----

LAHORE = {"lat": 31.520370, "lng": 74.358749, "label": ""}


def to_address_step(s, shop=BAKERY):
    say(s, "1 cookies", shop=shop); say(s, "done", shop=shop)
    return say(s, "Sara", shop=shop)


def share(s, location, shop=BAKERY):
    return handle(s, "", shop, place_order=place, location=location)


def test_address_question_offers_the_location_button():
    s = Session()
    asked = to_address_step(s)
    assert asked.ask_location and "Send location" in asked.text and s.stage == "address"


def test_shared_location_then_house_number_becomes_the_address():
    s = Session()
    to_address_step(s)
    got = share(s, LAHORE)
    assert s.stage == "address_detail" and "house or flat number" in got.text and not got.ask_location
    assert "special instructions" in say(s, "House 12, near the mosque").text
    check = say(s, "skip")
    assert "House 12, near the mosque · 📍 https://maps.google.com/?q=31.52037,74.358749" in check.text
    placed.clear()
    say(s, "yes")
    assert placed[0]["address"] == "House 12, near the mosque · 📍 https://maps.google.com/?q=31.52037,74.358749"
    assert placed[0]["location"] == {"lat": 31.52037, "lng": 74.358749, "label": ""}


def test_skipping_the_house_number_keeps_the_place_name_or_just_the_link():
    s = Session()
    to_address_step(s)
    share(s, {"lat": 31.5, "lng": 74.3, "label": "Liberty Market, Gulberg III"})
    say(s, "skip")
    assert s.address == "Liberty Market, Gulberg III · 📍 https://maps.google.com/?q=31.5,74.3"
    s2 = Session()
    to_address_step(s2)
    share(s2, {"lat": 31.5, "lng": 74.3})
    say(s2, "skip")
    assert s2.address == "📍 https://maps.google.com/?q=31.5,74.3"


def test_location_address_fits_cafe_os_and_keeps_the_link_whole():
    s = Session()
    to_address_step(s)
    share(s, LAHORE)
    say(s, "Flat " + "9" * 400)
    assert len(s.address) <= 200 and s.address.endswith("https://maps.google.com/?q=31.52037,74.358749")


def test_bad_or_early_locations():
    s = Session()
    to_address_step(s)
    for bad in ({"lat": 200, "lng": 74}, {"lat": "x", "lng": 1}, {"lat": 0, "lng": 0}, {}):
        reply = share(s, bad)
        assert reply.ask_location and s.stage == "address"   # asked again, nothing saved
    early = Session()
    assert "when you place your order" in share(early, LAHORE).text and early.stage == "idle"
    say(early, "1 cookies")
    assert "order" in share(early, LAHORE).text and early.stage == "cart"   # cart kept


def test_typed_address_still_works_and_location_is_silent_when_a_person_has_the_chat():
    s = Session()
    to_address_step(s)
    say(s, "House 1, Gulberg III, Lahore")
    assert s.stage == "note" and s.location is None
    h = Session(stage="human")
    assert share(h, LAHORE).text == ""


def test_location_wording_in_roman_urdu_and_urdu():
    for lang, word in (("roman", "Location mil gayi"), ("ur", "لوکیشن مل گئی")):
        s = Session(lang=lang)
        to_address_step(s)
        assert word in share(s, LAHORE).text


# ---- Voice notes (the owner's recorded clips) ----
# Their own shop settings, so these test the feature whatever the demo profile
# currently records: all three clips, sent to Roman Urdu and Urdu customers only.
VOICE_BAKERY = dataclasses.replace(BAKERY, voice={
    "languages": ["roman", "ur"],
    "clips": {"greeting": "greeting.ogg", "menu": "menu.ogg", "order_confirmed": "order_confirmed.ogg"},
})


def test_voice_notes_go_to_the_languages_the_shop_chose():
    s = Session(lang="roman")
    assert say(s, "salam", shop=VOICE_BAKERY).voice == "greeting"
    assert say(s, "menu", shop=VOICE_BAKERY).voice == "menu"
    say(s, "1 cookies", shop=VOICE_BAKERY); checkout(s, shop=VOICE_BAKERY)
    assert say(s, "haan", shop=VOICE_BAKERY).voice == "order_confirmed"


def test_no_voice_notes_for_a_language_the_shop_left_out():
    s = Session(lang="en")
    assert say(s, "hello", shop=VOICE_BAKERY).voice is None
    assert say(s, "menu", shop=VOICE_BAKERY).voice is None


def test_menu_voice_note_only_when_the_menu_is_the_whole_answer():
    s = Session(lang="roman")
    assert say(s, "menu aur timings batao", shop=VOICE_BAKERY).voice is None   # two answers: text only
    assert say(s, "2 brownies", shop=VOICE_BAKERY).voice is None


def test_demo_bakery_plays_its_welcome_to_every_customer():
    # The demo has one clip, the owner's Urdu welcome, for every language.
    for lang in ("en", "roman", "ur"):
        assert say(Session(lang=lang), "salam").voice == "greeting"
    assert say(Session(lang="en"), "menu").voice is None
