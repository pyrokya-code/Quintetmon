"""Quintetos: the training currency. They replace the Mints, Bottle Caps, Ability Capsule and Ability Patch: wherever one
of those used to drop (the daily and vote roulettes, battle loot, the battle pass...), the same roll now gives Quintetos
(PRIZES: a Mint's slot the fewest, the legendary items' the most). They are spent in the Activity (a Pokemon's page, Edit
with Quintetos) on its IVs, nature, ability and gender. They can't be traded or bought: only played for.

Balance (worked out with the drop tables): a player who claims the daily reward and votes once a day
earns about 350 a month (~165 of it from the vote roulette, ~70 from the battle pass; Dec 16-17: no 12 / 15 in the roulettes and the 5 made rare), daily only about 215. A "perfect"
Pokemon from a fresh catch (6 IVs from ~15 to 31, its nature, its Hidden Ability, its gender) costs about 220, so that
player makes 2-3 a month (a bred one, with some 31s already, costs less; that's breeding's reward).

Stored in trainers.quintetos. A reward hands out a "quintetos-N" pseudo item (ITEMS, category "currency", so the
roulettes, loot lines and the pass can show it like any prize): items.add_item turns it into N Quintetos.
"""

from __future__ import annotations

import json
import math

from pokebot.config import LOGGER
from pokebot.database import db
from pokebot.gamedata import ALL_TYPE_NAMES, FREE_NATURES, GENDER_FEMALE, GENDER_MALE, NATURES, STAT_KEYS

# what each retired item is worth now (a Mint the fewest, the legendary ones the most)
MINT_VALUE, SILVER_CAP_VALUE, CAPSULE_VALUE, PATCH_VALUE, GOLD_CAP_VALUE = 1, 3, 5, 12, 15
RETIRED = {"silver-bottle-cap": SILVER_CAP_VALUE, "ability-capsule": CAPSULE_VALUE, "ability-patch": PATCH_VALUE,
           "gold-bottle-cap": GOLD_CAP_VALUE}
BOSS_VALUE = 10            # a world boss win: a fixed prize (Dec 16), no roulette
# 12 / 15 stay prizes for the battle pass (and packs already won); no roulette holds them since Dec 16
PRIZES = (MINT_VALUE, SILVER_CAP_VALUE, CAPSULE_VALUE, BOSS_VALUE, PATCH_VALUE, GOLD_CAP_VALUE)

TERA_TYPES = [*ALL_TYPE_NAMES, "Stellar"]

# prices
IV_POINT_COST = 1.5        # per IV point raised (lowering is free); 0 -> 31 on one stat = 47
NATURE_COST = 30
ABILITY_COST = 15          # to one of its regular abilities
HIDDEN_ABILITY_COST = 40   # to its Hidden Ability
GENDER_COST = 10

MARK = "quintetos_convert_2026_12"


def prize_slug(amount):
    return f"quintetos-{amount}"


def retired_value(slug):
    """Quintetos a retired training item is worth now (0 for any other item)."""
    slug = str(slug or "")
    if slug.endswith("-mint"):
        return MINT_VALUE
    return RETIRED.get(slug, 0)


