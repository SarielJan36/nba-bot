"""Which night to show, and fetching/caching its games and recaps."""
from __future__ import annotations

import logging
import threading
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from . import config, db, espn, factcheck, recap, youtube

log = logging.getLogger(__name__)


def last_night() -> date:
    """Games played during the Israeli night carry the previous US date,
    so "last night" is always yesterday's date in Israel."""
    return datetime.now(ZoneInfo(config.TIMEZONE)).date() - timedelta(days=1)


def games_for(day: date) -> list[dict]:
    key = day.isoformat()
    cached = db.get_night(key)
    # A finished night never changes. An unfinished one is refreshed every 10 minutes.
    if cached and (cached["all_final"] or time.time() - cached["fetched"] < 600):
        return cached["games"]
    games = espn.fetch_night(day)
    db.save_night(key, games, all_final=all(g["final"] for g in games))
    return games


_recaps_lock = threading.Lock()  # many users may tap at once; write the recaps only once


def recaps_for(day: date) -> tuple[dict[str, str], dict[str, str]]:
    """({game_id: recap}, {game_id: direct video url}) for last night's finished games."""
    with _recaps_lock:
        return _recaps_for(day)


def _recaps_for(day: date) -> tuple[dict[str, str], dict[str, str]]:
    games = games_for(day)
    cached = db.get_night(day.isoformat())
    done = {g["id"] for g in games if g["final"]}
    if cached and cached["recaps"] and done <= set(cached["recaps"]):
        recaps = cached["recaps"]
    else:
        recaps = recap.write_recaps(games)       # writer agent
        recaps = factcheck.verify(games, recaps)  # fact-check agent + number check
    # Highlights agent: only games without a link yet are searched (videos may be uploaded late).
    known = cached["videos"] if cached else {}
    videos = youtube.links_for(games, known)
    db.save_recaps(day.isoformat(), recaps, videos)
    return recaps, videos
