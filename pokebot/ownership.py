"""A trainer's own Pokemon: ids, party slots, box slots, and moving / adding / looking them up.

Layout (see database.POKEDEX_SCHEMA): every trainer has their own group of Pokemon keyed by (user_id, id). A Pokemon is
either in the party (`slot` 1-6) or in the box (`box_slot` 1, 2, 3...), never both. Box slots are stored: they never shift
when another Pokemon leaves, and the lowest free box slot is the next one handed out.
"""

from __future__ import annotations

from pokebot.api import species_label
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
def trainer_name_of(conn, user_id):
    row = conn.execute("SELECT name FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    return row["name"] if row else None


def add_pokemon(conn, user_id, poke, original_ability=None, met=None, to_box=False):
    """Stores a freshly built Pokemon dict for a trainer: first free party slot, otherwise first free box slot.
    to_box: straight to the box (catches), party room or not. `met` (or poke["met"]): where it was met (met.py).
    Returns (id, party_slot or None, box_slot or None)."""
    import json
    new_id = allocate_id(conn, user_id)
    slot = None if to_box else first_free_slot(conn, user_id)
    box_slot = None if slot else first_free_box_slot(conn, user_id)
    conn.execute(
        "INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, exp, moves, ivs, evs, nature, friendship, "
        "slot, box_slot, shiny, ability, is_hidden_ability, gender, tera_type, ball, ot_id, ot_name, met, favorite, "
        "lucky_shiny) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (user_id, new_id, poke["id"], poke["name"], poke["level"], poke["exp"],
         json.dumps([m["slug"] for m in poke["moves"]]), json.dumps(poke["ivs"]), json.dumps(poke["evs"]),
         poke["nature"], 70, slot, box_slot, int(poke["shiny"]),
         original_ability or poke["ability"], int(poke["is_hidden_ability"]), poke["gender"], poke.get("tera_type"),
         poke.get("caught_ball"),                        # the ball it was caught in (its send-out animation)
         user_id, trainer_name_of(conn, user_id),        # its original trainer (OT): trades and gifts keep it
         met or poke.get("met"),
         int(auto_favorite(poke)),                      # shinies and legends start as ♥ favorites (no release by mistake)
         int(lucky_of(poke, met or poke.get("met")))))  # a shiny found by luck (the shiny titles count only those)
    return new_id, slot, box_slot


def lucky_of(poke, met):
    """A new Pokemon's lucky_shiny: a shiny rolled by luck where it was met (shiny_luck.LUCKY_METS); poke["lucky_shiny"]
    says it outright (a hatch kept from a shiny parent: that parent's)."""
    from pokebot.shiny_luck import lucky_met
    if "lucky_shiny" in poke:
        return bool(poke.get("shiny") and poke["lucky_shiny"])
    return bool(poke.get("shiny")) and lucky_met(met)


def auto_favorite(poke):
    """A shiny, or a legendary / mythical / paradox Pokemon / Ultra Beast: it comes in as a ♥ favorite."""
    from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET
    return bool(poke.get("shiny") or poke.get("is_legendary") or poke.get("id") in ALL_LEGENDARY_MYTHICAL_SET)


def strip_item(conn, user_id, pokemon_id):
    """A Pokemon going to the box leaves its held item in the bag (a built-in plate / memory stays: it's part of it).
    Saved teams remember their members' items and give them back when loaded (teams.load). Returns the slug or None."""
    from pokebot.items import ITEMS, add_item
    row = conn.execute("SELECT held_item FROM pokedex WHERE user_id = ? AND id = ?", (user_id, pokemon_id)).fetchone()
    item = row["held_item"] if row else None
    if not item or ITEMS.get(item, {}).get("built_in"):
        return None
    add_item(conn, user_id, item, 1)
    conn.execute("UPDATE pokedex SET held_item = NULL WHERE user_id = ? AND id = ?", (user_id, pokemon_id))
    return item


def strip_boxed_items_once():
    """Once: every boxed Pokemon's held item goes to its trainer's bag (the rule above, for those boxed before it).
    Returns how many, or None when it already ran."""
    from pokebot.items import ITEMS
    from pokebot.database import db
    with db() as conn:
        if conn.execute("SELECT 1 FROM market_meta WHERE key = 'boxed_items_stripped'").fetchone():
            return None
        rows = conn.execute("SELECT user_id, id, held_item FROM pokedex WHERE slot IS NULL AND box_slot IS NOT NULL "
                            "AND held_item IS NOT NULL AND held_item != ''").fetchall()
        n = 0
        for r in rows:
            if not ITEMS.get(r["held_item"], {}).get("built_in"):
                n += bool(strip_item(conn, r["user_id"], r["id"]))
        conn.execute("INSERT INTO market_meta (key, value) VALUES ('boxed_items_stripped', 1)")
    return n


def send_to_box(conn, user_id, pokemon_id):
    """Party -> lowest free box slot, its held item to the bag. Returns the box slot."""
    box_slot = first_free_box_slot(conn, user_id)
    conn.execute("UPDATE pokedex SET slot = NULL, box_slot = ? WHERE user_id = ? AND id = ?", (box_slot, user_id, pokemon_id))
    strip_item(conn, user_id, pokemon_id)
    return box_slot


def take_from_box(conn, user_id, pokemon_id, party_slot):
    """Box -> the given (free) party slot; the box slot it leaves stays empty."""
    conn.execute("UPDATE pokedex SET slot = ?, box_slot = NULL WHERE user_id = ? AND id = ?", (party_slot, user_id, pokemon_id))


