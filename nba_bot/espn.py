"""Data agent: pulls last night's games from ESPN's public JSON API and turns each one
into a flat dict of facts (score, drama metrics, top performers) that the rating and
recap agents work from. No API key needed."""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from urllib.parse import quote_plus

import requests

log = logging.getLogger(__name__)

BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def _get(url: str, **params) -> dict:
    r = requests.get(url, params=params, headers=HEADERS, timeout=20)
    r.raise_for_status()
    return r.json()


def _clock_seconds(text: str) -> float:
    """'5:32' -> 332, '2.0' -> 2."""
    try:
        if ":" in text:
            m, s = text.split(":")
            return int(m) * 60 + float(s)
        return float(text)
    except (ValueError, AttributeError):
        return 0.0


def _num(v) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def _record_pct(competitor: dict) -> float:
    for rec in competitor.get("records", []) or []:
        summary = rec.get("summary", "")
        if "-" in summary:
            w, l = summary.split("-")[:2]
            if _num(w) + _num(l):
                return _num(w) / (_num(w) + _num(l))
    return 0.5


def _players(summary: dict) -> list[dict]:
    """Every player who played, with the stats we care about."""
    out = []
    for team_block in summary.get("boxscore", {}).get("players", []):
        abbr = team_block["team"]["abbreviation"]
        for stat_group in team_block.get("statistics", []):
            labels = stat_group.get("labels", [])
            for a in stat_group.get("athletes", []):
                stats = a.get("stats") or []
                if not stats or a.get("didNotPlay"):
                    continue
                row = dict(zip(labels, stats))
                if _num(row.get("MIN")) == 0:
                    continue
                out.append({
                    "name": a["athlete"]["displayName"],
                    "team": abbr,
                    "min": _num(row.get("MIN")),
                    "pts": _num(row.get("PTS")),
                    "reb": _num(row.get("REB")),
                    "ast": _num(row.get("AST")),
                    "stl": _num(row.get("STL")),
                    "blk": _num(row.get("BLK")),
                    "fg": row.get("FG", ""),
                    "3pt": row.get("3PT", ""),
                })
    return out


def _drama(plays: list[dict], winprob: list[dict]) -> dict:
    """Metrics describing how the game *felt*, computed from play-by-play."""
    lead_changes = ties = 0
    prev_sign = 0
    max_home_lead = max_away_lead = 0
    late_plays = late_close = 0
    clutch_scores = []  # scoring plays in the last 2 minutes of Q4 / any OT

    for p in plays:
        if "homeScore" not in p:
            continue
        diff = p["homeScore"] - p["awayScore"]
        max_home_lead = max(max_home_lead, diff)
        max_away_lead = max(max_away_lead, -diff)
        sign = (diff > 0) - (diff < 0)
        if p.get("scoringPlay"):
            if sign == 0 and prev_sign != 0:
                ties += 1          # score got tied
            elif sign != 0 and prev_sign != 0 and sign != prev_sign:
                lead_changes += 1  # the other team took the lead
            if sign != 0:
                prev_sign = sign   # remember who led last
        period = p.get("period", {}).get("number", 0)
        secs = _clock_seconds(p.get("clock", {}).get("displayValue", "0"))
        if (period == 4 and secs <= 360) or period > 4:
            late_plays += 1
            if abs(diff) <= 5:
                late_close += 1
        if p.get("scoringPlay") and ((period == 4 and secs <= 120) or period > 4):
            clutch_scores.append(f"Q{period} {p['clock'].get('displayValue')} - {p.get('text', '')} "
                                 f"({p['awayScore']}-{p['homeScore']})")

    # Win-probability metrics. ESPN's line jitters on single possessions (free throws),
    # so we sample every 10th point before summing the swings.
    wp_by_play = {w.get("playId"): w.get("homeWinPercentage") for w in winprob
                  if w.get("homeWinPercentage") is not None}
    wp = list(wp_by_play.values())
    excitement = late_doubt = None
    if len(wp) > 30:
        sampled = wp[::10] + [wp[-1]]
        excitement = sum(abs(b - a) for a, b in zip(sampled, sampled[1:]))
        # How undecided was the game in crunch time? 1 = coin flip, 0 = already decided.
        late = [wp_by_play[p["id"]] for p in plays if p.get("id") in wp_by_play and (
            (p.get("period", {}).get("number", 0) == 4 and _clock_seconds(p["clock"].get("displayValue", "0")) <= 360)
            or p.get("period", {}).get("number", 0) > 4)]
        if late:
            late_doubt = sum(4 * x * (1 - x) for x in late) / len(late)

    return {
        "lead_changes": lead_changes,
        "ties": ties,
        "max_home_lead": max_home_lead,
        "max_away_lead": max_away_lead,
        "late_close_share": round(late_close / late_plays, 2) if late_plays else 0.0,
        "excitement": round(excitement, 2) if excitement is not None else None,
        "late_doubt": round(late_doubt, 2) if late_doubt is not None else None,
        "clutch_plays": clutch_scores[-12:],
    }


