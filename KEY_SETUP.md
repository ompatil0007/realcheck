# Key setup — Om fills these, Muse never sees values in chat
Copy `.env.example` to `.env` in this folder, paste each key after `=`,
restart the app. Empty keys = offline/test mode (everything still runs,
sample adapters labelled). `CHANNELS_LIVE` stays 0 until you approve
real sending.

| Key | Where to get it (free tier) | Unlocks |
|---|---|---|
| GEMINI_API_KEY | aistudio.google.com → Get API key → Create API key | Real LLM brain (default) |
| GROQ_API_KEY | console.groq.com → API Keys (optional fallback) | Backup LLM |
| GOOGLE_MAPS_API_KEY | console.cloud.google.com → APIs & Services → Credentials (Maps/Places/Distance Matrix) | Real geo/commute |
| WEB_SEARCH_API_KEY | e.g. tavily.com or brave.com/search/api free tier | Investigator web search |
| OCR_API_KEY | e.g. Google Vision or OCR.space free tier | Screenshot/brochure OCR |
| WHATSAPP_ACCESS_TOKEN + WHATSAPP_PHONE_NUMBER_ID + WHATSAPP_VERIFY_TOKEN | developers.facebook.com → your app → WhatsApp → API Setup (system-user token for production) | WhatsApp intake/follow-up |
| SMS_API_KEY | e.g. Twilio/MSG91 account | SMS fallback |
| VOICE_API_KEY | e.g. Twilio Voice / speech-to-text provider | Voice notes Hindi/Marathi/English |
| DATABASE_URL | Supabase project → Settings → Database (when moving off local SQLite) | Production Postgres |

Rules: never paste keys in chat; never commit `.env`; rotate any key that
leaks; MahaRERA/portal data needs lawful access/permission — no scraping
bypass, discuss source before wiring.
