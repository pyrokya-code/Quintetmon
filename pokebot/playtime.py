"""Time played: every trainer's total time in the game (the Activity, the apps), for their Profile, the developers'
player list and the time titles (titles.py, category "time").

While the game is on screen and the player did something in the last few minutes, the page sends a heartbeat every
minute (POST /api/played). Each one counts the time since the previous heartbeat of that player, at most BEAT_MAX
seconds: a page left open and forgotten stops counting, and two devices open at once count the time once, not twice.
The total lives in title_stats ("played", seconds), like the other title counters (point zero wipes it with them).
"""

from __future__ import annotations

import time

from pokebot.database import db

BEAT_MAX = 60            # seconds one heartbeat can add (the page sends one a minute)
_LAST = {}               # user id -> when their last heartbeat was counted


def beat(user_id, now=None):
    """Counts a heartbeat. Returns the seconds added."""
    from pokebot.titles import track
    now = time.time() if now is None else now
    last = _LAST.get(user_id)
    _LAST[user_id] = now
    add = BEAT_MAX if last is None else max(0.0, min(BEAT_MAX, now - last))
    if add >= 1:
        track(user_id, "played", int(add))
    return int(add) if add >= 1 else 0


def played(user_id):
    """Total seconds played."""
    with db() as conn:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'title_stats'").fetchone():
            return 0
        row = conn.execute("SELECT n FROM title_stats WHERE user_id = ? AND key = 'played'", (user_id,)).fetchone()
    return row["n"] if row else 0


def all_played():
    """{user id: seconds} for everyone who has played."""
    with db() as conn:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'title_stats'").fetchone():
            return {}
        return {r["user_id"]: r["n"] for r in conn.execute("SELECT user_id, n FROM title_stats WHERE key = 'played'")}


def hours_text(seconds):
    """12 h 05 min / 45 min (the same in English and Spanish)."""
    m = int(seconds) // 60
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"
