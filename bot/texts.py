"""Every sentence the bot can send, in English (en), Roman Urdu (roman) and Urdu (ur).

Written by people, not generated per message, so the wording is always the
same and nothing can be invented. Placeholders in {braces} are filled by code.
"""

TEXT = {
    "greeting": {
        "en": "Assalam o Alaikum! Welcome to {name} {emoji}\nI'm the automated assistant. Reply *MENU* for prices, "
              "or send your order, e.g. \"{example}\". Type *HUMAN* anytime to talk to a person.",
        "roman": "Assalam o Alaikum! {name} mein khush aamdeed {emoji}\nMain automated assistant hoon. Qeemat dekhne ke "
                 "liye *MENU* likhein, ya apna order bhejein, jaise \"{example}\". Kisi insaan se baat ke liye "
                 "*HUMAN* likhein.",
        "ur": "السلام علیکم! {name} میں خوش آمدید {emoji}\nمیں خودکار اسسٹنٹ ہوں۔ قیمتیں دیکھنے کے لیے *مینو* لکھیں، "
              "یا اپنا آرڈر بھیجیں، جیسے \"{example}\"۔ کسی انسان سے بات کرنے کے لیے *انسان* لکھیں۔",
    },
    # Added to the English greeting only when the shop offers the other languages.
    "lang_hint": {"en": "Roman Urdu ke liye *ROMAN* likhein · اردو کے لیے *اردو* لکھیں"},
    "english_only": {"en": "Sorry, we can only chat in English here."},
    "lang_set": {
        "en": "Okay, I'll reply in English.",
        "roman": "Theek hai, ab main Roman Urdu mein jawab doon ga.",
        "ur": "ٹھیک ہے، اب میں اردو میں جواب دوں گا۔",
    },
    "unknown": {
        "en": "Sorry, I didn't understand that. You can ask about *MENU*, *TIMINGS*, *DELIVERY* or *PAYMENT*, "
              "or send an order like \"{example}\". Type *HUMAN* to talk to a person.",
        "roman": "Maazrat, mujhe samajh nahi aaya. Aap *MENU*, *TIMINGS*, *DELIVERY* ya *PAYMENT* ke baare mein "
                 "pooch sakte hain, ya order bhejein jaise \"{example}\". Insaan se baat ke liye *HUMAN* likhein.",
        "ur": "معذرت، مجھے سمجھ نہیں آیا۔ آپ *مینو*، *اوقات*، *ڈیلیوری* یا *ادائیگی* کے بارے میں پوچھ سکتے ہیں، "
              "یا آرڈر بھیجیں جیسے \"{example}\"۔ انسان سے بات کرنے کے لیے *انسان* لکھیں۔",
    },
    "text_only": {
        "en": "Sorry, I can only read text messages. Please type your message, or send *HUMAN* to talk to a person.",
        "roman": "Maazrat, main sirf likha hua message parh sakta hoon. Meharbani karke type karein, "
                 "ya *HUMAN* likhein.",
        "ur": "معذرت، میں صرف لکھا ہوا پیغام پڑھ سکتا ہوں۔ براہ مہربانی لکھ کر بھیجیں، یا *انسان* لکھیں۔",
    },
    "menu_title": {"en": "*{name} menu*", "roman": "*{name} ka menu*", "ur": "*{name} کا مینو*"},
    "menu_hint": {
        "en": "To order, send the item number (e.g. *3*, or *3 x 2* for two) or just write what you want, "
              "e.g. \"{example2}\".",
        "roman": "Order ke liye item ka number bhejein (jaise *3*, ya do ke liye *3 x 2*) ya likh dein kya chahiye, "
                 "jaise \"{example2_roman}\".",
        "ur": "آرڈر کے لیے آئٹم کا نمبر بھیجیں (جیسے *3*، یا دو کے لیے *3 x 2*) یا لکھ دیں کیا چاہیے، "
              "جیسے \"{example2_ur}\"۔",
    },
    "bad_number": {
        "en": "There's no item number {numbers} on the menu. Please choose a number from 1 to {last}, "
              "or send *MENU* to see the list.",
        "roman": "Menu mein item number {numbers} nahi hai. 1 se {last} tak koi number chunein, "
                 "ya list dekhne ke liye *MENU* likhein.",
        "ur": "مینو میں آئٹم نمبر {numbers} نہیں ہے۔ 1 سے {last} تک کوئی نمبر چنیں، "
              "یا فہرست دیکھنے کے لیے *مینو* لکھیں۔",
    },
    "price_hint": {
        "en": "To order, send the quantity, e.g. \"1 {alias}\".",
        "roman": "Order ke liye quantity bhejein, jaise \"1 {alias}\".",
        "ur": "آرڈر کے لیے تعداد بھیجیں، جیسے \"1 {alias}\"۔",
    },
    "added": {"en": "Added to your order:", "roman": "Aap ke order mein shamil kar diya:", "ur": "آپ کے آرڈر میں شامل کر دیا:"},
    "delivery_label": {"en": "Delivery", "roman": "Delivery", "ur": "ڈیلیوری"},
    "free": {"en": "FREE", "roman": "FREE", "ur": "مفت"},
    "total_label": {"en": "Total", "roman": "Kul", "ur": "کل"},
    "cart_prompt": {
        "en": "Anything else? Send more items, or reply *DONE* to place the order.",
        "roman": "Kuch aur? Mazeed items bhejein, ya order dene ke liye *DONE* likhein.",
        "ur": "کچھ اور؟ مزید چیزیں بھیجیں، یا آرڈر دینے کے لیے *بس* لکھیں۔",
    },
    "what_like": {"en": "What would you like?", "roman": "Aap ko kya chahiye?", "ur": "آپ کو کیا چاہیے؟"},
    "see_menu": {"en": "Send *MENU* to see prices.", "roman": "Qeemat ke liye *MENU* likhein.",
                 "ur": "قیمتوں کے لیے *مینو* لکھیں۔"},
    "bulk": {
        "en": "For more than {max} of an item ({items}), please type *HUMAN* and our team will arrange a bulk order.",
        "roman": "Kisi item ke {max} se zyada ({items}) ke liye *HUMAN* likhein, hamari team bulk order arrange karegi.",
        "ur": "کسی چیز کی {max} سے زیادہ تعداد ({items}) کے لیے *انسان* لکھیں، ہماری ٹیم بڑا آرڈر ترتیب دے گی۔",
    },
    "ask_name": {"en": "Great! What name should we put on the order?", "roman": "Zabardast! Order kis naam par likhein?",
                 "ur": "بہت اچھا! آرڈر کس نام پر لکھیں؟"},
    "need_name": {"en": "Please send the name for this order.", "roman": "Meharbani karke order ke liye naam bhejein.",
                  "ur": "براہ مہربانی آرڈر کے لیے نام بھیجیں۔"},
    "ask_address": {
        "en": "Thanks {name}! Where should we deliver? Tap *📍 Send location* to share where you are, "
              "or type the full address.",
        "roman": "Shukriya {name}! Delivery kahan karni hai? Apni jagah bhejne ke liye *📍 Send location* "
                 "dabayein, ya poora pata likh dein.",
        "ur": "شکریہ {name}! ڈیلیوری کہاں کرنی ہے؟ اپنی جگہ بھیجنے کے لیے *📍 لوکیشن بھیجیں* دبائیں، "
              "یا پورا پتہ لکھ دیں۔",
    },
    "need_address": {
        "en": "Please tap *📍 Send location*, or type the full address (house, street, area) so the rider "
              "can find you.",
        "roman": "Meharbani karke *📍 Send location* dabayein, ya poora pata likhein (ghar, gali, ilaqa) "
                 "taake rider aap tak pohanch sake.",
        "ur": "براہ مہربانی *📍 لوکیشن بھیجیں* دبائیں، یا پورا پتہ لکھیں (گھر، گلی، علاقہ) تاکہ رائیڈر "
              "آپ تک پہنچ سکے۔",
    },
    "ask_address_detail": {
        "en": "Got your location 📍 Now add your house or flat number, floor, or a nearby landmark "
              "(e.g. \"House 12, near the mosque\"), or reply *SKIP*.",
        "roman": "Location mil gayi 📍 Ab ghar ya flat number, manzil, ya qareeb koi nishani likh dein "
                 "(jaise \"House 12, masjid ke paas\"), ya *SKIP* likhein.",
        "ur": "لوکیشن مل گئی 📍 اب گھر یا فلیٹ نمبر، منزل، یا قریب کوئی نشانی لکھ دیں "
              "(جیسے \"مکان 12، مسجد کے پاس\")، یا *SKIP* لکھیں۔",
    },
    "location_not_now": {
        "en": "Thanks for the location 📍 I'll ask for it when you place your order. Reply *MENU* to start.",
        "roman": "Location ka shukriya 📍 Order dete waqt main yeh dobara maang loonga. Shuru karne ke liye "
                 "*MENU* likhein.",
        "ur": "لوکیشن کا شکریہ 📍 آرڈر کرتے وقت میں یہ دوبارہ مانگ لوں گا۔ شروع کرنے کے لیے *مینو* لکھیں۔",
    },
    "send_location_button": {"en": "📍 Send location", "roman": "📍 Send location", "ur": "📍 لوکیشن بھیجیں"},
    "check": {"en": "Please check your order:", "roman": "Apna order check kar lein:", "ur": "اپنا آرڈر چیک کر لیں:"},
    "name_label": {"en": "Name", "roman": "Naam", "ur": "نام"},
    "address_label": {"en": "Address", "roman": "Pata", "ur": "پتہ"},
    "payment_line": {"en": "Payment: cash on delivery", "roman": "Payment: cash on delivery",
                     "ur": "ادائیگی: کیش آن ڈیلیوری"},
    "confirm_q": {
        "en": "Reply *YES* to confirm or *NO* to cancel.",
        "roman": "Confirm karne ke liye *HAAN* aur cancel ke liye *NAHI* likhein.",
        "ur": "تصدیق کے لیے *جی* اور منسوخ کرنے کے لیے *نہیں* لکھیں۔",
    },
    "confirm_remind": {
        "en": "Please reply *YES* to confirm the order or *NO* to cancel it.",
        "roman": "Meharbani karke *HAAN* ya *NAHI* likhein.",
        "ur": "براہ مہربانی *جی* یا *نہیں* لکھیں۔",
    },
    "confirmed": {
        "en": "✅ Order {number} confirmed! Total {total}, cash on delivery. We'll start on it now. Thank you!",
        "roman": "✅ Order {number} confirm ho gaya! Kul {total}, cash on delivery. Hum abhi tayyar karna shuru "
                 "kar rahe hain. Shukriya!",
        "ur": "✅ آرڈر {number} کنفرم ہو گیا! کل {total}، کیش آن ڈیلیوری۔ ہم ابھی تیار کرنا شروع کر رہے ہیں۔ شکریہ!",
    },
    "not_placed": {
        "en": "Okay, the order was not placed. Send *MENU* to start again.",
        "roman": "Theek hai, order nahi diya gaya. Dobara shuru karne ke liye *MENU* likhein.",
        "ur": "ٹھیک ہے، آرڈر نہیں دیا گیا۔ دوبارہ شروع کرنے کے لیے *مینو* لکھیں۔",
    },
    "cancelled": {
        "en": "Order cancelled. Send *MENU* whenever you want to start again.",
        "roman": "Order cancel ho gaya. Jab chahein *MENU* likh kar dobara shuru karein.",
        "ur": "آرڈر منسوخ ہو گیا۔ جب چاہیں *مینو* لکھ کر دوبارہ شروع کریں۔",
    },
    "nothing_cancel": {
        "en": "Nothing to cancel. Send *MENU* to see what we have.",
        "roman": "Cancel karne ke liye koi order nahi. *MENU* likh kar dekhein hamare paas kya hai.",
        "ur": "منسوخ کرنے کے لیے کوئی آرڈر نہیں۔ *مینو* لکھ کر دیکھیں ہمارے پاس کیا ہے۔",
    },
    "delivery_fee": {"en": "Delivery charge {fee}.", "roman": "Delivery charges {fee}.", "ur": "ڈیلیوری چارجز {fee}۔"},
    "delivery_free_above": {"en": "Free on orders of {free} or more.", "roman": "{free} ya zyada ke order par free.",
                            "ur": "{free} یا زیادہ کے آرڈر پر مفت۔"},
    "delivery_free": {"en": "Delivery is free.", "roman": "Delivery free hai.", "ur": "ڈیلیوری مفت ہے۔"},
    "choose_one": {"en": "Choose one, reply with its number:", "roman": "Ek chunein, uska number bhejein:",
                   "ur": "ایک چنیں، اس کا نمبر بھیجیں:"},
    "choose_one_optional": {"en": "Choose one, or 0 for none:", "roman": "Ek chunein, ya kuch nahi ke liye 0:",
                            "ur": "ایک چنیں، یا کچھ نہیں کے لیے 0:"},
    "choose_many": {"en": "Choose one or more (e.g. 1, 2):", "roman": "Ek ya zyada chunein (jaise 1, 2):",
                    "ur": "ایک یا زیادہ چنیں (جیسے 1، 2):"},
    "choose_many_optional": {"en": "Choose any (e.g. 1, 2), or 0 for none:",
                             "roman": "Jitne chahein chunein (jaise 1, 2), ya kuch nahi ke liye 0:",
                             "ur": "جتنے چاہیں چنیں (جیسے 1، 2)، یا کچھ نہیں کے لیے 0:"},
    "no_thanks": {"en": "No thanks", "roman": "Nahi shukriya", "ur": "نہیں، شکریہ"},
    "bad_choice": {"en": "Sorry, please reply with one of the numbers below.",
                   "roman": "Maazrat, neeche diye gaye numbers mein se koi bhejein.",
                   "ur": "معذرت، نیچے دیے گئے نمبروں میں سے کوئی بھیجیں۔"},
    "ask_note": {
        "en": "Any special instructions (e.g. less sugar, extra hot)? Send them, or reply *SKIP*.",
        "roman": "Koi khaas hidayat (jaise kam cheeni, zyada garam)? Likh dein, ya *SKIP* likhein.",
        "ur": "کوئی خاص ہدایت (جیسے کم چینی، زیادہ گرم)؟ لکھ دیں، یا *SKIP* لکھیں۔",
    },
    "note_label": {"en": "Note", "roman": "Hidayat", "ur": "ہدایت"},
    "order_failed_retry": {
        "en": "Sorry, I couldn't reach our ordering system just now. Reply *YES* to try again, "
              "or *HUMAN* to talk to a person.",
        "roman": "Maazrat, abhi ordering system se rabta nahi ho saka. Dobara koshish ke liye *HAAN* likhein, "
                 "ya *HUMAN* likhein.",
        "ur": "معذرت، ابھی آرڈرنگ سسٹم سے رابطہ نہیں ہو سکا۔ دوبارہ کوشش کے لیے *جی* لکھیں، یا *انسان* لکھیں۔",
    },
    "order_failed": {
        "en": "Sorry, something on your order changed (an item or option may have sold out), so it wasn't placed. "
              "Send *MENU* to see what's available now.",
        "roman": "Maazrat, aap ke order mein kuch badal gaya (shayad koi item khatam ho gaya), is liye order nahi hua. "
                 "Abhi kya available hai dekhne ke liye *MENU* likhein.",
        "ur": "معذرت، آپ کے آرڈر میں کچھ بدل گیا (شاید کوئی چیز ختم ہو گئی)، اس لیے آرڈر نہیں ہوا۔ "
              "ابھی کیا دستیاب ہے دیکھنے کے لیے *مینو* لکھیں۔",
    },
    "shop_unavailable": {
        "en": "Sorry, ordering is unavailable for a moment. Please try again in a few minutes, "
              "or type *HUMAN* to talk to a person.",
        "roman": "Maazrat, ordering abhi thori dair ke liye band hai. Kuch minute baad koshish karein, "
                 "ya *HUMAN* likhein.",
        "ur": "معذرت، آرڈرنگ ابھی تھوڑی دیر کے لیے دستیاب نہیں۔ چند منٹ بعد کوشش کریں، یا *انسان* لکھیں۔",
    },
    "handoff": {
        "en": "I've told the team. A person will reply here shortly. (Send *BOT* to talk to the assistant again.)",
        "roman": "Maine team ko bata diya hai. Thori dair mein koi insaan yahan jawab dega. "
                 "(Assistant se dobara baat ke liye *BOT* likhein.)",
        "ur": "میں نے ٹیم کو بتا دیا ہے۔ تھوڑی دیر میں کوئی انسان یہاں جواب دے گا۔ "
              "(اسسٹنٹ سے دوبارہ بات کے لیے *BOT* لکھیں۔)",
    },
}

LANGUAGES = ("en", "roman", "ur")


def t(key: str, lang: str, **values) -> str:
    return TEXT[key].get(lang, TEXT[key]["en"]).format(**values)
