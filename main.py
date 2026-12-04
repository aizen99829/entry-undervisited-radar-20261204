#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one JSON snapshot of Roblox game records from stdin and writes a
ranked shortlist of game ids to stdout, one per line.

Only games below 25,000 total visits may appear in the output. The score
rewards a STEADY rising trend -- not a single spike -- combining daily
growth, consistency, favorites per visit, session length, and age.
Games with no clear upward signal are left out entirely: a short honest
shortlist beats a long guessy one, especially in weeks where nothing
breaks out.

Input: JSON on stdin -- either a list of game records, or an object with
a list under "games" / "snapshot" / "records" / "data".
Output: ranked game ids, one per line, to stdout. Exit code is always 0.
"""

import json
import math
import sys

MAX_VISITS = 25000
MAX_PICKS = 10

# Field-name variants the snapshot may use (kept tolerant on purpose).
ID_KEYS = ("id", "game_id", "gameId", "gameID", "place_id", "placeId")
VISITS_KEYS = ("total_visits", "totalVisits", "visits", "total_visits_count")
FAVORITES_KEYS = ("favorites", "favourites", "favorite_count", "favorites_count")
SESSION_KEYS = ("avg_session_length", "average_session_length",
                "avgSessionLength", "session_length", "avg_session_seconds")
AGE_KEYS = ("days_since_release", "daysSinceRelease", "age_days",
            "days_old", "age")
DAILY_KEYS = ("daily_visits", "dailyVisits", "visits_14d", "history",
              "daily_visits_14d", "visits_by_day", "daily")


def _first(d, keys, default=None):
    """Return the first present, non-None value among the key variants."""
    for key in keys:
        value = d.get(key)
        if value is not None:
            return value
    return default


def _num(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def load_snapshot(raw):
    """Parse stdin JSON into a list of game records (or [] on bad input)."""
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return []
    if isinstance(data, list):
        return [g for g in data if isinstance(g, dict)]
    if isinstance(data, dict):
        for key in ("games", "snapshot", "records", "data", "items"):
            value = data.get(key)
            if isinstance(value, list):
                return [g for g in value if isinstance(g, dict)]
    return []


def normalize(game):
    """Extract the fields we score from one record, tolerating variants."""
    daily = _first(game, DAILY_KEYS, []) or []
    if isinstance(daily, dict):
        daily = list(daily.values())
    daily = [_num(v) for v in daily if v is not None]
    return {
        "id": _first(game, ID_KEYS),
        "visits": _num(_first(game, VISITS_KEYS, 0)),
        "favorites": _num(_first(game, FAVORITES_KEYS, 0)),
        "session": _num(_first(game, SESSION_KEYS, 0)),
        "age_days": _num(_first(game, AGE_KEYS, 0)),
        "daily": daily,
    }


def trend_stats(daily):
    """Summarise a 14-day (or shorter) daily-visits series.

    Returns (growth, slope_norm, spike_ratio):
      growth     -- mean of the last 7 days / mean of the first 7 days
                    (falls back to last-half vs first-half on short series)
      slope_norm -- linear-regression slope per day, divided by the mean
      spike_ratio-- single biggest day / mean (high = one-off spike)
    """
    series = [max(0.0, v) for v in daily]
    if not series:
        return 1.0, 0.0, 1.0
    n = len(series)
    mean = sum(series) / n
    if mean <= 0:
        return 1.0, 0.0, 1.0
    half = max(1, n // 2)
    early = sum(series[:half]) / half
    late = sum(series[half:]) / max(1, n - half)
    growth = late / early if early > 0 else (2.0 if late > 0 else 1.0)
    # Ordinary least squares slope over the day index.
    mean_x = (n - 1) / 2.0
    num = sum((i - mean_x) * (v - mean) for i, v in enumerate(series))
    den = sum((i - mean_x) ** 2 for i in range(n))
    slope = num / den if den else 0.0
    slope_norm = slope / mean
    spike_ratio = max(series) / mean
    return growth, slope_norm, spike_ratio


def score_game(g):
    """Score one normalised game; return None when it has no clear signal.

    The score is a weighted blend of steady-trend signals. A single spike
    is punished hard: a game carried by one day cannot be a breakout.
    """
    daily = g["daily"]
    growth, slope_norm, spike = trend_stats(daily)

    # No usable history at all: we cannot tell a trend from noise.
    if not daily or sum(daily) <= 0:
        return None
    # Flat or falling games are not breakouts, however liked they are.
    if growth <= 1.05 and slope_norm <= 0.0:
        return None
    # A single-day spike is not a trend: exclude it outright.
    if spike >= 4.0 and growth < 1.5:
        return None

    # --- signal components, each roughly 0..1 (higher = more promising) ---
    # Steady growth: recent week vs earlier week, capped so a freak week
    # cannot dominate the score.
    growth_c = min(max(growth - 1.0, 0.0), 1.5) / 1.5
    # Slope: per-day rise relative to the mean, capped the same way.
    slope_c = min(max(slope_norm, 0.0), 0.15) / 0.15
    # Consistency: a low spike ratio means the rise is spread across days.
    consist_c = 1.0 - min(max(spike - 1.0, 0.0), 2.0) / 2.0
    # Engagement: favorites per visit, log-compressed (0.02 is already good).
    fav_rate = g["favorites"] / g["visits"] if g["visits"] > 0 else 0.0
    fav_c = min(math.log1p(fav_rate / 0.02), 1.0)
    # Session length: longer sessions mean players stick around.
    session_c = min(math.log1p(g["session"] / 300.0), 1.0)
    # Age: a young game growing fast is more promising than an old one
    # creeping along; the factor is mild so old games are not excluded.
    age_c = 1.0 / (1.0 + max(g["age_days"], 0.0) / 180.0)

    score = (0.30 * growth_c + 0.25 * slope_c + 0.20 * consist_c
             + 0.10 * fav_c + 0.10 * session_c + 0.05 * age_c)

    # Clear-signal gate: a pick must show real growth AND be consistent.
    if growth < 1.15 or slope_norm <= 0.01 or consist_c < 0.35:
        return None
    if score < 0.35:
        return None
    return score


def main():
    try:
        raw = sys.stdin.read()
    except Exception:
        raw = ""
    games = load_snapshot(raw)

    ranked = []
    for game in games:
        g = normalize(game)
        if g["id"] is None:
            continue
        # Hard rule: only games below 25,000 total visits may be picked.
        if g["visits"] >= MAX_VISITS:
            continue
        score = score_game(g)
        if score is None:
            continue
        ranked.append((score, str(g["id"])))

    ranked.sort(key=lambda item: (-item[0], item[1]))
    for _, game_id in ranked[:MAX_PICKS]:
        print(game_id)
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
