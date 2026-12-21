"""HTTP layer: the WhatsApp webhook, a browser chat simulator for demos, and
an owner endpoint listing orders.

Two modes (BOT_MODE):
- "file": menu from bot/business.json, orders saved in SQLite (the demo bakery)
- "cafe-os": live menu from cafe-os, orders sent into cafe-os for staff

Run locally:  python -m uvicorn bot.app:app --port 8090
"""

from __future__ import annotations

import json
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field, model_validator

from . import ai, cafeos, config, whatsapp
from .engine import Reply, handle
from .shop import Shop, shop_from_file
from .store import Orders, Sessions
from .texts import t

app = FastAPI(title="WhatsApp Order Bot (demo)", version="1.1")
orders = Orders(config.DB_PATH)
sessions = Sessions()

_cafe = cafeos.CafeOsShop(Path(config.BUSINESS_FILE)) if config.BOT_MODE == "cafe-os" else None
_file_shop = None if _cafe else shop_from_file(Path(config.BUSINESS_FILE))


def current_shop() -> Shop:
    """The menu right now. Raises cafeos.ShopUnavailable if cafe-os can't be reached."""
    return _cafe.current() if _cafe else _file_shop


def place_order(customer: str, order: dict) -> dict:
    if _cafe:
        return cafeos.place_order(customer, order)
    return {"number": orders.add(customer, order),
            **{k: order[k] for k in ("subtotal", "delivery", "total")}}

# Meta retries a webhook if it doesn't get a 200 quickly, so the same message
# can arrive twice. Remember recent message ids and skip repeats.
_seen: OrderedDict = OrderedDict()
_seen_lock = threading.Lock()


def _first_time(message_id: str) -> bool:
    with _seen_lock:
        if message_id in _seen:
            return False
        _seen[message_id] = True
        while len(_seen) > 10_000:
            _seen.popitem(last=False)
        return True


def _converse(customer: str, text: str, location: dict | None = None) -> tuple:
    """Returns (reply, shop). The shop is None when the menu couldn't be loaded."""
    session = sessions.get(customer)
    with session.lock:
        try:
            shop = current_shop()
        except cafeos.ShopUnavailable:
            return Reply(t("shop_unavailable", session.lang)), None
        reply = handle(session, text, shop, place_order=lambda order: place_order(customer, order),
                       classify=lambda message: ai.classify(message, shop), location=location)
        return reply, shop


def voice_file(shop: Shop | None, clip: str | None) -> Path | None:
    """The recorded file for a clip name, or None if it isn't configured or not recorded yet."""
    name = (shop.voice.get("clips", {}) if shop else {}).get(clip or "")
    path = Path(config.VOICE_DIR) / name if name else None
    return path if path and path.is_file() else None


def _owner_summary(customer: str, reply: Reply) -> str:
    order = reply.order
    items = "\n".join(f"• {i['qty']} × {i['name']}" + (f" ({', '.join(i['options'])})" if i["options"] else "")
                      for i in order["items"])
    note = f"\nNote: {order['note']}" if order.get("note") else ""
    return (f"🆕 New order {order['number']}\n{items}\nTotal: {order['total_text']} (COD)\n"
            f"Name: {order['name']}\nAddress: {order['address']}{note}\nCustomer: +{customer}")


def _reply_on_whatsapp(customer: str, text: str | None, location: dict | None = None) -> None:
    if text is None and location is None:
        session = sessions.get(customer)
        if session.stage != "human":  # a person is handling this chat; let them hear it
            whatsapp.send_text(customer, t("text_only", session.lang))
        return
    reply, shop = _converse(customer, text or "", location)
    clip = voice_file(shop, reply.voice)
    if clip:
        whatsapp.send_audio(customer, clip)  # the owner's voice first, then the exact details in text
    if reply.text and reply.ask_location:
        whatsapp.send_location_request(customer, reply.text)
    elif reply.text:
        whatsapp.send_text(customer, reply.text)
    if config.OWNER_WHATSAPP and reply.order:
        whatsapp.send_text(config.OWNER_WHATSAPP, _owner_summary(customer, reply))
    if config.OWNER_WHATSAPP and reply.handoff:
        whatsapp.send_text(config.OWNER_WHATSAPP, f"🙋 Customer +{customer} asked to talk to a person.")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/webhook", response_class=PlainTextResponse)
