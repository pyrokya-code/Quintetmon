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
import time

from pokebot.config import LOGGER
from pokebot.database import db
from pokebot.schedule import RESET_AT

MARK = "point_zero_2026_12_07"
BACKUP_NAME = "before_point_zero.db.gz"

# every table with game progress (the rest - friends, user_settings, user_lang, alerts, player_guilds, api_cache,
# legend_channels, market_meta, ranked_meta, boss_spawns / boss_meta - is kept)
WIPED = ("pokedex", "trainers", "items", "legend_spawns", "open_battles", "ranked", "ranked_history", "ranked_matches",
         "vote_claims", "boss_attempts", "gym_badges", "gym_rematches", "daily_claims", "loot_pity", "market_listings",
         "market_sales", "market_pokemon", "raid_windows", "raid_runs", "missions", "lottery_tickets", "lottery_draws",
         "elite_runs", "dex_entries", "saved_teams", "pass_progress", "pass_missions", "cosmetics", "eggs",
         "title_stats", "casino", "casino_hands", "casino_poker", "push_inbox")
PLAYER_SETTINGS_WIPED = ("assistant_day",)          # (a per-day counter, not a setting)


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
