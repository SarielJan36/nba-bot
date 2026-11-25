"""SQLite storage: users and their favorites, cached nights, processed message ids."""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    phone TEXT PRIMARY KEY,
    fav_teams TEXT NOT NULL DEFAULT '[]',
    fav_players TEXT NOT NULL DEFAULT '[]',
    state TEXT NOT NULL DEFAULT 'new',          -- new | awaiting_favorites | active | stopped
    last_inbound REAL NOT NULL DEFAULT 0,       -- unix time of the user's last message (24h window)
    created REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS nights (
    day TEXT PRIMARY KEY,                       -- US date of the games, YYYY-MM-DD
    games TEXT NOT NULL,
    all_final INTEGER NOT NULL,
    recaps TEXT,
    fetched REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS seen_messages (
    id TEXT PRIMARY KEY,
    at REAL NOT NULL
);
"""


@contextmanager
def conn():
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init():
    with conn() as c:
        c.executescript(SCHEMA)
        # Added later: Hebrew names of favorite players, for display only.
        cols = {r["name"] for r in c.execute("PRAGMA table_info(users)")}
        if "fav_players_he" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN fav_players_he TEXT NOT NULL DEFAULT '[]'")
        # Added later: direct YouTube links per game, {game_id: url}.
        if "videos" not in {r["name"] for r in c.execute("PRAGMA table_info(nights)")}:
            c.execute("ALTER TABLE nights ADD COLUMN videos TEXT NOT NULL DEFAULT '{}'")


# --- users ---
def get_user(phone: str) -> dict | None:
    with conn() as c:
        row = c.execute("SELECT * FROM users WHERE phone=?", (phone,)).fetchone()
    if not row:
        return None
    u = dict(row)
    u["fav_teams"] = json.loads(u["fav_teams"])
    u["fav_players"] = json.loads(u["fav_players"])
    u["fav_players_he"] = json.loads(u["fav_players_he"]) or u["fav_players"]
    return u


def upsert_user(phone: str, **fields) -> dict:
    with conn() as c:
        c.execute("INSERT OR IGNORE INTO users(phone, created) VALUES(?, ?)", (phone, time.time()))
        for k, v in fields.items():
            if k in ("fav_teams", "fav_players", "fav_players_he"):
                v = json.dumps(v, ensure_ascii=False)
            c.execute(f"UPDATE users SET {k}=? WHERE phone=?", (v, phone))
    return get_user(phone)


def active_users() -> list[dict]:
    with conn() as c:
        phones = [r["phone"] for r in c.execute("SELECT phone FROM users WHERE state='active'")]
    return [get_user(p) for p in phones]


# --- nights cache ---
def get_night(day: str) -> dict | None:
    with conn() as c:
        row = c.execute("SELECT * FROM nights WHERE day=?", (day,)).fetchone()
    if not row:
        return None
    return {
        "games": json.loads(row["games"]),
        "all_final": bool(row["all_final"]),
        "recaps": json.loads(row["recaps"]) if row["recaps"] else None,
        "videos": json.loads(row["videos"]),
        "fetched": row["fetched"],
    }


def save_night(day: str, games: list[dict], all_final: bool):
    with conn() as c:
        c.execute(
            "INSERT INTO nights(day, games, all_final, fetched) VALUES(?,?,?,?) "
            "ON CONFLICT(day) DO UPDATE SET games=excluded.games, all_final=excluded.all_final, "
            "fetched=excluded.fetched, recaps=CASE WHEN excluded.all_final=nights.all_final THEN nights.recaps END",
            (day, json.dumps(games, ensure_ascii=False), int(all_final), time.time()),
        )


def save_recaps(day: str, recaps: dict, videos: dict):
    with conn() as c:
        c.execute("UPDATE nights SET recaps=?, videos=? WHERE day=?",
                  (json.dumps(recaps, ensure_ascii=False), json.dumps(videos), day))


# --- webhook de-duplication (Meta retries deliveries) ---
def first_time_seen(msg_id: str) -> bool:
    with conn() as c:
        cur = c.execute("INSERT OR IGNORE INTO seen_messages(id, at) VALUES(?, ?)", (msg_id, time.time()))
        c.execute("DELETE FROM seen_messages WHERE at < ?", (time.time() - 7 * 86400,))
        return cur.rowcount == 1
