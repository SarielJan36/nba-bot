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
- `nba_bot/factcheck.py` fact-check agent: a second Claude call checks each recap against its fact sheet and fixes it; then code verifies every number (and triple-double / double-double / overtime claims) exists in the facts, else falls back to a code-built recap. Accuracy is a hard requirement from Sariel.
- `nba_bot/prefs.py` favorites agent (Claude) maps free text (typos OK) to ESPN team codes + player {English, Hebrew} names; every player is confirmed against the 30 live ESPN rosters, unknown names go back to the user as "לא זיהיתי".
- `nba_bot/llm.py` single Claude entry point: Claude Code CLI headless (`claude -p --json-schema`), billed to Sariel's subscription via CLAUDE_CODE_OAUTH_TOKEN (same as job-agent). No paid API key.
- `nba_bot/bot.py` conversation state machine (new -> awaiting_favorites -> active/stopped) and the morning job.
- `nba_bot/db.py` SQLite at `$DATA_DIR/bot.db` (default `./data`).

## Key decisions
- "Last night" = Israel date minus one (US game date). Unfinished games are listed separately; cache refreshes every 10 min until all are final.
- WhatsApp 24h window: inside it the morning ranking goes out free-form (free); outside it the `nba_morning` template (2 params + quick reply "הצג דירוג") opens the window.
- Ranking tags must not reveal how a game unfolds. Sariel rejected "קאמבק" (seeing a 30-point deficit would reveal the comeback). He is fine with "סיום מותח" and "הוכרע מוקדם" (low-rated games aren't watched anyway).
- Highlights: `nba_bot/youtube.py` finds a direct video via YouTube Data API (YOUTUBE_API_KEY, optional). Accepts only the NBA channel or the two teams' channels, published within 2 days of tip-off, title has both nicknames + 'highlight', no other date in the title, no preseason/summer league/quarter/shorts. Otherwise the YouTube search link (ESPN clips are geo-restricted). Sariel: direct links only if they never cause problems, search is an acceptable fallback. Tested with the real API (25.11.2026) on 20.11 + 24.11: 9/12 direct links, all the correct game, 3 search fallbacks, 0 wrong. Key lives in local .env (gitignored).
- Hosting must be free (Sariel rejected Railway's $5/mo): Google Cloud e2-micro Always Free VM, Debian 12. `deploy/setup.sh` installs swap, Claude CLI, venv, a systemd unit `nba-bot`, and Caddy with an automatic HTTPS cert on `<ip-dashed>.sslip.io`. Code is uploaded as `git archive` zip via the browser SSH window.
- Model: `CLAUDE_MODEL` env (CLI alias, default `opus`), effort low.

## Commands
- `.venv\Scripts\python cli.py ranking [--date YYYY-MM-DD] [--teams LAL] [--debug]`
- `.venv\Scripts\python cli.py recaps` (uses the local Claude Code login)
- `.venv\Scripts\python cli.py chat` / `morning` (fake WhatsApp in the terminal)
- `.venv\Scripts\uvicorn app:app --port 8000`

## Roadmap
- [ ] Deploy to GCP e2-micro + Meta setup (README steps)
- [ ] Follow-up message for late West-coast games that end after 08:00
- [ ] Test writer + fact-check agents live once CLAUDE_CODE_OAUTH_TOKEN exists (only simulated so far)
