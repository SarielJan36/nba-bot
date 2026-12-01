<p align="center">
  <img src="deploy/bot-picture.png" width="140" alt="nba-bot logo">
</p>

<h1 align="center">nba-bot</h1>

<p align="center">
  <b>Wake up, see which NBA games were worth watching, without spoilers.</b><br>
  A Telegram bot that every morning ranks last night's games by how exciting they were,<br>
  then gives Hebrew recaps and highlight videos when you ask for them.
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.11+-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white">
  <img alt="Telegram" src="https://img.shields.io/badge/Telegram-bot-26A5E4?logo=telegram&logoColor=white">
  <img alt="Claude" src="https://img.shields.io/badge/Claude-recaps-D97757?logo=anthropic&logoColor=white">
  <img alt="Google Cloud" src="https://img.shields.io/badge/Google_Cloud-free_tier-4285F4?logo=googlecloud&logoColor=white">
  <img alt="Cost" src="https://img.shields.io/badge/running_cost-%240-brightgreen">
</p>

---

## The problem

NBA games end in the middle of the Israeli night. In the morning you want to know which ones are
worth watching, but any score, headline or notification spoils it. This bot answers one question,
**"which games should I watch?"**, without telling you what happened.

## What it looks like

Every day at **08:00 (Israel)** the bot sends:

```
🏀 דירוג משחקי הלילה (28.11)
בלי ספוילרים, מהכי שווה צפייה

🥇 אוקלהומה סיטי – מילווקי ❤️
    8.7/10 · חובה לצפות
    🔥 סיום מותח · ⭐ תצוגה אישית מיוחדת

🥈 פילדלפיה – יוסטון
    7.1/10 · שווה צפייה
    ↔️ הרבה חילופי יתרון

🥉 ברוקלין – שארלוט
    3.9/10 · אפשר לדלג
    😴 הוכרע מוקדם

   [ 📝 סיכומים ותקצירים ]   [ ⚙️ שינוי מועדפים ]
```

No scores, no winners. Only a rating, a verdict and tags that can't give away the result.
Games with your favorite teams or players get a bonus and a ❤️.

Tap **סיכומים ותקצירים** when you're ready for spoilers. You get a short Hebrew recap of each game
and a link to its highlights video.

## How it works

The bot is a small pipeline of agents, and each one does a single job:

```mermaid
flowchart LR
    ESPN[(ESPN public API)] --> D[Data agent<br/>espn.py]
    D --> R[Rating agent<br/>rating.py<br/><i>no AI</i>]
    R -->|08:00| TG[Telegram]
    TG -->|button tap| W[Recap writer<br/>recap.py · Claude]
    W --> F[Fact-check agent<br/>factcheck.py · Claude + code]
    F --> TG
    Y[(YouTube Data API)] --> H[Highlights agent<br/>youtube.py] --> TG
    TG -->|"free text: 'Lakers, Jokic'"| P[Favorites agent<br/>prefs.py · Claude] --> R
```

| Agent | File | What it does |
|---|---|---|
| **Data** | `nba_bot/espn.py` | Pulls scores, play-by-play, win probability and box scores from ESPN's public API. From these it computes "drama" metrics: lead changes, how close the game was late, comebacks. |
| **Rating** | `nba_bot/rating.py` | Scores each game 0–10 by close finish, lead swings, overtime and big individual nights, plus a bonus for your favorites. **Deliberately not an LLM**, so no model sees the result before you do and nothing can leak into the morning message. Weights were calibrated on 56 real games. |
| **Recap writer** | `nba_bot/recap.py` | Claude writes a short Hebrew recap of each game from a fact sheet. It runs only when you tap the button and is cached per night. |
| **Fact-check** | `nba_bot/factcheck.py` | A second Claude call checks each recap against the facts and fixes mistakes. Then **code** checks every number in the text, plus claims like triple-double or overtime, against the real stats. If anything doesn't match, the bot sends a safe recap built by code instead. Accuracy was a hard requirement. |
| **Favorites** | `nba_bot/prefs.py` | Understands free text with typos ("לייקרס, יוקיץ'") and maps it to team codes and players. Every player is checked against the 30 live rosters. |
| **Highlights** | `nba_bot/youtube.py` | Finds a direct highlights video. It accepts only official NBA or team channels, the right date and both teams in the title. It also skips videos that are geo-blocked in Israel. If nothing passes, it sends a YouTube search link. |
| **Orchestrator** | `nba_bot/bot.py` | The conversation state machine (new → choosing favorites → active) and the morning job. |

