"""Status moves PokeAPI files as "unique" (or in categories the generic handlers don't cover), each written out here:
stat tricks (Psych Up, the swaps and splits, Power Trick, Topsy-Turvy, Acupressure), ability and type changes (Skill
Swap, Worry Seed, Soak, Reflect Type...), HP and status (Fillet Away, Take Heart, Purify, Psycho Shift...), items
(Recycle, Corrosive Gas) and a few others (Sleep Talk, Destiny Bond, Shed Tail, Spite, Magnet Rise, Heal Block...).

Every handler has the status_moves signature (att, dfn, move, log, field) and returns False when the move fails.
Changes meant to last only while the Pokemon stays in (an ability, raw stats, moves) are remembered with backup_stat
and undone when it leaves (core.restore_transform)."""

from __future__ import annotations

import random

from pokebot.engine.core import (
    backup_stat,
    def_ab,
    can_pivot,
    change_stages,
    heal_hp,
    pivot_event,
    side,
    status_block_reason,
    inflict_status,
)
from pokebot.gamedata import STAGE_KEYS
from pokebot.engine.ability_flags import aid, cant_suppress, no_entrain, no_role_play, no_skill_swap
from pokebot.items import item_name
from pokebot.api import move_title

TYPES = ("Normal", "Fire", "Water", "Electric", "Grass", "Ice", "Fighting", "Poison", "Ground", "Flying", "Psychic", "Bug",
         "Rock", "Ghost", "Dragon", "Dark", "Steel", "Fairy")
# which abilities the ability-changing moves can't touch: ability_flags.py (Showdown's per-ability flags)
NO_SLEEP_TALK = {"sleep-talk", "assist", "copycat", "me-first", "metronome", "mimic", "mirror-move", "nature-power",
                 "sketch", "bide", "focus-punch", "uproar", "belch", "shell-trap", "beak-blast", "chatter",
                 "solar-beam", "solar-blade", "razor-wind", "skull-bash", "sky-attack", "freeze-shock", "ice-burn",
                 "meteor-beam", "electro-shot", "fly", "dig", "dive", "bounce", "phantom-force", "shadow-force",
                 "geomancy", "dynamax-cannon", "struggle"}
RAW_STATS = ("attack", "defense", "special-attack", "special-defense", "speed")


def _norm(name):
    return (name or "").strip().lower().replace(" ", "-")


def call_move(att, dfn, move, log, field):
    """Runs another move as if `att` had chosen it (Sleep Talk, Metronome, Copycat...): no PP, its own effects."""
    from pokebot.engine.execution import use_attack
    from pokebot.engine.status_moves import execute_status_move
    if move["class"] == "status":
        execute_status_move(att, dfn, move, log, field)    # each announces itself ("used X!" / "used X for N DMG!")
    else:
        use_attack(att, dfn, move, log, field)


# ---------------------------------------------------------------------------------------------- simple ones
def _h_splash(att, dfn, move, log, field):
    log.append("But nothing happened!")
    return True


def _h_sleep_talk(att, dfn, move, log, field):
    if att["status"] != "slp":
        return False
    options = [m for m in att["moves"] if m["slug"] not in NO_SLEEP_TALK and not m.get("two_turn")]
    if not options:
        return False
    pick = random.choice(options)
    from pokebot.movedata import reveal
    reveal(att, pick["slug"])                                # no PP from the called move, but now it's known
    call_move(att, dfn, pick, log, field)
    return True


def _h_destiny_bond(att, dfn, move, log, field):
    if att.get("destiny_bond_used"):                     # not twice in a row
        att["destiny_bond_used"] = False
        return False
    att["destiny_bond"] = att["destiny_bond_used"] = True
    log.append(f"{att['label']} is hoping to take its attacker down with it!")
    return True


def _h_tidy_up(att, dfn, move, log, field):
    cleared = False
    for s in field["sides"].values():
        for k in ("stealth-rock", "spikes", "toxic-spikes", "sticky-web"):
            if s.get(k):
                s[k], cleared = 0, True
    for m in (att, dfn):
        if m.get("substitute", 0) > 0:
            m["substitute"], cleared = 0, True
    if cleared:
        log.append("Tidying up complete!")
    change_stages(att, att, [{"stat": "atk", "change": 1}, {"stat": "spe", "change": 1}], log, field)
    return True


