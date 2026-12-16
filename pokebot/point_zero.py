"""Point zero: the bot's official start (schedule.RESET_AT, Monday 2026-12-07 00:00 Argentina time).

At that moment every trainer's game progress is wiped, once: Pokemon, items, coins, badges, Pokedex, ranked, missions,
streaks, raids, the battle pass, the market... Kept: friends (and friend requests), settings (language, sprites, sound,
alerts) and the servers each player was seen in. Everyone registers and picks a starter again.

Before touching anything the whole database is saved next to it as BACKUP_NAME. The mark lives in market_meta (kept),
so it runs once. The Activity shows a countdown until then (pending()). watch() wipes on time while the bot is running
and restarts it (battles, raid groups and the like live in memory); a bot that was off at that moment wipes on its next
start (run_if_due, called from app.py).
"""

from __future__ import annotations

import asyncio
import os
import re
import time

from pokebot.config import LOGGER, MAX_POKEDEX_ID
from pokebot.database import db
from pokebot.schedule import RESET_AT

MARK = "point_zero_2026_12_07"
BACKUP_NAME = "before_point_zero.db.gz"

# every table with game progress (the rest - friends, user_settings, user_lang, alerts, player_guilds, api_cache,
# legend_channels, market_meta, ranked_meta, boss_spawns / boss_meta - is kept)
WIPED = ("pokedex", "trainers", "items", "legend_spawns", "open_battles", "ranked", "ranked_history", "ranked_matches",
         "vote_claims", "boss_attempts", "gym_badges", "gym_rematches", "daily_claims", "loot_pity", "market_listings",
         "market_sales", "market_pokemon", "market_requests", "raid_windows", "raid_runs", "missions", "lottery_tickets", "lottery_draws",
         "elite_runs", "dex_entries", "saved_teams", "pass_progress", "pass_missions", "cosmetics", "eggs",
         "title_stats", "casino", "casino_hands", "casino_poker", "push_inbox", "shiny_chains", "raid_groups", "chat_global", "chat_bridge", "feed")
PLAYER_SETTINGS_WIPED = ("assistant_day",)          # (a per-day counter, not a setting)


# the beta's final standings, saved by the wipe before it deletes anything (hall_of_fame is kept forever)
HALL_SEASON = "beta"
HALL_SIZE = 10
HALL_BOARDS = {     # board -> the query giving (user_id, value), best first (bots are left out; developers count too)
    "ranked": "SELECT r.user_id, r.rating AS value FROM ranked r WHERE r.wins + r.losses + r.draws > 0 "
              "ORDER BY r.rating DESC, r.wins DESC",
    # species caught in the Pokedex (released / traded ones still count), plus the ones owned not synced there yet;
    # a database without dex_entries (from before it) counts the species owned
    "dex": (f"SELECT user_id, COUNT(*) AS value FROM (SELECT user_id, pokemon_id FROM dex_entries WHERE caught = 1 "
            f"AND pokemon_id BETWEEN 1 AND {MAX_POKEDEX_ID} UNION SELECT user_id, pokemon_id FROM pokedex "
            f"WHERE pokemon_id BETWEEN 1 AND {MAX_POKEDEX_ID}) GROUP BY user_id ORDER BY value DESC",
            "SELECT user_id, COUNT(DISTINCT pokemon_id) AS value FROM pokedex GROUP BY user_id ORDER BY value DESC"),
    "coins": "SELECT user_id, coins AS value FROM trainers WHERE coins > 0 ORDER BY coins DESC",
    "pass": "SELECT user_id, MAX(xp) AS value FROM pass_progress GROUP BY user_id HAVING value > 0 ORDER BY value DESC",
}


