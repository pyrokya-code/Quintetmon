"""Species hunt: a trainer picks species they have caught (its Pokedex page, "Hunt"). It covers its whole family,
each stage in its own rarity tier (wild.hunt_by_tier): while exploring, when the encounter's rolled tier is the tier
of a family stage the route has, that stage is picked HUNT_CHANCE of the time (the rest, a random species of that tier
as usual, which can still be it). Hunting Pidgey: Pidgeot stays very rare, but a very rare roll is Pidgeot 25% of the
time.

Two hunts at a time, one per slot: a "normal" species and a legendary one (legendary / mythical / paradox / Ultra
Beast: config.ALL_LEGENDARY_MYTHICAL_SET), each working on its own tier. A species goes to its own slot, replacing
what was there. The legendary slot's family is picked LEGEND_HUNT_CHANCE of the time instead. Kept in user_settings ("hunt" / "hunt_legend": the Pokedex number).

Shiny chain (Dec 18): each slot counts the non-shiny Pokemon of its family met while exploring (`encounter`, from
start_wild_battle), and their shiny chance climbs with it (shiny.chain_chance, by the family's tier). A shiny of the
family, a new species in the slot or stopping the hunt starts it over. user_settings CHAIN_KEYS: "<dex>:<n>"."""

from __future__ import annotations

from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET
from pokebot.database import db

HUNT_CHANCE = 0.25
LEGEND_HUNT_CHANCE = 0.5                       # the legendary slot's hunt (the owner's ask, Dec 17)
KEY = "hunt"
LEGEND_KEY = "hunt_legend"
SLOTS = (KEY, LEGEND_KEY)
CHAIN_KEYS = {KEY: "hunt_chain", LEGEND_KEY: "hunt_legend_chain"}


class HuntError(Exception):
    """A refused hunt; the message is shown to the player (translated)."""


def slot_of(dex):
    """Which hunt a species takes: the legendary one or the normal one."""
    return LEGEND_KEY if int(dex) in ALL_LEGENDARY_MYTHICAL_SET else KEY


def hunts(user_id):
    """{slot: Pokedex number} of what the trainer hunts (none, one or both slots)."""
    with db() as conn:
        rows = conn.execute(f"SELECT key, value FROM user_settings WHERE user_id = ? AND key IN ({','.join('?' * len(SLOTS))})",
                            (user_id, *SLOTS)).fetchall()
    return {r["key"]: int(r["value"]) for r in rows if str(r["value"] or "").isdigit()}


def get(user_id):
    """The hunted species' Pokedex numbers (the normal one first), or [] (wild.generate_wild's `hunt`)."""
    h = hunts(user_id)
    return [h[k] for k in SLOTS if k in h]


def set_hunt(user_id, dex):
    """Hunts this species in its slot (it must be caught in the Pokedex); None stops both hunts."""
    with db() as conn:
        if dex is None:
            keys = (*SLOTS, *CHAIN_KEYS.values())
            conn.execute(f"DELETE FROM user_settings WHERE user_id = ? AND key IN ({','.join('?' * len(keys))})",
                         (user_id, *keys))
            return
        if not conn.execute("SELECT 1 FROM dex_entries WHERE user_id = ? AND pokemon_id = ? AND caught = 1",
                            (user_id, dex)).fetchone():
            raise HuntError("Catch that species first to hunt it.")
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (user_id, slot_of(dex), str(dex)))
        conn.execute("DELETE FROM user_settings WHERE user_id = ? AND key = ? AND value NOT LIKE ?",   # another species
                     (user_id, CHAIN_KEYS[slot_of(dex)], f"{int(dex)}:%"))


def stop(user_id, dex):
    """Stops hunting this species (the other slot keeps going)."""
    with db() as conn:
        if conn.execute("DELETE FROM user_settings WHERE user_id = ? AND key = ? AND value = ?",
                        (user_id, slot_of(dex), str(int(dex)))).rowcount:
            conn.execute("DELETE FROM user_settings WHERE user_id = ? AND key = ?", (user_id, CHAIN_KEYS[slot_of(dex)]))


def chain(user_id, slot):
    """The slot's chain: hunted non-shiny Pokemon met since the last shiny (0 with none or another species)."""
    dex = hunts(user_id).get(slot)
    with db() as conn:
        row = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = ?",
                           (user_id, CHAIN_KEYS[slot])).fetchone()
    head, _, n = str((row["value"] if row else "") or "").partition(":")
    return int(n) if dex and head == str(dex) and n.isdigit() else 0


def _set_chain(user_id, slot, dex, n):
    with db() as conn:
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value",
                     (user_id, CHAIN_KEYS[slot], f"{int(dex)}:{max(0, int(n))}"))


async def family(dex):
    """The Pokedex numbers of the species' whole evolution family."""
    from pokebot import wild
    species = await wild.get_species(int(dex)) or {}
    evo = await wild.get_evolution_chain(species.get("evolution_chain")) if species.get("evolution_chain") else None
    return set(wild.chain_ids(evo)) | {int(dex)}


async def tier_of(dex):
    from pokebot import wild
    if int(dex) in ALL_LEGENDARY_MYTHICAL_SET:
        return "legendary"
    return await wild.family_rarity(int(dex), await wild.get_species(int(dex)) or {})


async def odds_of(user_id, slot, dex, n=None):
    """The slot's shiny chance now, as X in "1 in X" (rounded)."""
    from pokebot.shiny import chain_chance
    n = chain(user_id, slot) if n is None else n
    return max(1, round(1 / chain_chance(user_id, await tier_of(dex), n)))


async def encounter(user_id, poke, number=None):
    """A wild Pokemon met while exploring: when it is of a hunted family, its shiny chance is the slot's chain's
    (shiny.top_up with chain_chance), then the chain grows by one (a shiny: back to 0). Returns True when a hunt counted
    it (the caller then skips the plain top_up)."""
    if not poke:
        return False
    if number is None:
        from pokebot.dex_registry import dex_number
        number = await dex_number(poke)
    for slot, dex in hunts(user_id).items():
        if number not in await family(dex):
            continue
        from pokebot.shiny import chain_chance, top_up
        n = chain(user_id, slot)
        want = chain_chance(user_id, await tier_of(dex), n)
        await top_up(user_id, poke, want=want)
        _set_chain(user_id, slot, dex, 0 if poke.get("shiny") else n + 1)
        poke["hunt_chain"], poke["hunt_odds"] = n, max(1, round(1 / want))      # the battle's chain chip (scene_json)
        return True
    return False
