"""Breeding, PokeMMO style: two Pokemon go in, both are lost (but a Ditto: it can't be
bred, so it stays), one egg comes out. Coins buy what items do in the games.

  * Parents: a shared egg group and opposite genders, or one Ditto (genderless species only with Ditto). Never two
    Dittos, legendaries / mythicals, the "no-eggs" group (babies too), custom or fused Pokemon, battle pass Pokemon (no_breed). A ♥ favorite can go in, but only once the player confirmed it
    (favorites_ok: the page warns first; a ♥ Ditto needs nothing, it stays).
  * The baby is the first stage of the mother's line (the non-Ditto parent's), level 1.
  * IVs (PokeMMO's rule): DIRECT stats come unchanged from one parent or the other, the rest are the parents' average
    (rounded down). Locks (LOCK_COST each; one per parent, on different stats) pick which stat a parent passes, and
    count toward DIRECT. So two parents with the same IV in a stat always pass it. (No Destiny Knot: it was taken out.)
  * Nature: random, or a parent's (NATURE_COST). Gender: random by species, or chosen (GENDER_COST) when the species
    has both. Ability: the mother's always passes (the parents are lost, so it's never left to chance): her hidden
    ability (HIDDEN_CHANCE, 100%) or her regular one, by its slot (inherit_ability). Shiny: the trainer's odds like the wild (shiny.py), but a shiny
    parent that leaves (not a Ditto) and is of the egg's own family (the same evolution chain) makes it shiny for sure
    (shiny_kept).
  * Every coin spent is gone (the economy's sink): nothing goes to the lottery or to other players.
  * The egg waits in an incubator (INCUBATORS per trainer) for a time set by the species (hatch_hours), shortened by
    BATTLE_MINUTES per battle won (battle_tick, called from battlepass.event), then it is opened (hatch) into the party
    or the box.
Everything about the baby is rolled when the parents go in (stored with the egg), so it can't be re-rolled.
"""

from __future__ import annotations

import json
import random
import time

from pokebot.config import LOGGER
from pokebot.database import db
from pokebot.shiny import roll as shiny_roll
from pokebot.gamedata import GENDER_FEMALE, GENDER_MALE, GENDER_NONE, NATURES, ROLLED_NATURES, STAT_KEYS

BASE_COST = 1_000
LOCK_COST = 2_000
NATURE_COST = 3_000
GENDER_COST = 2_000
DIRECT = 3
HIDDEN_CHANCE = 1.0                 # the mother's hidden ability always passes (so does her regular one)
INCUBATORS = 2
BATTLE_MINUTES = 5
RANKED_MINUTES = 15                 # a ranked win: more progress than any other battle
WARM_ABILITIES = ("flame body", "magma armor")   # one in the party (like in the games) doubles what a battle gives
MIN_HOURS, MAX_HOURS = 2, 8
DITTO = 132
NO_EGGS = "no-eggs"



class BreedError(Exception):
    """A refused breeding; the message is shown to the player (translated)."""


# ---- pure rules (unit tested) ---------------------------------------------------------------------------------------
def cost(locks=0, nature=False, gender=False):
    return BASE_COST + LOCK_COST * locks + NATURE_COST * bool(nature) + GENDER_COST * bool(gender)


