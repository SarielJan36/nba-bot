"""Recap agent: writes a short Hebrew summary for every game. Runs only when the user
taps "סיכומים", and the result is cached per night, so Claude is called at most once a day."""
from __future__ import annotations

import json

from . import llm
from .teams import he

SYSTEM = """You are an NBA writer for an Israeli fan who just woke up and wants to know what happened last night.
Write in natural, lively Hebrew (the way Israeli sports sites write), 2-3 short sentences per game.
Cover: who won and how (blowout / tight / comeback / overtime), the decisive moment, and the standout performance with real numbers.
Accuracy comes first:
- Use only the facts you are given. Never invent stats, standings, streaks, injuries or quotes.
- Copy every number exactly as it appears in the facts. Do not convert units (feet to meters) or round.
- Call something a triple-double / double-double only if the player's `notable` field says so.
- Write scores as winner:loser in Hebrew order, e.g. "ניצחה 113:111".
Write player names in Hebrew transliteration the way Israeli media does (e.g. ניקולה יוקיץ', לוקה דונצ'יץ'); keep a name in English only if you are unsure how it is written in Hebrew."""

SCHEMA = {
    "type": "object",
    "properties": {
        "recaps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "game_id": {"type": "string"},
                    "text": {"type": "string"},
                },
                "required": ["game_id", "text"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["recaps"],
    "additionalProperties": False,
}


def notable(p: dict) -> str:
    """Pre-computed labels so the writer never has to count double-digit categories itself."""
    tens = sum(v >= 10 for v in (p["pts"], p["reb"], p["ast"], p["stl"], p["blk"]))
    if tens >= 3:
        return ", notable: triple-double"
    if tens == 2:
        return ", notable: double-double"
    return ""


def facts(g: dict) -> dict:
    """The compact fact sheet Claude gets for one game."""
    top = sorted(g.get("players", []), key=lambda p: p["pts"] + p["reb"] + p["ast"], reverse=True)[:6]
    return {
        "game_id": g["id"],
        "away": f"{g['away_name']} ({he(g['away'])}), record {g['away_record']}",
        "home": f"{g['home_name']} ({he(g['home'])}), record {g['home_record']}",
        "final_score": f"{g['away']} {g['away_score']} - {g['home_score']} {g['home']}",
        "quarters_away": g["away_lines"],
        "quarters_home": g["home_lines"],
        "overtimes": max(0, g["periods"] - 4),
        "lead_changes": g["drama"]["lead_changes"],
        "biggest_lead_home": g["drama"]["max_home_lead"],
        "biggest_lead_away": g["drama"]["max_away_lead"],
        "last_minutes_scoring": g["drama"]["clutch_plays"],
        "top_players": [
            f"{p['name']} ({p['team']}): {p['pts']} pts, {p['reb']} reb, {p['ast']} ast, "
            f"FG {p['fg']}, 3PT {p['3pt']}{notable(p)}"
            for p in top
        ],
        "winner": g["home_name"] if g["home_score"] > g["away_score"] else g["away_name"],
        "margin": abs(g["home_score"] - g["away_score"]),
        "note": g.get("note", ""),
    }


def write_recaps(games: list[dict]) -> dict[str, str]:
    """{game_id: hebrew recap} for all finished games."""
    finished = [g for g in games if g["final"]]
    if not finished:
        return {}
    prompt = (
        "Write a recap for each of these games. Return one entry per game_id.\n\n"
        + json.dumps([facts(g) for g in finished], ensure_ascii=False, indent=1)
    )
    out = llm.ask_json(SYSTEM, prompt, SCHEMA)
    return {r["game_id"]: r["text"].strip() for r in out["recaps"]}
