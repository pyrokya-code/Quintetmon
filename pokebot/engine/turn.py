"""Turn flow: begin / end of turn, play_turn, resume_turn, opponent_turn."""

from __future__ import annotations

import random

from pokebot.engine.core import (
    pct_hp,
    FLEE_EVENTS,
    UNNERVE,
    announce_faints,
    FORCE_EVENT,
    PIVOT_EVENT,
    ab,
    illusion_break,
    announce_paradox_boost,
    change_form,
    change_stages,
    heal_hp,
    inflict_status,
    is_grounded,
    it,
    lose_hp,
    move_priority,
    release_stale_traps,
    run_form_checks,
    set_gravity,
    side,
    side_key,
    status_block_reason,
    update_forecast,
    wx,
)
from pokebot.engine.damage import effective_speed
from pokebot.engine.execution import hit_damage
from pokebot.engine.restrictions import check_berry_trigger, locked_move
from pokebot.engine.status_moves import execute_move, note_faints
from pokebot.gamedata import SIDE_TIMERS, STAGE_KEYS, WEATHER_END
from pokebot.items import item_name
from pokebot.movedata import pp_left


# ---- the end of the turn ------------------------------------------------------------------------------------
# The games' order (Gen 9): each step runs for every active Pokemon, fastest first (Trick Room: slowest first; a tie is
# a coin flip), before the next step starts. A Pokemon that faints along the way takes no part in what's left (nothing
# heals it back), and Leech Seed only drains while the seeder's side has someone out.
#   1 weather: it ends first (then no damage that turn), else sandstorm damage and the weather abilities
#   2 Future Sight / Doom Desire      3 Wish
#   4 Grassy Terrain, then Hydration / Shed Skin, then Leftovers / Black Sludge
#   5 Aqua Ring  6 Ingrain  7 Leech Seed  8 poison (Poison Heal)  9 burn  10 Nightmare  11 Curse  12 binding moves
#   13 Octolock  14 Salt Cure  15 Taunt / Encore / Disable / Magnet Rise / Telekinesis / Heal Block / Embargo end
#   16 Yawn  17 Perish Song
#   18 the field: screens & co. on each side, Trick Room, Gravity, the Rooms, the terrain end
#   19 Speed Boost (not on the turn it came in mid-turn), Bad Dreams, Moody, Hunger Switch
# Sitrus / Oran Berries are checked after every step (they act as soon as the HP drops).

def _alive(p):
    return p["current_hp"] > 0


def _hurt(p, amount, log, text):
    if ab(p) != "magic-guard":
        lose_hp(p, max(1, amount), log, text)


