"""Species hunt: a trainer picks species they have caught (its Pokedex page, "Hunt"). It covers its whole family,
each stage in its own rarity tier (wild.hunt_by_tier): while exploring, when the encounter's rolled tier is the tier
of a family stage the route has, that stage is picked HUNT_CHANCE of the time (the rest, a random species of that tier
as usual, which can still be it). Hunting Pidgey: Pidgeot stays very rare, but a very rare roll is Pidgeot 25% of the
time.

Two hunts at a time, one per slot: a "normal" species and a legendary one (legendary / mythical / paradox / Ultra
Beast: config.ALL_LEGENDARY_MYTHICAL_SET), each working on its own tier. A species goes to its own slot, replacing
what was there. The legendary slot's family is picked LEGEND_HUNT_CHANCE of the time instead. Kept in user_settings ("hunt" / "hunt_legend": the Pokedex number)."""

from __future__ import annotations

from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET
from pokebot.database import db

HUNT_CHANCE = 0.25
LEGEND_HUNT_CHANCE = 0.5                       # the legendary slot's hunt (the owner's ask, Dec 17)
KEY = "hunt"
LEGEND_KEY = "hunt_legend"
SLOTS = (KEY, LEGEND_KEY)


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
            conn.execute(f"DELETE FROM user_settings WHERE user_id = ? AND key IN ({','.join('?' * len(SLOTS))})",
                         (user_id, *SLOTS))
            return
        if not conn.execute("SELECT 1 FROM dex_entries WHERE user_id = ? AND pokemon_id = ? AND caught = 1",
                            (user_id, dex)).fetchone():
            raise HuntError("Catch that species first to hunt it.")
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (user_id, slot_of(dex), str(dex)))


def stop(user_id, dex):
    """Stops hunting this species (the other slot keeps going)."""
    with db() as conn:
        conn.execute("DELETE FROM user_settings WHERE user_id = ? AND key = ? AND value = ?",
                     (user_id, slot_of(dex), str(int(dex))))
