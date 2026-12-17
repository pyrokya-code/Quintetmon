"""Lucky shinies: the shiny titles count only shinies a trainer found by luck themselves.

    lucky      a shiny rolled where it was met (LUCKY_METS: exploring, the wild, a legendary encounter, a raid, the
               starter) or hatched by luck (the trainer's odds, shiny.py); a baby kept shiny from a shiny parent (breeding.shiny_kept)
               carries that parent's luck (egg data "kept_lucky"), so breeding one never adds a lucky shiny
    not lucky  given by hand / by developers (met "gift", "dev"), rewards ("pass", "boss", "gym"), and every shiny whose
               original trainer is someone else (bought, traded, gifted, guild storage, market requests)

Stored as `pokedex.lucky_shiny` (set by ownership.add_pokemon, copied like the OT) and `dex_entries.lucky_shiny`
(dex_registry.mark_caught / sync_owned). titles.stats counts: "shinies" = owned lucky ones whose OT is the trainer,
"shiny_species" = species registered from a lucky one, "hatch_shiny" = lucky hatches only (breeding.hatch).

`recount_once` (startup, repairs.run_repairs, marker market_meta "lucky_shinies") marked the Pokemon from before
the rule and took back the shiny titles whose numbers fell under their goal.
"""

from __future__ import annotations

import json
from collections import defaultdict

from pokebot.config import LOGGER
from pokebot.database import db

LUCKY_METS = ("wild", "legendary", "raid", "starter")          # plus every "route:<key>"
SHINY_TITLES = ("shiny-hunter", "sparkle", "golden-hatch", "genesis", "prismatic")
MARKER = "lucky_shinies"


def lucky_met(met):
    """True when a shiny met there was rolled by luck (exploring, the wild, a legend, a raid, the starter)."""
    return bool(met) and (met.startswith("route:") or met in LUCKY_METS)


def row_is_lucky(row, user_id):
    """A stored Pokemon (pokedex row) that counts as `user_id`'s lucky shiny: theirs from the start (OT) and lucky."""
    keys = row.keys() if hasattr(row, "keys") else ()
    return bool(row["shiny"]) and "lucky_shiny" in keys and bool(row["lucky_shiny"]) \
        and "ot_id" in keys and row["ot_id"] == user_id


# ---- once: the Pokemon and numbers from before the rule ------------------------------------------------------------
def _feed_hatches(conn):
    """{user: [dex, ...]}: the lucky shiny hatches Home's feed still holds (a kept one was never posted)."""
    out = defaultdict(list)
    try:
        for r in conn.execute("SELECT user_id, data FROM feed WHERE kind = 'hatch' ORDER BY id"):
            try:
                out[r["user_id"]].append(json.loads(r["data"]).get("dex"))
            except ValueError:
                out[r["user_id"]].append(None)
    except Exception:                                    # (no feed table yet)
        pass
    return out


def _mark_pokemon(conn, hatches):
    """lucky_shiny on the Pokemon from before the rule: a lucky place met (an unknown one too: older Pokemon) with the
    trainer as OT; a hatched shiny only as many as the feed's lucky hatches (the rest came from a shiny parent)."""
    conn.execute("UPDATE pokedex SET lucky_shiny = 1 WHERE shiny = 1 AND ot_id = user_id AND (met IS NULL "
                 f"OR met LIKE 'route:%' OR met IN ({','.join('?' * len(LUCKY_METS))}))", LUCKY_METS)
    for uid, dexes in hatches.items():
        eggs = conn.execute("SELECT id, pokemon_id FROM pokedex WHERE user_id = ? AND shiny = 1 AND ot_id = user_id "
                            "AND met = 'egg' ORDER BY id", (uid,)).fetchall()
        left = list(dexes)
        picked = []
        for r in eggs:                                   # the same species first, then any (it may have evolved)
            if r["pokemon_id"] in left:
                left.remove(r["pokemon_id"])
                picked.append(r["id"])
        for r in eggs:
            if left and r["id"] not in picked:
                left.pop()
                picked.append(r["id"])
        for i in picked:
            conn.execute("UPDATE pokedex SET lucky_shiny = 1 WHERE user_id = ? AND id = ?", (uid, i))


