"""Fact-check agent: nothing reaches the user unless it matches the box score.

Two layers:
1. Claude (a separate call from the writer) compares every recap to the game's fact sheet
   and rewrites any sentence with a wrong number, wrong player/team, or an invented claim.
2. A plain-code check: every number in the final text must appear in the fact sheet.
   If one doesn't, the recap is replaced by a short summary built straight from the data.
"""
from __future__ import annotations

import json
import logging
import re

from . import llm
from .recap import facts
from .teams import he

log = logging.getLogger(__name__)

SYSTEM = """You are a strict fact-checker for Hebrew NBA game recaps.
For each recap you get the official fact sheet. Check every claim in the recap against it:
numbers (score, points, rebounds, assists, shooting, quarters, leads, times), who won, which team each player plays for,
labels like triple-double/double-double (allowed only if the fact sheet's `notable` says so),
and any claim not supported by the fact sheet (standings, streaks, "best in the league", injuries, history).
If everything is supported: errors = [] and corrected = the recap unchanged.
Otherwise list each problem in `errors` (short, in English) and put in `corrected` the recap in Hebrew with every
unsupported claim fixed or removed, keeping the same style and length. Never add new facts."""

SCHEMA = {
    "type": "object",
    "properties": {
        "checks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "game_id": {"type": "string"},
                    "errors": {"type": "array", "items": {"type": "string"}},
                    "corrected": {"type": "string"},
                },
                "required": ["game_id", "errors", "corrected"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["checks"],
    "additionalProperties": False,
}

_NUM = re.compile(r"\d+(?:\.\d+)?")


def allowed_numbers(sheet: dict) -> set[str]:
    """Every number in the fact sheet, plus its rounded form ("19.8" seconds may be written "20")."""
    nums = set()
    for n in _NUM.findall(json.dumps(sheet, ensure_ascii=False)):
        nums.add(n)
        nums.add(str(round(float(n))))
        nums.add(str(int(float(n))))
    nums.update(str(i) for i in range(6))  # small counts: "2 שלשות", "3 שניות", quarter numbers
    return nums


def unsupported_numbers(text: str, sheet: dict) -> list[str]:
    """Numbers that don't appear in the fact sheet, plus labels the sheet doesn't back up."""
    ok = allowed_numbers(sheet)
    bad = [n for n in _NUM.findall(text) if n not in ok]
    sheet_text = json.dumps(sheet)
    if "טריפל" in text and "triple-double" not in sheet_text:
        bad.append("triple-double")
    if "דאבל-דאבל" in text and "double-double" not in sheet_text and "triple-double" not in sheet_text:
        bad.append("double-double")
    if "הארכה" in text and sheet.get("overtimes", 0) == 0:
        bad.append("overtime")
    return bad


def safe_recap(g: dict) -> str:
    """Fallback written by code, so it can't be wrong."""
    home_won = g["home_score"] > g["away_score"]
    w, l = (g["home"], g["away"]) if home_won else (g["away"], g["home"])
    ws, ls = max(g["home_score"], g["away_score"]), min(g["home_score"], g["away_score"])
    ot = g["periods"] - 4
    text = f"{he(w)} ניצחה את {he(l)} {ws}:{ls}" + (" אחרי הארכה" if ot == 1 else f" אחרי {ot} הארכות" if ot > 1 else "") + "."
    players = sorted(g.get("players", []), key=lambda p: p["pts"], reverse=True)
    if players:
        p = players[0]
        text += f" הקלע המוביל: {p['name']} ({he(p['team'])}) עם {p['pts']} נקודות, {p['reb']} ריבאונדים ו-{p['ast']} אסיסטים."
    return text


def verify(games: list[dict], recaps: dict[str, str]) -> dict[str, str]:
    """Returns recaps that passed both checks (fixed where needed)."""
    by_id = {g["id"]: g for g in games if g["final"]}
    sheets = {gid: facts(g) for gid, g in by_id.items()}

    checked = dict(recaps)
    try:
        payload = [{"facts": sheets[gid], "recap": text} for gid, text in recaps.items() if gid in sheets]
        out = llm.ask_json(SYSTEM, "Check these recaps:\n\n" + json.dumps(payload, ensure_ascii=False, indent=1), SCHEMA)
        for c in out["checks"]:
            if c["game_id"] in checked and c["errors"]:
                log.warning("fact-check fixed %s: %s", c["game_id"], "; ".join(c["errors"]))
                checked[c["game_id"]] = c["corrected"].strip()
    except Exception:
        log.exception("fact-check agent failed; relying on the number check only")

    final = {}
    for gid, g in by_id.items():
        text = checked.get(gid, "")
        bad = unsupported_numbers(text, sheets[gid]) if text else ["missing"]
        if bad:
            log.warning("recap %s has unsupported numbers %s, using the safe version", gid, bad)
            final[gid] = safe_recap(g)
        else:
            final[gid] = text
    return final