def _game(event: dict) -> dict:
    comp = event["competitions"][0]
    teams = {c["homeAway"]: c for c in comp["competitors"]}
    home, away = teams["home"], teams["away"]
    status = event["status"]["type"]
    g = {
        "id": event["id"],
        "home": home["team"]["abbreviation"],
        "away": away["team"]["abbreviation"],
        "home_name": home["team"]["displayName"],
        "away_name": away["team"]["displayName"],
        "home_score": _num(home.get("score")),
        "away_score": _num(away.get("score")),
        "home_record": (home.get("records") or [{}])[0].get("summary", ""),
        "away_record": (away.get("records") or [{}])[0].get("summary", ""),
        "home_pct": _record_pct(home),
        "away_pct": _record_pct(away),
        "home_lines": [_num(l.get("value")) for l in home.get("linescores", [])],
        "away_lines": [_num(l.get("value")) for l in away.get("linescores", [])],
        "final": bool(status.get("completed")),
        "status": status.get("shortDetail", ""),
        "start": event.get("date", ""),
        "note": " ".join(n.get("headline", "") for n in comp.get("notes", []) or []),
    }
    g["periods"] = max(len(g["home_lines"]), 4)
    return g


def _enrich(g: dict, day: date) -> dict:
    """Add box score + play-by-play metrics to a finished game."""
    try:
        s = _get(f"{BASE}/summary", event=g["id"])
    except requests.RequestException as e:
        log.warning("summary failed for %s: %s", g["id"], e)
        g.update(players=[], drama=_drama([], []), espn_video=None)
        return g
    g["players"] = _players(s)
    g["drama"] = _drama(s.get("plays", []), s.get("winprobability", []))
    video = next((v for v in s.get("videos", []) if "highlight" in v.get("headline", "").lower()), None)
    g["espn_video"] = (video or {}).get("links", {}).get("web", {}).get("href")
    return g


def highlights_link(g: dict, day: date) -> str:
    """YouTube search for the official highlights: works everywhere, unlike ESPN's geo-locked clips."""
    q = f"{g['away_name']} vs {g['home_name']} highlights {day.strftime('%B')} {day.day} {day.year}"
    return "https://www.youtube.com/results?search_query=" + quote_plus(q)


def all_players() -> dict[str, tuple[str, str]]:
    """{normalized name: (ESPN name, team)} for every player on a current NBA roster.
    Used to confirm that favorite players really exist (30 requests, only when favorites change)."""
    from .rating import norm
    from .teams import TEAMS_EN

    def roster(abbr: str) -> list[tuple[str, str]]:
        try:
            data = _get(f"{BASE}/teams/{abbr.lower()}/roster")
            return [(a["displayName"], abbr) for a in data.get("athletes", [])]
        except requests.RequestException as e:
            log.warning("roster %s failed: %s", abbr, e)
            return []

    with ThreadPoolExecutor(max_workers=6) as pool:
        rosters = pool.map(roster, TEAMS_EN)
    return {norm(name): (name, team) for r in rosters for name, team in r}


def fetch_night(day: date) -> list[dict]:
    """All games played on `day` (US date). Finished games come with full metrics."""
    data = _get(f"{BASE}/scoreboard", dates=day.strftime("%Y%m%d"))
    games = [_game(e) for e in data.get("events", [])]
    finished = [g for g in games if g["final"]]
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(lambda g: _enrich(g, day), finished))
    for g in games:
        g["highlights"] = highlights_link(g, day)
    return games