def _h_shed_tail(att, dfn, move, log, field):
    """Pays half its HP for a substitute and leaves: the Pokemon that comes in gets the substitute."""
    cost = (att["max_hp"] + 1) // 2
    if att["current_hp"] <= cost or not can_pivot(field, att):
        return False
    att["current_hp"] -= cost
    side(field, att)["shed_tail_sub"] = max(1, att["max_hp"] // 4)
    log.append(f"{att['label']} shed its tail to create a decoy! (-{cost} HP)")
    field["events"].add(pivot_event(att))
    return True


def _h_fillet_away(att, dfn, move, log, field):
    cost = att["max_hp"] // 2
    if att["current_hp"] <= cost or all(att["stat_stages"][k] >= 6 for k in ("atk", "spa", "spe")):
        return False
    att["current_hp"] -= cost
    log.append(f"{att['label']} cut its own HP! (-{cost} HP)")
    change_stages(att, att, [{"stat": k, "change": 2} for k in ("atk", "spa", "spe")], log, field)
    return True


def _cure(p, log):
    if p["status"]:
        p["status"] = None
        log.append(f"{p['label']}'s status returned to normal!")
        return True
    return False


def _h_take_heart(att, dfn, move, log, field):
    cured = _cure(att, log)
    if not cured and att["stat_stages"]["spa"] >= 6 and att["stat_stages"]["spd"] >= 6:
        return False
    change_stages(att, att, [{"stat": "spa", "change": 1}, {"stat": "spd", "change": 1}], log, field)
    return True


def _h_heal_cure(att, dfn, move, log, field):
    """Lunar Blessing / Jungle Healing: a quarter of the HP back and the status cured."""
    if att["current_hp"] >= att["max_hp"] and not att["status"]:
        return False
    heal_hp(att, max(1, att["max_hp"] // 4), log, f"{att['label']} restored HP!")
    _cure(att, log)
    return True


def _h_refresh(att, dfn, move, log, field):
    if att["status"] not in ("brn", "par", "psn", "tox"):
        return False
    return _cure(att, log)


def _h_purify(att, dfn, move, log, field):
    if not dfn["status"] or dfn["current_hp"] <= 0:
        return False
    _cure(dfn, log)
    heal_hp(att, max(1, att["max_hp"] // 2), log, f"{att['label']} restored HP!")
    return True


def _h_psycho_shift(att, dfn, move, log, field):
    code = att["status"]
    if not code or dfn["status"] or status_block_reason(dfn, code, field, att):
        return False
    att["status"] = None
    inflict_status(dfn, code, log, att)
    log.append(f"{att['label']} was cured!")
    return True


# ---------------------------------------------------------------------------------------------- stat tricks
def _h_psych_up(att, dfn, move, log, field):
    att["stat_stages"] = dict(dfn["stat_stages"])
    att["focus_energy"] = dfn.get("focus_energy", False)
    log.append(f"{att['label']} copied {dfn['label']}'s stat changes!")
    return True


def _swap_stages(keys, what):
    def handler(att, dfn, move, log, field):
        for k in keys:
            att["stat_stages"][k], dfn["stat_stages"][k] = dfn["stat_stages"][k], att["stat_stages"][k]
        log.append(f"{att['label']} switched {what} with {dfn['label']}!")
        return True
    return handler


def _h_topsy_turvy(att, dfn, move, log, field):
    if not any(dfn["stat_stages"].values()):
        return False
    dfn["stat_stages"] = {k: -v for k, v in dfn["stat_stages"].items()}
    log.append(f"{dfn['label']}'s stat changes were all reversed!")
    return True


def _h_acupressure(att, dfn, move, log, field):
    room = [k for k in STAGE_KEYS if att["stat_stages"][k] < 6]
    if not room:
        return False
    change_stages(att, att, [{"stat": random.choice(room), "change": 2}], log, field)
    return True


def _swap_raw(a, b, text):
    """Power Trick (its own Attack and Defense), Power Shift (both pairs)."""
    def handler(att, dfn, move, log, field):
        backup_stat(att, *RAW_STATS)
        for x, y in zip(a, b):
            att[x], att[y] = att[y], att[x]
        log.append(text.format(att["label"]))
        return True
    return handler


def _h_speed_swap(att, dfn, move, log, field):
    backup_stat(att, "speed")
    backup_stat(dfn, "speed")
    att["speed"], dfn["speed"] = dfn["speed"], att["speed"]
    log.append(f"{att['label']} switched Speed with {dfn['label']}!")
    return True


def _split(keys, what):
    def handler(att, dfn, move, log, field):
        for k in keys:
            backup_stat(att, k)
            backup_stat(dfn, k)
            att[k] = dfn[k] = (att[k] + dfn[k]) // 2
        log.append(f"{att['label']} shared its {what} with {dfn['label']}!")
        return True
    return handler


def _h_flower_shield(att, dfn, move, log, field):
    grass = [m for m in (att, dfn) if "Grass" in m["types"] and m["current_hp"] > 0]
    if not grass:
        return False
    for m in grass:
        change_stages(att, m, [{"stat": "def", "change": 1}], log, field)
    return True


def _h_rototiller(att, dfn, move, log, field):
    """Rototiller: +1 Attack and Sp. Atk to every Grass type on the ground, on both sides."""
    from pokebot.engine.core import is_grounded
    grass = [m for m in (att, dfn) if m and "Grass" in m["types"] and m["current_hp"] > 0 and is_grounded(m)]
    if not grass:
        return False
    for m in grass:
        change_stages(att, m, [{"stat": "atk", "change": 1}, {"stat": "spa", "change": 1}], log, field)
    return True


def _h_toxic_thread(att, dfn, move, log, field):
    """Toxic Thread: -1 Speed and poison; fails only when neither works."""
    from pokebot.engine.core import inflict_status, status_block_reason
    before = dict(dfn["stat_stages"])
    change_stages(att, dfn, [{"stat": "spe", "change": -1}], log, field)
    poisoned = status_block_reason(dfn, "psn", field, att) is None
    if poisoned:
        inflict_status(dfn, "psn", log, att)
    return poisoned or dfn["stat_stages"] != before


def _h_tar_shot(att, dfn, move, log, field):
    """Tar Shot: -1 Speed and Fire moves hit it twice as hard (not a Terastallized one) until it switches out."""
    before = dict(dfn["stat_stages"])
    change_stages(att, dfn, [{"stat": "spe", "change": -1}], log, field)
    tarred = not dfn.get("tar_shot") and not dfn.get("terastallized")
    if tarred:
        dfn["tar_shot"] = True
        log.append(f"{dfn['label']} became weaker to fire!")
    return tarred or dfn["stat_stages"] != before


def _h_venom_drench(att, dfn, move, log, field):
    """Venom Drench: -1 Atk / SpA / Spe, only on a poisoned target."""
    if dfn.get("status") not in ("psn", "tox"):
        return False
    change_stages(att, dfn, [{"stat": s, "change": -1} for s in ("atk", "spa", "spe")], log, field)
    return True


# ---------------------------------------------------------------------------------------------- abilities
def _ability_change(target, name):
    backup_stat(target, "ability")
    target["ability"] = name
    target["gastro_acid"] = False
    target["ability_revealed"] = True                    # the message names it


def _h_set_foe_ability(name):
    """Worry Seed (Insomnia), Simple Beam (Simple)."""
    def handler(att, dfn, move, log, field):
        theirs = dfn.get("ability")
        if cant_suppress(theirs) or aid(theirs) in (aid(name), "truant"):
            return False
        _ability_change(dfn, name)
        if name == "Insomnia" and dfn["status"] == "slp":
            dfn["status"] = None
            log.append(f"{dfn['label']} woke up!")
        log.append(f"{dfn['label']} acquired {name}!")
        return True
    return handler


def _h_entrainment(att, dfn, move, log, field):
    mine, theirs = att.get("ability"), dfn.get("ability")
    if no_entrain(mine) or cant_suppress(theirs) or aid(theirs) == "truant" or aid(mine) == aid(theirs):
        return False
    _ability_change(dfn, mine)
    log.append(f"{dfn['label']} acquired {mine}!")
    return True


def _h_role_play(att, dfn, move, log, field):
    theirs, mine = dfn.get("ability"), att.get("ability")
    if no_role_play(theirs) or cant_suppress(mine) or aid(theirs) == aid(mine):
        return False
    _ability_change(att, theirs)
    dfn["ability_revealed"] = True
    log.append(f"{att['label']} copied {dfn['label']}'s {theirs}!")
    return True


def _h_doodle(att, dfn, move, log, field):
    """Doodle: the user (and its ally: in a raid, each Pokemon is in its own fight, so only the user) copies the
    target's ability."""
    theirs, mine = dfn.get("ability"), att.get("ability")
    if no_role_play(theirs) or cant_suppress(mine) or aid(theirs) == aid(mine):
        return False
    _ability_change(att, theirs)
    log.append(f"{att['label']} copied {dfn['label']}'s {theirs}!")
    return True


def _h_skill_swap(att, dfn, move, log, field):
    a, b = att.get("ability"), dfn.get("ability")
    if no_skill_swap(a) or no_skill_swap(b):
        return False
    _ability_change(att, b)
    _ability_change(dfn, a)
    log.append(f"{att['label']} swapped Abilities with its target!")
    log.append(f"{att['label']} acquired {b}!")
    log.append(f"{dfn['label']} acquired {a}!")
    return True


def _h_gastro_acid(att, dfn, move, log, field):
    if dfn.get("gastro_acid") or cant_suppress(dfn.get("ability")):
        return False
    dfn["gastro_acid"] = True
    log.append(f"{dfn['label']}'s Ability was suppressed!")
    from pokebot.engine.core import illusion_break
    illusion_break(dfn, log)
    return True


# ---------------------------------------------------------------------------------------------- types
def _set_types(p, types, log, text):
    if p.get("terastallized") or list(p["types"]) == list(types):
        return False
    p["types"] = list(types)
    log.append(text)
    return True


def _h_soak(att, dfn, move, log, field):
    return _set_types(dfn, ["Water"], log, f"{dfn['label']} transformed into the Water type!")


def _add_type(kind):
    def handler(att, dfn, move, log, field):
        if kind in dfn["types"] or dfn.get("terastallized"):
            return False
        dfn["types"] = list(dfn["types"]) + [kind]
        log.append(f"{kind} type was added to {dfn['label']}!")
        return True
    return handler


def _h_reflect_type(att, dfn, move, log, field):
    return _set_types(att, dfn["types"], log, f"{att['label']}'s type became the same as {dfn['label']}'s type!")


CAMOUFLAGE = {"electric": "Electric", "grassy": "Grass", "misty": "Fairy", "psychic": "Psychic"}


def _h_camouflage(att, dfn, move, log, field):
    kind = CAMOUFLAGE.get(field.get("terrain"), "Normal")
    return _set_types(att, [kind], log, f"{att['label']}'s type changed to {kind}!")


def _h_conversion(att, dfn, move, log, field):
    first = next((m for m in att["moves"] if m["slug"] != "conversion"), None)
    if not first or first["type"] in att["types"]:
        return False
    return _set_types(att, [first["type"]], log, f"{att['label']}'s type changed to {first['type']}!")


def _h_conversion_2(att, dfn, move, log, field):
    from pokebot.engine.stats import get_type_multiplier
    last = next((m for m in dfn["moves"] if m["slug"] == dfn.get("last_move")), None)
    if not last or last["type"] == "Typeless":
        return False
    resist = [t for t in TYPES if get_type_multiplier(last["type"], [t]) < 1 and t not in att["types"]]
    if not resist:
        return False
    kind = random.choice(resist)
    return _set_types(att, [kind], log, f"{att['label']}'s type changed to {kind}!")


# ---------------------------------------------------------------------------------------------- foes and timers
def _h_spite(att, dfn, move, log, field):
    last = dfn.get("last_move")
    pp = dfn.get("pp") or {}
    if dfn.get("guild_boss"):                             # infinite PP (raids.py)
        return False
    if not last or pp.get(last, 0) <= 0:
        return False
    cut = min(4, pp[last])
    pp[last] -= cut
    name = next((m["name"] for m in dfn["moves"] if m["slug"] == last), move_title(last))
    log.append(f"It reduced the PP of {dfn['label']}'s {name} by {cut}!")
    return True


def _timer(key, turns, text, on_foe=False):
    """Magnet Rise (5 turns on the user), Heal Block (5 on the foe)..."""
    def handler(att, dfn, move, log, field):
        who = dfn if on_foe else att
        if who.get(key) or who["current_hp"] <= 0:
            return False
        if key == "magnet_rise" and (field.get("gravity") or att.get("ingrain")):
            return False
        who[key] = turns
        log.append(text.format(who["label"]))
        return True
    return handler


def _h_corrosive_gas(att, dfn, move, log, field):
    item = dfn.get("held_item")
    if not item or def_ab(att, dfn) == "sticky-hold":
        return False
    from pokebot.engine.status_moves import _locked_item
    if _locked_item(dfn, att):
        return False
    dfn["held_item"] = None
    log.append(f"{att['label']} corroded {dfn['label']}'s {item_name(item)}!")
    return True


def _h_recycle(att, dfn, move, log, field):
    item = att.get("consumed_item")
    if not item or att.get("held_item"):
        return False
    att["held_item"], att["consumed_item"] = item, None
    log.append(f"{att['label']} found one {item_name(item)}!")
    return True


def _h_stockpile(att, dfn, move, log, field):
    if att.get("stockpile", 0) >= 3:
        return False
    att["stockpile"] = att.get("stockpile", 0) + 1
    log.append(f"{att['label']} stockpiled {att['stockpile']}!")
    change_stages(att, att, [{"stat": "def", "change": 1}, {"stat": "spd", "change": 1}], log, field)
    return True


# ---------------------------------------------------------------------------------------------- moves that call moves
COPY_BANNED = NO_SLEEP_TALK | {"protect", "detect", "endure", "kings-shield", "spiky-shield", "baneful-bunker",
                               "obstruct", "silk-trap", "burning-bulwark", "transform", "counter", "mirror-coat",
                               "metal-burst", "destiny-bond", "magic-coat", "snatch", "helping-hand", "follow-me",
                               "rage-powder", "spotlight", "ally-switch", "quash", "after-you", "instruct", "celebrate",
                               "hold-hands", "happy-hour", "splash", "teatime", "revival-blessing"}


def _known_move(p, slug):
    """A move dict for `slug`: one of the Pokemon's own, else one the bot already loaded."""
    from pokebot.api import MOVE_CACHE
    return next((m for m in p.get("moves", []) if m["slug"] == slug), None) or MOVE_CACHE.get(slug)


def _h_metronome(att, dfn, move, log, field):
    from pokebot.api import MOVE_CACHE
    pool = [m for s, m in MOVE_CACHE.items() if m and s not in COPY_BANNED and not m.get("z_base")
            and not m.get("two_turn") and "--" not in s]
    if not pool:
        return False
    call_move(att, dfn, random.choice(pool), log, field)
    return True


def _h_copycat(att, dfn, move, log, field):
    last = field.get("last_used_move")
    if not last or last["slug"] in COPY_BANNED:
        return False
    call_move(att, dfn, last, log, field)
    return True


def _h_mirror_move(att, dfn, move, log, field):
    last = dfn.get("last_move")
    m = _known_move(dfn, last) if last else None
    if not m or last in COPY_BANNED:
        return False
    call_move(att, dfn, m, log, field)
    return True


def _h_me_first(att, dfn, move, log, field):
    m = dfn.get("chosen_move")
    if dfn.get("moved") or not m or m.get("class") == "status" or m["slug"] in COPY_BANNED:
        return False
    call_move(att, dfn, {**m, "power": int((m.get("power") or 0) * 1.5)}, log, field)
    return True


def _h_assist(att, dfn, move, log, field):
    allies = [x for x in field.get("parties", {}).get("player" if att.get("side", "player") == "player" else "opp", [])
              if x is not att]
    pool = [m for x in allies for m in x.get("moves", []) if m["slug"] not in COPY_BANNED and not m.get("two_turn")]
    if not pool:
        return False
    call_move(att, dfn, random.choice(pool), log, field)
    return True


NATURE_POWER = {"electric": "thunderbolt", "grassy": "energy-ball", "misty": "moonblast", "psychic": "psychic"}


def _h_nature_power(att, dfn, move, log, field):
    slug = NATURE_POWER.get(field.get("terrain"), "tri-attack")
    m = _known_move(att, slug)
    if not m:
        return False
    log.append(f"Nature Power turned into {m['name']}!")
    call_move(att, dfn, m, log, field)
    return True


def _h_mimic(att, dfn, move, log, field):
    last = dfn.get("last_move")
    m = _known_move(dfn, last) if last else None
    if not m or last in COPY_BANNED | {"mimic", "struggle"} or any(x["slug"] == last for x in att["moves"]):
        return False
    backup_stat(att, "moves", "pp")
    att["moves"] = [dict(m) if x["slug"] == "mimic" else x for x in att["moves"]]
    att.setdefault("pp", {})[last] = 5
    log.append(f"{att['label']} learned {m['name']}!")
    return True


def _h_transform(att, dfn, move, log, field):
    from pokebot.engine.core import transform_into
    return transform_into(att, dfn, log)


# ---------------------------------------------------------------------------------------------- flags and timers
def _flag(key, text, on_foe=False, value=True, check=None):
    """Sets a flag on the user (or the foe), once."""
    def handler(att, dfn, move, log, field):
        who = dfn if on_foe else att
        if who.get(key) or who["current_hp"] <= 0 or (check and not check(att, dfn)):
            return False
        who[key] = value
        log.append(text.format(who["label"], att["label"]))
        return True
    return handler


def _h_octolock(att, dfn, move, log, field):
    if dfn.get("octolock") or "Ghost" in dfn["types"]:
        return False
    dfn["octolock"] = dfn["no_escape"] = True
    dfn["no_escape_by"] = att
    log.append(f"{dfn['label']} can no longer escape because of Octolock!")
    return True


def _field_timer(key, turns, on_text, off_text):
    """Wonder Room / Magic Room / Mud Sport / Water Sport: 5 turns; using a Room again while it is up ends it."""
    def handler(att, dfn, move, log, field):
        if field.get(key):
            if off_text is None:
                return False
            field[key] = 0
            log.append(off_text)
            on = False
        else:
            field[key] = turns
            log.append(on_text)
            on = True
        if key == "magic_room":
            for party in field.get("parties", {}).values():
                for mon in party:
                    mon["magic_room"] = on
        return True
    return handler


def _h_fairy_lock(att, dfn, move, log, field):
    if field.get("fairy_lock"):
        return False
    field["fairy_lock"] = 2
    for party in field.get("parties", {}).values():
        for mon in party:
            mon["fairy_locked"] = True
    log.append("No one will be able to run away during the next turn!")
    return True


def _h_ion_deluge(att, dfn, move, log, field):
    field["ion_deluge"] = True
    log.append("A deluge of ions showers the battlefield!")
    return True


def _h_lucky_chant(att, dfn, move, log, field):
    s = side(field, att)
    if s.get("lucky_chant"):
        return False
    s["lucky_chant"] = 5
    log.append("The Lucky Chant shielded your team from critical hits!" if att.get("side", "player") == "player"
               else "The Lucky Chant shielded the opposing team from critical hits!")
    return True


def _h_magic_powder(att, dfn, move, log, field):
    return _set_types(dfn, ["Psychic"], log, f"{dfn['label']} transformed into the Psychic type!")


def _h_bestow(att, dfn, move, log, field):
    from pokebot.engine.status_moves import _locked_item
    item = att.get("held_item")
    if not item or dfn.get("held_item") or _locked_item(att, dfn):
        return False
    att["held_item"], dfn["held_item"] = None, item
    log.append(f"{dfn['label']} received {item_name(item)} from {att['label']}!")
    return True


def fainted_allies(field, key):
    """(party index, Pokemon) of every fainted member of side `key`'s party."""
    return [(i, m) for i, m in enumerate(field.get("parties", {}).get(key, [])) if m["current_hp"] <= 0]


def revive(field, key, idx, log):
    """Revival Blessing's effect on the chosen party member: back with half its HP and no status."""
    mon = field["parties"][key][idx]
    if mon["current_hp"] > 0:
        return False
    mon["current_hp"] = max(1, mon["max_hp"] // 2)
    mon["status"], mon["faint_logged"] = None, False
    log.append(f"{mon['label']} was revived and is ready to fight again!")
    field["sides"][key].pop("revive_pending", None)
    return True


def _h_revival_blessing(att, dfn, move, log, field):
    """Revives a fainted party member with half its HP. A trainer picks which (the battle shows a menu: the side's
    "revive_pending" flag); the AI picks the strongest one by itself."""
    key = "player" if att.get("side", "player") == "player" else "opp"
    fainted = fainted_allies(field, key)
    if not fainted:
        return False
    if key == "opp" and not field.get("pvp"):
        idx, _ = max(fainted, key=lambda im: (im[1]["level"], sum(im[1].get("base_stats", {}).values())))
        return revive(field, key, idx, log)
    field["sides"][key]["revive_pending"] = True
    log.append(f"{att['label']} is ready to bring back a fainted ally! Choose one.")
    return True


# ---------------------------------------------------------------------------------------------- double-battle moves
GUARD_TEXT = {"wide_guard": "Wide Guard", "quick_guard": "Quick Guard", "crafty_shield": "Crafty Shield",
              "mat_block": "Mat Block"}
NO_INSTRUCT = {"instruct", "sketch", "transform", "mimic", "bide", "focus-punch", "beak-blast", "shell-trap",
               "struggle", "copycat", "metronome", "mirror-move", "me-first", "assist", "sleep-talk", "nature-power",
               "outrage", "thrash", "petal-dance", "raging-fury", "uproar", "rollout", "ice-ball", "dynamax-cannon"}
NO_SKETCH = {"sketch", "struggle", "chatter"}


def _h_team_guard(att, dfn, move, log, field):
    """Wide Guard (spread moves), Quick Guard (priority moves), Crafty Shield (status moves), Mat Block (damaging
    moves, first turn only): the user's whole side this turn."""
    from pokebot.engine.restrictions import try_protect
    kind = move["arg"]
    if kind != "crafty_shield" and not try_protect(att):
        return False
    side(field, att)[kind] = True
    if kind == "mat_block":
        log.append(f"{att['label']} intends to flip up a mat and block incoming attacks!")
    else:
        log.append(f"{GUARD_TEXT[kind]} protected {att['label']}'s team!")
    return True


def _h_after_you(att, dfn, move, log, field):
    """After You: the target moves right after the user (a raid moves its turn up; alone, it was next anyway)."""
    if dfn["moved"] or dfn["current_hp"] <= 0:
        return False
    field["after_you"] = dfn
    log.append(f"{dfn['label']} took the kind offer!")
    return True


def _h_quash(att, dfn, move, log, field):
    """Quash: the target moves last this turn."""
    if dfn["moved"] or dfn["current_hp"] <= 0:
        return False
    field["quash"] = dfn
    log.append(f"{dfn['label']}'s move was postponed!")
    return True


def _h_instruct(att, dfn, move, log, field):
    """Instruct: the target uses its last move again, right away (it spends the PP)."""
    from pokebot.movedata import pp_left, spend_pp
    last = dfn.get("last_move")
    m = next((x for x in dfn["moves"] if x["slug"] == last), None)
    if dfn["current_hp"] <= 0 or m is None or last in NO_INSTRUCT or m.get("two_turn") or m.get("is_recharge") \
            or pp_left(dfn, m) <= 0 or dfn.get("charging"):
        return False
    boss = field.get("raid_boss")
    foe = boss if boss is not None and dfn is not boss else att     # in a raid, a teammate's foe is the boss
    log.append(f"{dfn['label']} used the move instructed by {att['label']}!")
    spend_pp(dfn, m)
    call_move(dfn, foe, m, log, field)
    return True


def _h_happy_hour(att, dfn, move, log, field):
    log.append("Everyone is caught up in the happy atmosphere!")
    return True


def _h_teatime(att, dfn, move, log, field):
    """Teatime: every Pokemon out eats its Berry (a raid: the whole team and the boss)."""
    from pokebot.engine.core import berry_effect
    mons = list(field.get("raid_allies") or []) + ([field["raid_boss"]] if field.get("raid_boss") else [])
    mons = [m for m in (mons or [att, dfn]) if m["current_hp"] > 0]
    ate = False
    for m in mons:
        berry = m.get("held_item")
        if berry and berry.endswith("-berry"):
            if not ate:
                log.append("It's teatime! Everyone dug in to their Berries!")
            ate = True
            m["consumed_item"], m["held_item"] = berry, None
            log.append(f"{m['label']} ate its {item_name(berry)}!")
            berry_effect(m, berry, log)
    return ate


def _h_sketch(att, dfn, move, log, field):
    """Sketch: the user learns the target's last move in Sketch's place (for this battle)."""
    from pokebot.movedata import max_pp
    last = dfn.get("last_move")
    m = next((x for x in dfn["moves"] if x["slug"] == last), None)
    if m is None or last in NO_SKETCH or any(x["slug"] == last for x in att["moves"]):
        return False
    att["moves"] = [dict(m) if x["slug"] == "sketch" else x for x in att["moves"]]
    att.setdefault("pp", {})[last] = max_pp(m)
    log.append(f"{att['label']} sketched {m['name']}!")
    return True


def _h_ally(att, dfn, move, log, field):
    """A move for an ally, with no ally beside the user: it fails (a raid runs these itself, raid_combat.py)."""
    log.append(f"{att['label']} used {move['name']}... But it failed!")
    return False


EXTRA_HANDLERS = {
    "ally": _h_ally,
    "metronome": _h_metronome, "copycat": _h_copycat, "mirror-move": _h_mirror_move, "me-first": _h_me_first,
    "assist": _h_assist, "nature-power": _h_nature_power, "mimic": _h_mimic, "transform": _h_transform,
    "magic-coat": _flag("magic_coat", "{0} shrouded itself with Magic Coat!"),
    "snatch": _flag("snatch", "{0} waits for a target to make a move!"),
    "lock-on": _flag("lock_on", "{0} took aim at its target!"),
    "laser-focus": _flag("laser_focus", "{0} concentrated intensely!", value=2),
    "imprison": _flag("imprison", "{0} sealed any moves its target shares with it!"),
    "grudge": _flag("grudge", "{0} wants its target to bear a grudge!"),
    "nightmare": _flag("nightmare", "{0} began having a nightmare!", on_foe=True,
                       check=lambda a, d: d["status"] == "slp"),
    "embargo": _flag("embargo", "{0} can't use items anymore!", on_foe=True, value=5),
    "identify": _flag("identified", "{1} identified {0}!", on_foe=True),
    "miracle-eye": _flag("miracle_eye", "{1} identified {0}!", on_foe=True),
    "telekinesis": _flag("telekinesis", "{0} was hurled into the air!", on_foe=True, value=3),
    "electrify": _flag("electrified", "{0}'s moves have been electrified!", on_foe=True),
    "powder": _flag("powder", "{0} is covered in powder!", on_foe=True),
    "octolock": _h_octolock, "fairy-lock": _h_fairy_lock, "ion-deluge": _h_ion_deluge, "lucky-chant": _h_lucky_chant,
    "wonder-room": _field_timer("wonder_room", 5, "It created a bizarre area in which Defense and Sp. Def stats are swapped!",
                                "Wonder Room wore off, and Defense and Sp. Def stats returned to normal!"),
    "magic-room": _field_timer("magic_room", 5, "It created a bizarre area in which Pokemon's held items lose their effects!",
                               "Magic Room wore off, and held items' effects returned to normal!"),
    "mud-sport": _field_timer("mud_sport", 5, "Electricity's power was weakened!", None),
    "water-sport": _field_timer("water_sport", 5, "Fire's power was weakened!", None),
    "magic-powder": _h_magic_powder, "bestow": _h_bestow, "revival-blessing": _h_revival_blessing,
    "stockpile": _h_stockpile,
    "splash": _h_splash, "sleep-talk": _h_sleep_talk, "destiny-bond": _h_destiny_bond, "tidy-up": _h_tidy_up,
    "shed-tail": _h_shed_tail, "fillet-away": _h_fillet_away, "take-heart": _h_take_heart, "heal-cure": _h_heal_cure,
    "refresh": _h_refresh, "purify": _h_purify, "psycho-shift": _h_psycho_shift,
    "psych-up": _h_psych_up, "guard-swap": _swap_stages(("def", "spd"), "all changes to its Defense and Sp. Def"),
    "power-swap": _swap_stages(("atk", "spa"), "all changes to its Attack and Sp. Atk"),
    "heart-swap": _swap_stages(STAGE_KEYS, "stat changes"),
    "topsy-turvy": _h_topsy_turvy, "acupressure": _h_acupressure,
    "power-trick": _swap_raw(("attack",), ("defense",), "{} switched its Attack and Defense!"),
    "power-shift": _swap_raw(("attack", "special-attack"), ("defense", "special-defense"),
                             "{} switched its offensive and defensive stats!"),
    "speed-swap": _h_speed_swap,
    "guard-split": _split(("defense", "special-defense"), "guard"),
    "power-split": _split(("attack", "special-attack"), "power"),
    "flower-shield": _h_flower_shield,
    "rototiller": _h_rototiller, "toxic-thread": _h_toxic_thread, "tar-shot": _h_tar_shot,
    "venom-drench": _h_venom_drench,
    "worry-seed": _h_set_foe_ability("Insomnia"), "simple-beam": _h_set_foe_ability("Simple"),
    "entrainment": _h_entrainment, "role-play": _h_role_play, "doodle": _h_doodle,
    "team-guard": _h_team_guard, "after-you": _h_after_you, "quash": _h_quash, "instruct": _h_instruct,
    "happy-hour": _h_happy_hour, "teatime": _h_teatime, "sketch": _h_sketch, "skill-swap": _h_skill_swap, "gastro-acid": _h_gastro_acid,
    "soak": _h_soak, "trick-or-treat": _add_type("Ghost"), "forests-curse": _add_type("Grass"),
    "reflect-type": _h_reflect_type, "camouflage": _h_camouflage, "conversion": _h_conversion,
    "conversion-2": _h_conversion_2,
    "spite": _h_spite, "magnet-rise": _timer("magnet_rise", 5, "{} levitated with electromagnetism!"),
    "heal-block": _timer("heal_block", 5, "{} was prevented from healing!", on_foe=True),
    "corrosive-gas": _h_corrosive_gas, "recycle": _h_recycle,
}
