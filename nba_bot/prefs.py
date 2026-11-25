"""Preferences agent: turns a free-text Hebrew/English message like
"אני אוהד של הלייקרס, ואוהב את יוקיץ' ודני אבדיה" into team codes and player names."""
from __future__ import annotations

from . import espn, llm
from .rating import norm
from .teams import TEAMS_EN, TEAMS_HE

SYSTEM = """You map an NBA fan's free-text message (Hebrew or English, may have typos or nicknames) to structured favorites.
Teams: return ESPN abbreviations from the given list only.
Players: for each player return `name`, the full official English name as ESPN writes it without accents (e.g. "Nikola Jokic", "Deni Avdija", "Luka Doncic"),
and `he`, the name in Hebrew the way Israeli sports media writes it (e.g. "ניקולה יוקיץ'", "דני אבדיה", "לוקה דונצ'יץ'").
If a name is ambiguous or not a current NBA player, put it in `unclear` instead of guessing."""

SCHEMA = {
    "type": "object",
    "properties": {
        "teams": {"type": "array", "items": {"type": "string", "enum": sorted(TEAMS_EN)}},
        "players": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"name": {"type": "string"}, "he": {"type": "string"}},
                "required": ["name", "he"],
                "additionalProperties": False,
            },
        },
        "unclear": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["teams", "players", "unclear"],
    "additionalProperties": False,
}


def parse_favorites(text: str) -> dict:
    teams = "\n".join(f"{abbr}: {TEAMS_EN[abbr]} / {TEAMS_HE[abbr]}" for abbr in sorted(TEAMS_EN))
    prompt = f"Team list:\n{teams}\n\nFan's message:\n{text}"
    out = llm.ask_json(SYSTEM, prompt, SCHEMA)
    # Check every player against the real NBA rosters, so a guessed or misspelled name
    # is reported back to the user instead of silently never matching a box score.
    rosters = espn.all_players()
    unique, unclear = {}, list(out["unclear"])
    for p in out["players"]:
        hit = rosters.get(norm(p["name"]))
        if hit or not rosters:  # if ESPN is down, trust Claude rather than reject everyone
            unique[hit[0] if hit else p["name"]] = p["he"]
        else:
            unclear.append(p["he"] or p["name"])
    return {
        "teams": sorted(set(out["teams"])),
        "players": list(unique),               # English (ESPN spelling), for matching box scores
        "players_he": list(unique.values()),   # Hebrew, for showing to the user
        "unclear": unclear,
    }
