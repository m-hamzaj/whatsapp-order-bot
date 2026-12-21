"""HTTP layer: webhook security, de-duplication, simulator and owner endpoint."""

import hashlib
import hmac
import json

from fastapi.testclient import TestClient

from bot import app as app_module
from bot import cafeos, config, whatsapp

client = TestClient(app_module.app)
SECRET = "test-app-secret"


def signed(payload: dict) -> tuple:
    body = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    return body, {"x-hub-signature-256": sig, "content-type": "application/json"}


def wa_message(msg_id: str, sender: str, text: str | None = "menu") -> dict:
    msg = {"id": msg_id, "from": sender, "type": "text", "text": {"body": text}} if text is not None \
        else {"id": msg_id, "from": sender, "type": "audio", "audio": {"id": "x"}}
    return {"entry": [{"changes": [{"value": {"messages": [msg]}}]}]}


def capture_sends(monkeypatch):
    sent = []
    monkeypatch.setattr(whatsapp, "send_text", lambda to, text: sent.append((to, text)))
    return sent


def test_webhook_verification(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_VERIFY_TOKEN", "my-verify")
    ok = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "my-verify", "hub.challenge": "123"})
    assert ok.status_code == 200 and ok.text == "123"
    bad = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "123"})
    assert bad.status_code == 403


def test_verification_fails_when_no_token_is_configured(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_VERIFY_TOKEN", "")
    r = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "", "hub.challenge": "1"})
    assert r.status_code == 403


