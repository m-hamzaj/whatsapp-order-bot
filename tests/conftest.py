import os
import tempfile

# Tests never touch the real orders.db, a real .env, Groq or WhatsApp.
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test-orders.db")
for key in ("GROQ_API_KEY", "WHATSAPP_TOKEN", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_VERIFY_TOKEN",
            "WHATSAPP_APP_SECRET", "OWNER_WHATSAPP", "OWNER_KEY"):
    os.environ[key] = ""
os.environ["ENABLE_SIMULATOR"] = "1"