def balance(user_id):
    with db() as conn:
        row = conn.execute("SELECT quintetos FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    return int(row["quintetos"] or 0) if row else 0


def add(conn, user_id, amount):
    conn.execute("UPDATE trainers SET quintetos = COALESCE(quintetos, 0) + ? WHERE user_id = ?", (int(amount), user_id))


def costs():
    """The price list (the Activity's editor shows the total as you pick)."""
    return {"iv_point": IV_POINT_COST, "nature": NATURE_COST, "ability": ABILITY_COST, "hidden": HIDDEN_ABILITY_COST,
            "gender": GENDER_COST}


class EditError(Exception):
    pass


def _fold(text):
    return "".join(ch for ch in str(text or "").lower() if ch.isalnum())


DITTO = 132                # breeding.DITTO: its IVs can't be edited (it stays after breeding)


def iv_cost(old, new):
    raised = sum(max(0, int(new.get(k, old.get(k, 0))) - int(old.get(k, 0))) for k in STAT_KEYS)
    return math.ceil(raised * IV_POINT_COST)


def plan(row, base, gender_rate, changes):
    """Pure: (cost, updates, lines) for `changes` ({"ivs": {stat: 0-31}, "nature", "ability", "gender"}) on a pokedex
    row. `base` is the species' cached data (std_abilities / hidden_abilities), `gender_rate` PokeAPI's (-1 genderless,
    0 male only, 8 female only). Raises EditError when something can't be done."""
    from pokebot.gamedata import EVENT_ABILITIES
    cost, updates, lines = 0, {}, []
    old_ivs = json.loads(row["ivs"] or "{}") if isinstance(row["ivs"], str) else dict(row["ivs"] or {})
    if changes.get("ivs"):
        new_ivs = dict(old_ivs)
        for k, v in changes["ivs"].items():
            if k not in STAT_KEYS:
                raise EditError("That stat doesn't exist.")
            try:
                v = int(v)
            except (TypeError, ValueError):
                raise EditError("An IV goes from 0 to 31.")
            if not 0 <= v <= 31:
                raise EditError("An IV goes from 0 to 31.")
            new_ivs[k] = v
        if new_ivs != old_ivs and "pokemon_id" in row.keys() and row["pokemon_id"] == DITTO:          # it never leaves a breeding: no bought 31s
            raise EditError("Ditto's IVs can't be changed: it stays after breeding, so they only come from catching it.")
        if new_ivs != old_ivs:
            cost += iv_cost(old_ivs, new_ivs)
            updates["ivs"] = json.dumps({k: new_ivs.get(k, 0) for k in STAT_KEYS})
            lines.append("IVs: " + " / ".join(str(new_ivs.get(k, 0)) for k in STAT_KEYS))
    nature = changes.get("nature")
    if nature and nature != row["nature"]:
        if nature not in NATURES:
            raise EditError("That nature doesn't exist.")
        cost += 0 if nature in FREE_NATURES else NATURE_COST
        updates["nature"] = nature
        lines.append(f"Nature: {nature}")
    ability = changes.get("ability")
    if ability and _fold(ability) != _fold(row["ability"]):
        if _fold(row["ability"]) in {_fold(a) for a in EVENT_ABILITIES}:
            raise EditError("Its ability is an event ability: it can't be changed.")
        regular = [a for a in dict.fromkeys((base or {}).get("std_abilities") or [])
                   if _fold(a) not in {_fold(e) for e in EVENT_ABILITIES}]
        hidden = list(dict.fromkeys((base or {}).get("hidden_abilities") or []))
        pick = next((a for a in hidden if _fold(a) == _fold(ability)), None)
        if pick is not None:
            cost += HIDDEN_ABILITY_COST
            updates.update(ability=pick, is_hidden_ability=1)
        else:
            pick = next((a for a in regular if _fold(a) == _fold(ability)), None)
            if pick is None:
                raise EditError("That Pokemon can't have that ability.")
            cost += ABILITY_COST
            updates.update(ability=pick, is_hidden_ability=0)
        lines.append(f"Ability: {pick}")
    gender = changes.get("gender")
    if gender and gender != row["gender"]:
        if gender not in (GENDER_MALE, GENDER_FEMALE) or not (0 < (gender_rate if gender_rate is not None else -1) < 8):
            raise EditError("That Pokemon's gender can't be changed.")
        cost += GENDER_COST
        updates["gender"] = gender
        lines.append(f"Gender: {'male' if gender == GENDER_MALE else 'female'}")
    tera = changes.get("tera")
    if tera and tera != row["tera_type"]:                  # the Tera Type: free (the Tera Shards are gone)
        from pokebot.training import tera_change
        if tera not in TERA_TYPES:
            raise EditError("That type doesn't exist.")
        name = row["nickname"] if "nickname" in row.keys() and row["nickname"] else row["pokemon_name"]
        ok, msg, change = tera_change(row["tera_type"], tera, name, tera_lock_key(base))
        if not ok:
            raise EditError(msg)
        updates.update(change)
        lines.append(f"Tera Type: {tera}")
    if not updates:
        raise EditError("Nothing to change.")
    return cost, updates, lines


def tera_lock_key(base):
    """What decides a fixed Tera Type (Ogerpon's masks, Terapagos): the form it is in, else its species."""
    from pokebot.gamedata import fixed_tera_type
    base = base or {}
    return base.get("name") if fixed_tera_type(base.get("name")) else base.get("species")


async def _species(row):
    """(base, gender_rate) of the form a stored Pokemon is in now."""
    from pokebot.api import get_egg_info, get_pokemon_base
    from pokebot.formchange import form_slug
    key = (form_slug(row["pokemon_id"], row["form"]) if row["form"] else None) or row["pokemon_id"]
    base = await get_pokemon_base(key)                      # the abilities of the form it is in now
    if base is None and key != row["pokemon_id"]:
        base = await get_pokemon_base(row["pokemon_id"])
    if base is None:
        raise EditError("Something went wrong. Please try again.")
    info = await get_egg_info(base["species"])
    return base, (info or {}).get("gender_rate", -1)


def tera_choosable(row, base):
    from pokebot.gamedata import NO_TERA_SPECIES, fixed_tera_type
    key = tera_lock_key(base)
    return not (fixed_tera_type(key) or key in NO_TERA_SPECIES)


async def options(user_id, mon_id):
    """What the Activity's editor offers for one Pokemon: its current values, the abilities it can have (regular and
    Hidden), whether its gender can change, the prices and the player's balance."""
    from pokebot.gamedata import EVENT_ABILITIES
    with db() as conn:
        row = conn.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (user_id, mon_id)).fetchone()
    if not row:
        raise EditError("That Pokemon isn't yours.")
    base, gender_rate = await _species(row)
    event = {_fold(e) for e in EVENT_ABILITIES}
    locked = _fold(row["ability"]) in event
    regular = [a for a in dict.fromkeys(base.get("std_abilities") or []) if _fold(a) not in event]
    hidden = [a for a in dict.fromkeys(base.get("hidden_abilities") or []) if _fold(a) not in {_fold(r) for r in regular}]
    ivs = json.loads(row["ivs"] or "{}")
    return {"id": row["id"], "name": row["nickname"] or row["pokemon_name"], "balance": balance(user_id), "costs": costs(),
            "ivs": {k: int(ivs.get(k, 0)) for k in STAT_KEYS}, "ivs_locked": row["pokemon_id"] == DITTO, "nature": row["nature"], "ability": row["ability"],
            "hidden": bool(row["is_hidden_ability"]), "gender": row["gender"],
            "evs": json.loads(row["evs"] or "{}") if "evs" in row.keys() else {},          # boxed ones too (the page)
            "abilities": [] if locked else [{"name": a, "hidden": False} for a in regular] + [{"name": a, "hidden": True} for a in hidden],
            "gender_choosable": 0 < (gender_rate if gender_rate is not None else -1) < 8,
            "natures": list(NATURES), "free_natures": list(FREE_NATURES), "tera_type": row["tera_type"], "tera_types": TERA_TYPES,
            "tera_locked": not tera_choosable(row, base)}


