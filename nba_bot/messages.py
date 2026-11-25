"""Hebrew text for everything the bot sends. WhatsApp formatting: *bold*, _italic_."""
from __future__ import annotations

from datetime import date

from .rating import verdict
from .teams import he

MEDALS = ["🥇", "🥈", "🥉"]

WELCOME = (
    "היי! 🏀 אני הבוט של משחקי ה-NBA.\n\n"
    "כל בוקר ב-8:00 אשלח לך דירוג של משחקי הלילה, *בלי ספוילרים*: "
    "רק כמה כל משחק היה שווה צפייה (מתח, משחק צמוד, תצוגות אישיות).\n"
    "אחרי הדירוג תוכל ללחוץ על כפתור ולקבל סיכומים ותקצירים.\n\n"
    "*מי הקבוצות והשחקנים שאתה אוהב?* כתוב בחופשיות, למשל:\n"
    "_לייקרס, פורטלנד, דני אבדיה ויוקיץ'_\n\n"
    "משחקים שלהם יקבלו בונוס בדירוג. אין לך? כתוב *דלג*."
)

HELP = (
    "*פקודות:*\n"
    "• *דירוג*: הדירוג של הלילה האחרון\n"
    "• *סיכומים*: סיכומים ותקצירים (עם ספוילרים)\n"
    "• *מועדפים*: לשנות קבוצות ושחקנים אהובים\n"
    "• *עצור* / *התחל*: להפסיק או לחדש את הודעת הבוקר"
)

BTN_RECAPS = ("recaps", "📝 סיכומים ותקצירים")
BTN_FAVS = ("favorites", "⚙️ שינוי מועדפים")
BTN_RANKING = ("ranking", "🏀 הצג דירוג")


def _date_he(day: date) -> str:
    return f"{day.day}.{day.month}"


def matchup(g: dict) -> str:
    return f"{he(g['away'])} – {he(g['home'])}"


def favorites_summary(teams: list[str], players: list[str]) -> str:
    parts = [he(t) for t in teams] + players
    return ", ".join(parts) if parts else "אין (כל המשחקים שווים)"


def ranking(day: date, ranked: list[dict], unfinished: list[dict]) -> str:
    if not ranked and not unfinished:
        return f"🏀 לא היו משחקי NBA בלילה ({_date_he(day)}). נתראה מחר!"
    lines = [f"🏀 *דירוג משחקי הלילה* ({_date_he(day)})", "_בלי ספוילרים, מהכי שווה צפייה_", ""]
    for i, g in enumerate(ranked):
        icon = MEDALS[i] if i < 3 else f"{i + 1}."
        heart = " ❤️" if g["favorites_hit"] else ""
        lines.append(f"{icon} *{matchup(g)}*{heart}")
        detail = f"    {g['rating']:.1f}/10 · {verdict(g['rating'])}"
        if g["tags"]:
            detail += "\n    " + " · ".join(g["tags"])
        lines.append(detail)
        lines.append("")
    if unfinished:
        lines.append("⏳ *עדיין לא נגמרו:* " + ", ".join(matchup(g) for g in unfinished))
        lines.append("_כתוב *דירוג* מאוחר יותר לעדכון._")
    return "\n".join(lines).strip()


def recaps(day: date, ranked: list[dict], texts: dict[str, str], videos: dict[str, str] | None = None) -> str:
    """Direct video link when the highlights agent found a verified one, else a YouTube search."""
    videos = videos or {}
    blocks = [f"📝 *סיכומי הלילה* ({_date_he(day)}) ⚠️ ספוילרים!"]
    for g in ranked:
        score = f"{he(g['away'])} {g['away_score']} – {g['home_score']} {he(g['home'])}"
        ot = g["periods"] - 4
        if ot > 0:
            score += " (הארכה)" if ot == 1 else f" ({ot} הארכות)"
        heart = " ❤️" if g["favorites_hit"] else ""
        body = texts.get(g["id"], "אין סיכום למשחק הזה.")
        link = videos.get(g["id"]) or g["highlights"]
        blocks.append(f"🏀 *{score}*{heart}\n{body}\n▶️ {link}")
    return "\n\n".join(blocks)
