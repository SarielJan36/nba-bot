"""Preferences agent: turns a free-text Hebrew/English message like
"אני אוהד של הלייקרס, ואוהב את יוקיץ' ודני אבדיה" into team codes and player names."""
from __future__ import annotations

from . import llm
from .teams import TEAMS_EN, TEAMS_HE

SYSTEM = """You map an NBA fan's free-text message (Hebrew or English, may have typos or nicknames) to structured favorites.
Teams: return ESPN abbreviations from the given list only.
Players: return each player's full official English name as ESPN writes it, without accents (e.g. "Nikola Jokic", "Deni Avdija", "Luka Doncic").
If a name is ambiguous or not a current NBA player, put it in `unclear` instead of guessing."""

SCHEMA = {
    "type": "object",
    "properties": {
        "teams": {"type": "array", "items": {"type": "string", "enum": sorted(TEAMS_EN)}},
        "players": {"type": "array", "items": {"type": "string"}},
        "unclear": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["teams", "players", "unclear"],
    "additionalProperties": False,
}


def parse_favorites(text: str) -> dict:
    teams = "\n".join(f"{abbr}: {TEAMS_EN[abbr]} / {TEAMS_HE[abbr]}" for abbr in sorted(TEAMS_EN))
    prompt = f"Team list:\n{teams}\n\nFan's message:\n{text}"
    out = llm.ask_json(SYSTEM, prompt, SCHEMA, max_tokens=4000)
    out["teams"] = sorted(set(out["teams"]))
    out["players"] = sorted(set(out["players"]))
    return out
