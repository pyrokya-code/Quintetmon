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


def species_number(pokemon_id):
    """A form's National Dex number (Alolan Raichu, 10100 in PokeAPI -> 26) from the data already cached, or None."""
    from pokebot.database import disk_get, disk_set
    try:
        pid = int(pokemon_id)
    except (TypeError, ValueError):
        return None
    if _valid(pid):
        return pid
    hit, number = disk_get(f"dexno:{pid}")
    if hit:
        return number
    def cached(key):                          # the current cache format, or the one before it (same id / species)
        hit, value = disk_get(f"pokemon4:{key}")
        return (hit, value) if hit else disk_get(f"pokemon3:{key}")
    hit, base = cached(pid)
    species = (base or {}).get("species") if hit else None
    hit, sbase = cached(species) if species else (False, None)
    number = (sbase or {}).get("id") if hit else None
    if not _valid(number):
        return None
    disk_set(f"dexno:{pid}", int(number))
    return int(number)


async def dex_number(poke):
    """A Pokemon's National Dex number: its own id, or for a form (Alolan Raichu is 10100) its species' number."""
    pid = poke.get("id")
    number = species_number(pid)
    if number:
        return number
    from pokebot.api import get_pokemon_base
    name = poke.get("species") or poke.get("name")
    base = await get_pokemon_base(name) if name else None
    number = (base or {}).get("id")
    if not _valid(number):
        return None
    if pid is not None:
        from pokebot.database import disk_set
        disk_set(f"dexno:{pid}", int(number))
    return int(number)


async def resolve_forms(user_id):
    """Looks up (PokeAPI if needed) the species of every form the trainer owns, so sync_owned can count them."""
    from pokebot.api import get_pokemon_base
    with db() as conn:
        ids = [r[0] for r in conn.execute("SELECT DISTINCT pokemon_id FROM pokedex WHERE user_id = ? AND pokemon_id > ? UNION "
                                          "SELECT DISTINCT pokemon_id FROM market_pokemon WHERE seller_id = ? AND pokemon_id > ?",
                                          (user_id, MAX_POKEDEX_ID, user_id, MAX_POKEDEX_ID))]
    for pid in ids:
        if species_number(pid) is None:
            base = await get_pokemon_base(str(pid))
            if base:
                await dex_number({"id": pid, "species": base.get("species")})


def mark_seen(user_id, pokemon_id):
    if _valid(pokemon_id):
        with db() as conn:
            conn.execute("INSERT OR IGNORE INTO dex_entries (user_id, pokemon_id, caught) VALUES (?, ?, 0)",
                         (user_id, int(pokemon_id)))


_UPSERT = ("INSERT INTO dex_entries (user_id, pokemon_id, caught, shiny, lucky_shiny) VALUES (?, ?, 1, ?, ?) "
           "ON CONFLICT(user_id, pokemon_id) DO UPDATE SET caught = 1, shiny = MAX(shiny, excluded.shiny), "
           "lucky_shiny = MAX(COALESCE(lucky_shiny, 0), excluded.lucky_shiny)")


def mark_caught(user_id, pokemon_id, shiny=False, lucky=False):
    """Caught (kept after a release). `lucky`: a shiny the trainer found by luck (shiny_luck.py): only those count
    for the shiny titles; a traded, bought, gifted or kept-from-a-parent shiny only marks the species shiny."""
    pokemon_id = species_number(pokemon_id)                # a form counts as its species
    if pokemon_id:
        with db() as conn:
            conn.execute(_UPSERT, (user_id, int(pokemon_id), int(bool(shiny)), int(bool(shiny and lucky))))


def sync_owned(conn, user_id):
    """Every species the trainer owns now counts as caught (shiny / lucky shiny as they are: shiny_luck.py)."""
    for table, owner, lucky in (("pokedex", "user_id", "CASE WHEN shiny = 1 AND lucky_shiny = 1 AND ot_id = user_id "
                                                       "THEN 1 ELSE 0 END"),
                                ("market_pokemon", "seller_id", "0")):
        conn.execute(f"INSERT INTO dex_entries (user_id, pokemon_id, caught, shiny, lucky_shiny) "
                     f"SELECT ?, pokemon_id, 1, MAX(COALESCE(shiny, 0)), MAX({lucky}) FROM {table} "
                     f"WHERE {owner} = ? AND pokemon_id BETWEEN 1 AND ? GROUP BY pokemon_id "
                     "ON CONFLICT(user_id, pokemon_id) DO UPDATE SET caught = 1, shiny = MAX(shiny, excluded.shiny), "
                     "lucky_shiny = MAX(COALESCE(lucky_shiny, 0), excluded.lucky_shiny)",
                     (user_id, user_id, MAX_POKEDEX_ID))
        # forms (ids past the National Dex): as their species, when it is known (species_number / resolve_forms)
        for r in conn.execute(f"SELECT pokemon_id, MAX(COALESCE(shiny, 0)) AS shiny, MAX({lucky}) AS lucky FROM {table} "
                              f"WHERE {owner} = ? AND pokemon_id > ? GROUP BY pokemon_id", (user_id, MAX_POKEDEX_ID)).fetchall():
            number = species_number(r["pokemon_id"])
            if number:
                conn.execute(_UPSERT, (user_id, number, int(bool(r["shiny"])), int(bool(r["lucky"]))))


CAUGHT_SQL = ("SELECT user_id, pokemon_id FROM dex_entries WHERE caught = 1 AND pokemon_id BETWEEN 1 AND {n} UNION "
              "SELECT user_id, pokemon_id FROM pokedex WHERE pokemon_id BETWEEN 1 AND {n}")


def caught_species(conn, user_id):
    """How many species the trainer has caught in the Pokedex (released / traded ones still count, forms count as
    their species, owned ones not synced into dex_entries yet count too): the profile, the leaderboard, critical
    captures."""
    return conn.execute(f"SELECT COUNT(*) FROM ({CAUGHT_SQL.format(n=MAX_POKEDEX_ID)}) WHERE user_id = ?",
                        (user_id,)).fetchone()[0]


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
    pokemon_id = species_number(pokemon_id)                # a form: its species
    if not pokemon_id:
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
