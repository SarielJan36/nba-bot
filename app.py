"""Web server: WhatsApp webhook + the 8:00 scheduler. Run: uvicorn app:app --port 8000"""
import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, Response

from nba_bot import bot, config, db
from nba_bot.whatsapp import WhatsApp, valid_signature

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")
wa = WhatsApp()


@asynccontextmanager
async def lifespan(_app):
    db.init()
    scheduler = BackgroundScheduler(timezone=config.TIMEZONE)
    scheduler.add_job(lambda: bot.morning_job(wa),
                      CronTrigger(hour=config.SEND_HOUR, minute=config.SEND_MINUTE, timezone=config.TIMEZONE),
                      id="morning", misfire_grace_time=3600, coalesce=True)
    scheduler.start()
    log.info("scheduler on: every day %02d:%02d %s", config.SEND_HOUR, config.SEND_MINUTE, config.TIMEZONE)
    yield
    scheduler.shutdown()


app = FastAPI(lifespan=lifespan)


@app.get("/")
def health():
    return {"ok": True}


@app.get("/webhook")
def verify(request: Request):
    """Meta calls this once when you register the webhook URL."""
    p = request.query_params
    if p.get("hub.mode") == "subscribe" and p.get("hub.verify_token") == config.WA_VERIFY_TOKEN:
        return Response(content=p.get("hub.challenge", ""), media_type="text/plain")
    raise HTTPException(403)


def _incoming(payload: dict):
    """Yield (message_id, phone, text) for every user message in a webhook payload."""
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for m in change.get("value", {}).get("messages", []) or []:
                kind = m.get("type")
                if kind == "text":
                    text = m["text"]["body"]
                elif kind == "interactive":
                    i = m["interactive"]
                    text = (i.get("button_reply") or i.get("list_reply") or {}).get("id", "")
                elif kind == "button":  # quick-reply button on a template
                    text = m["button"].get("text", "")
                else:
                    text = "עזרה"
                yield m["id"], m["from"], text


@app.post("/webhook")
async def receive(request: Request, tasks: BackgroundTasks):
    body = await request.body()
    if not valid_signature(body, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(401)
    for msg_id, phone, text in _incoming(await request.json()):
        if config.ALLOWED_NUMBERS and phone not in config.ALLOWED_NUMBERS:
            log.info("ignoring number not in ALLOWED_NUMBERS")
            continue
        if db.first_time_seen(msg_id):
            # Answer Meta right away; the real work (ESPN, Claude) runs in the background.
            tasks.add_task(_safe_handle, phone, text)
    return {"ok": True}


def _safe_handle(phone: str, text: str):
    try:
        bot.handle_message(wa, phone, text)
    except Exception:
        log.exception("handling message failed")


@app.post("/cron/daily")
def cron_daily(request: Request, tasks: BackgroundTasks):
    """Backup trigger for an external cron service. Requires ?key=CRON_SECRET."""
    if not config.CRON_SECRET or request.query_params.get("key") != config.CRON_SECRET:
        raise HTTPException(403)
    tasks.add_task(bot.morning_job, wa)
    return {"started": True}