### Design decisions worth mentioning

- **Spoiler-safe by construction.** The morning message comes only from the deterministic rating.
  Tags were chosen to reveal nothing: "comeback" was removed, because knowing there was a 30-point
  deficit already spoils the game.
- **Claude without an API bill.** All LLM calls go through the Claude Code CLI in headless mode
  (`claude -p --json-schema`) and are billed to an existing Claude subscription. Outputs are
  structured JSON validated against a schema.
- **Few, cached LLM calls.** Recaps are written at most once per night, and only if someone asks for them.
- **One messaging interface.** `telegram.py` and `whatsapp.py` expose the same `text / buttons / template`
  methods, so the bot logic doesn't care which channel it runs on.
- **No public endpoint needed.** The Telegram client uses long polling, so the bot works behind any
  network without webhooks or certificates.

## Running cost: $0

| Part | Where | Cost |
|---|---|---|
| Server | Google Cloud e2-micro + 10 GB standard disk (Always Free tier) | $0 |
| LLM | Claude Code CLI on an existing subscription | $0 extra |
| Messaging | Telegram Bot API | $0 |
| Data | ESPN public API, YouTube Data API free quota | $0 |

## Try it locally

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt        # on Linux/macOS: .venv/bin/pip

.venv\Scripts\python cli.py ranking                  # last night's ranking in the terminal
.venv\Scripts\python cli.py ranking --date 2026-11-17 --teams LAL --debug
.venv\Scripts\python cli.py recaps                   # Claude recaps (uses your local Claude Code login)
.venv\Scripts\python cli.py chat                     # talk to the bot in the terminal, no Telegram needed
```

## Deploy your own

1. **Telegram bot:** message [@BotFather](https://t.me/BotFather), send `/newbot` and keep the token.
2. **Claude token:** run `claude setup-token` on your PC. This prints `CLAUDE_CODE_OAUTH_TOKEN`.
3. **Server:** create a Google Cloud `e2-micro` VM in `us-central1`, `us-west1` or `us-east1`,
   with Debian and a *standard* persistent disk. Only those regions and that disk type are free.
4. **Install:** upload the code (`git archive -o nba-bot.zip HEAD`) and run:
   ```bash
   unzip -o nba-bot.zip -d nba-bot && cd nba-bot && bash deploy/setup.sh
   ```
   This installs the Claude CLI, a Python venv and a `systemd` service that starts on boot.
5. **Secrets:** fill in `.env` (see [`.env.example`](.env.example)), or use the interactive helpers
   `deploy/secrets.sh` and `deploy/telegram.sh`. They validate each value and never print it.
6. **Allow yourself:** send `/start` to your bot. Your chat id appears in
   `journalctl -u nba-bot` ("ignoring Telegram chat …"). Add it to `ALLOWED_TG_IDS` and restart,
   or set `ALLOWED_TG_IDS=*` to open the bot to everyone (favorites updates are capped per user per day).

Optional: add a `YOUTUBE_API_KEY` (YouTube Data API v3, free quota) for direct highlight links.

## Project layout

```
app.py              FastAPI app: 08:00 scheduler, Telegram polling, WhatsApp webhook, privacy page
cli.py              Local runner: ranking / recaps / chat / morning
nba_bot/
  espn.py           data agent
  rating.py         rating agent (deterministic)
  recap.py          recap writer (Claude)
  factcheck.py      fact-check agent (Claude + code checks)
  prefs.py          favorites agent (Claude + live rosters)
  youtube.py        highlights agent
  bot.py            conversation + morning job
  telegram.py       Telegram client (long polling)
  whatsapp.py       WhatsApp Cloud API client (kept, see below)
  llm.py            the single entry point to Claude
  db.py             SQLite: users, nightly cache
deploy/             server setup and helper scripts
```

## A note on WhatsApp

The bot was first built for the WhatsApp Cloud API, and that code still works: HMAC-verified webhook,
a template for messages outside the 24-hour window, and reply buttons. Meta, however, locks new
business accounts until they pass business verification, which a personal project can't do.
So the bot moved to Telegram. To switch back, leave `TG_TOKEN` empty and fill in the `WA_*` settings.

---

<p align="center">Built by Sariel, with <a href="https://claude.com/claude-code">Claude Code</a>.</p>
