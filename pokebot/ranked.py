"""Ranked battles: Elo, tiers, monthly seasons, team rules and the global matchmaking queue (shared by every server).

  * Everyone starts a season at their soft-reset rating (1000 for newcomers). Elo with K = 40 for a player's first
    PLACEMENT_GAMES games of the season, 24 after; a draw counts half. Ratings never go below RATING_FLOOR.
  * Tiers are named after Poke Balls (universal names): Poke Ball < 1100 <= Great Ball < 1300 <= Ultra Ball < 1500 <= Master Ball.
  * Seasons are calendar months (UTC). When a new month starts, the final standings are archived in ranked_history and every
    rating moves halfway back to 1000 (1400 -> 1200); wins / losses start again.
  * Ranked battles are fought at level 100 (copies of the party: stored Pokemon never change), species clause (no two
    Pokemon of the same species), no coins: the reward is the rating.
  * The queue pairs players whose ratings are close, widening the window the longer they wait, and never pairs the same two
    trainers twice within REMATCH_COOLDOWN (15 minutes), from point zero on (schedule.RESET_AT; off before it).
The battle view lives in views/ranked_battle.py, the commands in cmds/ranked.py.
"""

from __future__ import annotations

import datetime
import time

from pokebot.schedule import RESET_AT
from pokebot.database import db

START_RATING = 1000
RATING_FLOOR = 100
PLACEMENT_GAMES = 10
K_PLACEMENT, K_NORMAL = 40, 24
RANKED_LEVEL = 100

TIERS = ((1500, "Master Ball"), (1300, "Ultra Ball"), (1100, "Great Ball"), (0, "Poke Ball"))

QUEUE_TIMEOUT = 600                 # seconds in the queue before giving up
# Anti-farming: the same two trainers are not paired again for this many seconds. OFF (0) while ranked is being tested;
# set it back to 900 (15 minutes) before the official first season (see ROADMAP.md).
REMATCH_COOLDOWN = 900           # the same two trainers aren't paired again for 15 minutes...
ANTI_FARM_FROM = RESET_AT        # ...from point zero on (off while testing before it)


def rematch_cooldown(now=None):
    now = time.time() if now is None else now
    return REMATCH_COOLDOWN if now >= ANTI_FARM_FROM else 0
BASE_WINDOW, WINDOW_STEP, WINDOW_EVERY, MAX_WINDOW = 100, 50, 15, 600   # rating gap allowed: +50 every 15 s waited

# the ranked, ranked_history, ranked_matches and ranked_meta tables are created by database.init_db


# ---------------------------------------------------------------------------------------------- rating maths
def tier_of(rating):
    return next(name for floor, name in TIERS if rating >= floor)


def expected_score(rating, other):
    return 1 / (1 + 10 ** ((other - rating) / 400))


def k_factor(games_played):
    return K_PLACEMENT if games_played < PLACEMENT_GAMES else K_NORMAL


def rating_delta(rating, other, score, games_played):
    """Points won (or lost, negative) for `score` (1 win, 0.5 draw, 0 loss) against a trainer rated `other`."""
    return round(k_factor(games_played) * (score - expected_score(rating, other)))


# ---------------------------------------------------------------------------------------------- seasons
def season_of(now=None):
    moment = datetime.datetime.fromtimestamp(now if now is not None else time.time(), datetime.timezone.utc)
    return moment.strftime("%Y-%m")