def _hall_table(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS hall_of_fame (season TEXT NOT NULL, board TEXT NOT NULL, place INTEGER NOT NULL, "
                 "user_id INTEGER NOT NULL, name TEXT NOT NULL, value INTEGER NOT NULL, PRIMARY KEY (season, board, place))")


def standings(conn, size=HALL_SIZE):
    """{board: [{place, user_id, name, value}]}: the top `size` of every board in this database, developers included
    (only bots and unregistered ids are left out)."""
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    names = {r["user_id"]: r["name"] for r in conn.execute("SELECT user_id, name FROM trainers")}
    out = {}
    for board, queries in HALL_BOARDS.items():
        # the first query whose tables this database has
        query = next((q for q in (queries if isinstance(queries, tuple) else (queries,))
                      if set(re.findall(r"FROM (\w+)", q)) <= tables), None)
        if query is None:
            continue
        rows = []
        for row in conn.execute(query).fetchall():
            uid, value = row["user_id"], row["value"]
            if uid is None or uid <= 0 or uid not in names:
                continue
            rows.append({"place": len(rows) + 1, "user_id": uid, "name": names[uid] or "?", "value": int(value)})
            if len(rows) >= size:
                break
        if rows:
            out[board] = rows
    return out


def save_hall(conn, season=HALL_SEASON, source=None):
    """Stores a season's final top HALL_SIZE of every board (read from `source`, a database connection, or `conn`), with
    the trainers' names as they were. Returns how many rows were saved."""
    _hall_table(conn)
    conn.execute("DELETE FROM hall_of_fame WHERE season = ?", (season,))
    saved = 0
    for board, rows in standings(source or conn).items():
        for r in rows:
            conn.execute("INSERT INTO hall_of_fame VALUES (?, ?, ?, ?, ?, ?)", (season, board, r["place"], r["user_id"], r["name"], r["value"]))
            saved += 1
    return saved


HALL_DEVS_MARK = "hall_beta_devs"


def rebuild_beta_hall():
    """(Once) The beta's Hall of Fame was first saved without the developers: it is saved again, with them, from the copy
    of the database point zero kept (BACKUP_NAME). Returns the rows saved, or None (no copy, or already done)."""
    import gzip
    import sqlite3
    import tempfile
    from pokebot.backup import _db_dir
    path = os.path.join(_db_dir(), BACKUP_NAME)
    with db() as conn:
        if not done() or conn.execute("SELECT 1 FROM market_meta WHERE key = ?", (HALL_DEVS_MARK,)).fetchone():
            return None
    if not os.path.exists(path):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "beta.db")
        with gzip.open(path, "rb") as src, open(copy, "wb") as dst:
            dst.write(src.read())
        old = sqlite3.connect(copy)
        old.row_factory = sqlite3.Row
        try:
            with db() as conn:
                saved = save_hall(conn, HALL_SEASON, source=old)
                conn.execute("INSERT OR REPLACE INTO market_meta (key, value) VALUES (?, 1)", (HALL_DEVS_MARK,))
        finally:
            old.close()
    LOGGER.info("Hall of Fame (beta) saved again with the developers: %d rows", saved)
    return saved


def seasons():
    """The past seasons in the Hall of Fame, newest first."""
    with db() as conn:
        _hall_table(conn)
        rows = conn.execute("SELECT season, MIN(rowid) AS n FROM hall_of_fame GROUP BY season ORDER BY n DESC").fetchall()
    return [r["season"] for r in rows]


def current_hall():
    """This season's live standings (the same boards, developers included)."""
    with db() as conn:
        return standings(conn)


def hall(season=HALL_SEASON):
    """{board: [{place, user_id, name, value}]} of a past season (empty before point zero)."""
    with db() as conn:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'hall_of_fame'").fetchone():
            return {}
        rows = conn.execute("SELECT board, place, user_id, name, value FROM hall_of_fame WHERE season = ? ORDER BY board, place",
                            (season,)).fetchall()
    out = {}
    for r in rows:
        out.setdefault(r["board"], []).append({"place": r["place"], "user_id": r["user_id"], "name": r["name"], "value": r["value"]})
    return {b: out[b] for b in HALL_BOARDS if b in out}


# beta testers (the kept Beta Tester title) get a small head start when they register again after point zero, once
BETA_GIFT = {"coins": 25_000, "quintetos": 30, "ultra-ball": 10}


