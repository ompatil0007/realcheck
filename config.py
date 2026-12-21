"""Config loader: reads .env (if present) then environment. Empty values =
offline/test mode. Keys are NEVER hard-coded; see KEY_SETUP.md."""
import os
def load_env(path=".env"):
    if os.path.exists(path):
        for line in open(path):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    return status()
def status():
    keys = ["GEMINI_API_KEY", "GROQ_API_KEY", "GOOGLE_MAPS_API_KEY",
            "WHATSAPP_ACCESS_TOKEN", "WHATSAPP_PHONE_NUMBER_ID",
            "SMS_API_KEY", "VOICE_API_KEY", "OCR_API_KEY",
            "WEB_SEARCH_API_KEY", "DATABASE_URL"]
    return {k: ("configured" if os.environ.get(k) else "empty (offline/test mode)")
            for k in keys} | {"CHANNELS_LIVE": os.environ.get("CHANNELS_LIVE", "0")}
