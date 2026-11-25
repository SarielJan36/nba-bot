"""Local testing without WhatsApp.

  python cli.py ranking [--date 2026-11-24] [--teams LAL,POR] [--players "Deni Avdija"]
  python cli.py recaps  [--date 2026-11-24]          (calls Claude via your Claude Code login)
  python cli.py chat                                 (talk to the bot in the terminal)
  python cli.py morning                              (run the 8:00 job with a fake WhatsApp)
"""
import argparse
import io
import logging
import sys
from datetime import date

from nba_bot import bot, db, espn, factcheck, messages, nights, rating, recap, youtube

# Windows terminals default to cp1255/cp1252; Hebrew + emoji need UTF-8.
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


class FakeWhatsApp:
    def text(self, to, body):
        print(f"\n--- to {to} ---\n{body}")

    def buttons(self, to, body, buttons):
        self.text(to, body)
        print("  " + "  ".join(f"[{title}]" for _, title in buttons))

    def template(self, to, games_count, top_game):
        print(f"\n--- template to {to} ---\nבוקר טוב! 🏀 דירוג {games_count} משחקי הלילה מוכן, בלי ספוילרים. "
              f"המשחק המוביל: {top_game}\n  [הצג דירוג]")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["ranking", "recaps", "chat", "morning"])
    ap.add_argument("--date", help="US game date YYYY-MM-DD (default: last night)")
    ap.add_argument("--teams", default="")
    ap.add_argument("--players", default="")
    ap.add_argument("--debug", action="store_true", help="print rating details")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO if a.debug else logging.WARNING)
    db.init()
    day = date.fromisoformat(a.date) if a.date else nights.last_night()

    if a.cmd in ("ranking", "recaps"):
        games = espn.fetch_night(day)
        teams = [t.strip().upper() for t in a.teams.split(",") if t.strip()]
        players = [p.strip() for p in a.players.split(",") if p.strip()]
        ranked = rating.rank(games, teams, players)
        if a.cmd == "ranking":
            print(messages.ranking(day, ranked, [g for g in games if not g["final"]]))
            if a.debug:
                for g in ranked:
                    print(g["away"], g["home"], g["base_rating"], g["drama"] | {"clutch_plays": len(g["drama"]["clutch_plays"])})
        else:
            texts = factcheck.verify(games, recap.write_recaps(games))
            print(messages.recaps(day, ranked, texts, youtube.links_for(games, {})))

    elif a.cmd == "chat":
        wa = FakeWhatsApp()
        print("Type messages as the user (Ctrl+C to quit). Buttons: type their text.")
        while True:
            bot.handle_message(wa, "972500000000", input("\nyou> "))

    elif a.cmd == "morning":
        bot.morning_job(FakeWhatsApp())


if __name__ == "__main__":
    main()
