"""Status move effects."""

from __future__ import annotations

import random

from pokebot.engine.core import (
    CHARGE_TEXT,
    ab,
    can_mega,
    set_gravity,
    is_ultra_burst,
    mega_evolve,
    active_mons,
    announce_paradox_boost,
    can_pivot,
    change_form,
    change_stages,
    def_ab,
    explain_block,
    foe_side,
    force_out,
    gulp_prey,
    heal_hp,
    lose_hp,
    inflict_status,
    is_grounded,
    it,
    move_type_for,
    pivot_event,
    refresh_gas,
    run_form_checks,
    set_terrain,
    set_weather,
    side,
    side_key,
    status_block_reason,
    wx,
)
from pokebot.engine.execution import reach_target, use_attack
from pokebot.engine.restrictions import can_act, cancel_charge, try_protect
from pokebot.gamedata import CHOICE_ITEMS, GENDER_FEMALE, GENDER_MALE, SIDE_TURNS, STAGE_KEYS, WEATHER_NAMES
from pokebot.movedata import BYPASS_SUB, CHARGE_BOOSTS, DANCE_MOVES, PROTECTED_SWAPS, STATUS_THROUGH_SHIELDS, RAMPAGE_MOVES, SEMI_INVULNERABLE, SOUND_MOVES, pp_left, spend_pp
from pokebot.api import move_title, normalize_name
from pokebot.items import item_name
from pokebot.engine.stats import get_stage_multiplier


def _sub_blocks(att, dfn, move):
    return dfn["substitute"] > 0 and move["slug"] not in SOUND_MOVES and move["slug"] not in BYPASS_SUB \
        and ab(att) not in ("infiltrator", "stalwart")


