# WhatsApp Order Bot

A WhatsApp assistant for small businesses. It answers price, timing, delivery
and payment questions instantly, takes orders step by step, saves them, and
sends each new order to the owner. The demo business is a made-up bakery,
**Sweet Crumbs Bakery**.

It replies in **English, Roman Urdu or Urdu**, picking the language from how
the customer writes (or the commands ENGLISH / ROMAN / اردو) and remembering
it. It understands quantities like "do cupcakes aur teen cookies" or
"دو براؤنی", answers several questions in one message, and hands the chat to a
person when the customer types *HUMAN*.

Customers can order by name or by menu number, answer option questions
("Milk? 1. Whole 2. Oat (+$0.50)"), and add special instructions ("extra hot")
before confirming.

For the delivery address they can type it, or tap **📍 Send location** (WhatsApp's
own location button, sent with the address question) and then add a house
number or landmark. The order carries a Google Maps link to the pin, so the
rider can open it directly; easier for customers who find typing an address hard.
The demo page has the same button, using the browser's location permission.
WhatsApp bots receive a current location, not live location.

## Two modes

| `BOT_MODE` | Menu comes from | Orders go to |
| --- | --- | --- |
| `file` (default) | `bot/business.json` | SQLite, plus the owner's WhatsApp |
| `cafe-os` | the cafe's live cafe-os menu (`GET /api/bot/menu`) | cafe-os's **WhatsApp orders** screen (`POST /api/bot/orders`) |

In cafe-os mode, price and stock changes reach the bot within a minute, sold-out
options disappear from the questions, and cafe-os prices every order itself: the
confirmation shows cafe-os's total and order number. If cafe-os can't be reached,
the last menu keeps working; an order that can't be sent stays on the
confirmation step so the customer can reply YES again, with the same reference,
so it can't be placed twice. The cafe's name and info texts are in `bot/cafe.json`.

cafe-os is a separate project: **[github.com/m-hamzaj/cafe-os](https://github.com/m-hamzaj/cafe-os)**
(point of sale, inventory and AI insights for a cafe). Its WhatsApp orders screen
is where staff mark these orders paid, which is when stock is deducted.

```bash
BOT_MODE=cafe-os CAFE_OS_URL=http://localhost:3000 CAFE_OS_BOT_SECRET=<same as WHATSAPP_BOT_SECRET in cafe-os>
```

## Voice notes from the owner

The owner records a few messages once (welcome, menu, order confirmed) and the
bot sends them as WhatsApp voice notes, followed by the exact details in text.
Customers hear a real person; prices and totals still come from code.

- Clips live in `voice/` and are listed under `voice` in `business.json`,
  along with which reply languages get them. Possible clips: `greeting`,
  `menu`, `order_confirmed`.
- The demo bakery has one: the owner's Urdu welcome (`voice/greeting.ogg`),
  sent to every customer who greets the shop, whatever language they write in.
- Recordings need a WhatsApp voice-note format (OGG with Opus, mono):
  `ffmpeg -i recording.m4a -ac 1 -ar 48000 -c:a libopus -b:a 32k voice/greeting.ogg`
- A missing clip is skipped and the text is still sent. Each clip is uploaded
  to Meta once and its media id reused.

## Design rule: the AI never writes the reply

Every price, total and business fact comes from the menu (`bot/business.json`
or cafe-os) or from code. Delivery charges in the "delivery" answer are built
from the same numbers the totals use, so they can't disagree. An optional Groq model is used only when keywords find nothing, and only
to *classify* the message (which intents, which menu items). Its output is
checked against the real menu before use, so it cannot invent a product, a
price, a discount or a claim. If the AI is down, the bot still works.

## Run it locally (no WhatsApp needed)

```bash
pip install -r requirements.txt
python -m uvicorn bot.app:app --port 8090
```

Open http://127.0.0.1:8090 for a WhatsApp-style demo chat with an owner panel
that shows confirmed orders. Run the tests with `python -m pytest -q`.

## Put the demo online (Render)

`render.yaml` deploys the demo bakery as a free Render web service: in Render,
choose **New → Blueprint** and pick this repository. The demo chat is then at
the service's address (`https://<name>.onrender.com`), on any phone.
The free plan sleeps after about 15 minutes idle and takes 30 to 60 seconds to
wake, so open the link a minute before showing it; a paid plan stays awake.

## Connect real WhatsApp (Meta WhatsApp Cloud API)

1. Create an app at developers.facebook.com and add the WhatsApp product.
   Meta gives you a free test number.
2. Copy `.env.example` to `.env` and fill in the token, phone number id,
   app secret and a verify token you choose.
3. Make the server reachable over HTTPS (deploy it, or use a tunnel such as
   cloudflared while testing) and set the webhook URL to
   `https://<your-host>/webhook` with the same verify token. Subscribe to
   `messages`.

Replies to a customer who messaged first (within 24 hours) are free under
Meta's current pricing. Check Meta's pricing page before quoting a client.

## Safety and reliability

- Webhook requests must carry a valid Meta signature (`X-Hub-Signature-256`);
  without an app secret configured, the webhook refuses everything.
- Duplicate deliveries from Meta are ignored, and replies are sent after the
  webhook returns, so Meta doesn't time out and retry.
- Orders are stored in SQLite. Half-finished chats are kept in memory for two
  hours and are lost on restart; a multi-server setup would move them to Redis.
- More than 20 of one item, voice notes and "talk to a person" all go to a human.
- `/orders` is off unless `OWNER_KEY` is set; the demo chat can be switched off
  with `ENABLE_SIMULATOR=0`.

## Layout

```
bot/engine.py      conversation logic (pure, fully tested)
bot/shop.py        the menu, options, money format and message matching
bot/cafeos.py      cafe-os mode: live menu and placing orders
bot/texts.py       every reply in English, Roman Urdu and Urdu
bot/business.json  menu, prices, timings, voice clips: edit this for a new client
bot/cafe.json      name, timings and voice clips for cafe-os mode (menu comes from cafe-os)
voice/             the owner's recorded voice notes (placeholders for now)
bot/ai.py          optional Groq classifier
bot/whatsapp.py    signature check, message parsing, sending
bot/store.py       SQLite orders, in-memory sessions
bot/app.py         FastAPI: /webhook, /chat (demo), /orders, /health
bot/static/        demo chat page
tests/             80 tests, no network needed (cafe-os answers are faked)
```
