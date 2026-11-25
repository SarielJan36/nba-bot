"""Highlights agent: finds a direct link to each game's highlights video on YouTube.

Safe by design: it only accepts a video from the official NBA channel or one of the two
teams' channels, uploaded within 2 days of the game, whose title names both teams and says
"highlights". Anything else (no API key, quota, network error, no matching video) falls back
to the plain YouTube search link, which is what the bot used before.

Needs YOUTUBE_API_KEY (free, from the same Google Cloud project). Each search costs 100 of
the 10,000 free daily units, and runs at most once per game per night."""
from __future__ import annotations

import logging
import re
from datetime import date, datetime, timedelta

import requests

from . import config

log = logging.getLogger(__name__)

API = "https://www.googleapis.com/youtube/v3/search"
NBA_CHANNEL_ID = "UCWJ2lWNubArHWmf3FIHbfcQ"
BAD_WORDS = ("quarter", "#shorts", "shorts", "live", "reaction", "2k", "simulation", "preview",
             "press conference", "summer league", "preseason", "pre-season")
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_DATE_NUM = re.compile(r"\b(\d{1,2})[/.\-](\d{1,2})(?:[/.\-](\d{2}|\d{4}))?\b")  # 11/20/2026, 11.20.26, 11/20
# November 20, 2026 / Nov. 20th 2026 / January 27th
_DATE_TXT = re.compile(r"\b(" + "|".join(MONTHS) + r")[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b,?\s*(\d{4})?")


def _nickname(full_name: str) -> str:
    """'Orlando Magic' -> 'magic', 'Portland Trail Blazers' -> 'blazers'."""
    return full_name.split()[-1].lower()


def game_day(g: dict) -> date:
    """US date of the game (ESPN gives the tip-off in UTC; evening games are already 'tomorrow' in UTC)."""
    return (datetime.fromisoformat(g["start"].replace("Z", "+00:00")) - timedelta(hours=8)).date()


def wrong_date(title: str, day: date) -> bool:
    """True if the title mentions a date and it is not the game's date (old meeting of the same teams)."""
    found = []  # (year or None, month, day)
    for m, d, y in _DATE_NUM.findall(title):
        if 1 <= int(m) <= 12 and 1 <= int(d) <= 31:
            found.append((int(y) + (2000 if len(y) == 2 else 0) if y else None, int(m), int(d)))
    for mon, d, y in _DATE_TXT.findall(title):
        found.append((int(y) if y else None, MONTHS.index(mon) + 1, int(d)))
    matches = any(m == day.month and d == day.day and y in (None, day.year) for y, m, d in found)
    return bool(found) and not matches


def pick(g: dict, items: list[dict]) -> str | None:
    """Choose the best acceptable video from YouTube search results, or None."""
    teams = {g["home_name"].lower(), g["away_name"].lower()}
    nicks = (_nickname(g["home_name"]), _nickname(g["away_name"]))
    day = game_day(g)
    best, best_rank = None, 99
    for it in items:
        vid = it.get("id", {}).get("videoId")
        sn = it.get("snippet", {})
        title = sn.get("title", "").lower()
        channel = sn.get("channelTitle", "").lower()
        if not vid or "highlight" not in title or any(w in title for w in BAD_WORDS):
            continue
        if not all(n in title for n in nicks) or wrong_date(title, day):
            continue
        if sn.get("channelId") == NBA_CHANNEL_ID or channel == "nba":
            rank = 0                      # official league channel
        elif channel in teams:
            rank = 1                      # one of the two teams' own channels
        else:
            continue                      # unknown channels are never trusted
        if rank < best_rank:
            best, best_rank = f"https://www.youtube.com/watch?v={vid}", rank
    return best


def direct_link(g: dict) -> str | None:
    if not config.YOUTUBE_API_KEY:
        return None
    try:
        start = datetime.fromisoformat(g["start"].replace("Z", "+00:00"))
        r = requests.get(API, timeout=15, params={
            "key": config.YOUTUBE_API_KEY,
            "part": "snippet",
            "type": "video",
            "maxResults": 25,
            "q": f"{g['away_name']} vs {g['home_name']} highlights",
            "publishedAfter": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "publishedBefore": (start + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
        r.raise_for_status()
        return pick(g, r.json().get("items", []))
    except Exception as e:  # never let highlights break the recaps
        log.warning("YouTube lookup failed for %s: %s", g.get("id"), e)
        return None


def links_for(games: list[dict], known: dict[str, str]) -> dict[str, str]:
    """{game_id: direct url} for finished games; keeps links already found earlier."""
    out = dict(known)
    for g in games:
        if g["final"] and g["id"] not in out:
            url = direct_link(g)
            if url:
                out[g["id"]] = url
    return out
