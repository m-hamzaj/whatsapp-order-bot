"""WhatsApp Cloud API helpers: check that a webhook really came from Meta,
pull text messages out of it, and send replies."""

from __future__ import annotations

import hashlib
import hmac
import threading
import time
from pathlib import Path

import httpx

from . import config


def signature_is_valid(app_secret: str, body: bytes, header: str | None) -> bool:
    """Meta signs every webhook body with the app secret (X-Hub-Signature-256)."""
    if not app_secret or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))


def extract_messages(payload: dict) -> list:
    """Return (message_id, sender, text, location) for each incoming message.
    location is {"lat", "lng", "label"} when the customer shared a map pin;
    text and location are both None for other messages (voice notes, images, stickers)."""
    found = []
    for entry in payload.get("entry", []) or []:
        for change in entry.get("changes", []) or []:
            for msg in (change.get("value") or {}).get("messages", []) or []:
                if not msg.get("id") or not msg.get("from"):
                    continue
                text = (msg.get("text") or {}).get("body") if msg.get("type") == "text" else None
                location = None
                if msg.get("type") == "location":
                    pin = msg.get("location") or {}
                    label = ", ".join(p for p in (pin.get("name"), pin.get("address")) if p)
                    location = {"lat": pin.get("latitude"), "lng": pin.get("longitude"), "label": label}
                found.append((msg["id"], msg["from"], text, location))
    return found


def _configured() -> bool:
    return bool(config.WHATSAPP_TOKEN and config.WHATSAPP_PHONE_NUMBER_ID)


def _graph(path: str) -> str:
    return f"https://graph.facebook.com/{config.GRAPH_API_VERSION}/{config.WHATSAPP_PHONE_NUMBER_ID}/{path}"


def _auth() -> dict:
    return {"Authorization": f"Bearer {config.WHATSAPP_TOKEN}"}


def send_text(to: str, text: str) -> None:
    if not _configured():
        print(f"[whatsapp] not configured; would send to {to}: {text[:80]!r}")
        return
    try:
        response = httpx.post(_graph("messages"), timeout=10, headers=_auth(),
                              json={"messaging_product": "whatsapp", "to": to, "type": "text",
                                    "text": {"body": text[:4096]}})
        response.raise_for_status()
    except httpx.HTTPError as error:
        # Never crash the webhook because one reply failed; log it for the owner.
        print(f"[whatsapp] send to {to} failed: {error}")


def send_location_request(to: str, text: str) -> None:
    """The message with WhatsApp's own "Send location" button under it. If Meta
    refuses it (older app, API change), the same words go out as plain text,
    which still asks for a typed address."""
    if not _configured():
        print(f"[whatsapp] not configured; would ask {to} for location: {text[:80]!r}")
        return
    try:
        response = httpx.post(_graph("messages"), timeout=10, headers=_auth(), json={
            "messaging_product": "whatsapp", "recipient_type": "individual", "to": to, "type": "interactive",
            "interactive": {"type": "location_request_message", "body": {"text": text[:1024]},
                            "action": {"name": "send_location"}},
        })
        response.raise_for_status()
    except httpx.HTTPError as error:
        print(f"[whatsapp] location request to {to} failed, sending text instead: {error}")
        send_text(to, text)


# Uploaded clips get a media id from Meta. Reuse it instead of uploading the
# same file for every customer, and upload again well before it expires.
MEDIA_TTL = 20 * 24 * 60 * 60
_media: dict = {}  # path -> (media_id, uploaded_at, file_mtime)
_media_lock = threading.Lock()


def _media_id(path: Path) -> str:
    mtime = path.stat().st_mtime
    with _media_lock:
        cached = _media.get(str(path))
        if cached and cached[2] == mtime and time.time() - cached[1] < MEDIA_TTL:
            return cached[0]
    response = httpx.post(_graph("media"), timeout=30, headers=_auth(),
                          data={"messaging_product": "whatsapp", "type": "audio/ogg"},
                          files={"file": (path.name, path.read_bytes(), "audio/ogg")})
    response.raise_for_status()
    media_id = response.json()["id"]
    with _media_lock:
        _media[str(path)] = (media_id, time.time(), mtime)
    return media_id


def send_audio(to: str, path: Path) -> bool:
    """Send a recorded clip as a voice note. Returns False if it couldn't be sent,
    so the caller can carry on with the text reply."""
    if not _configured():
        print(f"[whatsapp] not configured; would send voice note {path.name} to {to}")
        return False
    try:
        media_id = _media_id(path)
        response = httpx.post(_graph("messages"), timeout=10, headers=_auth(),
                              json={"messaging_product": "whatsapp", "to": to, "type": "audio",
                                    "audio": {"id": media_id}})
        response.raise_for_status()
        return True
    except (httpx.HTTPError, KeyError, ValueError, OSError) as error:
        with _media_lock:
            _media.pop(str(path), None)  # a stale media id is retried fresh next time
        print(f"[whatsapp] voice note {path.name} to {to} failed: {error}")
        return False