async def edit(user_id, mon_id, changes):
    """Spends Quintetos on one of the player's Pokemon. Returns {"cost", "balance", "lines"}. The price and the checks
    are worked out again inside the write, from the row as it is then (another device may have changed it)."""
    from pokebot.checks import ACTIVE_BATTLES, TRADES
    if user_id in ACTIVE_BATTLES or user_id in TRADES:
        raise EditError("Finish your current battle or trade first!")
    with db() as conn:
        row = conn.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (user_id, mon_id)).fetchone()
    if not row:
        raise EditError("That Pokemon isn't yours.")
    base, gender_rate = await _species(row)
    with db() as conn:
        row = conn.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (user_id, mon_id)).fetchone()
        if not row:
            raise EditError("That Pokemon isn't yours.")
        cost, updates, lines = plan(row, base, gender_rate, changes)
        paid = conn.execute("UPDATE trainers SET quintetos = quintetos - ? WHERE user_id = ? AND quintetos >= ?",
                            (cost, user_id, cost)).rowcount
        if not paid:
            raise EditError("You don't have enough Quintetos.")
        cols = ", ".join(f"{k} = ?" for k in updates)
        conn.execute(f"UPDATE pokedex SET {cols} WHERE user_id = ? AND id = ?", (*updates.values(), user_id, mon_id))
        left = conn.execute("SELECT quintetos FROM trainers WHERE user_id = ?", (user_id,)).fetchone()["quintetos"]
    from pokebot import security
    security.log("quintetos", user_id, detail=f"#{mon_id} {row['pokemon_name']}: {'; '.join(lines)} ({cost})")
    return {"cost": cost, "balance": left, "lines": lines}


def convert_retired_once():
    """Once: every retired item in a bag, and on the market (its listing ends), becomes Quintetos for its owner.
    Returns {user_id: Quintetos given}, or None when it already ran."""
    return _convert_once(MARK, retired_value, "the retired training items")


TERA_MARK = "tera_shards_gone_2026_12"
TERA_SHARD_VALUE = 1       # a Tera Shard (gone: the Tera Type changes for free) is worth a Mint's Quinteto


def tera_shard_value(slug):
    return TERA_SHARD_VALUE if str(slug or "").endswith("-tera-shard") else 0


def convert_tera_shards_once():
    """Once: every Tera Shard in a bag or on the market becomes TERA_SHARD_VALUE Quintetos for its owner."""
    return _convert_once(TERA_MARK, tera_shard_value, "the Tera Shards")


def _convert_once(mark, retired_value, what):
    """Items `retired_value` prices (bags and market listings) -> Quintetos for their owners, once per `mark`."""
    with db() as conn:
        if conn.execute("SELECT 1 FROM market_meta WHERE key = ?", (mark,)).fetchone():
            return None
        given = {}
        for r in conn.execute("SELECT user_id, item_slug, quantity FROM items WHERE quantity > 0").fetchall():
            value = retired_value(r["item_slug"])
            if value:
                given[r["user_id"]] = given.get(r["user_id"], 0) + value * r["quantity"]
        for r in conn.execute("SELECT seller_id, item_slug, quantity FROM market_listings").fetchall():
            value = retired_value(r["item_slug"])
            if value:
                given[r["seller_id"]] = given.get(r["seller_id"], 0) + value * r["quantity"]
        slugs = {r[0] for r in conn.execute("SELECT DISTINCT item_slug FROM items UNION "
                                             "SELECT DISTINCT item_slug FROM market_listings") if retired_value(r[0])}
        for slug in slugs:
            conn.execute("DELETE FROM items WHERE item_slug = ?", (slug,))
            conn.execute("DELETE FROM market_listings WHERE item_slug = ?", (slug,))
        for uid, amount in given.items():
            add(conn, uid, amount)
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, 1)", (mark,))
    if given:
        LOGGER.info("Quintetos: converted %s of %d trainer(s) (%d Quintetos)", what, len(given), sum(given.values()))
    return given
