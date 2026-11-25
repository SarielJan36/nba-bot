"""Rating agent: scores each finished game for "how worth watching was it" (0-10),
then adds a personal bonus for the user's favorite teams and players.

Deterministic on purpose: no LLM sees the result before the user does, so nothing can
leak a spoiler into the morning message, and it costs nothing."""
from __future__ import annotations

import unicodedata


def norm(name: str) -> str:
    """'Nikola Jokić' -> 'nikola jokic' so favorites match ESPN's spelling."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return " ".join(s.lower().replace(".", "").split())


def _star_points(players: list[dict]) -> tuple[float, bool]:
    """Bonus for big individual nights. Returns (points, had_special_performance)."""
    best = 0.0
    for p in players:
        b = 0.0
        if p["pts"] >= 50:
            b += 10
        elif p["pts"] >= 40:
            b += 6
        elif p["pts"] >= 35:
            b += 3
        doubles = sum(v >= 10 for v in (p["pts"], p["reb"], p["ast"], p["stl"], p["blk"]))
        if doubles >= 3:
            b += 5
        if p["reb"] >= 20 or p["ast"] >= 15 or p["blk"] >= 7:
            b += 3
        best = max(best, b)
    return min(best, 12.0), best >= 5


def base_score(g: dict) -> dict:
    """Watchability on a 0-100 scale plus spoiler-safe tags."""
    d = g["drama"]
    margin = abs(g["home_score"] - g["away_score"])
    overtimes = max(0, g["periods"] - 4)

    # Weights were calibrated on 56 real games (17-24 Nov 2026).
    # 1. Crunch time: how undecided was the game in the last 6 minutes (the best single signal).
    doubt = d.get("late_doubt")
    late = (doubt if doubt is not None else d["late_close_share"] * 0.8) * 30

    # 2. Win-probability swings over the whole game. Blowouts ~0.5-1.5, wild games ~4-5.
    if d.get("excitement") is not None:
        swings = min(max(d["excitement"] - 1.0, 0.0) / 3.5, 1.0) * 15
    else:
        swings = min(d["lead_changes"] / 18.0, 1.0) * 15

    # 3. How close the final score was, plus overtime.
    closeness = max(0.0, 15 - 1.7 * (margin - 1))
    closeness += 10 * min(overtimes, 1) + 4 * max(0, overtimes - 1)

    # 4. Back-and-forth.
    back_forth = min((d["lead_changes"] + d["ties"] / 2) / 18.0, 1.0) * 7

    # 5. Comeback: the loser once led by a lot (or the winner trailed a lot).
    home_won = g["home_score"] > g["away_score"]
    deficit_overcome = d["max_away_lead"] if home_won else d["max_home_lead"]
    comeback = min(deficit_overcome / 18.0, 1.0) * 8

    # 6. Individual brilliance.
    stars, special = _star_points(g.get("players", []))

    # 7. Quality of the teams (two good teams > two tanking teams).
    quality = (g["home_pct"] + g["away_pct"]) / 2 * 8

    # A truly great game sums to ~80 raw, so stretch to use the full 0-10 range.
    total = (swings + closeness + late + back_forth + comeback + stars + quality) * 1.2
    total = max(0.0, min(total, 100.0))

    # Tags must not tell you *how* the game unfolds: no "comeback" tag (if you see a team
    # down 30 you'd know it comes back). A comeback still raises the score above.
    tags = []
    tense = doubt >= 0.6 if doubt is not None else d["late_close_share"] >= 0.7
    if tense or overtimes:
        tags.append("🔥 סיום מותח")
    if d["lead_changes"] >= 12:
        tags.append("↔️ הרבה חילופי יתרון")
    if special:
        tags.append("⭐ תצוגה אישית מיוחדת")
    if margin >= 15 and (doubt if doubt is not None else d["late_close_share"]) < 0.05:
        tags.append("😴 הוכרע מוקדם")

    return {"score100": round(total, 1), "tags": tags}


def personal_bonus(g: dict, fav_teams: list[str], fav_players: list[str]) -> tuple[float, list[str]]:
    """Extra points (0-100 scale) and the names of favorites who were in this game."""
    hits = []
    bonus = 0.0
    for t in (g["home"], g["away"]):
        if t in fav_teams:
            bonus += 15
            hits.append(t)
    wanted = {norm(p) for p in fav_players}
    for p in g.get("players", []):
        if norm(p["name"]) in wanted:
            bonus += 10
            hits.append(p["name"])
    return min(bonus, 25.0), hits


def rank(games: list[dict], fav_teams: list[str], fav_players: list[str]) -> list[dict]:
    """Finished games sorted best-first, each with a 0-10 `rating`."""
    ranked = []
    for g in games:
        if not g["final"]:
            continue
        b = base_score(g)
        bonus, hits = personal_bonus(g, fav_teams, fav_players)
        score100 = min(b["score100"] + bonus, 100.0)
        ranked.append({
            **g,
            "rating": round(score100 / 10, 1),
            "base_rating": round(b["score100"] / 10, 1),
            "tags": b["tags"],
            "favorites_hit": hits,
        })
    ranked.sort(key=lambda x: x["rating"], reverse=True)
    return ranked


def verdict(rating: float) -> str:
    if rating >= 8:
        return "חובה לצפות"
    if rating >= 6.5:
        return "שווה צפייה"
    if rating >= 4.5:
        return "מספיק תקציר"
    return "אפשר לדלג"
