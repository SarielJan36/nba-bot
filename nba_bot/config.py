"""All settings come from environment variables (see .env.example)."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


# --- WhatsApp (Meta Cloud API) ---
WA_TOKEN = _env("WA_TOKEN")                    # permanent System User access token
WA_PHONE_NUMBER_ID = _env("WA_PHONE_NUMBER_ID")  # the bot's phone number id (not the number itself)
WA_VERIFY_TOKEN = _env("WA_VERIFY_TOKEN")      # any secret string; same one goes into the Meta webhook form
WA_APP_SECRET = _env("WA_APP_SECRET")          # used to verify that webhook calls really come from Meta
WA_API_VERSION = _env("WA_API_VERSION", "v23.0")
WA_TEMPLATE_NAME = _env("WA_TEMPLATE_NAME", "nba_morning")
WA_TEMPLATE_LANG = _env("WA_TEMPLATE_LANG", "he")

# Optional allow-list: comma separated numbers in international format without "+" (972501234567).
ALLOWED_NUMBERS = {n.strip().lstrip("+") for n in _env("ALLOWED_NUMBERS").split(",") if n.strip()}

# --- Telegram (used instead of WhatsApp when TG_TOKEN is set; messages are fetched by polling) ---
TG_TOKEN = _env("TG_TOKEN")                      # from @BotFather
# Allow-list of Telegram chat ids (comma separated). Unknown chats are ignored and their id is logged.
# "*" opens the bot to everyone.
ALLOWED_TG_IDS = {n.strip() for n in _env("ALLOWED_TG_IDS").split(",") if n.strip()}
TG_OPEN = "*" in ALLOWED_TG_IDS
# Max favorites updates per user per day (each one is a Claude call).
FAVORITES_PER_DAY = int(_env("FAVORITES_PER_DAY", "5"))

# --- Claude ---
CLAUDE_MODEL = _env("CLAUDE_MODEL", "opus")  # CLI alias: latest Opus on the subscription
CLAUDE_EFFORT = _env("CLAUDE_EFFORT", "low")

# --- YouTube (optional): direct highlight links. Without it the bot sends search links. ---
YOUTUBE_API_KEY = _env("YOUTUBE_API_KEY")
VIDEO_REGION = _env("VIDEO_REGION", "IL")  # only send videos that can be watched in this country

# --- Schedule ---
TIMEZONE = _env("TIMEZONE", "Asia/Jerusalem")
SEND_HOUR = int(_env("SEND_HOUR", "8"))
SEND_MINUTE = int(_env("SEND_MINUTE", "0"))
CRON_SECRET = _env("CRON_SECRET")  # protects /cron/daily (backup trigger from an external cron service)

# --- Storage ---
DATA_DIR = Path(_env("DATA_DIR", str(Path(__file__).resolve().parent.parent / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "bot.db"
