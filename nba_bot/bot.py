"""Conversation logic (orchestrator): what the bot does with each incoming message,
and the morning job that sends every active user their ranking."""
from __future__ import annotations

import logging
import time

from . import config, db, messages, nights, prefs, rating

log = logging.getLogger(__name__)

_fav_calls: dict[str, tuple[str, int]] = {}  # phone -> (day, count): daily cap on Claude calls


def _fav_allowed(phone: str) -> bool:
    today = time.strftime("%Y-%m-%d")
    day, n = _fav_calls.get(phone, (today, 0))
    n = n if day == today else 0
    if n >= config.FAVORITES_PER_DAY:
        return False
    _fav_calls[phone] = (today, n + 1)
    return True

WINDOW = 24 * 3600 - 10 * 60  # stay a bit inside WhatsApp's 24h customer-service window

COMMANDS = {
    "ranking": {"דירוג", "ranking", "הצג דירוג", "🏀 הצג דירוג"},
    "recaps": {"סיכומים", "סיכום", "תקצירים", "recaps", "📝 סיכומים ותקצירים"},
    "favorites": {"מועדפים", "הגדרות", "favorites", "settings", "⚙️ שינוי מועדפים"},
    "help": {"עזרה", "help", "?", "/help"},
    "stop": {"עצור", "stop", "הפסק"},
    "start": {"התחל", "start", "/start"},
}


def _command(text: str) -> str | None:
    t = text.strip().lower()
    for cmd, words in COMMANDS.items():
        if t in words:
            return cmd
    return None


def _ranked_for(user: dict):
    day = nights.last_night()
    games = nights.games_for(day)
    ranked = rating.rank(games, user["fav_teams"], user["fav_players"])
    unfinished = [g for g in games if not g["final"]]
    return day, ranked, unfinished


def send_ranking(wa, user: dict):
    day, ranked, unfinished = _ranked_for(user)
    text = messages.ranking(day, ranked, unfinished)
    if ranked:
        wa.buttons(user["phone"], text, [messages.BTN_RECAPS, messages.BTN_FAVS])
    else:
        wa.text(user["phone"], text)


def send_recaps(wa, user: dict):
    day, ranked, _ = _ranked_for(user)
    if not ranked:
        wa.text(user["phone"], "אין עדיין משחקים שהסתיימו לסכם.")
        return
    wa.text(user["phone"], "✍️ מכין סיכומים, רגע...")
    try:
        texts, videos = nights.recaps_for(day)
    except Exception:
        log.exception("recap agent failed")
        texts, videos = {}, {}
        wa.text(user["phone"], "לא הצלחתי לכתוב סיכומים כרגע, הנה התוצאות והתקצירים:")
    # Games with your favorites first, then the rest by rating.
    ordered = sorted(ranked, key=lambda g: not g["favorites_hit"])
    wa.text(user["phone"], messages.recaps(day, ordered, texts, videos))


def handle_message(wa, phone: str, text: str):
    """Entry point for every incoming message (typed text or a tapped button title/id)."""
    user = db.get_user(phone) or db.upsert_user(phone)
    db.upsert_user(phone, last_inbound=time.time())
    cmd = _command(text)

    if user["state"] == "new":
        db.upsert_user(phone, state="awaiting_favorites")
        wa.text(phone, messages.WELCOME)
        return

    if user["state"] == "awaiting_favorites" and cmd is None:
        _save_favorites(wa, phone, text)
        return

    if cmd == "ranking":
        send_ranking(wa, user)
    elif cmd == "recaps":
        send_recaps(wa, user)
    elif cmd == "favorites":
        db.upsert_user(phone, state="awaiting_favorites")
        wa.text(phone, "כרגע המועדפים שלך: " + messages.favorites_summary(user["fav_teams"], user["fav_players_he"])
                + "\n\nכתוב את הרשימה החדשה (היא תחליף את הקודמת), או *דלג* כדי לאפס.")
    elif cmd == "stop":
        db.upsert_user(phone, state="stopped")
        wa.text(phone, "עצרתי את הודעת הבוקר. כתוב *התחל* כדי לחדש.")
    elif cmd == "start":
        db.upsert_user(phone, state="active")
        wa.text(phone, "חזרנו! 🏀 הדירוג יגיע כל בוקר ב-8:00.")
    else:
        wa.text(phone, messages.HELP)


def _save_favorites(wa, phone: str, text: str):
    if text.strip() in {"דלג", "skip", "אין"}:
        found = {"teams": [], "players": [], "players_he": [], "unclear": []}
    elif not _fav_allowed(phone):
        wa.text(phone, "הגעת למגבלת עדכוני המועדפים להיום. נסה שוב מחר 🙂")
        db.upsert_user(phone, state="active")
        return
    else:
        try:
            found = prefs.parse_favorites(text)
        except Exception:
            log.exception("favorites agent failed")
            wa.text(phone, "משהו השתבש בזיהוי. נסה לכתוב שוב, למשל: _לייקרס, יוקיץ'_")
            return
    db.upsert_user(phone, fav_teams=found["teams"], fav_players=found["players"],
                   fav_players_he=found["players_he"], state="active")
    reply = "✅ שמרתי! המועדפים שלך: " + messages.favorites_summary(found["teams"], found["players_he"])
    if found["unclear"]:
        reply += "\n🤔 לא זיהיתי: " + ", ".join(found["unclear"]) + " (כתוב *מועדפים* כדי לתקן)"
    reply += "\n\nהדירוג יגיע כל בוקר ב-8:00. רוצה לראות עכשיו את הדירוג של הלילה האחרון?"
    wa.buttons(phone, reply, [messages.BTN_RANKING])


def morning_job(wa):
    """Runs at 8:00. Inside the 24h window we send the ranking itself (free);
    otherwise the approved template, whose button opens the window and shows the ranking."""
    users = db.active_users()
    log.info("morning job: %d active users", len(users))
    for user in users:
        try:
            if not getattr(wa, "has_24h_window", True) or time.time() - user["last_inbound"] < WINDOW:
                send_ranking(wa, user)
            else:
                day, ranked, _ = _ranked_for(user)
                if not ranked:
                    continue  # no games: nothing worth paying for a template
                wa.template(user["phone"], len(ranked), messages.matchup(ranked[0]))
        except Exception:
            log.exception("morning send failed for %s", user["phone"][-4:])