def child_ivs(ivs_a, ivs_b, locks=None, rng=random):
    """The baby's IVs. ivs_a / ivs_b: {stat: value}; locks: {stat: "a" | "b"}."""
    locks = dict(locks or {})
    out = {s: (ivs_a if p == "a" else ivs_b).get(s, 0) for s, p in locks.items()}
    free = [s for s in STAT_KEYS if s not in locks]
    for s in rng.sample(free, max(0, DIRECT - len(locks))):
        out[s] = rng.choice((ivs_a, ivs_b)).get(s, 0)
    for s in STAT_KEYS:
        out.setdefault(s, (ivs_a.get(s, 0) + ivs_b.get(s, 0)) // 2)
    return out


def iv_odds(ivs_a, ivs_b, locks=None):
    """What each stat can come out as: {stat: [(iv, chance), ...]} (the preview)."""
    locks = dict(locks or {})
    free = 6 - len(locks)
    direct = (DIRECT - len(locks)) / free if free else 0
    out = {}
    for s in STAT_KEYS:
        if s in locks:
            out[s] = [((ivs_a if locks[s] == "a" else ivs_b).get(s, 0), 1.0)]
            continue
        a, b = ivs_a.get(s, 0), ivs_b.get(s, 0)
        odds = {}
        for iv, p in ((min(a, b), direct / 2), ((a + b) // 2, 1 - direct), (max(a, b), direct / 2)):
            odds[iv] = odds.get(iv, 0) + p
        out[s] = sorted(odds.items())
    return out


def hatch_hours(hatch_counter):
    return max(MIN_HOURS, min(MAX_HOURS, round((hatch_counter or 20) / 10)))


def roll_gender(gender_rate, rng=random):
    if gender_rate == -1:
        return GENDER_NONE
    return GENDER_FEMALE if rng.randint(1, 8) <= gender_rate else GENDER_MALE


def gender_choosable(gender_rate):
    return 0 < (gender_rate if gender_rate is not None else -1) < 8


def compatible(a, b):
    """None when the two can breed, else the reason. a / b: {"dex", "gender", "groups"}."""
    if a["dex"] == DITTO and b["dex"] == DITTO:
        return "Two Ditto can't breed."
    for m in (a, b):
        if NO_EGGS in m["groups"]:
            return "That Pokemon can't breed."
    if DITTO in (a["dex"], b["dex"]):
        return None
    if GENDER_NONE in (a["gender"], b["gender"]):
        return "A genderless Pokemon can only breed with Ditto."
    if a["gender"] == b["gender"]:
        return "The parents need opposite genders."
    if not set(a["groups"]) & set(b["groups"]):
        return "They don't share an egg group."
    return None


def mother_of(a, b):
    """The parent whose species the baby takes: the non-Ditto one, else the female."""
    if a["dex"] == DITTO:
        return "b"
    if b["dex"] == DITTO:
        return "a"
    return "a" if a["gender"] == GENDER_FEMALE else "b"


def shiny_kept(rows, facts, baby_info):
    """True when a shiny parent that leaves (a Ditto stays) is of the egg's family: the egg is shiny then."""
    chain = (baby_info or {}).get("chain")
    return bool(chain) and any(rows[k]["shiny"] and facts[k]["dex"] != DITTO and facts[k].get("chain") == chain for k in rows)


# ---- species data ---------------------------------------------------------------------------------------------------
async def egg_facts(row):
    """Breeding facts of a stored Pokemon (a pokedex row): None when it can never breed."""
    from pokebot.api import get_egg_info, get_pokemon_base
    from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET
    from pokebot.market import _is_custom
    if _is_custom(row) or row["fused_with"] or ("no_breed" in row.keys() and row["no_breed"]):
        return None                                                    # (no_breed: the battle pass' Pokemon)
    base = await get_pokemon_base(row["pokemon_id"])
    info = await get_egg_info(base["species"]) if base else None
    if not info:
        return None
    groups = list(info["egg_groups"]) or [NO_EGGS]
    if info["legendary"] or row["pokemon_id"] in ALL_LEGENDARY_MYTHICAL_SET:
        groups = [NO_EGGS]
    return {"dex": row["pokemon_id"], "gender": row["gender"] or GENDER_NONE, "groups": groups, "species": base["species"],
            "chain": info["chain"]}


def baby_std(base):
    """The regular abilities an egg of this species can hatch with (no event-only ones)."""
    from pokebot.api import normalize_name
    from pokebot.gamedata import EVENT_ABILITIES
    std = base.get("std_abilities") or []
    return [a for a in std if normalize_name(a) not in EVENT_ABILITIES] or std or ["Overgrow"]


def inherit_ability(mom_ability, mom_std, baby_std):
    """The baby's regular ability from the mother's: the same one if the baby's species has it, otherwise the one in the
    same slot (Raichu's 2nd ability -> Pichu's 2nd). None when it can't be told (the caller rolls one)."""
    from pokebot.api import normalize_name
    key = normalize_name(mom_ability or "")
    if not key or not baby_std:
        return None
    for a in baby_std:
        if normalize_name(a) == key:
            return a
    slots = [normalize_name(a) for a in mom_std]
    if key in slots and slots.index(key) < len(baby_std):
        return baby_std[slots.index(key)]
    return None


async def baby_species(species, chain_url):
    """The first stage of a line (Pichu for Raichu)."""
    from pokebot.api import get_evolution_chain
    chain = await get_evolution_chain(chain_url) if chain_url else None
    return (chain or {}).get("species", {}).get("name") or species


def _line_region(node, species, region=None):
    """The region a line's evolution needs on the way to `species` (Clodsire: from Paldean Wooper), or None. Only an
    evolution that exists from the regional form alone counts: Slowbro / Slowking / Persian also come from the normal
    form (a level, a trade), so a Kanto one lays normal babies."""
    from pokebot.evolution import _form_of, regional_variant
    if (node or {}).get("species", {}).get("name") == species:
        return region
    for evo in (node or {}).get("evolves_to", []):
        needs = {regional_variant(_form_of(d)) if _form_of(d) else None for d in evo.get("evolution_details", [])}
        need = next(iter(needs)) if len(needs) == 1 else None    # every way to it needs that one region
        found = _line_region(evo, species, need or region)
        if found:
            return found
    return None


async def baby_form(mom_row, facts):
    """The egg's species and the form it hatches as: the mother's regional form passes (an Alolan Raichu's egg is an
    Alolan Pichu if that exists, else a Pichu; a Paldean Wooper or a Clodsire lays Paldean Woopers; a Perrserker,
    Galarian Meowths). Returns (species, form name)."""
    from pokebot.api import get_evolution_chain, get_pokemon_base
    from pokebot.evolution import regional_form_exists, regional_variant
    species = await baby_species(facts["species"], facts["chain"])
    own = await get_pokemon_base(mom_row["pokemon_id"])
    region = regional_variant((own or {}).get("name"))
    if not region and facts.get("chain"):                       # a regional-only evolution (Clodsire, Sirfetch'd...)
        region = _line_region(((await get_evolution_chain(facts["chain"])) or {}), facts["species"])
    form = f"{species}-{region}" if region and await regional_form_exists(f"{species}-{region}") else species
    return species, form


# ---- the database ---------------------------------------------------------------------------------------------------
def eggs_of(user_id, now=None):
    now = int(time.time() if now is None else now)
    with db() as conn:
        rows = conn.execute("SELECT * FROM eggs WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()
    out = []
    for r in rows:
        data = json.loads(r["data"])
        out.append({"id": r["id"], "species": r["species"], "dex": r["dex_id"], "created_at": r["created_at"],
                    "hatch_at": r["hatch_at"], "ready": r["hatch_at"] <= now, "total": data.get("hours", MIN_HOURS) * 3600,
                    # what was rolled at breed time, to look at while it incubates (the shiny roll stays a surprise)
                    "facts": {k: data.get(k) for k in ("ivs", "nature", "gender", "ability", "hidden")}})
    return out


def incubator_status(user_id, lang="en", ranked=False, now=None):
    """The eggs in the incubators for the battle screens: each one's time left and the battles won it still needs
    (ceil(left / the minutes a win takes off)), or None with no eggs. Never raises."""
    import math
    from pokebot.evolution import evolution_label
    from pokebot.i18n import tr
    try:
        eggs = eggs_of(user_id, now)
        if not eggs:
            return None
        now = int(time.time() if now is None else now)
        with db() as conn:
            per_win = battle_minutes(conn, user_id, ranked)
        out = []
        for e in eggs:
            left = max(0, e["hatch_at"] - now)
            out.append({"name": tr(evolution_label(e["species"]), lang), "left": left, "ready": left == 0,
                        "wins": math.ceil(left / (per_win * 60)), "pct": round(100 * (1 - left / max(1, e["total"])))})
        return {"eggs": out, "per_win": per_win}
    except Exception as e:
        LOGGER.warning("incubator status for %s: %s", user_id, e)
        return None


def warm_party(conn, user_id):
    """True when a party Pokemon has Flame Body (or Magma Armor): eggs hatch twice as fast from battles."""
    marks = ",".join("?" * len(WARM_ABILITIES))
    return bool(conn.execute(f"SELECT 1 FROM pokedex WHERE user_id = ? AND slot IS NOT NULL AND "
                             f"lower(replace(ability, '-', ' ')) IN ({marks}) LIMIT 1", (user_id, *WARM_ABILITIES)).fetchone())


def battle_minutes(conn, user_id, ranked=False):
    return (RANKED_MINUTES if ranked else BATTLE_MINUTES) * (2 if warm_party(conn, user_id) else 1)


def battle_tick(user_id, ranked=False, now=None):
    """A battle won: every egg in an incubator gets closer (BATTLE_MINUTES, RANKED_MINUTES for a ranked win; twice that
    with Flame Body in the party). Never raises."""
    try:
        with db() as conn:
            if not conn.execute("SELECT 1 FROM eggs WHERE user_id = ? LIMIT 1", (user_id,)).fetchone():
                return
            conn.execute("UPDATE eggs SET hatch_at = hatch_at - ? WHERE user_id = ?",
                         (battle_minutes(conn, user_id, ranked) * 60, user_id))
    except Exception as e:
        LOGGER.warning("breeding battle tick for %s: %s", user_id, e)


async def breed(user_id, id_a, id_b, locks=None, nature=None, gender=None, rng=random, now=None, favorites_ok=False):
    """Puts two of the trainer's Pokemon in: they are gone (a Ditto stays: it can't be bred, so it's never used up), the coins are spent, an egg waits. Returns the egg's id.
    locks: {"a": stat or None, "b": stat or None}; nature: "a" / "b" / None; gender: "M" / "F" / None.
    favorites_ok: the player was warned that a ♥ favorite parent will be lost and said yes."""
    from pokebot.checks import ACTIVE_BATTLES, TRADES
    from pokebot.api import get_egg_info, get_pokemon_base
    from pokebot.ownership import close_party_gaps
    from pokebot.items import add_item
    now = int(time.time() if now is None else now)
    if user_id in TRADES:
        raise BreedError("Finish your current battle or trade first!")
    if id_a == id_b:
        raise BreedError("Pick two different Pokemon.")
    locks = {k: v for k, v in (locks or {}).items() if v}
    if any(k not in ("a", "b") or v not in STAT_KEYS for k, v in locks.items()):
        raise BreedError("That doesn't look right. Check the values and try again.")
    if len(locks) == 2 and locks["a"] == locks["b"]:
        raise BreedError("Each parent has to pass a different stat.")
    if nature not in (None, "a", "b") or gender not in (None, GENDER_MALE, GENDER_FEMALE):
        raise BreedError("That doesn't look right. Check the values and try again.")
    with db() as conn:
        rows = {k: conn.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (user_id, i)).fetchone()
                for k, i in (("a", id_a), ("b", id_b))}
    if not rows["a"] or not rows["b"]:
        raise BreedError("That Pokemon isn't yours.")
    if user_id in ACTIVE_BATTLES and any(r["slot"] is not None for r in rows.values()):
        raise BreedError("Your party is in a battle: breed Pokemon from your Box, or finish the battle first.")    # a battle holds the party; boxed parents are free
    facts = {k: await egg_facts(r) for k, r in rows.items()}
    if not facts["a"] or not facts["b"]:
        raise BreedError("That Pokemon can't breed.")
    if not favorites_ok and any(rows[k]["favorite"] and facts[k]["dex"] != DITTO for k in rows):    # (a Ditto stays, so a ♥ one is fine)
        raise BreedError("That's a ♥ favorite: confirm that you want to breed it (it will be gone).")
    why = compatible(facts["a"], facts["b"])
    if why:
        raise BreedError(why)
    mom = mother_of(facts["a"], facts["b"])
    egg_species, species = await baby_form(rows[mom], facts[mom])      # species: the form it hatches as
    base = await get_pokemon_base(species)
    info = await get_egg_info(egg_species)
    if not base or not info:
        raise BreedError("That Pokemon can't breed.")
    if gender and not gender_choosable(info["gender_rate"]):
        raise BreedError("This species' gender can't be chosen.")
    price = cost(len(locks), nature, gender)
    ivs = {k: json.loads(rows[k]["ivs"] or "{}") for k in ("a", "b")}
    by_stat = {stat: who for who, stat in locks.items()}
    baby_ivs = child_ivs(ivs["a"], ivs["b"], by_stat, rng)
    hidden = bool(rows[mom]["is_hidden_ability"]) and bool(base.get("hidden_abilities")) and rng.random() < HIDDEN_CHANCE
    std = baby_std(base)
    mom_base = await get_pokemon_base(rows[mom]["pokemon_id"])
    passed = None if hidden else inherit_ability(rows[mom]["ability"], (mom_base or {}).get("std_abilities") or [], std)
    kept = shiny_kept(rows, facts, info)                           # a shiny parent's: guaranteed, not luck
    from pokebot.shiny_luck import row_is_lucky                    # ...the baby carries that parent's luck (shiny_luck.py)
    kept_lucky = kept and any(row_is_lucky(rows[k], user_id) and facts[k]["dex"] != DITTO
                              and facts[k].get("chain") == info.get("chain") for k in rows)
    data = {"ivs": baby_ivs, "nature": rows[nature]["nature"] if nature else rng.choice(ROLLED_NATURES),
            "gender": gender or roll_gender(info["gender_rate"], rng),
            "ability": base["hidden_abilities"][0] if hidden else passed or rng.choice(std), "hidden": hidden,
            "shiny": kept or shiny_roll(user_id, rng), "shiny_kept": kept, "kept_lucky": kept_lucky, "hours": hatch_hours(info["hatch_counter"]),
            "parents": [rows["a"]["pokemon_name"], rows["b"]["pokemon_name"]], "paid": price}
    with db() as conn:
        if conn.execute("SELECT COUNT(*) FROM eggs WHERE user_id = ?", (user_id,)).fetchone()[0] >= INCUBATORS:
            raise BreedError("Both incubators are busy: hatch an egg first.")
        leaving = [r for k, r in rows.items() if facts[k]["dex"] != DITTO]
        if user_id in ACTIVE_BATTLES and leaving and conn.execute(          # (a battle may have started meanwhile)
                f"SELECT COUNT(*) FROM pokedex WHERE user_id = ? AND slot IS NOT NULL AND id IN ({','.join('?' * len(leaving))})",
                (user_id, *[r["id"] for r in leaving])).fetchone()[0]:
            raise BreedError("Your party is in a battle: breed Pokemon from your Box, or finish the battle first.")
        party = conn.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = ? AND slot IS NOT NULL", (user_id,)).fetchone()[0]
        if party - sum(r["slot"] is not None for r in leaving) < 1:
            raise BreedError("Keep at least one Pokemon in your party.")
        paid = conn.execute("UPDATE trainers SET coins = coins - ? WHERE user_id = ? AND coins >= ?", (price, user_id, price)).rowcount
        if not paid:
            raise BreedError("You don't have enough coins.")
        for r in leaving:                                             # the parents are gone (a Ditto stays); their items stay
            if r["held_item"]:
                add_item(conn, user_id, r["held_item"], 1)
            gone = conn.execute("DELETE FROM pokedex WHERE user_id = ? AND id = ?", (user_id, r["id"])).rowcount
            if not gone:
                raise BreedError("That Pokemon isn't yours.")       # (the transaction rolls back: coins too)
        if any(r["slot"] is not None for r in leaving):
            close_party_gaps(conn, user_id)
        cur = conn.execute("INSERT INTO eggs (user_id, species, dex_id, data, created_at, hatch_at) VALUES (?, ?, ?, ?, ?, ?)",
                           (user_id, species, base["id"], json.dumps(data), now, now + data["hours"] * 3600))
        egg_id = cur.lastrowid
    from pokebot import security
    security.log("breed", user_id, detail=f"{data['parents'][0]} + {data['parents'][1]} -> {species} egg "
                                          f"({sum(v == 31 for v in baby_ivs.values())}x31, {price} coins)")
    return egg_id


async def hatch(user_id, egg_id, now=None):
    """Opens a ready egg: the baby goes to the party (or the box). Returns its pokedex row id and name."""
    from pokebot.builder import build_pokemon
    from pokebot.ownership import add_pokemon
    from pokebot import dex_registry
    now = int(time.time() if now is None else now)
    with db() as conn:
        row = conn.execute("SELECT * FROM eggs WHERE user_id = ? AND id = ?", (user_id, egg_id)).fetchone()
    if not row:
        raise BreedError("That egg isn't yours.")
    if row["hatch_at"] > now:
        raise BreedError("That egg isn't ready yet.")
    data = json.loads(row["data"])
    poke = await build_pokemon(row["species"], level=1, ivs=data["ivs"], nature=data["nature"], shiny=data["shiny"],
                               ability=data["ability"], is_hidden_ability=data["hidden"], gender=data["gender"])
    if not poke:
        raise BreedError("Something went wrong. Please try again.")
    poke["caught_ball"] = None
    kept = bool(data.get("shiny_kept"))
    poke["lucky_shiny"] = bool(data.get("kept_lucky")) if kept else bool(data["shiny"])   # (shiny_luck.py)
    with db() as conn:
        if not conn.execute("DELETE FROM eggs WHERE user_id = ? AND id = ?", (user_id, egg_id)).rowcount:
            raise BreedError("That egg isn't yours.")                # (opened twice at once)
        new_id, slot, box_slot = add_pokemon(conn, user_id, poke, met="egg", to_box=True)   # hatches go to the box
    dex_registry.mark_caught(user_id, poke["id"], poke["shiny"], lucky=poke["lucky_shiny"])
    from pokebot import feed
    if not data.get("shiny_kept"):                                 # a lucky shiny only: a kept one isn't news
        from pokebot.activity_api import chat_mon
        try:
            snap = await chat_mon(user_id, new_id)
        except Exception:
            snap = None
        feed.hatched(user_id, poke, mon=snap)                      # a shiny: Home's feed
    from pokebot.titles import track
    track(user_id, "hatch")
    from pokebot.guild_weekly import mission_event
    mission_event(user_id, "hatch", 1, now)
    if len(data["ivs"]) == 6 and all(v == 31 for v in data["ivs"].values()):
        track(user_id, "hatch_6iv")
    if data["shiny"] and not kept:                                 # a lucky hatch only: a kept one is no luck
        track(user_id, "hatch_shiny")
    return {"id": new_id, "name": poke["name"], "dex": poke["id"], "shiny": bool(poke["shiny"]), "slot": slot,
            "box_slot": box_slot, "ivs": data["ivs"], "nature": data["nature"], "gender": data["gender"],
            "ability": data["ability"], "hidden": data["hidden"]}