def test_webhook_refuses_everything_without_an_app_secret(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_APP_SECRET", "")
    body, headers = signed(wa_message("m0", "923001234567"))
    assert client.post("/webhook", content=body, headers=headers).status_code == 503


def test_webhook_rejects_bad_signatures(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_APP_SECRET", SECRET)
    sent = capture_sends(monkeypatch)
    body, _ = signed(wa_message("m1", "923001234567"))
    assert client.post("/webhook", content=body, headers={"x-hub-signature-256": "sha256=forged"}).status_code == 403
    assert client.post("/webhook", content=body).status_code == 403
    assert sent == []


def test_signed_message_gets_a_reply_and_duplicates_are_ignored(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_APP_SECRET", SECRET)
    sent = capture_sends(monkeypatch)
    body, headers = signed(wa_message("wamid.dup", "923001111111", "menu"))
    assert client.post("/webhook", content=body, headers=headers).status_code == 200
    assert client.post("/webhook", content=body, headers=headers).status_code == 200  # Meta retry
    assert len(sent) == 1
    assert sent[0][0] == "923001111111" and "Sweet Crumbs Bakery menu" in sent[0][1]


def test_voice_notes_get_a_text_only_reply(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_APP_SECRET", SECRET)
    sent = capture_sends(monkeypatch)
    body, headers = signed(wa_message("wamid.voice", "923002222222", None))
    client.post("/webhook", content=body, headers=headers)
    assert "only read text" in sent[0][1]


def test_owner_gets_new_orders_and_handoffs(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_APP_SECRET", SECRET)
    monkeypatch.setattr(config, "OWNER_WHATSAPP", "923009999999")
    sent = capture_sends(monkeypatch)
    for n, text in enumerate(["1 red velvet", "done", "Hina", "House 9, Block C, DHA Phase 5, Lahore",
                              "Ring the bell twice", "yes"]):
        body, headers = signed(wa_message(f"wamid.o{n}", "923003333333", text))
        client.post("/webhook", content=body, headers=headers)
    owner = [t for to, t in sent if to == "923009999999"]
    assert len(owner) == 1 and "New order SC-" in owner[0] and "Hina" in owner[0] and "PKR 3,000" in owner[0]
    assert "Note: Ring the bell twice" in owner[0]

    body, headers = signed(wa_message("wamid.h", "923004444444", "human"))
    client.post("/webhook", content=body, headers=headers)
    assert any("asked to talk to a person" in t for to, t in sent if to == "923009999999")


def wa_location(msg_id: str, sender: str, lat=31.5204, lng=74.3587, name=None, address=None) -> dict:
    pin = {"latitude": lat, "longitude": lng, **({"name": name} if name else {}), **({"address": address} if address else {})}
    return {"entry": [{"changes": [{"value": {"messages": [
        {"id": msg_id, "from": sender, "type": "location", "location": pin}]}}]}]}


def test_extract_messages_reads_shared_locations():
    found = whatsapp.extract_messages(wa_location("m.loc", "92300", name="Liberty Market", address="Gulberg III"))
    assert found == [("m.loc", "92300", None, {"lat": 31.5204, "lng": 74.3587, "label": "Liberty Market, Gulberg III"})]
    assert whatsapp.extract_messages(wa_message("m.t", "92300", "menu"))[0][2:] == ("menu", None)


def test_whatsapp_order_with_a_shared_location(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_APP_SECRET", SECRET)
    monkeypatch.setattr(config, "OWNER_WHATSAPP", "923009999999")
    sent = capture_sends(monkeypatch)
    asks = []
    monkeypatch.setattr(whatsapp, "send_location_request", lambda to, text: asks.append((to, text)))
    customer = "923005555555"
    for n, text in enumerate(["1 cookies", "done", "Zainab"]):
        body, headers = signed(wa_message(f"wamid.l{n}", customer, text))
        client.post("/webhook", content=body, headers=headers)
    assert len(asks) == 1 and asks[0][0] == customer and "Send location" in asks[0][1]   # the button message

    body, headers = signed(wa_location("wamid.lpin", customer))
    client.post("/webhook", content=body, headers=headers)
    assert "house or flat number" in sent[-1][1]
    for n, text in enumerate(["Flat 4, 2nd floor", "skip", "yes"]):
        body, headers = signed(wa_message(f"wamid.lend{n}", customer, text))
        client.post("/webhook", content=body, headers=headers)
    owner = [t for to, t in sent if to == "923009999999"]
    assert "Address: Flat 4, 2nd floor · 📍 https://maps.google.com/?q=31.5204,74.3587" in owner[-1]


def test_location_request_payload_and_text_fallback(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_TOKEN", "tok")
    monkeypatch.setattr(config, "WHATSAPP_PHONE_NUMBER_ID", "123")
    posts = []

    class Ok:
        def raise_for_status(self):
            pass

    monkeypatch.setattr(whatsapp.httpx, "post", lambda url, **kw: posts.append(kw["json"]) or Ok())
    whatsapp.send_location_request("92300", "Where should we deliver?")
    assert posts[0]["type"] == "interactive"
    assert posts[0]["interactive"] == {"type": "location_request_message", "body": {"text": "Where should we deliver?"},
                                       "action": {"name": "send_location"}}

    texts = []
    monkeypatch.setattr(whatsapp, "send_text", lambda to, text: texts.append(text))

    def refuse(url, **kw):
        raise whatsapp.httpx.ConnectError("down")

    monkeypatch.setattr(whatsapp.httpx, "post", refuse)
    whatsapp.send_location_request("92300", "Where should we deliver?")
    assert texts == ["Where should we deliver?"]


def test_simulator_location_button():
    for text in ["1 cookies", "done"]:
        client.post("/chat", json={"user": "loc1", "text": text})
    asked = client.post("/chat", json={"user": "loc1", "text": "Usman"}).json()
    assert asked["ask_location"] is True
    got = client.post("/chat", json={"user": "loc1", "location": {"lat": 31.52, "lng": 74.35}}).json()
    assert "house or flat number" in got["reply"] and got["ask_location"] is False
    assert client.post("/chat", json={"user": "loc1", "location": {"lat": 120, "lng": 74}}).status_code == 422


def test_simulator_conversation_and_order_listing(monkeypatch):
    monkeypatch.setattr(config, "OWNER_KEY", "owner-secret")
    for text in ["2 cupcakes", "done", "Bilal", "Flat 3, Gulberg II, Lahore", "skip"]:
        client.post("/chat", json={"user": "t1", "text": text})
    final = client.post("/chat", json={"user": "t1", "text": "yes"}).json()
    assert final["order"]["total_text"] == "PKR 2,200" and final["order"]["number"].startswith("SC-")

    assert client.get("/orders").status_code == 404                      # no key
    assert client.get("/orders", params={"key": "wrong"}).status_code == 404
    listed = client.get("/orders", params={"key": "owner-secret"}).json()
    assert any(o["number"] == final["order"]["number"] and o["customer"] == "sim:t1" for o in listed)


def test_orders_endpoint_is_off_without_an_owner_key(monkeypatch):
    monkeypatch.setattr(config, "OWNER_KEY", "")
    assert client.get("/orders", params={"key": ""}).status_code == 404


def test_simulator_can_be_switched_off(monkeypatch):
    monkeypatch.setattr(config, "ENABLE_SIMULATOR", False)
    assert client.post("/chat", json={"user": "x", "text": "hi"}).status_code == 404
    assert client.get("/").status_code == 404
    assert client.get("/shop").status_code == 404


def test_demo_page_header_matches_the_running_shop(monkeypatch):
    monkeypatch.setattr(config, "ENABLE_SIMULATOR", True)
    shop = app_module.current_shop()
    assert client.get("/shop").json() == {"name": shop.name, "emoji": shop.emoji, "languages": list(shop.languages)}


def test_voice_note_is_sent_before_the_text(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_APP_SECRET", SECRET)
    events = []
    monkeypatch.setattr(whatsapp, "send_text", lambda to, text: events.append(("text", text)))
    monkeypatch.setattr(whatsapp, "send_audio", lambda to, path: events.append(("audio", path.name)))
    body, headers = signed(wa_message("wamid.v1", "923005555555", "salam, kya haal hai"))
    client.post("/webhook", content=body, headers=headers)
    assert events[0] == ("audio", "greeting.ogg")
    assert events[1][0] == "text" and "khush aamdeed" in events[1][1]


def test_missing_voice_file_is_skipped_and_text_still_sent(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "WHATSAPP_APP_SECRET", SECRET)
    monkeypatch.setattr(config, "VOICE_DIR", str(tmp_path))   # empty folder: nothing recorded yet
    events = []
    monkeypatch.setattr(whatsapp, "send_text", lambda to, text: events.append("text"))
    monkeypatch.setattr(whatsapp, "send_audio", lambda to, path: events.append("audio"))
    body, headers = signed(wa_message("wamid.v2", "923006666666", "salam, kya haal hai"))
    client.post("/webhook", content=body, headers=headers)
    assert events == ["text"]


def test_voice_note_from_customer_gets_reply_in_their_language(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_APP_SECRET", SECRET)
    sent = capture_sends(monkeypatch)
    monkeypatch.setattr(whatsapp, "send_audio", lambda to, path: True)
    for n, msg in enumerate([wa_message("wamid.u1", "923007777777", "مینو"),
                             wa_message("wamid.u2", "923007777777", None)]):
        body, headers = signed(msg)
        client.post("/webhook", content=body, headers=headers)
    assert "صرف لکھا ہوا پیغام" in sent[-1][1]


def test_simulator_returns_a_playable_voice_url():
    data = client.post("/chat", json={"user": "v1", "text": "salam, menu bhejo"}).json()
    assert data["voice"] is None or data["voice"].startswith("/voice/")
    data = client.post("/chat", json={"user": "v2", "text": "salam kya haal hai"}).json()
    assert data["voice"] == "/voice/greeting"
    audio = client.get(data["voice"])
    assert audio.status_code == 200 and audio.headers["content-type"] == "audio/ogg"
    assert audio.content[:4] == b"OggS"


def test_voice_route_serves_only_listed_clips():
    assert client.get("/voice/../bot/config.py").status_code == 404
    assert client.get("/voice/secret").status_code == 404
    assert client.get("/voice/business.json").status_code == 404


def test_uploaded_clip_media_id_is_reused(monkeypatch, tmp_path):
    clip = tmp_path / "greeting.ogg"
    clip.write_bytes(b"OggS fake audio")
    monkeypatch.setattr(config, "WHATSAPP_TOKEN", "tok")
    monkeypatch.setattr(config, "WHATSAPP_PHONE_NUMBER_ID", "123")
    monkeypatch.setattr(whatsapp, "_media", {})
    calls = []

    class Resp:
        def __init__(self, data): self._data = data
        def raise_for_status(self): pass
        def json(self): return self._data

    def fake_post(url, **kwargs):
        calls.append(url.rsplit("/", 1)[-1])
        return Resp({"id": "media-1"} if url.endswith("/media") else {"messages": [{"id": "x"}]})

    monkeypatch.setattr(whatsapp.httpx, "post", fake_post)
    assert whatsapp.send_audio("923001", clip) and whatsapp.send_audio("923002", clip)
    assert calls == ["media", "messages", "messages"]   # uploaded once, sent twice


def test_customer_is_told_when_the_menu_cannot_be_loaded(monkeypatch):
    def down():
        raise cafeos.ShopUnavailable("cafe-os is down")

    monkeypatch.setattr(app_module, "current_shop", down)
    data = client.post("/chat", json={"user": "down1", "text": "menu"}).json()
    assert "ordering is unavailable" in data["reply"] and data["voice"] is None


def test_simulator_validates_input():
    assert client.post("/chat", json={"user": "x", "text": ""}).status_code == 422
    assert client.post("/chat", json={"user": "x", "text": "a" * 1001}).status_code == 422