def swap_party_box(conn, user_id, party_id, party_slot, box_id, box_slot):
    """A party Pokemon and a boxed one trade places: the boxed one takes the party slot, the party one takes over the
    box slot (so nothing else in the box moves) and its held item goes to the bag. Goes through a spare box slot so the unique constraints hold."""
    spare = first_free_box_slot(conn, user_id)
    conn.execute("UPDATE pokedex SET slot = NULL, box_slot = ? WHERE user_id = ? AND id = ?", (spare, user_id, party_id))
    conn.execute("UPDATE pokedex SET slot = ?, box_slot = NULL WHERE user_id = ? AND id = ?", (party_slot, user_id, box_id))
    conn.execute("UPDATE pokedex SET box_slot = ? WHERE user_id = ? AND id = ?", (box_slot, user_id, party_id))
    strip_item(conn, user_id, party_id)                 # the one going to the box leaves its item in the bag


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


def party_slot(target):
    """None / "" -> 1 (the lead); "1".."6" -> that slot; anything else (a name, 7, "box") -> None."""
    text = "" if target is None else str(target).strip()
    if not text:
        return 1
    return int(text) if text.isdigit() and 1 <= int(text) <= PARTY_SIZE else None


def find_owned(user_id, target=None):
    """The Pokemon in party slot `target` (1-6, default 1 = the lead), or None. Commands never pick a Pokemon by name:
    two Pokemon can share one, so the party slot is the only unambiguous choice."""
    slot = party_slot(target)
    if slot is None:
        return None
    with db() as conn:
        return conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot = ? LIMIT 1",
                            (user_id, slot)).fetchone()


async def party_target(ctx, target=None):
    """find_owned for commands: when there is no Pokemon to use it tells the player why and returns None. `box 5`
    (`caja 5`) picks Box Slot 5 instead of a party slot."""
    words = str(target or "").split()
    if len(words) == 2 and words[0].lower() in ("box", "caja") and words[1].isdigit():
        row = get_box_pokemon(ctx.author.id, int(words[1]))
        if not row:
            await ctx.send(f"You don't have a Pokemon in Box Slot #{words[1]}.")
        return row
    slot = party_slot(target)
    if slot is None:
        await ctx.send(f"**{target}** isn't a party slot: use a number from 1 to 6 (slot 1 is your lead).")
        return None
    row = find_owned(ctx.author.id, slot)
    if not row:
        await ctx.send(f"Your Party Slot {slot} is empty!")
    return row


# ---- fusions (Kyurem, Calyrex, Necrozma) ------------------------------------------------------------------
# While fused, the partner (Zekrom, Glastrier, Solgaleo...) is not in the party or box: its whole row is kept in the
# fused Pokemon's `fused_with` column, and comes back to the box, exactly as it was, when they are unfused. A trade
# moves the fused Pokemon with its partner inside.
FUSION_KEEP = ("pokemon_id", "pokemon_name", "level", "exp", "moves", "ivs", "evs", "nature", "friendship", "shiny",
               "ability", "is_hidden_ability", "gender", "held_item", "nickname", "form", "tera_type", "battle_level",
               "ot_id", "ot_name", "no_breed", "met", "lucky_shiny")


def find_fusion_partner(conn, user_id, partner_dex, exclude_id):
    """The Pokemon of `partner_dex` the fusion takes: a box one first (lowest slot), then a party one."""
    return conn.execute(
        "SELECT * FROM pokedex WHERE user_id = ? AND pokemon_id = ? AND id != ? AND fused_with IS NULL "
        "ORDER BY (box_slot IS NULL), box_slot, slot LIMIT 1", (user_id, partner_dex, exclude_id)).fetchone()


def absorb_partner(conn, user_id, fused_id, partner):
    """The partner leaves the party / box and is kept inside the fused Pokemon."""
    import json
    keep = {k: partner[k] for k in FUSION_KEEP if k in partner.keys()}
    conn.execute("DELETE FROM pokedex WHERE user_id = ? AND id = ?", (user_id, partner["id"]))
    conn.execute("UPDATE pokedex SET fused_with = ? WHERE user_id = ? AND id = ?", (json.dumps(keep), user_id, fused_id))
    if partner["slot"]:
        close_party_gaps(conn, user_id)


def release_partner(conn, user_id, fused_row):
    """Unfusing: the partner comes back (first free box slot), as it was. Returns its name, or None when there was
    none kept (Pokemon fused before partners were kept)."""
    import json
    # read from the database, not from `fused_row`: a row read before an await may be stale, and giving the partner
    # back from it twice (two unfuse requests at once) would duplicate it
    now = conn.execute("SELECT fused_with FROM pokedex WHERE user_id = ? AND id = ?", (user_id, fused_row["id"])).fetchone()
    raw = now["fused_with"] if now else None
    if not raw:
        return None
    keep = json.loads(raw)
    cols = {**keep, "user_id": user_id, "id": allocate_id(conn, user_id), "slot": None,
            "box_slot": first_free_box_slot(conn, user_id)}
    conn.execute(f"INSERT INTO pokedex ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", list(cols.values()))
    conn.execute("UPDATE pokedex SET fused_with = NULL WHERE user_id = ? AND id = ?", (user_id, fused_row["id"]))
    return keep.get("nickname") or keep["pokemon_name"]
