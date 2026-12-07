"""All settings come from environment variables (or a local .env file)."""

import os
from pathlib import Path

_env = Path(__file__).resolve().parent.parent / ".env"


def _load_env_file() -> None:
    if not _env.exists():
        return
    for line in _env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if key and value and key not in os.environ:  # real environment wins
            os.environ[key] = value


_load_env_file()

# Where the menu comes from: "file" (bot/business.json, the demo bakery) or
# "cafe-os" (the live menu and orders of a cafe-os install; profile in bot/cafe.json).
BOT_MODE = os.environ.get("BOT_MODE", "file")
CAFE_OS_URL = os.environ.get("CAFE_OS_URL", "http://localhost:3000").rstrip("/")
CAFE_OS_BOT_SECRET = os.environ.get("CAFE_OS_BOT_SECRET", "")
CURRENCY_PREFIX = os.environ.get("CURRENCY_PREFIX", "$")  # cafe-os prices are in cents
_bot_dir = Path(__file__).resolve().parent
BUSINESS_FILE = os.environ.get("BUSINESS_FILE",
                               str(_bot_dir / ("cafe.json" if BOT_MODE == "cafe-os" else "business.json")))

# Optional AI classifier (Groq). Without a key the bot still works on keywords alone.
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.1-8b-instant")

# WhatsApp Cloud API (Meta). Needed only for the real WhatsApp connection.
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "")
WHATSAPP_VERIFY_TOKEN = os.environ.get("WHATSAPP_VERIFY_TOKEN", "")
WHATSAPP_APP_SECRET = os.environ.get("WHATSAPP_APP_SECRET", "")
GRAPH_API_VERSION = os.environ.get("GRAPH_API_VERSION", "v23.0")

# Optional: the owner's WhatsApp number (international format, no +) gets each new order.
OWNER_WHATSAPP = os.environ.get("OWNER_WHATSAPP", "")
# Optional: protects GET /orders. Without it the endpoint is switched off.
OWNER_KEY = os.environ.get("OWNER_KEY", "")

# The browser chat simulator at "/". Turn off (0) on a public server.
ENABLE_SIMULATOR = os.environ.get("ENABLE_SIMULATOR", "1") == "1"
VOICE_DIR = os.environ.get("VOICE_DIR", str(Path(__file__).resolve().parent.parent / "voice"))
DB_PATH = os.environ.get("DB_PATH", str(Path(__file__).resolve().parent.parent / "orders.db"))