def beta_gift(conn, user_id):
    """Pays the gift inside the register write. Returns it, or None (not a beta tester, before point zero, or paid)."""
    if not conn.execute("SELECT 1 FROM market_meta WHERE key = ?", (MARK,)).fetchone():
        return None
    if not conn.execute("SELECT 1 FROM cosmetics WHERE user_id = ? AND key = 'title:beta'", (user_id,)).fetchone():
        return None
    if conn.execute("INSERT OR IGNORE INTO user_settings (user_id, key, value) VALUES (?, 'beta_gift', '1')",
                    (user_id,)).rowcount == 0:
        return None                                      # paid already (user_settings outlives a trainer row)
    from pokebot.items import add_item
    from pokebot.quintetos import add
    conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (BETA_GIFT["coins"], user_id))
    add(conn, user_id, BETA_GIFT["quintetos"])
    add_item(conn, user_id, "ultra-ball", BETA_GIFT["ultra-ball"])
    return BETA_GIFT


def done():
    with db() as conn:
        return bool(conn.execute("SELECT 1 FROM market_meta WHERE key = ?", (MARK,)).fetchone())


def pending(now=None):
    """RESET_AT while point zero hasn't happened yet (the Activity's countdown), else None."""
    now = time.time() if now is None else now
    return RESET_AT if now < RESET_AT and not done() else None


def wipe(now=None):
    """Backs up, then wipes. Returns a summary, or None when it already ran, isn't due yet or the backup failed."""
    now = time.time() if now is None else now
    if now < RESET_AT or done():
        return None
    try:
        from pokebot.backup import _db_dir, make_backup
        data, _ = make_backup()
        with open(os.path.join(_db_dir(), BACKUP_NAME), "wb") as f:
            f.write(data)
    except Exception as e:
        LOGGER.error("Point zero: the backup failed, nothing was wiped", exc_info=e)
        return None
    from pokebot.market import POOL_KEY
    from pokebot.titles import KEPT_AT_RESET, grant_beta
    grant_beta(now=RESET_AT - 1)                  # everyone registered before point zero: Beta Tester, kept
    summary = {}
    with db() as conn:
        try:
            summary["hall_of_fame"] = save_hall(conn)        # the beta's final standings, before anything goes
            conn.execute("INSERT OR REPLACE INTO market_meta (key, value) VALUES (?, 1)", (HALL_DEVS_MARK,))   # (devs in)
        except Exception as e:                               # (never a reason not to wipe)
            LOGGER.error("Point zero: the hall of fame failed", exc_info=e)
        existing = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        for table in WIPED:
            if table == "cosmetics" and table in existing:      # the Beta Tester title stays
                summary[table] = conn.execute(f"DELETE FROM cosmetics WHERE key NOT IN ({','.join('?' * len(KEPT_AT_RESET))})",
                                              KEPT_AT_RESET).rowcount
            elif table in existing:
                summary[table] = conn.execute(f"DELETE FROM {table}").rowcount
        marks = ",".join("?" * len(PLAYER_SETTINGS_WIPED))
        conn.execute(f"DELETE FROM user_settings WHERE key IN ({marks})", PLAYER_SETTINGS_WIPED)
        # the title shown: a wiped one becomes Beta Tester for whoever has it; anyone else shows none, so the first title
        # earned after point zero goes on by itself (titles.give)
        conn.execute("UPDATE user_settings SET value = 'beta' WHERE key = 'title' AND value != 'beta' "
                     "AND user_id IN (SELECT user_id FROM cosmetics WHERE key = 'title:beta')")
        conn.execute("DELETE FROM user_settings WHERE key = 'title' AND value != 'beta'")
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, 0) ON CONFLICT(key) DO UPDATE SET value = 0", (POOL_KEY,))
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, 1)", (MARK,))
    LOGGER.info("Point zero: everything wiped (backup: %s): %s", BACKUP_NAME, summary)
    return summary


def run_if_due():
    """At startup: a bot that was off at point zero wipes now."""
    return wipe()


async def watch():
    """While the bot runs: waits for point zero, wipes and restarts (memory state goes with it)."""
    while not done():
        left = RESET_AT - time.time()
        if left > 0:
            await asyncio.sleep(min(left, 300))
            continue
        if wipe() is not None:
            from pokebot.updater import restart
            LOGGER.info("Point zero reached: restarting")
            restart()
        return