def _meta(conn, key, default=None):
    row = conn.execute("SELECT value FROM ranked_meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def ensure_season(now=None):
    """Starts the new season when the month changed: archives the final standings and soft-resets every rating.
    Returns the current season ("2026-11"). Cheap to call before anything ranked."""
    current = season_of(now)
    with db() as conn:
        stored = _meta(conn, "season")
        if stored is not None and current <= stored:           # same month (or a clock that went back): nothing to do
            return stored
        if stored is not None:
            standings = conn.execute("SELECT * FROM ranked WHERE wins + losses + draws > 0 "
                                     "ORDER BY rating DESC, wins DESC, user_id").fetchall()
            for position, r in enumerate(standings, start=1):
                conn.execute("INSERT OR REPLACE INTO ranked_history (season, user_id, position, rating, wins, losses, draws, peak) "
                             "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                             (stored, r["user_id"], position, r["rating"], r["wins"], r["losses"], r["draws"], r["peak"]))
            for r in conn.execute("SELECT user_id, rating FROM ranked").fetchall():
                soft = round(START_RATING + (r["rating"] - START_RATING) / 2)
                conn.execute("UPDATE ranked SET rating = ?, peak = ?, wins = 0, losses = 0, draws = 0 WHERE user_id = ?",
                             (soft, soft, r["user_id"]))
        conn.execute("INSERT OR REPLACE INTO ranked_meta (key, value) VALUES ('season', ?)", (current,))
    return current


# ---------------------------------------------------------------------------------------------- ratings
def get_rating(user_id):
    """The trainer's ranked row (created at START_RATING the first time)."""
    ensure_season()
    with db() as conn:
        row = conn.execute("SELECT * FROM ranked WHERE user_id = ?", (user_id,)).fetchone()
        if row is None:
            conn.execute("INSERT INTO ranked (user_id, rating, peak) VALUES (?, ?, ?)", (user_id, START_RATING, START_RATING))
            row = conn.execute("SELECT * FROM ranked WHERE user_id = ?", (user_id,)).fetchone()
    return row


def games_of(row):
    return row["wins"] + row["losses"] + row["draws"]


def record_result(user_a, user_b, winner_id):
    """Applies a finished ranked battle (winner_id None = draw). Returns {user_id: (old, new)}."""
    season = ensure_season()
    a, b = get_rating(user_a), get_rating(user_b)
    score_a = 0.5 if winner_id is None else (1.0 if winner_id == user_a else 0.0)
    da = rating_delta(a["rating"], b["rating"], score_a, games_of(a))
    db_ = rating_delta(b["rating"], a["rating"], 1 - score_a, games_of(b))
    out = {}
    now = int(time.time())
    with db() as conn:
        for row, delta, score in ((a, da, score_a), (b, db_, 1 - score_a)):
            new = max(RATING_FLOOR, row["rating"] + delta)
            column = "wins" if score == 1 else "losses" if score == 0 else "draws"
            conn.execute(f"UPDATE ranked SET rating = ?, peak = MAX(peak, ?), {column} = {column} + 1, last_played = ? "
                         "WHERE user_id = ?", (new, new, now, row["user_id"]))
            out[row["user_id"]] = (row["rating"], new)
        conn.execute("INSERT INTO ranked_matches (season, user_a, user_b, winner, rating_a, rating_b, delta_a, delta_b, ended_at) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                     (season, user_a, user_b, winner_id, a["rating"], b["rating"],
                      out[user_a][1] - a["rating"], out[user_b][1] - b["rating"], now))
    if winner_id is not None and winner_id > 0:                    # (a ranked bot's win counts for nothing here)
        from pokebot.titles import track
        from pokebot.breeding import battle_tick
        track(winner_id, "ranked_win")
        battle_tick(winner_id, ranked=True)                       # eggs: a ranked win counts triple
    return out


def leaderboard(limit=10):
    """This season's top trainers (only those who played), best first, with their trainer name."""
    ensure_season()
    with db() as conn:
        rows = conn.execute("SELECT r.*, COALESCE(t.name, '?') AS name FROM ranked r LEFT JOIN trainers t ON t.user_id = r.user_id "
                            "WHERE r.wins + r.losses + r.draws > 0 ORDER BY r.rating DESC, r.wins DESC, r.user_id "
                            "LIMIT ?", (limit,)).fetchall()
    from pokebot.ranked_bots import bot_of                # ranked bots are on the ladder under their usernames
    out = []
    for r in rows:
        d = dict(r)
        if d["user_id"] < 0 and bot_of(d["user_id"]):
            d["name"] = bot_of(d["user_id"])["bot"]
        out.append(d)
    return out


def position_of(user_id):
    """1-based position this season, or None if the trainer has not played yet."""
    row = get_rating(user_id)
    if not games_of(row):
        return None
    with db() as conn:
        better = conn.execute("SELECT COUNT(*) AS n FROM ranked WHERE wins + losses + draws > 0 AND "
                              "(rating > ? OR (rating = ? AND (wins > ? OR (wins = ? AND user_id < ?))))",
                              (row["rating"], row["rating"], row["wins"], row["wins"], user_id)).fetchone()["n"]
    return better + 1


def recently_matched(user_a, user_b, now=None):
    now = now if now is not None else time.time()
    cooldown = rematch_cooldown(now)
    if cooldown <= 0:                          # anti-farming switched off (before point zero)
        return False
    with db() as conn:
        row = conn.execute("SELECT 1 FROM ranked_matches WHERE ended_at >= ? AND "
                           "((user_a = ? AND user_b = ?) OR (user_a = ? AND user_b = ?)) LIMIT 1",
                           (int(now - cooldown), user_a, user_b, user_b, user_a)).fetchone()
    return row is not None


# ---------------------------------------------------------------------------------------------- team rules
def party_problem(rows):
    """Why this party (pokedex rows of slots 1-6) can't play ranked, or None. Species clause: no repeated species."""
    if not rows:
        return "Your party is empty."
    from pokebot.api import normalize_name
    seen = {}
    for r in rows:
        species = normalize_name(r["pokemon_name"])
        if species in seen:
            return f"Species clause: only one of each species in ranked (**{r['pokemon_name']}** is in your party twice)."
        seen[species] = True
    return None


def level_for_ranked(party):
    """Ranked is fought at level 100: the battle copies get level-100 stats (the stored Pokemon never change)."""
    from pokebot.engine.stats import apply_stats
    for p in party:
        p["level"] = RANKED_LEVEL
        apply_stats(p, heal_to_full=True)
    return party


# ---------------------------------------------------------------------------------------------- matchmaking
def search_window(waited):
    return min(MAX_WINDOW, BASE_WINDOW + WINDOW_STEP * int(waited // WINDOW_EVERY))


def find_pairs(entries, now=None, rematch=recently_matched):
    """Pairs queue entries ({"user_id", "rating", "joined"}): longest-waiting first, each with the closest rating inside
    both trainers' windows. Returns [(entry_a, entry_b), ...]; entries not paired stay in the queue."""
    now = now if now is not None else time.time()
    waiting = sorted(entries, key=lambda e: e["joined"])
    taken, pairs = set(), []
    for e in waiting:
        if e["user_id"] in taken:
            continue
        window = search_window(now - e["joined"])
        best = None
        for other in waiting:
            if other is e or other["user_id"] in taken:
                continue
            gap = abs(other["rating"] - e["rating"])
            if gap > window or gap > search_window(now - other["joined"]):
                continue
            if rematch(e["user_id"], other["user_id"], now):
                continue
            if best is None or gap < abs(best["rating"] - e["rating"]):
                best = other
        if best is not None:
            taken.update((e["user_id"], best["user_id"]))
            pairs.append((e, best))
    return pairs
