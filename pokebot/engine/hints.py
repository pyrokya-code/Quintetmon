"""What the move buttons tell the player before they pick (the Activity): the move's real type and how well it does
against the foe on the field, as far as the player can know it. Its type chart: the same special cases as calc_damage
(Scrappy, Foresight, Freeze-Dry, Flying Press, Ring Target, Delta Stream, Stellar). An ability that blocks the move
(Levitate, Flash Fire, Volt Absorb, Soundproof...) only counts once the foe's ability was revealed in this battle, and an
Air Balloon once it was seen. Nothing here changes the battle.
"""

from __future__ import annotations

from pokebot.api import normalize_name
from pokebot.engine.core import ab, avoids_move, it, move_type_for
from pokebot.engine.stats import TYPE_CHART, calc_stats, get_type_multiplier

SPEED_MOVES = ("gyro-ball", "electro-ball")          # their power hangs on the foe's Speed stat, which is never shown
UNKNOWN_ITEM = "leftovers"                            # stands for "some item" when the foe's item wasn't seen


def possible_abilities(p):
    """The abilities `p`'s species (its current form) can have, regular and hidden; None under an Illusion (the
    disguise's would be a guess, the real one's a giveaway)."""
    if p.get("illusion"):
        return None
    data = (p.get("forms") or {}).get(p.get("form") or "base") or {}
    names = list(dict.fromkeys((data.get("std_abilities") or []) + (data.get("hidden_abilities") or [])))
    if p.get("ability") and normalize_name(p["ability"]) not in {normalize_name(n) for n in names}:
        names.append(p["ability"])                     # an event ability, a form that kept its old one...
    return names or None


def known_ability_of(p):
    """The foe's ability as the player knows it: revealed in this battle, or the only one its species can have."""
    if p.get("ability_revealed"):
        return p.get("ability")
    names = possible_abilities(p)
    return names[0] if names and len(names) == 1 else None


def item_known(p):
    """Whether the player knows what the foe holds: an item seen in this battle, or none left after losing its own."""
    held = p.get("held_item")
    return bool(held and p.get("item_revealed") == held) or bool(p.get("start_item") and not held)


def speed_range(p):
    """The lowest and highest Speed stat `p` could have at its level (0 IVs, no EVs, a slowing nature .. 31 IVs, 252
    EVs, a speeding one), always including its real one."""
    real = p.get("speed") or 1
    base = p.get("base_stats")
    if not base:
        return real, real
    lo = calc_stats(base, p["level"], {k: 0 for k in base}, "Brave", {})["speed"]
    hi = calc_stats(base, p["level"], {k: 31 for k in base}, "Timid", {"speed": 252})["speed"]
    return min(lo, real), max(hi, real)


def power_range(att, dfn, move, field):
    """The power a move would hit the foe with, as (low, high) over what the player can't know about the foe: its Speed
    stat (Gyro Ball, Electro Ball), an unrevealed ability (Heavy / Light Metal for Low Kick, Heavy Slam...) and an
    unseen item (Knock Off). (p, p) when it's certain; None for status moves."""
    from pokebot.engine.damage import shown_power
    if move.get("class") == "status":
        return None
    foes = [dfn]
    if not known_ability_of(dfn):
        names = possible_abilities(dfn) or [dfn.get("ability")]
        foes = [{**f, "ability": a} for f in foes for a in names]
    if not item_known(dfn):
        foes = [{**f, "held_item": i} for f in foes for i in (None, UNKNOWN_ITEM)]
    if move.get("slug") in SPEED_MOVES:
        foes = [{**f, "speed": v} for f in foes for v in speed_range(dfn)]
    got = [x for x in (shown_power(att, f, move, field) for f in foes) if x]
    return (min(got), max(got)) if got else None


def move_hint(att, dfn, move, field):
    """{"type": the move's type now, "mult": x0 / x0.25 ... x4 or None (status), "immune": the blocking ability or item
    (by name) or None}."""
    field = field or {}
    mtype = move_type_for(att, move, field)
    out = {"type": mtype, "mult": None, "immune": None}
    if dfn is None or dfn.get("current_hp", 0) <= 0:
        return out
    look = dfn.get("illusion") or {}
    shown = {**dfn, "types": look.get("types") or dfn.get("types")}
    known_ability = bool(known_ability_of(dfn)) and not look
    known_item = dfn.get("held_item") and dfn.get("item_revealed") == dfn.get("held_item")
    probe = shown if known_ability else {**shown, "ability": None}
    if not known_item and it(probe) == "air-balloon":
        probe = {**probe, "held_item": None}
    reason = avoids_move(att, probe, move, field)
    if reason:
        out["immune"] = "Air Balloon" if reason == "air-balloon" else (dfn.get("ability") or reason)
        out["mult"] = 0 if move.get("class") != "status" else None
        return out
    if move.get("class") == "status":
        return out
    slug, a_hab = move.get("slug", ""), ab(att)
    d_types = list(shown["types"] or [])
    ignore = it(probe) == "ring-target" or (mtype == "Ground" and it(probe) == "iron-ball")
    if a_hab in ("scrappy", "minds-eye") and mtype in ("Normal", "Fighting"):
        d_types = [t for t in d_types if t != "Ghost"] or ["Normal"]
    if dfn.get("identified") and mtype in ("Normal", "Fighting"):
        d_types = [t for t in d_types if t != "Ghost"] or ["Normal"]
    if dfn.get("miracle_eye") and mtype == "Psychic":
        d_types = [t for t in d_types if t != "Dark"] or ["Normal"]
    mult = get_type_multiplier(mtype, d_types, ignore_immunity=ignore)
    if mtype == "Stellar":
        mult = 2.0 if dfn.get("terastallized") else 1.0
    if slug == "freeze-dry" and "Water" in d_types:
        mult *= 4
    if slug == "flying-press":
        mult *= get_type_multiplier("Flying", d_types)
    if field.get("primal") == "wind" and "Flying" in d_types and TYPE_CHART.get(mtype, {}).get("Flying", 1.0) > 1:
        mult /= TYPE_CHART[mtype]["Flying"]
    if field.get("primal") == "royal" and "Water" in d_types and TYPE_CHART.get(mtype, {}).get("Water", 1.0) > 1:
        mult /= TYPE_CHART[mtype]["Water"]
    if mult == 0:
        out["immune"] = "type"
    out["mult"] = mult
    return out


def gimmick_preview(att, foe, field, mega=False, tera=False):
    """The move buttons while Mega Evolve / Terastallize is toggled on: copies of (attacker, foe, field) with the
    attacker already Mega Evolved / Terastallized (its new types, ability, stats, Tera STAB), so each button shows
    the move as it would hit this turn. Nothing of the real battle changes; untoggled, the real ones come back."""
    if not (mega or tera):
        return att, foe, field
    import copy
    from pokebot.engine.core import mega_evolve, terastallize
    from pokebot.engine.planner import STATIC_KEYS
    memo = {}
    for mon in [att, foe] + [m for party in ((field or {}).get("parties") or {}).values() for m in party]:
        if not mon:
            continue
        for key in STATIC_KEYS:
            if key in mon:
                memo[id(mon[key])] = mon[key]
        for move in mon.get("moves", []):
            memo[id(move)] = move               # shared: the button's move stays the same object
    att2, foe2, field2 = copy.deepcopy((att, foe, field), memo)
    scratch = []                                # what it would say: not shown
    if mega:
        mega_evolve(att2, foe2, field2 if field2 is not None else {}, scratch)
    if tera:
        terastallize(att2, scratch, field2)
    return att2, foe2, field2
