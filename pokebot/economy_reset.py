"""One-time economy reset (to try the market from scratch), run once at startup:

- every trainer's coins -> 0;
- every item gone (bag, held by Pokemon - also a fused partner's -, item listings on the market), except the custom
  Mega Stones (Shibatsu's Zuper Ampharosite); everyone keeps STARTER_BALLS Poke Balls to go on catching;
- Pokemon listed on the market go back to their owners' boxes; the lottery pool -> 0;
- every gym badge (and rematch timer) gone: the badges, and their first-win coins, can be won again.

Before touching anything the whole database is saved next to it as BACKUP_NAME (restore it with the usual
restore.db.gz if needed). Done once: the mark lives in market_meta, which backups keep, so restoring an older backup
taken after the reset never runs it again.
"""

from __future__ import annotations

import json
import os

from pokebot.config import LOGGER
from pokebot.database import db

MARK = "economy_reset_2026_11"
BACKUP_NAME = "before_economy_reset.db.gz"


def _kept_items():
    from pokebot.items import ITEMS
    return {slug for slug, meta in ITEMS.items() if meta.get("custom_mega")}


def reset_economy_once():
    """Returns a summary dict when it ran, None when it was already done."""
    from pokebot.items import BASIC_BALL, STARTER_BALLS
    from pokebot.market import POOL_KEY, _to_box
    with db() as conn:
        if conn.execute("SELECT 1 FROM market_meta WHERE key = ?", (MARK,)).fetchone():
            return None
    try:                                              # a full copy first, next to the database
        from pokebot.backup import _db_dir, make_backup
        data, _ = make_backup()
        with open(os.path.join(_db_dir(), BACKUP_NAME), "wb") as f:
            f.write(data)
    except Exception as e:
        LOGGER.error("Economy reset: the backup failed, nothing was changed", exc_info=e)
        return None
    keep = _kept_items()
    marks = ",".join("?" * len(keep)) or "''"
    with db() as conn:
        coins = conn.execute("SELECT COALESCE(SUM(coins), 0) FROM trainers").fetchone()[0]
        conn.execute("UPDATE trainers SET coins = 0")
        items = conn.execute(f"SELECT COALESCE(SUM(quantity), 0) FROM items WHERE item_slug NOT IN ({marks})",
                             tuple(keep)).fetchone()[0]
        conn.execute(f"DELETE FROM items WHERE item_slug NOT IN ({marks})", tuple(keep))
        held = conn.execute(f"UPDATE pokedex SET held_item = NULL WHERE held_item IS NOT NULL AND held_item NOT IN ({marks})",
                            tuple(keep)).rowcount
        for row in conn.execute("SELECT user_id, id, fused_with FROM pokedex WHERE fused_with IS NOT NULL").fetchall():
            partner = json.loads(row["fused_with"])
            if partner.get("held_item") and partner["held_item"] not in keep:
                partner["held_item"] = None
                conn.execute("UPDATE pokedex SET fused_with = ? WHERE user_id = ? AND id = ?",
                             (json.dumps(partner), row["user_id"], row["id"]))
        listings = conn.execute("DELETE FROM market_listings").rowcount
        mons = conn.execute("SELECT * FROM market_pokemon").fetchall()
        for r in mons:
            conn.execute("DELETE FROM market_pokemon WHERE id = ?", (r["id"],))
            _to_box(conn, r["seller_id"], json.loads(r["data"]))
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, 0) ON CONFLICT(key) DO UPDATE SET value = 0", (POOL_KEY,))
        badges = conn.execute("DELETE FROM gym_badges").rowcount
        conn.execute("DELETE FROM gym_rematches")
        trainers = [r["user_id"] for r in conn.execute("SELECT user_id FROM trainers")]
        for uid in trainers:
            conn.execute("INSERT INTO items (user_id, item_slug, quantity) VALUES (?, ?, ?) "
                         "ON CONFLICT(user_id, item_slug) DO UPDATE SET quantity = excluded.quantity",
                         (uid, BASIC_BALL, STARTER_BALLS))
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, 1)", (MARK,))
    summary = {"trainers": len(trainers), "coins": coins, "items": items, "held": held, "listings": listings,
               "pokemon_back": len(mons), "badges": badges}
    LOGGER.info("Economy reset done (backup: %s): %s", BACKUP_NAME, summary)
    return summary
