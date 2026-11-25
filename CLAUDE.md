# nba-bot

WhatsApp bot for Sariel: every morning at 08:00 (Israel) it sends a spoiler-free ranking of last night's NBA games; a button returns Hebrew recaps + highlight links. Users set favorite teams/players at the start of the chat; those games get a rating bonus.

## Talking to the maintainer
- Reply in Hebrew. Code, identifiers and commit messages stay in English.
- Sariel is learning: explain decisions briefly, prefer simple code over clever code.
- Cost matters: keep Claude calls rare and cached.

## Architecture
- `app.py`: FastAPI. `GET/POST /webhook` (Meta WhatsApp Cloud API, HMAC-verified), `POST /cron/daily?key=` backup trigger, APScheduler cron at SEND_HOUR:SEND_MINUTE inside the process (so run ONE worker).
- `nba_bot/espn.py` data agent: ESPN public site API (`/scoreboard?dates=`, `/summary?event=`), no key. Computes drama metrics from play-by-play + win probability.
- `nba_bot/rating.py` rating agent: deterministic 0-10, weights calibrated on 56 games from 17-24 Nov 2026. Never put an LLM here: the morning message must not leak results.
- `nba_bot/recap.py` recap agent (Claude, structured JSON), lazy on button tap, cached per night in SQLite.
- `nba_bot/prefs.py` favorites agent (Claude) maps free text to ESPN team codes + English player names.
- `nba_bot/llm.py` single Claude entry point (Anthropic SDK, `output_config` JSON schema, server-side refusal fallback for Opus/Sonnet).
- `nba_bot/bot.py` conversation state machine (new -> awaiting_favorites -> active/stopped) and the morning job.
- `nba_bot/db.py` SQLite at `$DATA_DIR/bot.db` (Railway volume at /data).

## Key decisions
- "Last night" = Israel date minus one (US game date). Unfinished games are listed separately; cache refreshes every 10 min until all are final.
- WhatsApp 24h window: inside it the morning ranking goes out free-form (free); outside it the `nba_morning` template (2 params + quick reply "הצג דירוג") opens the window.
- Highlights are YouTube search links (ESPN clips are geo-restricted).
- Hosting: Railway (Dockerfile). Model: `CLAUDE_MODEL` env, default claude-opus-5-5, effort low.

## Commands
- `.venv\Scripts\python cli.py ranking [--date YYYY-MM-DD] [--teams LAL] [--debug]`
- `.venv\Scripts\python cli.py recaps` (needs ANTHROPIC_API_KEY)
- `.venv\Scripts\python cli.py chat` / `morning` (fake WhatsApp in the terminal)
- `.venv\Scripts\uvicorn app:app --port 8000`

## Roadmap
- [ ] Deploy to Railway + Meta setup (README steps)
- [ ] Follow-up message for late West-coast games that end after 08:00