def verify_webhook(mode: str = Query("", alias="hub.mode"), token: str = Query("", alias="hub.verify_token"),
                   challenge: str = Query("", alias="hub.challenge")) -> str:
    """Meta calls this once when you register the webhook URL."""
    if config.WHATSAPP_VERIFY_TOKEN and mode == "subscribe" and token == config.WHATSAPP_VERIFY_TOKEN:
        return challenge
    raise HTTPException(status_code=403, detail="Verification failed")


@app.post("/webhook")
async def receive_webhook(request: Request, background: BackgroundTasks) -> dict:
    if not config.WHATSAPP_APP_SECRET:
        raise HTTPException(status_code=503, detail="WHATSAPP_APP_SECRET is not set")
    body = await request.body()
    if not whatsapp.signature_is_valid(config.WHATSAPP_APP_SECRET, body,
                                       request.headers.get("x-hub-signature-256")):
        raise HTTPException(status_code=403, detail="Invalid signature")
    try:
        payload = json.loads(body)
    except ValueError:
        raise HTTPException(status_code=400, detail="Body is not JSON")
    for message_id, sender, text, location in whatsapp.extract_messages(payload):
        if _first_time(message_id):
            # Reply after returning 200, so Meta doesn't time out and resend.
            background.add_task(_reply_on_whatsapp, sender, text, location)
    return {"status": "received"}


@app.get("/orders")
def list_orders(key: str = Query("")) -> list:
    if not config.OWNER_KEY or key != config.OWNER_KEY:
        raise HTTPException(status_code=404)
    return orders.recent()


# ---- Browser simulator (for demos without a WhatsApp number) ----

class LocationIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class ChatIn(BaseModel):
    user: str = Field(min_length=1, max_length=40)
    text: str = Field(default="", max_length=1000)
    location: LocationIn | None = None  # from the demo page's "Send location" button

    @model_validator(mode="after")
    def text_or_location(self):
        if not self.text and self.location is None:
            raise ValueError("send text or a location")
        return self


@app.post("/chat")
def chat(message: ChatIn) -> dict:
    if not config.ENABLE_SIMULATOR:
        raise HTTPException(status_code=404)
    location = message.location.model_dump() if message.location else None
    reply, shop = _converse(f"sim:{message.user}", message.text, location)
    voice = f"/voice/{reply.voice}" if voice_file(shop, reply.voice) else None
    order = None
    if reply.order:  # just what the owner panel shows
        order = {k: reply.order[k] for k in ("number", "items", "name", "address", "note", "total_text")}
    return {"reply": reply.text, "order": order, "handoff": reply.handoff, "voice": voice,
            "ask_location": reply.ask_location}


@app.get("/voice/{clip}", include_in_schema=False)
def voice_clip(clip: str):
    """Lets the demo page play the clips. Only names listed in the shop profile are served."""
    try:
        shop = current_shop()
    except cafeos.ShopUnavailable:
        shop = None
    path = voice_file(shop, clip) if config.ENABLE_SIMULATOR else None
    if path is None:
        raise HTTPException(status_code=404)
    return FileResponse(path, media_type="audio/ogg")


@app.get("/shop", include_in_schema=False)
def shop_info() -> dict:
    """Name and emoji for the demo page header, so it matches the running shop."""
    if not config.ENABLE_SIMULATOR:
        raise HTTPException(status_code=404)
    try:
        shop = current_shop()
        return {"name": shop.name, "emoji": shop.emoji, "languages": list(shop.languages)}
    except cafeos.ShopUnavailable:
        profile = json.loads(Path(config.BUSINESS_FILE).read_text(encoding="utf-8"))
        return {"name": profile.get("name", "Shop"), "emoji": profile.get("emoji", "🛍️"),
                "languages": profile.get("languages", ["en", "roman", "ur"])}


@app.get("/", include_in_schema=False)
def simulator_page():
    if not config.ENABLE_SIMULATOR:
        raise HTTPException(status_code=404)
    # no-store: a browser must never show an old copy of the demo page
    return FileResponse(Path(__file__).parent / "static" / "chat.html", headers={"Cache-Control": "no-store"})