def _mark_dex():
    """dex_entries.lucky_shiny: every shiny species stays lucky unless the trainer owns shinies of it now and none of
    them is lucky (a bought / traded / bred-from-a-parent one); released or traded-away ones can't be told: kept."""
    from pokebot.dex_registry import species_number
    with db() as conn:
        rows = conn.execute("SELECT user_id, pokemon_id, ot_id, lucky_shiny FROM pokedex WHERE shiny = 1").fetchall()
    owned = defaultdict(lambda: defaultdict(bool))      # user -> species -> any lucky
    for r in rows:                                      # (species_number may write its cache: outside a transaction)
        number = species_number(r["pokemon_id"])
        if number:
            owned[r["user_id"]][number] |= bool(r["lucky_shiny"]) and r["ot_id"] == r["user_id"]
    with db() as conn:
        _write_dex(conn, owned)


def _write_dex(conn, owned):
    conn.execute("UPDATE dex_entries SET lucky_shiny = shiny")
    for uid, species in owned.items():
        for number, lucky in species.items():
            if not lucky:
                conn.execute("UPDATE dex_entries SET lucky_shiny = 0 WHERE user_id = ? AND pokemon_id = ?", (uid, number))


def _recount_hatches(conn, hatches):
    """title_stats hatch_shiny: only the lucky hatches (the feed's), never more than it was."""
    for r in conn.execute("SELECT user_id, n FROM title_stats WHERE key = 'hatch_shiny'").fetchall():
        n = min(r["n"], len(hatches.get(r["user_id"], ())))
        conn.execute("UPDATE title_stats SET n = ? WHERE user_id = ? AND key = 'hatch_shiny'", (n, r["user_id"]))


def take_back_titles():
    """The shiny titles (and Arceus' Chosen, which needs them) whose goal isn't met any more. Returns {user: [keys]}."""
    from pokebot.titles import EARNABLE, TITLES, stats
    with db() as conn:
        users = [r[0] for r in conn.execute(
            f"SELECT DISTINCT user_id FROM cosmetics WHERE key IN ({','.join('?' * len(SHINY_TITLES))})",
            [f"title:{k}" for k in SHINY_TITLES])]
    out = {}
    for uid in users:
        with db() as conn:
            have = {r[0][6:] for r in conn.execute("SELECT key FROM cosmetics WHERE user_id = ? AND key LIKE 'title:%'",
                                                   (uid,))}
        st = stats(uid)
        gone = [k for k in SHINY_TITLES if k in have and st.get(TITLES[k]["rule"][0], 0) < TITLES[k]["rule"][1]]
        if gone and "arceus-chosen" in have and len((have - set(gone)) & set(EARNABLE)) < len(EARNABLE):
            gone.append("arceus-chosen")
        if not gone:
            continue
        with db() as conn:
            for k in gone:
                conn.execute("DELETE FROM cosmetics WHERE user_id = ? AND key = ?", (uid, f"title:{k}"))
                conn.execute("DELETE FROM feed WHERE user_id = ? AND kind = 'title' AND data LIKE ?", (uid, f'%"{k}"%'))
            conn.execute(f"DELETE FROM user_settings WHERE user_id = ? AND key = 'title' "
                         f"AND value IN ({','.join('?' * len(gone))})", (uid, *gone))
        out[uid] = gone
    return out


def recount_once():
    """Once: the rule for everything from before it. Returns {user: [titles taken back]}, or None when it already ran."""
    with db() as conn:
        if conn.execute("SELECT 1 FROM market_meta WHERE key = ?", (MARKER,)).fetchone():
            return None
        conn.execute("CREATE TABLE IF NOT EXISTS feed (id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, "
                     "user_id INTEGER NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL)")
        hatches = _feed_hatches(conn)
        _mark_pokemon(conn, hatches)
        _recount_hatches(conn, hatches)
    _mark_dex()
    taken = take_back_titles()
    with db() as conn:
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, 1)", (MARKER,))
    for uid, keys in taken.items():
        LOGGER.info("lucky shinies: titles taken back from %s: %s", uid, ", ".join(keys))
    return taken
