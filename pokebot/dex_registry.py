"""The trainer's Pokedex: which species they have seen and which they have caught (table dex_entries).

Seen: a wild Pokemon they met (wild_battle.start). Shiny: they caught or own a shiny one. Caught: one they caught, and any species they own now (party, box,
a market listing), so trades, market buys, starters and gifts count too; a caught species stays caught after it is
released. The Activity's Pokedex tab shows the whole National Dex with this (activity_api.dex_list), and the wild
battle's box shows a coloured Poke Ball for a species already caught (activity_scene.scene_json).
"""

from __future__ import annotations

from pokebot.config import MAX_POKEDEX_ID
from pokebot.database import db

# the National Dex by region: (key, English name, first id, last id)
REGIONS = (
    ("kanto", "Kanto", 1, 151), ("johto", "Johto", 152, 251), ("hoenn", "Hoenn", 252, 386),
    ("sinnoh", "Sinnoh", 387, 493), ("unova", "Unova", 494, 649), ("kalos", "Kalos", 650, 721),
    ("alola", "Alola", 722, 809), ("galar", "Galar", 810, 898), ("hisui", "Hisui", 899, 905),
    ("paldea", "Paldea", 906, 1025),
)


def _valid(pokemon_id):
    try:
        return 1 <= int(pokemon_id) <= MAX_POKEDEX_ID
    except (TypeError, ValueError):
        return False


async def dex_number(poke):
    """A Pokemon's National Dex number: its own id, or for a form (Alolan Raichu is 10100) its species' number."""
    pid = poke.get("id")
    if _valid(pid):
        return int(pid)
    from pokebot.api import get_pokemon_base
    base = await get_pokemon_base(poke.get("species") or poke.get("name") or "") if (poke.get("species") or poke.get("name")) else None
    return (base or {}).get("id")


def mark_seen(user_id, pokemon_id):
    if _valid(pokemon_id):
        with db() as conn:
            conn.execute("INSERT OR IGNORE INTO dex_entries (user_id, pokemon_id, caught) VALUES (?, ?, 0)",
                         (user_id, int(pokemon_id)))


def mark_caught(user_id, pokemon_id, shiny=False):
    if _valid(pokemon_id):
        with db() as conn:
            conn.execute("INSERT INTO dex_entries (user_id, pokemon_id, caught, shiny) VALUES (?, ?, 1, ?) "
                         "ON CONFLICT(user_id, pokemon_id) DO UPDATE SET caught = 1, shiny = MAX(shiny, excluded.shiny)",
                         (user_id, int(pokemon_id), int(bool(shiny))))


def sync_owned(conn, user_id):
    """Every species the trainer owns now counts as caught."""
    for table, owner in (("pokedex", "user_id"), ("market_pokemon", "seller_id")):
        conn.execute(f"INSERT INTO dex_entries (user_id, pokemon_id, caught, shiny) "
                     f"SELECT ?, pokemon_id, 1, MAX(COALESCE(shiny, 0)) FROM {table} "
                     f"WHERE {owner} = ? AND pokemon_id BETWEEN 1 AND ? GROUP BY pokemon_id "
                     "ON CONFLICT(user_id, pokemon_id) DO UPDATE SET caught = 1, shiny = MAX(shiny, excluded.shiny)",
                     (user_id, user_id, MAX_POKEDEX_ID))


def dex_state(user_id):
    """{pokemon_id: True (caught) / False (seen)}."""
    return {pid: caught for pid, (caught, _shiny) in dex_marks(user_id).items()}


def dex_marks(user_id):
    """{pokemon_id: (caught, shiny)}."""
    with db() as conn:
        sync_owned(conn, user_id)
        rows = conn.execute("SELECT pokemon_id, caught, shiny FROM dex_entries WHERE user_id = ?", (user_id,)).fetchall()
    return {r["pokemon_id"]: (bool(r["caught"]), bool(r["shiny"])) for r in rows}


def has_caught(user_id, pokemon_id):
    if not _valid(pokemon_id):
        return False
    with db() as conn:
        row = conn.execute("SELECT caught FROM dex_entries WHERE user_id = ? AND pokemon_id = ?",
                           (user_id, int(pokemon_id))).fetchone()
        if row and row["caught"]:
            return True
        return conn.execute("SELECT 1 FROM pokedex WHERE user_id = ? AND pokemon_id = ? LIMIT 1",
                            (user_id, int(pokemon_id))).fetchone() is not None


def region_of(pokemon_id):
    return next((key for key, _n, lo, hi in REGIONS if lo <= pokemon_id <= hi), None)


# ---- the whole National Dex (names, types), for the Activity's Pokedex tab -------------------------------------------
NAMES_CACHE = {}


def _slim_names(data):
    out = []
    for entry in data.get("results", []):
        try:
            pid = int(entry["url"].rstrip("/").rsplit("/", 1)[-1])
        except (KeyError, ValueError):
            continue
        if 1 <= pid <= MAX_POKEDEX_ID:
            out.append([pid, entry["name"]])
    return sorted(out)


async def national_dex():
    """[[id, PokeAPI name], ...] for every species (one PokeAPI call, cached on disk)."""
    from pokebot.api import cached_lookup
    from pokebot.config import API
    return await cached_lookup(NAMES_CACHE, "dexnames1", str(MAX_POKEDEX_ID),
                               f"{API}/pokemon-species?limit={MAX_POKEDEX_ID}", _slim_names) or []


async def type_lists():
    """{type: [ids]} for the type filter (the same cached lists the type trails use)."""
    import asyncio
    from pokebot.gamedata import ALL_TYPE_NAMES
    from pokebot.wild import type_pool
    lists = await asyncio.gather(*(type_pool(t) for t in ALL_TYPE_NAMES), return_exceptions=True)
    return {t: ids for t, ids in zip(ALL_TYPE_NAMES, lists) if isinstance(ids, list) and ids}
