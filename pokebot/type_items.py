"""Arceus' and Silvally's type, chosen on the Pokemon's page.

There are no plates or memories to find, buy or trade any more: picking a type puts that type's plate (Arceus,
Multitype) or memory (Silvally, RKS System) on the Pokemon as a built-in item (items.ITEMS "built_in"): it works in
battle as in the games (the type, Judgment / Multi-Attack, a plate's 1.2x), it can't be knocked off or tricked
(status_moves._locked_item), and it never reaches a bag (items.add_item drops it). Normal is no plate / memory: the
Pokemon can then hold any item; holding one replaces the built-in item (the type goes back to Normal).

Plates that were items before (bags, market listings, held by other Pokemon) became the type's boosting item once
(convert_plates_once): the same 1.2x for that type's moves.
"""

from __future__ import annotations

from pokebot.config import LOGGER
from pokebot.database import db
from pokebot.gamedata import ALL_TYPE_NAMES, MEMORIES, PLATES

SPECIES = {493: ("arceus", PLATES), 773: ("silvally", MEMORIES)}       # Pokedex number -> (species, item -> type)
MARK = "plates_built_in_2026_12"


class TypeError_(Exception):
    """A refused type change; the message is shown to the player (translated)."""


def item_for(dex, kind):
    """The built-in item that makes this species `kind`; None for Normal (or a type it has no item for)."""
    _species, table = SPECIES[dex]
    return next((slug for slug, t in table.items() if t == kind), None)


def current_type(dex, held_item):
    _species, table = SPECIES[dex]
    return table.get(held_item or "", "Normal")


def choice(row):
    """What the Pokemon's page offers: {"types", "current"} for Arceus / Silvally, None for anything else."""
    if row["pokemon_id"] not in SPECIES:
        return None
    return {"types": list(ALL_TYPE_NAMES), "current": current_type(row["pokemon_id"], row["held_item"])}


def set_type(user_id, mon_id, kind):
    """Gives one of the trainer's Arceus / Silvally that type. A real item it held goes back to the bag. Returns the
    line to show."""
    from pokebot.checks import ACTIVE_BATTLES, TRADES
    from pokebot.items import ITEMS, add_item, item_name
    if user_id in ACTIVE_BATTLES or user_id in TRADES:
        raise TypeError_("Finish your current battle or trade first!")
    if kind not in ALL_TYPE_NAMES:
        raise TypeError_("That type doesn't exist.")
    with db() as conn:
        row = conn.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (user_id, mon_id)).fetchone()
        if not row:
            raise TypeError_("That Pokemon isn't yours.")
        if row["pokemon_id"] not in SPECIES:
            raise TypeError_("Only Arceus and Silvally choose their type.")
        old = row["held_item"]
        built_in = bool(old and ITEMS.get(old, {}).get("built_in"))
        new = item_for(row["pokemon_id"], kind)                   # None: Normal
        target = new if new else (None if built_in else old)       # Normal keeps a real item it holds
        if target == old:
            raise TypeError_("Nothing to change.")
        back = old if new and old and not built_in else None       # a real item makes room for the plate / memory
        if back:
            add_item(conn, user_id, back, 1)
        conn.execute("UPDATE pokedex SET held_item = ? WHERE user_id = ? AND id = ?", (target, user_id, mon_id))
    name = row["nickname"] or row["pokemon_name"].title()
    line = f"{name} is {kind} type now."
    return [line, f"{item_name(back)} went back to your bag."] if back else [line]


def convert_plates_once():
    """Once: plates in bags, on the market or held by any Pokemon but Arceus become that type's boosting item (the same
    1.2x). Arceus keeps its plate (now its built-in type). Returns how many were changed, or None when it already ran."""
    from pokebot.battle_items import TYPE_BOOST_ITEMS
    booster = {t: slug for slug, t in TYPE_BOOST_ITEMS.items()}
    swap = {plate: booster[t] for plate, t in PLATES.items() if t in booster}
    changed = 0
    with db() as conn:
        if conn.execute("SELECT 1 FROM market_meta WHERE key = ?", (MARK,)).fetchone():
            return None
        for plate, item in swap.items():
            for r in conn.execute("SELECT user_id, quantity FROM items WHERE item_slug = ?", (plate,)).fetchall():
                conn.execute("INSERT INTO items (user_id, item_slug, quantity) VALUES (?, ?, ?) ON CONFLICT(user_id, item_slug) "
                             "DO UPDATE SET quantity = quantity + excluded.quantity", (r["user_id"], item, r["quantity"]))
                changed += r["quantity"]
            conn.execute("DELETE FROM items WHERE item_slug = ?", (plate,))
            changed += conn.execute("UPDATE market_listings SET item_slug = ? WHERE item_slug = ?", (item, plate)).rowcount
            changed += conn.execute("UPDATE pokedex SET held_item = ? WHERE held_item = ? AND pokemon_id != 493",
                                    (item, plate)).rowcount
        memories = tuple(MEMORIES)                     # (none existed, but a memory on anything but Silvally means nothing)
        conn.execute(f"UPDATE pokedex SET held_item = NULL WHERE pokemon_id != 773 AND held_item IN "
                     f"({','.join('?' * len(memories))})", memories)
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, 1)", (MARK,))
    if changed:
        LOGGER.info("Plates: %d became their type's boosting item", changed)
    return changed