def _h_stats(att, dfn, move, log, field):
    tgt = dfn if move["target"] == "target" else att
    if tgt is dfn and _sub_blocks(att, dfn, move):
        return False
    slug, changes = move.get("slug"), move["stat_changes"]
    if slug == "clangorous-soul":                      # costs a third of its HP; not with that little left
        cost = max(1, att["max_hp"] // 3)
        if att["current_hp"] <= cost:
            return False
        lose_hp(att, cost, log)
    elif slug == "no-retreat":                         # once: then it can't switch out
        if att.get("no_retreat"):
            return False
        att["no_retreat"] = att["no_escape"] = True
        att["no_escape_by"] = None
        log.append(f"{att['label']} can no longer escape because it used No Retreat!")
    elif slug == "stuff-cheeks":                       # eats its Berry first; none, no move
        berry = att.get("held_item") or ""
        if not berry.endswith("-berry"):
            return False
        from pokebot.engine.core import berry_effect
        att["consumed_item"], att["held_item"] = berry, None
        log.append(f"{att['label']} ate its {item_name(berry)}!")
        berry_effect(att, berry, log)
    elif slug == "growth" and wx(field) == "sun":    # twice as much in the sun
        changes = [{**c, "change": c["change"] * 2} for c in changes]
    if slug == "charge":                               # its next Electric move hits twice as hard
        att["charged"] = True
        log.append(f"{att['label']} began charging power!")
    change_stages(att, tgt, changes, log, field)
    return True


def _h_swagger(att, dfn, move, log, field):
    if _sub_blocks(att, dfn, move):
        return False
    change_stages(att, dfn, move["stat_changes"], log, field)
    reason = status_block_reason(dfn, "conf", field, att)
    if reason is None:
        inflict_status(dfn, "conf", log, att)
    else:
        explain_block(dfn, reason, log)
    return True


def _h_ailment(att, dfn, move, log, field):
    arg = move["arg"]
    if _sub_blocks(att, dfn, move):
        return False
    if arg == "seed":
        if dfn["seeded"] or "Grass" in dfn["types"]:
            return False
        dfn["seeded"] = True
        dfn["seeded_by"] = att.get("raid_key")          # a raid: which teammate the sapped HP goes to (raid_combat.py)
        log.append(f"{dfn['label']} was seeded!")
    elif arg == "yawn":
        if dfn["status"] or dfn["yawn"] or status_block_reason(dfn, "slp", field, att):
            return False
        dfn["yawn"] = 2
        log.append(f"{dfn['label']} became drowsy!")
    else:
        reason = status_block_reason(dfn, arg, field, att)
        if reason:
            explain_block(dfn, reason, log)
        else:
            inflict_status(dfn, arg, log, att)
    return True


def _h_heal(att, dfn, move, log, field):
    frac, w = move["arg"], wx(field)
    if frac == "sun-based":
        frac = 2 / 3 if w == "sun" else 0.25 if w in ("rain", "sand", "snow") else 0.5
    elif frac == "sand-based":
        frac = 2 / 3 if w == "sand" else 0.5
    if att["current_hp"] >= att["max_hp"]:
        return False
    heal_hp(att, max(1, int(att["max_hp"] * frac)), log, f"{att['label']} restored HP!")
    if move["slug"] == "roost" and "Flying" in att["types"] and not att["roost_types"] and not att.get("terastallized"):
        att["roost_types"] = list(att["types"])
        att["types"] = [t for t in att["types"] if t != "Flying"] or ["Normal"]
    return True


def _h_heal_target(att, dfn, move, log, field):
    """Heal Pulse / Floral Healing: they heal their target, which in a single battle is the opposing Pokemon."""
    frac = move["arg"]
    if move["slug"] == "floral-healing" and field.get("terrain") == "grassy":
        frac = 2 / 3
    if dfn["current_hp"] <= 0 or dfn["current_hp"] >= dfn["max_hp"]:
        return False
    heal_hp(dfn, max(1, int(dfn["max_hp"] * frac)), log, f"{dfn['label']} restored HP!")
    return True


def _h_rest(att, dfn, move, log, field):
    if att["current_hp"] >= att["max_hp"] or att["status"] == "slp" or ab(att) in ("insomnia", "vital-spirit", "comatose") \
            or att.get("heal_block") \
            or (is_grounded(att) and field.get("terrain") in ("electric", "misty")):
        return False
    gained = att["max_hp"] - att["current_hp"]
    att["current_hp"], att["status"], att["status_turns"], att["tox_count"] = att["max_hp"], "slp", 2, 1
    log.append(f"{att['label']} fell asleep and restored all its HP! (+{gained} HP)")    # (the scene's HP bar)
    return True


def _h_protect(att, dfn, move, log, field):
    if not try_protect(att):
        return False
    att["protected"] = move.get("arg", "protect")
    log.append(f"{att['label']} protected itself!")
    return True


def _h_weather(att, dfn, move, log, field):
    w = move["arg"]
    ok = set_weather(field, w, log, f"{WEATHER_NAMES[w]} began! ({att['label']}'s {move['name']})", setter=att)
    if ok:
        announce_paradox_boost(att, field, log)
        announce_paradox_boost(dfn, field, log)
    return ok


def _h_terrain(att, dfn, move, log, field):
    t = move["arg"]
    ok = set_terrain(field, t, log, f"{WEATHER_NAMES[t]} spread across the battlefield!", setter=att)
    if ok:
        announce_paradox_boost(att, field, log)
        announce_paradox_boost(dfn, field, log)
    return ok


def _h_screen(att, dfn, move, log, field):
    key, s = move["arg"], side(field, att)
    if s[key] > 0 or (key == "aurora-veil" and wx(field) != "snow"):
        return False
    s[key] = SIDE_TURNS[key] + (3 if it(att) == "light-clay" else 0)
    log.append(f"{move['name']} took effect on {att['label']}'s side!")
    return True


def _h_field(att, dfn, move, log, field):
    if field["trick_room"] > 0:
        field["trick_room"] = 0
        log.append("The twisted dimensions returned to normal!")
    else:
        field["trick_room"] = 5
        log.append(f"{att['label']} twisted the dimensions!")
        from pokebot.engine.more_items import room_service
        room_service(field, log)                         # Room Service: -1 Speed
    return True


def _h_gravity(att, dfn, move, log, field):
    if field.get("gravity"):
        return False
    set_gravity(field, True)
    log.append("Gravity intensified!")
    return True


def _h_hazard(att, dfn, move, log, field):
    key, s = move["arg"], foe_side(field, att)
    if key in ("spikes", "toxic-spikes"):
        if s[key] >= {"spikes": 3, "toxic-spikes": 2}[key]:
            return False
        s[key] += 1
    else:
        if s[key]:
            return False
        s[key] = True
    log.append(f"{move['name']} was set on the foe's side!")
    return True


def _h_clear_hazards(att, dfn, move, log, field):
    for s in (side(field, att), foe_side(field, att)):
        s.update({"spikes": 0, "toxic-spikes": 0, "stealth-rock": False, "sticky-web": False})
    fs = foe_side(field, att)
    for k in ("reflect", "light-screen", "aurora-veil", "safeguard", "mist"):
        fs[k] = 0
    log.append(f"{att['label']} blew away hazards and barriers!")
    if move.get("stat_changes") and not _sub_blocks(att, dfn, move):
        change_stages(att, dfn, move["stat_changes"], log, field)
    return True


def _h_substitute(att, dfn, move, log, field):
    cost = att["max_hp"] // 4
    if att["substitute"] > 0 or att["current_hp"] <= cost:
        return False
    att["current_hp"] -= cost
    att["substitute"] = cost
    log.append(f"{att['label']} put up a substitute! (-{cost} HP)")
    return True


def _h_belly_drum(att, dfn, move, log, field):
    if att["current_hp"] <= att["max_hp"] // 2 or att["stat_stages"]["atk"] >= 6:
        return False
    att["current_hp"] -= att["max_hp"] // 2
    att["stat_stages"]["atk"] = 6
    log.append(f"{att['label']} cut its HP and maximised its Attack! (-{att['max_hp'] // 2} HP)")
    return True


def _h_curse(att, dfn, move, log, field):
    """Curse: a Ghost (its current types) pays half its max HP to curse the foe (1/4 of its max HP every turn until it
    switches out); anyone else gets +1 Attack, +1 Defense and -1 Speed."""
    if "Ghost" not in att["types"]:
        st = att["stat_stages"]
        if st["atk"] >= 6 and st["def"] >= 6 and st["spe"] <= -6:
            return False
        change_stages(att, att, [{"stat": "atk", "change": 1}, {"stat": "def", "change": 1},
                                 {"stat": "spe", "change": -1}], log, field)
        return True
    if dfn["current_hp"] <= 0 or dfn.get("cursed"):     # (it goes through Protect)
        return False
    paid = min(att["current_hp"], att["max_hp"] // 2)
    att["current_hp"] -= paid
    dfn["cursed"] = True
    log.append(f"{att['label']} cut its own HP and laid a curse on {dfn['label']}! (-{paid} HP)")
    return True


def _h_memento(att, dfn, move, log, field):
    """Memento: the user faints and the foe's Attack and Sp. Atk drop by 2."""
    if dfn["current_hp"] <= 0 or (dfn.get("protected") and dfn["protected"] not in STATUS_THROUGH_SHIELDS):
        return False
    change_stages(att, dfn, [{"stat": "atk", "change": -2}, {"stat": "spa", "change": -2}], log, field)
    att["current_hp"] = 0                    # the faint itself is announced by the turn, like Healing Wish's
    return True


def _h_flag(flag, text):
    def handler(att, dfn, move, log, field):
        if att[flag]:
            return False
        att[flag] = True
        log.append(text.format(att["label"]))
        return True
    return handler


def _h_celebrate(att, dfn, move, log, field):
    log.append(f"Congratulations, {att['label']}!")
    return True


def _h_perish(att, dfn, move, log, field):
    hit = False
    for p in (att, dfn):
        if p["perish"] == 0 and ab(p) != "soundproof":
            p["perish"] = 4
            hit = True
    if hit:
        log.append("All Pokemon that heard the song will faint in 3 turns!")
    return hit


def _h_volatile(att, dfn, move, log, field):
    arg = move["arg"]
    if arg == "endure":
        if not try_protect(att):
            return False
        att["endure"] = True
        log.append(f"{att['label']} braced itself!")
        return True
    if arg == "focus_energy":
        if att["focus_energy"]:
            return False
        att["focus_energy"] = True
        log.append(f"{att['label']} is getting pumped!")
        return True
    if _sub_blocks(att, dfn, move):
        return False
    if def_ab(att, dfn) == "aroma-veil":
        return False
    foe = dfn["label"]
    if arg == "taunt":
        if dfn["taunt"] or def_ab(att, dfn) == "oblivious":
            return False
        dfn["taunt"] = 3
        log.append(f"{foe} fell for the taunt!")
    elif arg == "torment":
        if dfn["torment"]:
            return False
        dfn["torment"] = True
        log.append(f"{foe} was subjected to torment!")
    elif arg == "disable":
        if not dfn["last_move"] or dfn["disable_turns"] or dfn.get("last_move_z"):     # nothing to disable after a Z-Move
            return False
        dfn["disable_slug"], dfn["disable_turns"] = dfn["last_move"], 4
        log.append(f"{foe}'s {move_title(dfn['last_move'])} was disabled!")
    elif arg == "encore":
        if not dfn["last_move"] or dfn["encore_turns"] or dfn.get("last_move_z") \
                or not any(m["slug"] == dfn["last_move"] and pp_left(dfn, m) > 0 for m in dfn["moves"]):
            return False            # Encore fails after a Z-Move, or when the last move has no PP left

        dfn["encore_turns"] = 3
        log.append(f"{foe} received an encore!")
    elif arg == "attract":
        if dfn["infatuated"] or def_ab(att, dfn) == "oblivious" \
                or att.get("gender") not in (GENDER_MALE, GENDER_FEMALE) \
                or dfn.get("gender") not in (GENDER_MALE, GENDER_FEMALE) or att["gender"] == dfn["gender"]:
            return False
        dfn["infatuated"] = True
        log.append(f"{foe} fell in love with {att['label']}!")
        return True
    if it(dfn) == "mental-herb" and (dfn["taunt"] or dfn["torment"] or dfn["disable_turns"] or dfn["encore_turns"]):
        dfn["taunt"] = dfn["disable_turns"] = dfn["encore_turns"] = 0
        dfn["torment"], dfn["disable_slug"] = False, None
        dfn["consumed_item"], dfn["held_item"] = dfn.get("held_item"), None     # Recycle can bring it back
        log.append(f"{foe}'s Mental Herb cured it!")
    return True


def _h_force_switch(att, dfn, move, log, field):
    return force_out(dfn, log, field, att)


def _h_block(att, dfn, move, log, field):
    if dfn["no_escape"] or "Ghost" in dfn["types"] or _sub_blocks(att, dfn, move):
        return False
    dfn["no_escape"] = True
    dfn["no_escape_by"] = att                         # it ends when this one leaves (core.release_stale_traps)
    log.append(f"{dfn['label']} can no longer escape!")
    return True


def _h_pain_split(att, dfn, move, log, field):
    if _sub_blocks(att, dfn, move):
        return False
    avg = (att["current_hp"] + dfn["current_hp"]) // 2
    was = {id(att): att["current_hp"], id(dfn): dfn["current_hp"]}
    att["current_hp"], dfn["current_hp"] = min(att["max_hp"], avg), min(dfn["max_hp"], avg)
    log.append("The battlers shared their pain!")
    for p in (att, dfn):                           # each one's change on its own line (the scene's HP bars)
        diff = p["current_hp"] - was[id(p)]
        if diff > 0:
            log.append(f"{p['label']} restored HP! (+{diff} HP)")
        elif diff < 0:
            log.append(f"{p['label']} lost HP! ({diff} HP)")
    return True


def _h_haze(att, dfn, move, log, field):
    for p in (att, dfn):
        p["stat_stages"] = {k: 0 for k in STAGE_KEYS}
    log.append("All stat changes were eliminated!")
    return True


def _h_wish(att, dfn, move, log, field):
    s = side(field, att)
    if s["wish"][0] > 0:
        return False
    s["wish"] = [2, max(1, att["max_hp"] // 2)]
    log.append(f"{att['label']} made a wish!")
    return True


def _h_cure_team(att, dfn, move, log, field):
    for p in field["parties"][side_key(att)]:
        p["status"] = None
    log.append("A soothing bell cured the team's status conditions!")
    return True


def _h_teleport(att, dfn, move, log, field):
    if not can_pivot(field, att):
        return False
    field["events"].add(pivot_event(att))
    return True


def _h_baton_pass(att, dfn, move, log, field):
    if not can_pivot(field, att):
        return False
    field["events"].update({pivot_event(att), "pass_stats"})
    return True


def _locked_item(p, other=None):
    """Items that can't leave their holder (Trick, Knock Off, Thief, Fling...), as in the games (Showdown's onTakeItem):
    Z-Crystals always; a Mega Stone / Primal Orb, plate, memory, Ogerpon's mask, the Rusted Sword / Shield and the
    Griseous Core only on (or to) the Pokemon they belong to. `other`: the one that would take it (Arceus can't take a
    plate either)."""
    from pokebot.gamedata import MEGA_STONES, MEMORIES, OGERPON_MASKS, PLATES, PRIMAL_ORBS
    from pokebot.zmoves import SIGNATURE_Z, TYPE_CRYSTALS
    item = it(p) or normalize_name(p.get("held_item") or "")
    if not item:
        return False
    if item in TYPE_CRYSTALS or item in SIGNATURE_Z:
        return True
    from pokebot.items import ITEMS
    if (ITEMS.get(item) or {}).get("built_in"):      # a picked plate / memory (type_items.py): never leaves its holder
        return True
    masks = {f"{n.split('-')[1]}-mask" for n in OGERPON_MASKS if "-" in n}
    owner = (MEGA_STONES.get(item) or PRIMAL_ORBS.get(item) or (None,))[0]
    if owner:                                       # Charizardite on a Pikachu can be knocked off or tricked away
        owners = (owner,)
    elif item in PLATES:
        owners = ("arceus",)
    elif item in MEMORIES:
        owners = ("silvally",)
    elif item in masks:
        owners = ("ogerpon",)
    else:
        owners = {"rusted-sword": ("zacian",), "rusted-shield": ("zamazenta",), "griseous-core": ("giratina",)}.get(item)
    if not owners:
        return False
    def is_owner(m):
        species = str((m or {}).get("species") or (m or {}).get("name") or "").lower()
        return any(species == o or species.startswith(o + "-") for o in owners)
    return is_owner(p) or (owner is None and is_owner(other))


def _h_trick(att, dfn, move, log, field):
    """Trick / Switcheroo: the user and the target swap held items."""
    a, b = att.get("held_item"), dfn.get("held_item")
    if (not a and not b) or _locked_item(att, dfn) or _locked_item(dfn, att) or def_ab(att, dfn) == "sticky-hold" \
            or dfn.get("substitute"):
        return False
    att["held_item"], dfn["held_item"] = b, a
    att["choice_lock"] = dfn["choice_lock"] = None
    log.append(f"{att['label']} switched items with its target!")
    if b:
        log.append(f"{att['label']} obtained {item_name(b)}.")
    if a:
        log.append(f"{dfn['label']} obtained {item_name(a)}.")
    return True


def _h_strength_sap(att, dfn, move, log, field):
    """Heals the user by the target's Attack (with its stat stage), then lowers that Attack by 1."""
    stage = dfn["stat_stages"].get("atk", 0)
    if stage <= -6:
        return False
    amount = max(1, int(dfn["attack"] * get_stage_multiplier(stage)))
    change_stages(att, dfn, [{"stat": "atk", "change": -1}], log, field)
    if ab(dfn) == "liquid-ooze":                         # Liquid Ooze turns the healing into damage, as with drains
        if ab(att) != "magic-guard":
            lose_hp(att, amount, log, f"{att['label']} sucked up liquid ooze!")
    else:
        heal_hp(att, int(amount * (1.3 if it(att) == "big-root" else 1)), log, f"{att['label']} sapped {dfn['label']}'s strength!")
    return True


def _h_healing_wish(att, dfn, move, log, field):
    """Healing Wish / Lunar Dance: the user faints and the next Pokemon to come in is fully healed and cured."""
    party = field.get("parties", {}).get(side_key(att), [])
    if not any(m is not att and m["current_hp"] > 0 for m in party):
        return False
    att["current_hp"] = 0
    side(field, att)["healing_wish"] = True
    log.append(f"{att['label']} made a wish for the next Pokemon!")
    return True


COURT_KEYS = ("stealth-rock", "spikes", "toxic-spikes", "sticky-web", "reflect", "light-screen", "aurora-veil",
              "tailwind", "safeguard", "mist")


def _h_court_change(att, dfn, move, log, field):
    """Court Change: the two sides swap their hazards, screens and Tailwind."""
    a, b = field["sides"]["player"], field["sides"]["opp"]
    for k in COURT_KEYS:
        if k in a or k in b:
            a[k], b[k] = b.get(k, 0), a.get(k, 0)
    log.append(f"{att['label']} swapped the battle effects affecting each side of the field!")
    return True


STATUS_HANDLERS = {
    "stats": _h_stats, "swagger": _h_swagger, "ailment": _h_ailment, "heal": _h_heal, "heal-target": _h_heal_target, "rest": _h_rest,
    "protect": _h_protect, "weather": _h_weather, "terrain": _h_terrain, "screen": _h_screen, "field": _h_field,
    "hazard": _h_hazard, "clear-hazards": _h_clear_hazards, "substitute": _h_substitute,
    "belly-drum": _h_belly_drum, "ingrain": _h_flag("ingrain", "{} planted its roots!"),
    "aqua-ring": _h_flag("aqua_ring", "{} surrounded itself with a veil of water!"),
    "perish-song": _h_perish, "volatile": _h_volatile, "force-switch": _h_force_switch, "block": _h_block,
    "pain-split": _h_pain_split, "haze": _h_haze, "wish": _h_wish, "cure-team": _h_cure_team,
    "teleport": _h_teleport, "baton-pass": _h_baton_pass, "celebrate": _h_celebrate,
    "gravity": _h_gravity, "trick": _h_trick, "strength-sap": _h_strength_sap, "healing-wish": _h_healing_wish, "court-change": _h_court_change,
    "curse": _h_curse, "memento": _h_memento,
}
from pokebot.engine.extra_moves import EXTRA_HANDLERS  # noqa: E402  (they use this module lazily)
STATUS_HANDLERS.update(EXTRA_HANDLERS)


# self-targeting effects Snatch can steal (boosts, healing, screens, Substitute...)
SNATCHABLE = {"stats", "heal", "heal-cure", "screen", "substitute", "belly-drum", "ingrain", "aqua-ring", "wish",
              "magnet-rise", "stockpile", "fillet-away", "take-heart", "tidy-up", "lucky-chant", "refresh", "curse",
              "acupressure", "rest", "volatile"}


def is_reflectable(move):
    """Status moves Magic Bounce sends back to the user."""
    from pokebot.movedata import REFLECTABLE, STATUS_MOVES_KNOWN
    if move.get("slug") in REFLECTABLE:
        return True
    if move.get("slug") in STATUS_MOVES_KNOWN:
        return False
    eff = move.get("effect")
    if eff == "hazard":
        return True
    if move.get("target") != "target":
        return False
    if eff in ("ailment", "swagger", "block", "stats"):
        return True
    return eff == "volatile" and move.get("arg") in ("taunt", "torment", "disable", "encore", "attract")


def bounce_reaches(user, target, move, log, field):
    """A move bounced back (Magic Bounce / Magic Coat) still meets its new target's immunities: a Ground type is immune
    to a bounced Thunder Wave, a Grass type to a bounced powder, Good as Gold to any status move..."""
    from pokebot.engine.core import absorb_effect, avoids_move
    from pokebot.engine.stats import get_type_multiplier
    from pokebot.movedata import POWDER_MOVES
    slug, who = move.get("slug"), target["label"]
    if slug == "thunder-wave" and get_type_multiplier("Electric", target["types"]) == 0:
        log.append(f"It doesn't affect {who}...")
        return False
    if slug in POWDER_MOVES and ("Grass" in target["types"] or ab(target) == "overcoat" or it(target) == "safety-goggles"):
        log.append(f"It doesn't affect {who}...")
        return False
    reason = avoids_move(user, target, move, field)
    if reason:
        absorb_effect(user, target, reason, move, log, field)
        return False
    return True


RAID_BOSS_FAILS = frozenset(("perish-song", "destiny-bond", "pain-split", "power-split", "guard-split"))
# the guild boss (raids.py) on top: what swaps or flips its stats, or drains its PP
GUILD_BOSS_FAILS = RAID_BOSS_FAILS | frozenset(("guard-swap", "power-swap", "heart-swap", "speed-swap", "topsy-turvy",
                                                "spite", "grudge", "psych-up", "transform", "imprison"))


def execute_status_move(att, dfn, move, log, field):
    if move.get("target") == "target" and not reach_target(att, dfn, move, log, field):
        return
    if move.get("slug") in PROTECTED_SWAPS and dfn and dfn is not att and dfn.get("protected") \
            and dfn["protected"] not in STATUS_THROUGH_SHIELDS:
        log.append(f"{att['label']} used {move['name']}!")             # Guard Split, Heart Swap, Lock-On...: they
        log.append(f"{dfn['label']} protected itself from {move['name']}!")   # need to reach the foe
        return
    handler = STATUS_HANDLERS.get(move["effect"])
    if move.get("slug") in RAID_BOSS_FAILS and (att.get("raid_base_hp") or (dfn or {}).get("raid_base_hp")) \
            or move.get("slug") in GUILD_BOSS_FAILS and (att.get("guild_boss") or (dfn or {}).get("guild_boss")):
        log.append(f"{att['label']} used {move['name']}... But it failed!")     # as in Tera Raids
        return
    if not handler:
        log.append(f"{att['label']} used {move['name']}... But it failed!")
        return
    from pokebot.engine.more_items import ABILITY_CHANGERS, ability_shielded
    if move.get("slug") in ABILITY_CHANGERS and dfn is not att and ability_shielded(dfn):
        log.append(f"{att['label']} used {move['name']}!")
        ability_shielded(dfn, log)                     # Ability Shield: its ability can't be changed or suppressed
        return

    if def_ab(att, dfn) == "magic-bounce" and is_reflectable(move) and not move.get("_bounced"):
        log.append(f"{att['label']}'s {move['name']} was bounced back by {dfn['label']}'s Magic Bounce!")
        if bounce_reaches(dfn, att, move, log, field):
            handler(dfn, att, {**move, "_bounced": True}, log, field)
        return
    if dfn.get("magic_coat") and is_reflectable(move) and not move.get("_bounced"):
        log.append(f"{att['label']}'s {move['name']} was bounced back by Magic Coat!")
        if bounce_reaches(dfn, att, move, log, field):
            handler(dfn, att, {**move, "_bounced": True}, log, field)
        return
    if dfn.get("snatch") and move.get("target") == "user" and move["effect"] in SNATCHABLE and dfn["current_hp"] > 0:
        dfn["snatch"] = False
        log.append(f"{dfn['label']} snatched {att['label']}'s move!")
        handler(dfn, att, move, log, field)
        return

    if dfn is not None and dfn is not att and dfn.get("substitute", 0) > 0 and _sub_blocks(att, dfn, move) and (
            move.get("target") == "target" or move.get("slug") in PROTECTED_SWAPS):
        log.append(f"{att['label']} used {move['name']}... But it failed!")     # its Substitute takes no status move
        return                                                                    # (Showdown: unless "bypasssub")

    # Announce the move BEFORE its effects so the log reads "used X" -> "stat rose"
    announce_idx = len(log)
    log.append(f"{att['label']} used {move['name']}!")

    if not handler(att, dfn, move, log, field):
        del log[announce_idx:]          # drop the announcement and any partial messages
        log.append(f"{att['label']} used {move['name']}... But it failed!")
        return

    if move.get("pivot") and move["slug"] not in ("baton-pass", "teleport") and can_pivot(field, att):
        field["events"].add(pivot_event(att))


def note_faints(field, *mons):
    for p in mons:
        if p["current_hp"] <= 0:
            field["ally_fainted"][side_key(p)] = True
    refresh_gas(field)


def apply_z_effect(att, effect, log, field):
    """The bonus a Z status move gives its user before the move itself (Z-Swords Dance resets lowered stats, Z-Splash
    gives +3 Attack...)."""
    who, kind = att["label"], (effect or {}).get("kind")
    if kind == "curse":
        kind = "heal" if "Ghost" in att["types"] else "boost"
        effect = {"kind": kind, "stats": {"atk": 1}}
    if kind == "boost":
        log.append(f"{who} boosted its stats using its Z-Power!")
        change_stages(att, att, [{"stat": s, "change": n} for s, n in effect["stats"].items()], log, field)
    elif kind == "crit":
        att["focus_energy"] = True
        log.append(f"{who} boosted its critical-hit ratio using its Z-Power!")
    elif kind == "heal":
        heal_hp(att, att["max_hp"], log, f"{who} restored its HP using its Z-Power!")
    elif kind == "heal-next":                              # Z-Memento / Z-Parting Shot: the replacement comes in healed
        side(field, att)["z_heal_next"] = True
    elif kind == "reset":
        lowered = [k for k, v in att["stat_stages"].items() if v < 0]
        for k in lowered:
            att["stat_stages"][k] = 0
        if lowered:
            log.append(f"{who} returned its decreased stats to normal using its Z-Power!")


def z_after_effect(att, dfn, move, log, field):
    """What a signature Z-Move does after hitting (Genesis Supernova sets Psychic Terrain...)."""
    after = move.get("z_after")
    if after == "psychic-terrain":
        set_terrain(field, "psychic", log, "The battlefield got weird!")
    elif after == "end-terrain" and field.get("terrain") and not field.get("terrain_locked"):
        field["terrain"], field["terrain_turns"] = None, 0
        log.append("The terrain was cleared away!")


def _side_arm_physical(att, dfn):
    """Shell Side Arm is physical when that would hit harder (stats with their stages, as Showdown)."""
    def st(p, key, stage):
        s = (p.get("stat_stages") or {}).get(stage, 0)
        return p.get(key, 1) * ((2 + s) / 2 if s >= 0 else 2 / (2 - s))
    return st(att, "attack", "atk") / max(1, st(dfn, "defense", "def")) > \
        st(att, "special-attack", "spa") / max(1, st(dfn, "special-defense", "spd"))


FAIL_WORDS = ("But it failed", "doesn't affect", " missed!", "protected itself", "avoided the attack",
              "no target", "unaffected")


def execute_move(att, dfn, move, log, field):
    """Runs a move, then notes whether it failed (Stomping Tantrum / Temper Flare double next turn). Not moving at
    all (sleep, paralysis, flinch...) doesn't count, as in Gen 8+."""
    start, att["_acted"] = len(log), False
    _execute_move(att, dfn, move, log, field)
    if att.pop("_acted", False):
        failed = any(w in line for line in log[start:] for w in FAIL_WORDS)
        att["failed_turn"] = field.get("turn_id", 0) if failed else None


def _execute_move(att, dfn, move, log, field):
    who, slug = att["label"], move.get("slug", "")
    if att["current_hp"] <= 0:
        return
    att["destiny_bond"] = False                   # Destiny Bond lasts until its user moves again
    if slug != "destiny-bond":
        att["destiny_bond_used"] = False
    att["moved"] = True
    att["glaive_rush"] = False
    if not move.get("z_base") and att["encore_turns"] > 0 and att["last_move"] and slug != att["last_move"]:
        encored = next((m for m in att["moves"] if m["slug"] == att["last_move"] and pp_left(att, m) > 0), None)
        if encored is not None:                    # encored before it moved this turn: it uses the encored move instead
            move, slug = encored, encored["slug"]
    if not can_act(att, move, log, field):
        cancel_charge(att)
        att["rampage"] = None
        return
    att["_acted"] = True
    base = move.get("z_base")                 # a Z-Move: PP, last move and Choice lock are the base move's
    if base is not None:
        if move.get("needs_ultra_burst") and is_ultra_burst(att) and can_mega(att):
            mega_evolve(att, dfn, field, log)     # Light That Burns the Sky: Necrozma Ultra Bursts first
            who = att["label"]
        log.append(f"{who} surrounded itself with its Z-Power!")
        if move["class"] != "status":
            log.append(f"{who} unleashed its full-force Z-Move!")
        if not (att["charging"] == base["slug"] or (att.get("rampage") and att["rampage"][0] == base["slug"])):
            spend_pp(att, base, dfn)
        cancel_charge(att)
        att["last_move"], att["last_move_z"] = base["slug"], True
        if it(att) in CHOICE_ITEMS and not att.get("choice_lock"):
            att["choice_lock"] = base["slug"]
        if move["class"] == "status":
            apply_z_effect(att, move.get("z_effect"), log, field)
            if move.get("effect") != "z-boost":
                att["mm_active"] = ab(att) == "mycelium-might"
                execute_status_move(att, dfn, move, log, field)
                att["mm_active"] = False
            else:
                log.append(f"{who} used {move['name']}!")
            return
        att["ability_breaker"] = bool(move.get("ignores_abilities"))
        try:
            if use_attack(att, dfn, move, log, field):
                z_after_effect(att, dfn, move, log, field)
        finally:
            att["ability_breaker"] = att["z_through_protect"] = False
        return

    # PP is spent once per use, after the "can it move?" checks (sleep, paralysis, flinch... cost nothing). The second
    # turn of a charge move and the follow-up turns of Outrage & co. are the same use, so they cost nothing either.
    if not (att["charging"] == slug or (att.get("rampage") and att["rampage"][0] == slug)):
        spend_pp(att, move, dfn)

    if move.get("two_turn") and att["charging"] != slug:
        instant = (slug in ("solar-beam", "solar-blade") and wx(field) == "sun") or \
                  (slug == "electro-shot" and wx(field) == "rain")
        if not instant and it(att) == "power-herb":
            instant = True
            att["consumed_item"], att["held_item"] = att.get("held_item"), None     # Recycle can bring it back
            log.append(f"{who}'s Power Herb let it skip its charging turn!")
        if not instant:
            att["charging"] = slug
            att["invulnerable"] = SEMI_INVULNERABLE.get(slug, False)
            att["last_move"] = slug
            log.append(f"{who} {CHARGE_TEXT.get(slug, 'is charging power!')}")
            if slug == "dive":
                gulp_prey(att, log)
            for stat, chg in CHARGE_BOOSTS.get(slug, ()):
                change_stages(att, att, [{"stat": stat, "change": chg}], log, field)
            return
    cancel_charge(att)
    att["last_move"], att["last_move_z"] = slug, False
    if slug not in ("copycat", "struggle"):
        field["last_used_move"] = move                  # what Copycat copies
    if it(att) in CHOICE_ITEMS and not att.get("choice_lock") and slug != "struggle":
        att["choice_lock"] = slug

    att["move_actions"] = att.get("move_actions", 0) + 1
    if move.get("first_turn_only") and att["move_actions"] > 1:      # Fake Out: its first move since it came in
        log.append(f"{who} used {move['name']}... But it failed!")
        return
    if slug == "last-resort":       # only once every other move it knows has been used since it came in
        others = {m["slug"] for m in att["moves"] if m["slug"] != "last-resort"}
        if not others or not others <= set(att.get("moves_used") or ()):
            log.append(f"{who} used {move['name']}... But it failed!")
            return
    if slug == "aura-wheel" and (att.get("species") or "").split("-")[0] != "morpeko":
        log.append(f"{who} used {move['name']}... But {who} can't use the move!")
        return
    if (slug in ("burn-up", "double-shock") and {"burn-up": "Fire", "double-shock": "Electric"}[slug] not in att["types"]) \
            or (slug == "belch" and not (att.get("consumed_item") or "").endswith("-berry")):
        log.append(f"{who} used {move['name']}... But it failed!")     # not that type (any more) / no Berry eaten yet
        return
    if slug == "steel-roller" and not field.get("terrain"):
        log.append(f"{who} used {move['name']}... But it failed!")
        return
    if slug not in (att.get("moves_used") or []):
        att.setdefault("moves_used", []).append(slug)
    if slug == "focus-punch" and sum(att["dmg_taken"].values()) > 0:
        log.append(f"{who} lost its focus and couldn't move!")
        return
    if move.get("self_ko") and any(ab(m) == "damp" for m in active_mons(field)):
        log.append(f"{who} can't use {move['name']} because of Damp!")
        return
    if ab(att) in ("protean", "libero") and not att["protean_used"] and not att.get("terastallized"):
        mt = move_type_for(att, move, field)
        if mt != "Typeless" and att["types"] != [mt]:
            att["types"], att["protean_used"] = [mt], True
            log.append(f"{who}'s {att['ability']} changed its type to {mt}!")

    if ab(att) == "stance-change" and "blade" in (att.get("forms") or {}):
        if move["class"] != "status":
            change_form(att, "blade", log, f"{who} changed to Blade Forme!")
        elif slug == "kings-shield":
            change_form(att, "base", log, f"{who} changed to Shield Forme!")

    if move["class"] == "status":
        att["mm_active"] = ab(att) == "mycelium-might"
        execute_status_move(att, dfn, move, log, field)
        att["mm_active"] = False
    else:
        if slug == "shell-side-arm" and _side_arm_physical(att, dfn):
            move = dict(move, makes_contact=True, **{"class": "physical"})
        if slug == "fickle-beam" and random.random() < 0.3:     # 30%: double power
            move = dict(move, power=(move.get("power") or 80) * 2)
            log.append(f"{who} is going all out for this attack!")
        connected = use_attack(att, dfn, move, log, field)
        if slug in ("fusion-bolt", "fusion-flare"):
            field["fusion_used"] = (field.get("turn_id", 0), slug)
        if connected and slug == "relic-song" and att["current_hp"] > 0 and "pirouette" in (att.get("forms") or {}):
            pir = att.get("form") != "pirouette"             # Meloetta: Aria <-> Pirouette (for this battle)
            change_form(att, "pirouette" if pir else "base", log,
                        f"{att['label']} transformed into its {'Pirouette' if pir else 'Aria'} Forme!")
        if slug == "surf":
            gulp_prey(att, log)
        if att.get("charged") and move_type_for(att, move, field) == "Electric":
            att["charged"] = False
        if slug == "echoed-voice":
            field["echoed_voice_used"] = True
            field["echoed_voice_count"] = min(5, field.get("echoed_voice_count", 0) + 1)
        if slug in RAMPAGE_MOVES and att["current_hp"] > 0:
            if not connected:                       # a miss / immunity / Protect ends the rampage with no confusion
                att["rampage"] = None
            else:
                r = att["rampage"] = att["rampage"] or [slug, random.randint(2, 3)]
                r[1] -= 1
                if r[1] <= 0:
                    att["rampage"] = None
                    if not att["confused"] and ab(att) != "own-tempo":
                        att["confused"] = random.randint(2, 5)
                        log.append(f"{who} became confused due to fatigue!")
        if move.get("self_ko") and att["current_hp"] > 0:
            att["current_hp"] = 0
            log.append(f"{who} fainted from the explosion!")

    if slug in DANCE_MOVES and not move.get("_dancer") and ab(dfn) == "dancer" \
            and dfn["current_hp"] > 0 and att["current_hp"] > 0:
        log.append(f"{dfn['label']}'s Dancer copied {move['name']}!")
        copy = {**move, "_dancer": True}
        if copy["class"] == "status":
            execute_status_move(dfn, att, copy, log, field)
        else:
            use_attack(dfn, att, copy, log, field)
    note_faints(field, att, dfn)
    run_form_checks(field, log)
