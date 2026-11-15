"""A trainer's own Pokemon: ids, party slots, box slots, and moving / adding / looking them up.

Layout (see database.POKEDEX_SCHEMA): every trainer has their own group of Pokemon keyed by (user_id, id). A Pokemon is
either in the party (`slot` 1-6) or in the box (`box_slot` 1, 2, 3...), never both. Box slots are stored: they never shift
when another Pokemon leaves, and the lowest free box slot is the next one handed out.
"""

from __future__ import annotations

from pokebot.api import normalize_name, species_label
from pokebot.builder import OWNED_COLS
from pokebot.database import db

PARTY_SIZE = 6


# ---- finding places -------------------------------------------------------------------------------------
def first_free_slot(conn, user_id):
    """Lowest free party slot (1-6) or None."""
    used = {r["slot"] for r in conn.execute("SELECT slot FROM pokedex WHERE user_id = ? AND slot IS NOT NULL", (user_id,))}
    return next((s for s in range(1, PARTY_SIZE + 1) if s not in used), None)


def first_free_box_slot(conn, user_id):
    """Lowest unused box slot: a slot left empty by a release is filled before the box grows."""
    used = {r["box_slot"] for r in conn.execute("SELECT box_slot FROM pokedex WHERE user_id = ? AND box_slot IS NOT NULL", (user_id,))}
    n = 1
    while n in used:
        n += 1
    return n


def allocate_id(conn, user_id):
    """Next Pokemon id of this trainer (1, 2, 3...; an id is never reused). The UPDATE comes first so concurrent
    allocations queue up on SQLite's write lock instead of handing out the same number."""
    cur = conn.execute("UPDATE trainers SET next_poke_id = COALESCE(next_poke_id, 1) + 1 WHERE user_id = ?", (user_id,))
    if cur.rowcount:
        return conn.execute("SELECT next_poke_id FROM trainers WHERE user_id = ?", (user_id,)).fetchone()["next_poke_id"] - 1
    return conn.execute("SELECT COALESCE(MAX(id), 0) + 1 AS n FROM pokedex WHERE user_id = ?", (user_id,)).fetchone()["n"]


# ---- adding / moving ------------------------------------------------------------------------------------
def add_pokemon(conn, user_id, poke, original_ability=None):
    """Stores a freshly built Pokemon dict for a trainer: first free party slot, otherwise first free box slot.
    Returns (id, party_slot or None, box_slot or None)."""
    import json
    new_id = allocate_id(conn, user_id)
    slot = first_free_slot(conn, user_id)
    box_slot = None if slot else first_free_box_slot(conn, user_id)
    conn.execute(
        "INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, exp, moves, ivs, evs, nature, friendship, "
        "slot, box_slot, shiny, ability, is_hidden_ability, gender) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (user_id, new_id, poke["id"], poke["name"], poke["level"], poke["exp"],
         json.dumps([m["slug"] for m in poke["moves"]]), json.dumps(poke["ivs"]), json.dumps(poke["evs"]),
         poke["nature"], 70, slot, box_slot, int(poke["shiny"]),
         original_ability or poke["ability"], int(poke["is_hidden_ability"]), poke["gender"]))
    return new_id, slot, box_slot


def send_to_box(conn, user_id, pokemon_id):
    """Party -> lowest free box slot. Returns the box slot."""
    box_slot = first_free_box_slot(conn, user_id)
    conn.execute("UPDATE pokedex SET slot = NULL, box_slot = ? WHERE user_id = ? AND id = ?", (box_slot, user_id, pokemon_id))
    return box_slot


def take_from_box(conn, user_id, pokemon_id, party_slot):
    """Box -> the given (free) party slot; the box slot it leaves stays empty."""
    conn.execute("UPDATE pokedex SET slot = ?, box_slot = NULL WHERE user_id = ? AND id = ?", (party_slot, user_id, pokemon_id))