def _eot_weather(p, foe, log, field):
    hab, who, w = ab(p), p["label"], wx(field)
    if w == "sand" and not any(t in ("Rock", "Ground", "Steel") for t in p["types"]) \
            and hab not in ("overcoat", "sand-veil", "sand-rush", "sand-force") and it(p) != "safety-goggles":
        _hurt(p, pct_hp(p) // 16, log, f"{who} is buffeted by the sandstorm!")      # NB: Snow does no chip damage
    elif w == "rain" and hab == "rain-dish":
        heal_hp(p, max(1, p["max_hp"] // 16), log, f"{who}'s Rain Dish restored HP!")
    elif w == "rain" and hab == "dry-skin":
        heal_hp(p, max(1, p["max_hp"] // 8), log, f"{who}'s Dry Skin restored HP!")
    elif w == "sun" and hab in ("dry-skin", "solar-power"):
        _hurt(p, pct_hp(p) // 8, log, f"{who} was hurt by the sunlight!")
    elif w == "snow" and hab == "ice-body":
        heal_hp(p, max(1, p["max_hp"] // 16), log, f"{who}'s Ice Body restored HP!")
    if hab == "ice-face" and p.get("ice_face_broken") and w == "snow":
        p["ice_face_broken"] = False
        change_form(p, "base")
        log.append(f"{who}'s Ice Face was restored!")


def _eot_wish(p, foe, log, field):
    s = side(field, p)
    if s["wish"][0] > 0:
        s["wish"][0] -= 1
        if s["wish"][0] == 0:
            heal_hp(p, s["wish"][1], log, f"{p['label']}'s wish came true!")


def _eot_grassy(p, foe, log, field):
    if field.get("terrain") == "grassy" and is_grounded(p):
        heal_hp(p, max(1, p["max_hp"] // 16), log, f"{p['label']} was healed by Grassy Terrain!")


def _eot_cures(p, foe, log, field):
    hab, who = ab(p), p["label"]
    if hab == "hydration" and p["status"] and wx(field) == "rain":
        p["status"] = None
        log.append(f"{who}'s Hydration cured its status!")
    elif hab == "shed-skin" and p["status"] and random.random() < 1 / 3:
        p["status"] = None
        log.append(f"{who} shed its skin and cured its status!")


def _eot_items(p, foe, log, field):
    who = p["label"]
    if it(p) == "leftovers":
        heal_hp(p, max(1, p["max_hp"] // 16), log, f"{who}'s Leftovers restored HP!")
    elif it(p) == "black-sludge":
        if "Poison" in p["types"]:
            heal_hp(p, max(1, p["max_hp"] // 16), log, f"{who}'s Black Sludge restored HP!")
        else:
            _hurt(p, pct_hp(p) // 8, log, f"{who} is hurt by its Black Sludge!")
    from pokebot.engine.more_items import end_of_turn
    end_of_turn(p, log, field)                       # Flame Orb, Toxic Orb, Sticky Barb


def _eot_aqua_ring(p, foe, log, field):
    if p["aqua_ring"]:
        heal_hp(p, max(1, int(p["max_hp"] // 16 * (1.3 if it(p) == "big-root" else 1))), log, f"Aqua Ring restored {p['label']}'s HP!")


def _eot_ingrain(p, foe, log, field):
    if p["ingrain"]:
        heal_hp(p, max(1, int(p["max_hp"] // 16 * (1.3 if it(p) == "big-root" else 1))), log, f"{p['label']} absorbed nutrients with its roots!")


def _eot_leech_seed(p, foe, log, field):
    if p["seeded"] and _alive(foe) and ab(p) != "magic-guard":       # nobody across: nothing to feed, no damage
        amount = lose_hp(p, max(1, pct_hp(p) // 8), log, f"{p['label']}'s health is sapped by Leech Seed!")
        if ab(p) == "liquid-ooze":
            _hurt(foe, amount, log, f"{foe['label']} sucked up liquid ooze!")
        else:
            heal_hp(foe, int(amount * (1.3 if it(foe) == "big-root" else 1)), log, f"{foe['label']} absorbed the sapped HP!")


def _eot_poison(p, foe, log, field):
    who, st = p["label"], p["status"]
    if st in ("psn", "tox") and ab(p) == "poison-heal":
        heal_hp(p, max(1, p["max_hp"] // 8), log, f"{who}'s Poison Heal restored HP!")
    elif st == "psn":
        _hurt(p, pct_hp(p) // 8, log, f"{who} was hurt by poison!")
    elif st == "tox":
        _hurt(p, pct_hp(p) * p["tox_count"] // 16, log, f"{who} was hurt by toxic poison!")
    if st == "tox":
        p["tox_count"] = min(15, p["tox_count"] + 1)


def _eot_burn(p, foe, log, field):
    if p["status"] == "brn":
        _hurt(p, pct_hp(p) // (32 if ab(p) == "heatproof" else 16), log, f"{p['label']} was hurt by its burn!")


def _eot_nightmare(p, foe, log, field):
    if p.get("nightmare"):
        if p["status"] != "slp":
            p["nightmare"] = False
        else:
            _hurt(p, pct_hp(p) // 4, log, f"{p['label']} is locked in a nightmare!")


def _eot_curse(p, foe, log, field):
    if p.get("cursed"):
        _hurt(p, pct_hp(p) // 4, log, f"{p['label']} is afflicted by the curse!")


def _eot_binding(p, foe, log, field):
    release_stale_traps(p, foe)                      # its trapper switched out or fainted: no more Magma Storm
    if p["trapped_turns"] > 0:
        p["trapped_turns"] -= 1
        if p["trapped_turns"] == 0:
            log.append(f"{p['label']} was freed from {p['trapped_move_name']}!")
        else:
            band = it(p.get("trapped_by") or {}) == "binding-band"         # Binding Band: 1/6 instead of 1/8
            _hurt(p, pct_hp(p) // (6 if band else 8), log, f"{p['label']} is hurt by {p['trapped_move_name']}!")


def _eot_octolock(p, foe, log, field):
    if p.get("octolock") and _alive(foe):
        change_stages(foe, p, [{"stat": "def", "change": -1}, {"stat": "spd", "change": -1}], log, field)


def _eot_syrup_bomb(p, foe, log, field):
    if p.get("syrup_bomb", 0) > 0:
        p["syrup_bomb"] -= 1                       # a foe's drop: Clear Body / Mirror Armor apply
        change_stages(foe if _alive(foe) else p, p, [{"stat": "spe", "change": -1}], log, field)


def _eot_salt_cure(p, foe, log, field):
    if p.get("salt_cure"):
        _hurt(p, pct_hp(p) // (4 if any(t in p["types"] for t in ("Water", "Steel")) else 8), log,
              f"{p['label']} is hurt by Salt Cure!")


def _eot_timers(p, foe, log, field):
    who = p["label"]
    if p["encore_turns"] > 0 and not any(m["slug"] == p["last_move"] and pp_left(p, m) > 0 for m in p["moves"]):
        p["encore_turns"] = 1          # the encored move ran out of PP: Encore ends now (Showdown's onResidual)
    for key, label in (("taunt", "taunt"), ("encore_turns", "encore"), ("disable_turns", "disable")):
        if p[key] > 0:
            p[key] -= 1
            if p[key] == 0:
                if key == "disable_turns":
                    p["disable_slug"] = None
                log.append(f"{who}'s {label} wore off.")
    for key, text in (("magnet_rise", "{}'s electromagnetism wore off!"), ("telekinesis", "{} was freed from the telekinesis!"),
                      ("heal_block", "{}'s Heal Block wore off!"), ("embargo", "{} can use items again!"),
                      ("throat_chop", None),
                      ("laser_focus", None)):
        if p.get(key):
            p[key] -= 1
            if p[key] == 0 and text:
                log.append(text.format(who))


def _eot_yawn(p, foe, log, field):
    if p["yawn"] > 0:
        p["yawn"] -= 1
        if p["yawn"] == 0 and status_block_reason(p, "slp", field, p) is None:
            inflict_status(p, "slp", log)


def _eot_perish(p, foe, log, field):
    if p["perish"] > 0:
        p["perish"] -= 1
        log.append(f"{p['label']}'s perish count fell to {p['perish']}!")
        if p["perish"] == 0:
            p["current_hp"] = 0


def reeat_berry(p, berry, log):
    """Cud Chew: the Berry's effect once more (core.berry_effect)."""
    from pokebot.engine.core import berry_effect
    berry_effect(p, berry, log)


MIMICRY_TYPES = {"electric": "Electric", "grassy": "Grass", "misty": "Fairy", "psychic": "Psychic"}


def mimicry(p, field):
    """Mimicry: the Pokemon is the terrain's type while there is one (not while Terastallized)."""
    if ab(p) != "mimicry" or p.get("terastallized") or p["current_hp"] <= 0:
        return
    want = MIMICRY_TYPES.get((field or {}).get("terrain"))
    p["types"] = [want] if want else list(p.get("base_types") or p["types"])


def _eot_abilities(p, foe, log, field):
    hab, who = ab(p), p["label"]
    if hab == "speed-boost":
        if not p.get("fresh"):                       # not on the turn it came in (a lead or a replacement does boost)
            change_stages(p, p, [{"stat": "spe", "change": 1}], log, field)
    elif hab == "bad-dreams" and _alive(foe) and foe["status"] == "slp" and ab(foe) != "magic-guard":
        lose_hp(foe, max(1, pct_hp(foe) // 8), log, f"{foe['label']} is tormented by bad dreams!")
    elif hab == "moody":
        pool = list(STAGE_KEYS)
        ups = [s_ for s_ in pool if p["stat_stages"][s_] < 6]
        up = random.choice(ups) if ups else None
        if up:
            change_stages(p, p, [{"stat": up, "change": 2}], log, field)
        downs = [s_ for s_ in pool if s_ != up and p["stat_stages"][s_] > -6]
        if downs:
            change_stages(p, p, [{"stat": random.choice(downs), "change": -1}], log, field)
    elif hab == "harvest" and not p.get("held_item") and str(p.get("consumed_item") or "").endswith("-berry") \
            and (wx(field) == "sun" or random.random() < 0.5):
        p["held_item"], p["consumed_item"] = p["consumed_item"], None
        log.append(f"{who} harvested one {item_name(p['held_item'])}!")
        check_berry_trigger(p, log)
    elif hab == "cud-chew" and p.get("cud_chew"):
        p["cud_chew"]["turns"] -= 1
        if p["cud_chew"]["turns"] <= 0:
            berry = p.pop("cud_chew")["berry"]
            log.append(f"{who} chewed its {item_name(berry)} again!")
            reeat_berry(p, berry, log)
            p["cud_chew"] = None
    elif hab == "hunger-switch" and "hangry" in (p.get("forms") or {}):
        nxt = "base" if p.get("form") == "hangry" else "hangry"
        change_form(p, nxt, log, f"{who} switched to {'Full Belly' if nxt == 'base' else 'Hangry'} Mode!")


EOT_BEFORE_FIELD = (_eot_weather, "future", _eot_wish, _eot_grassy, _eot_cures, _eot_items, _eot_aqua_ring,
                    _eot_ingrain, _eot_leech_seed, _eot_poison, _eot_burn, _eot_nightmare, _eot_curse, _eot_binding,
                    _eot_octolock, _eot_syrup_bomb, _eot_salt_cure, _eot_timers, _eot_yawn, _eot_perish)
EOT_AFTER_FIELD = (_eot_abilities,)


def residual_order(player, opp, field):
    """Both active Pokemon, the one that acts first at the end of the turn first."""
    a, b = effective_speed(player, field), effective_speed(opp, field)
    if a == b:
        return random.choice([[player, opp], [opp, player]])
    return [player, opp] if (a > b) != (field["trick_room"] > 0) else [opp, player]


def _run_steps(steps, order, log, field):
    for step in steps:
        if step == "future":
            _future_sight(order, log, field)
        else:
            for p in order:
                foe = order[1] if p is order[0] else order[0]
                if _alive(p):
                    step(p, foe, log, field)
        for p in order:
            check_berry_trigger(p, log)
        announce_faints(log, *order)


def apply_end_of_turn_effects(p, foe, log, field):
    """One Pokemon's end-of-turn effects, in order (the battle runs them for both at once, step by step: end_turn)."""
    if p["roost_types"]:
        p["types"], p["roost_types"] = p["roost_types"], None
    _run_single(p, foe, log, field)
    p["turns_out"] += 1


def _run_single(p, foe, log, field):
    for step in EOT_BEFORE_FIELD + EOT_AFTER_FIELD:
        if step != "future" and _alive(p):
            step(p, foe, log, field)
        check_berry_trigger(p, log)
    announce_faints(log, p, foe)


def _weather_tick(field, log):
    """Step 1: the weather counts down first; when it ends it does nothing more this turn."""
    if field["weather"] and not field.get("primal"):
        field["weather_turns"] -= 1
        if field["weather_turns"] <= 0:
            log.append(WEATHER_END.get(field["weather"], "The weather cleared."))
            field["weather"] = None


def _future_sight(order, log, field):
    for p in order:
        s = field["sides"][side_key(p)]
        future = s.get("future")
        if not future:
            continue
        future["turns"] -= 1
        if future["turns"] > 0:
            continue
        s["future"] = None
        target = (field.get("active") or {}).get(side_key(p)) or p
        if target["current_hp"] <= 0:
            continue
        dmg, mult, _ = hit_damage(future["att"], target, future["move"], False, field)
        if mult == 0 or dmg <= 0:
            log.append(f"It doesn't affect {target['label']}...")
        else:
            lose_hp(target, dmg, log, f"{target['label']} took the {future['move']['name']} attack!")


def field_end_of_turn(field, log):
    """Step 18: the field's timers (screens & co. on each side, Trick Room, Gravity, the Rooms, then the terrain)."""
    for key, s in field["sides"].items():
        for k, label in SIDE_TIMERS:
            if s[k] > 0:
                s[k] -= 1
                if s[k] == 0:
                    who = (field.get("names") or {}).get(key) or ("your" if key == "player" else "the wild")
                    log.append(f"{label} wore off on {who} side.")
        if s.get("lucky_chant"):
            s["lucky_chant"] -= 1
            if s["lucky_chant"] <= 0:
                log.append("The Lucky Chant wore off!")
    if field["trick_room"] > 0:
        field["trick_room"] -= 1
        if field["trick_room"] == 0:
            log.append("The twisted dimensions returned to normal!")
    if field.get("gravity"):
        field["gravity"] -= 1
        if field["gravity"] <= 0:
            set_gravity(field, False)
            log.append("Gravity returned to normal!")
    for key, text in (("wonder_room", "Wonder Room wore off, and Defense and Sp. Def stats returned to normal!"),
                      ("magic_room", "Magic Room wore off, and held items' effects returned to normal!"),
                      ("mud_sport", "The effects of Mud Sport have faded."),
                      ("water_sport", "The effects of Water Sport have faded."), ("fairy_lock", None)):
        if field.get(key):
            field[key] -= 1
            if field[key] <= 0:
                field[key] = 0
                if text:
                    log.append(text)
                if key in ("magic_room", "fairy_lock"):
                    for party in field.get("parties", {}).values():
                        for mon in party:
                            mon["magic_room" if key == "magic_room" else "fairy_locked"] = False
    if field.get("terrain") and not field.get("terrain_locked"):      # (a locked terrain never ends)
        field["terrain_turns"] -= 1
        if field["terrain_turns"] <= 0:
            log.append(WEATHER_END.get(field["terrain"], "The terrain faded."))
            field["terrain"] = None
    if not field.get("echoed_voice_used"):
        field["echoed_voice_count"] = 0
    field["echoed_voice_used"] = False


def battle_decided(field, player, opp):
    """True when one side has nobody left standing (its whole party fainted): the battle is over."""
    parties = field.get("parties") or {}
    for p in (player, opp):
        party = parties.get(side_key(p)) or [p]
        if p["current_hp"] <= 0 and all(m["current_hp"] <= 0 for m in party if m):
            return True
    return False


def end_turn(player, opp, log, field):
    for p in (player, opp):
        if p["roost_types"]:                         # Roost lasts the turn
            p["types"], p["roost_types"] = p["roost_types"], None
    if battle_decided(field, player, opp):          # the last Pokemon of a side fainted: the battle ends right there,
        note_faints(field, player, opp)              # no poison, Leftovers, weather... after it
        return
    order = residual_order(player, opp, field)
    _weather_tick(field, log)
    _run_steps(EOT_BEFORE_FIELD, order, log, field)
    field_end_of_turn(field, log)
    _run_steps(EOT_AFTER_FIELD, order, log, field)
    for p in (player, opp):
        p["turns_out"] += 1
        p["fresh"] = False
    update_forecast(player, field)
    update_forecast(opp, field)
    run_form_checks(field, log)
    announce_paradox_boost(player, field, log)
    announce_paradox_boost(opp, field, log)
    note_faints(field, player, opp)


def begin_turn(player, opp, field):
    field["events"].clear()
    field["turn_id"] = field.get("turn_id", 0) + 1     # (stat changes "this turn": Lash Out, Burning Jealousy...)
    field["turn_open"], field["pending_move"] = False, None
    field["ally_fainted_prev"], field["ally_fainted"] = field["ally_fainted"], {"player": False, "opp": False}
    for p in (player, opp):
        if p.get("illusion") and ab(p) != "illusion":       # its ability was turned off (Gastro Acid, Neutralizing Gas...)
            illusion_break(p, None)
    for p, o in ((player, opp), (opp, player)):
        p["unnerved"] = ab(o) in UNNERVE and o["current_hp"] > 0          # Unnerve / As One: no Berries
        mimicry(p, field)
    for p in (player, opp):
        p["dmg_taken"] = {"physical": 0, "special": 0}
        if not p["used_protect"]:
            p["protect_count"] = 0
        p["used_protect"] = False
        p["protected"] = None
        p["endure"] = False
        p["flinched"] = False
        p["moved"] = False
        p["chosen_move"] = None
        p["magic_coat"] = p["snatch"] = p["electrified"] = p["powder"] = False     # this-turn-only effects
    field["ion_deluge"] = False
    field.pop("after_you", None)
    field.pop("quash", None)
    for s in (field.get("sides") or {}).values():          # Wide / Quick Guard, Crafty Shield, Mat Block: one turn
        for k in ("wide_guard", "quick_guard", "crafty_shield", "mat_block"):
            s.pop(k, None)


def decide_order(player, opp, p_move, o_move, log, field):
    """True if the player moves first this turn."""
    p_prio, o_prio = move_priority(player, p_move, field), move_priority(opp, o_move, field)
    if p_prio != o_prio:
        return p_prio > o_prio
    from pokebot.engine.more_items import order_bracket
    p_b, o_b = order_bracket(player, log), order_bracket(opp, log)       # Quick Claw, Custap Berry; Lagging Tail
    if p_b != o_b:
        return p_b > o_b
    p_quick = ab(player) == "quick-draw" and p_move["class"] != "status" and random.random() < 0.3
    o_quick = ab(opp) == "quick-draw" and o_move["class"] != "status" and random.random() < 0.3
    if p_quick != o_quick:
        log.append(f"{(player if p_quick else opp)['label']}'s Quick Draw let it move first!")
        return p_quick
    p_lag = ab(player) == "stall" or (ab(player) == "mycelium-might" and p_move["class"] == "status")
    o_lag = ab(opp) == "stall" or (ab(opp) == "mycelium-might" and o_move["class"] == "status")
    if p_lag != o_lag:
        return o_lag
    p_spe, o_spe = effective_speed(player, field), effective_speed(opp, field)
    if p_spe == o_spe:
        return random.choice([True, False])
    return (p_spe > o_spe) != (field["trick_room"] > 0)


def _after_move(att, dfn, field, pending=None):
    """What a move's events leave to do: "flee" (the battle is over), "force" (a Pokemon gets dragged out: the view
    switches it, then continue_after_force finishes the turn; `pending` is the move still to come, for Red Card),
    "pivot" (U-turn & co: the view asks for the switch, then resume_turn) or None (the turn goes on)."""
    ev = field["events"]
    if ev & FLEE_EVENTS:
        return "flee"
    if ev & set(FORCE_EVENT.values()):
        field["after_force"] = pending or (None, None)
        return "force"
    return None


def _needs_target(move):
    return bool(move) and (move.get("class") != "status" or move.get("target") == "target")


def _late_move(att, dfn, move, log, field):
    """A move still to come this turn whose target may be gone (fainted by itself, or a replacement that fainted to
    entry hazards): an attack fails with no target, a move on the user / the field (Dragon Dance, Stealth Rock...) still
    happens, as in Showdown."""
    if dfn["current_hp"] <= 0 and _needs_target(move):
        log.append(f"{att['label']} used {move['name']}... but there was no target!")
        return
    execute_move(att, dfn, move, log, field)
    announce_faints(log, att, dfn)


def play_turn(player, opp, p_move, o_move, log, field):
    begin_turn(player, opp, field)
    p_move, o_move = locked_move(player, p_move), locked_move(opp, o_move)
    player["chosen_move"], opp["chosen_move"] = p_move, o_move
    player_first = decide_order(player, opp, p_move, o_move, log, field)

    (first_p, first_m, second_p, second_m) = (player, p_move, opp, o_move) if player_first else (opp, o_move, player, p_move)
    execute_move(first_p, second_p, first_m, log, field)
    announce_faints(log, first_p, second_p)
    ev = field["events"]
    # Roar / Dragon Tail / Eject Button on the slower one: it is gone, its move with it. Red Card on the faster one
    # (it hit the card): the faster one is dragged out and the slower one still moves, at whoever comes in.
    red_card = FORCE_EVENT[side_key(first_p)] in ev and FORCE_EVENT[side_key(second_p)] not in ev \
        and second_p["current_hp"] > 0
    if _after_move(first_p, second_p, field, (second_m, side_key(second_p)) if red_card else None):
        return
    if second_p["current_hp"] > 0:
        pivoted = {s for s, e in PIVOT_EVENT.items() if e in ev}
        if side_key(first_p) in pivoted:      # U-turn & co: the slower side still has to move after the switch
            field["turn_open"], field["pending_move"], field["pending_side"] = True, second_m, side_key(second_p)
            return
        if side_key(second_p) in pivoted:     # Emergency Exit / Wimp Out: leaves before it can move
            field["turn_open"], field["pending_move"], field["pending_side"] = True, None, None
            return
        # the first mover may have fainted by itself (Memento, Explosion, Healing Wish): nothing left to aim at
        _late_move(second_p, first_p, second_m, log, field)
    if _after_move(second_p, first_p, field):
        return
    if ev & set(PIVOT_EVENT.values()):        # the slower one U-turned (or the faster one's Emergency Exit): the switch
        field["turn_open"], field["pending_move"], field["pending_side"] = True, None, None     # comes before the end
        return
    end_turn(player, opp, log, field)


def resume_turn(player, opp, log, field):
    """After a U-turn & co switch: the move still to come (if any), then the end of the turn."""
    field["turn_open"] = False
    pending = field.get("pending_move")
    field["pending_move"], side_ = None, field.get("pending_side")
    field["pending_side"] = None
    if pending:
        att, dfn = (player, opp) if side_ == "player" else (opp, player)
        if att["current_hp"] > 0:              # (the replacement may have fainted to hazards: only an attack fails)
            _late_move(att, dfn, pending, log, field)
            if _after_move(att, dfn, field):
                return
            if PIVOT_EVENT[side_key(att)] in field["events"]:   # it U-turned too: that switch first, then the end
                field["turn_open"] = True
                return
    end_turn(player, opp, log, field)


def continue_after_force(player, opp, log, field):
    """After the views dragged a Pokemon out (Roar, Dragon Tail, Red Card, Eject Button): the move still to come (Red
    Card), then the end of the turn - the residual effects happen as usual."""
    move, side_ = field.pop("after_force", None) or (None, None)
    for key in FORCE_EVENT.values():
        field["events"].discard(key)
    if move:
        att, dfn = (player, opp) if side_ == "player" else (opp, player)
        if att["current_hp"] > 0:
            _late_move(att, dfn, move, log, field)
            if _after_move(att, dfn, field):
                return
            if PIVOT_EVENT[side_key(att)] in field["events"]:
                field["turn_open"], field["pending_move"], field["pending_side"] = True, None, None
                return
    end_turn(player, opp, log, field)
