"""Species hunt: a trainer picks one species they have caught (its Pokedex page, "Hunt"). It covers its whole family,
each stage in its own rarity tier (wild.hunt_by_tier): while exploring, when the encounter's rolled tier is the tier
of a family stage the route has, that stage is picked HUNT_CHANCE of the time (the rest, a random species of that tier
as usual, which can still be it). Hunting Pidgey: Pidgeot stays very rare, but a very rare roll is Pidgeot 25% of the
time. One hunt at a
time; kept in user_settings ("hunt": the Pokedex number)."""

from __future__ import annotations

from pokebot.database import db

HUNT_CHANCE = 0.25
KEY = "hunt"


class HuntError(Exception):
    """A refused hunt; the message is shown to the player (translated)."""


def get(user_id):
    """The hunted species' Pokedex number, or None."""
    with db() as conn:
        row = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = ?", (user_id, KEY)).fetchone()
    return int(row["value"]) if row and str(row["value"] or "").isdigit() else None


def set_hunt(user_id, dex):
    """Hunts this species (it must be caught in the Pokedex); None stops hunting."""
    with db() as conn:
        if dex is None:
            conn.execute("DELETE FROM user_settings WHERE user_id = ? AND key = ?", (user_id, KEY))
            return
        if not conn.execute("SELECT 1 FROM dex_entries WHERE user_id = ? AND pokemon_id = ? AND caught = 1",
                            (user_id, dex)).fetchone():
            raise HuntError("Catch that species first to hunt it.")
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (user_id, KEY, str(dex)))