def swap_party_box(conn, user_id, party_id, party_slot, box_id, box_slot):
    """A party Pokemon and a boxed one trade places: the boxed one takes the party slot, the party one takes over the
    box slot (so nothing else in the box moves). Goes through a spare box slot so the unique constraints hold."""
    spare = first_free_box_slot(conn, user_id)
    conn.execute("UPDATE pokedex SET slot = NULL, box_slot = ? WHERE user_id = ? AND id = ?", (spare, user_id, party_id))
    conn.execute("UPDATE pokedex SET slot = ?, box_slot = NULL WHERE user_id = ? AND id = ?", (party_slot, user_id, box_id))
    conn.execute("UPDATE pokedex SET box_slot = ? WHERE user_id = ? AND id = ?", (box_slot, user_id, party_id))


def swap_party_slots(conn, user_id, a, b):
    """Swaps two party Pokemon: a and b are (id, slot) pairs."""
    (a_id, a_slot), (b_id, b_slot) = a, b
    conn.execute("UPDATE pokedex SET slot = NULL, box_slot = ? WHERE user_id = ? AND id = ?", (first_free_box_slot(conn, user_id), user_id, a_id))
    conn.execute("UPDATE pokedex SET slot = ? WHERE user_id = ? AND id = ?", (a_slot, user_id, b_id))
    conn.execute("UPDATE pokedex SET slot = ?, box_slot = NULL WHERE user_id = ? AND id = ?", (b_slot, user_id, a_id))


def close_party_gaps(conn, user_id):
    """Keeps the party contiguous (1, 2, 3...) after someone left it. Box slots are never renumbered."""
    left = conn.execute("SELECT id FROM pokedex WHERE user_id = ? AND slot IS NOT NULL ORDER BY slot", (user_id,)).fetchall()
    for new_slot, m in enumerate(left, 1):
        conn.execute("UPDATE pokedex SET slot = ? WHERE user_id = ? AND id = ?", (new_slot, user_id, m["id"]))


# ---- looking up -----------------------------------------------------------------------------------------
def get_box_pokemon(user_id, box_slot: int):
    """The Pokemon stored in this box slot, or None (also when the slot is empty)."""
    if box_slot < 1:
        return None
    with db() as conn:
        return conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND box_slot = ?",
                            (user_id, box_slot)).fetchone()


# SQL twin of normalize_name for the stored species name ("Mr. Mime" / "Zuper Ampharos" -> "mr-mime" / "zuper-ampharos")
NAME_KEY_SQL = "REPLACE(REPLACE(REPLACE(LOWER(pokemon_name), ' ', '-'), '.', ''), '''', '')"


def relabel_species_names():
    """Rewrites stored species names in today's display form ("Zuper-ampharos" -> "Zuper Ampharos"). Returns rows changed."""
    changed = 0
    with db() as conn:
        for row in conn.execute("SELECT DISTINCT pokemon_name FROM pokedex").fetchall():
            name = row["pokemon_name"]
            label = species_label(name)
            if label != name:
                changed += conn.execute("UPDATE pokedex SET pokemon_name = ? WHERE pokemon_name = ?", (label, name)).rowcount
    return changed


def find_owned(user_id, target=None):
    with db() as conn:
        if not target:
            return conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot = 1 LIMIT 1", (user_id,)).fetchone()
        target_str = str(target).strip()
        if target_str.isdigit() and 1 <= int(target_str) <= PARTY_SIZE:
            return conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot = ? LIMIT 1",
                                (user_id, int(target_str))).fetchone()
        row = conn.execute(
            f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND {NAME_KEY_SQL} = ? "
            "ORDER BY slot IS NULL, slot, id DESC LIMIT 1", (user_id, normalize_name(target_str))).fetchone()
        if row:
            return row
        return conn.execute(            # not a species name: maybe a nickname
            f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND LOWER(nickname) = ? "
            "ORDER BY slot IS NULL, slot, id DESC LIMIT 1", (user_id, target_str.lower())).fetchone()
