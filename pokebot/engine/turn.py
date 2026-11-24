"""Turn flow: begin / end of turn, play_turn, resume_turn, opponent_turn."""

from __future__ import annotations

import random

from pokebot.engine.core import (
    PIVOT_EVENT,
    STOP_EVENTS,
    ab,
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


def apply_end_of_turn_effects(p, foe, log, field):
    if p["roost_types"]:
        p["types"], p["roost_types"] = p["roost_types"], None
    p["turns_out"] += 1
    if p["current_hp"] <= 0:
        return
    hab, who, w, mg = ab(p), p["label"], wx(field), ab(p) == "magic-guard"

    def hurt(amount, text):
        if not mg:
            lose_hp(p, max(1, amount), log, text)

    if w == "sand" and not any(t in ("Rock", "Ground", "Steel") for t in p["types"]) \
            and hab not in ("overcoat", "sand-veil", "sand-rush", "sand-force") and it(p) != "safety-goggles":
        hurt(p["max_hp"] // 16, f"{who} is buffeted by the sandstorm!")      # NB: Snow does no chip damage in Gen 9
    if w == "rain":
        if hab == "rain-dish":
            heal_hp(p, max(1, p["max_hp"] // 16), log, f"{who}'s Rain Dish restored HP!")
        elif hab == "dry-skin":
            heal_hp(p, max(1, p["max_hp"] // 8), log, f"{who}'s Dry Skin restored HP!")
        if hab == "hydration" and p["status"]:
            p["status"] = None
            log.append(f"{who}'s Hydration cured its status!")
    elif w == "sun" and hab in ("dry-skin", "solar-power"):
        hurt(p["max_hp"] // 8, f"{who} was hurt by the sunlight!")
    elif w == "snow" and hab == "ice-body":
        heal_hp(p, max(1, p["max_hp"] // 16), log, f"{who}'s Ice Body restored HP!")
    if hab == "ice-face" and p.get("ice_face_broken") and w == "snow":
        p["ice_face_broken"] = False
        change_form(p, "base")
        log.append(f"{who}'s Ice Face was restored!")
    if it(p) == "leftovers":
        heal_hp(p, max(1, p["max_hp"] // 16), log, f"{who}'s Leftovers restored HP!")
    elif it(p) == "black-sludge":
        if "Poison" in p["types"]:
            heal_hp(p, max(1, p["max_hp"] // 16), log, f"{who}'s Black Sludge restored HP!")
        else:
            hurt(p["max_hp"] // 8, f"{who} is hurt by its Black Sludge!")
    if field.get("terrain") == "grassy" and is_grounded(p):
        heal_hp(p, max(1, p["max_hp"] // 16), log, f"{who} was healed by Grassy Terrain!")

    s = side(field, p)
    if p["current_hp"] > 0 and s["wish"][0] > 0:
        s["wish"][0] -= 1
        if s["wish"][0] == 0:
            heal_hp(p, s["wish"][1], log, f"{who}'s wish came true!")
    if p["current_hp"] > 0 and (p["ingrain"] or p["aqua_ring"]):
        heal_hp(p, max(1, p["max_hp"] // 16), log, f"{who} restored a little HP!")
    if p["current_hp"] > 0 and p["seeded"] and foe["current_hp"] > 0 and not mg:   # nobody across: nothing to feed
        amount = min(max(1, p["max_hp"] // 8), p["current_hp"])
        lose_hp(p, amount, log, f"{who}'s health is sapped by Leech Seed!")
        if hab == "liquid-ooze":
            lose_hp(foe, amount, log, f"{foe['label']} sucked up liquid ooze!")
        else:
            heal_hp(foe, amount, log, f"{foe['label']} absorbed the sapped HP!")
    if p["current_hp"] > 0 and p.get("cursed") and not mg:
        lose_hp(p, max(1, p["max_hp"] // 4), log, f"{who} is afflicted by the curse!")
    if p["current_hp"] > 0 and p.get("nightmare"):
        if p["status"] != "slp":
            p["nightmare"] = False
        elif not mg:
            lose_hp(p, max(1, p["max_hp"] // 4), log, f"{who} is locked in a nightmare!")
    if p["current_hp"] > 0 and p.get("octolock") and foe["current_hp"] > 0:
        change_stages(foe, p, [{"stat": "def", "change": -1}, {"stat": "spd", "change": -1}], log, field)
    for key, text in (("magnet_rise", "{}'s electromagnetism wore off!"), ("telekinesis", "{} was freed from the telekinesis!"),
                      ("heal_block", "{}'s Heal Block wore off!"), ("embargo", "{} can use items again!"),
                      ("laser_focus", None)):
        if p.get(key):
            p[key] -= 1
            if p[key] == 0 and text and p["current_hp"] > 0:
                log.append(text.format(who))
    release_stale_traps(p, foe)                      # its trapper switched out or fainted: no more Magma Storm
    if p["current_hp"] > 0 and p["trapped_turns"] > 0:
        p["trapped_turns"] -= 1
        if p["trapped_turns"] == 0:
            log.append(f"{who} was freed from {p['trapped_move_name']}!")
        else:
            hurt(p["max_hp"] // 8, f"{who} is hurt by {p['trapped_move_name']}!")

    st = p["status"]
    if p["current_hp"] > 0 and st in ("psn", "tox") and hab == "poison-heal":
        heal_hp(p, max(1, p["max_hp"] // 8), log, f"{who}'s Poison Heal restored HP!")
    elif p["current_hp"] > 0 and st == "brn":
        hurt(p["max_hp"] // 16, f"{who} was hurt by its burn!")
    elif p["current_hp"] > 0 and st == "psn":
        hurt(p["max_hp"] // 8, f"{who} was hurt by poison!")
    elif p["current_hp"] > 0 and st == "tox":
        hurt(p["max_hp"] * p["tox_count"] // 16, f"{who} was hurt by toxic poison!")
        p["tox_count"] = min(15, p["tox_count"] + 1)
    if p["current_hp"] > 0 and p.get("salt_cure"):
        hurt(p["max_hp"] // (4 if any(t in p["types"] for t in ("Water", "Steel")) else 8), f"{who} is hurt by Salt Cure!")
    if p["current_hp"] > 0 and p["status"] == "slp" and ab(foe) == "bad-dreams" and not mg:
        lose_hp(p, max(1, p["max_hp"] // 8), log, f"{who} is tormented by bad dreams!")

    if p["current_hp"] > 0:
        if hab == "speed-boost":
            change_stages(p, p, [{"stat": "spe", "change": 1}], log, field)
        elif hab == "shed-skin" and p["status"] and random.random() < 1 / 3:
            p["status"] = None
            log.append(f"{who} shed its skin and cured its status!")
        elif hab == "moody":
            pool = list(STAGE_KEYS)
            ups = [s_ for s_ in pool if p["stat_stages"][s_] < 6]
            if ups:
                up = random.choice(ups)
                change_stages(p, p, [{"stat": up, "change": 2}], log, field)
                downs = [s_ for s_ in pool if s_ != up and p["stat_stages"][s_] > -6]
                if downs:
                    change_stages(p, p, [{"stat": random.choice(downs), "change": -1}], log, field)
        elif hab == "hunger-switch" and "hangry" in (p.get("forms") or {}):
            nxt = "base" if p.get("form") == "hangry" else "hangry"
            change_form(p, nxt, log, f"{who} switched to {'Full Belly' if nxt == 'base' else 'Hangry'} Mode!")

    if p["yawn"] > 0:
        p["yawn"] -= 1
        if p["yawn"] == 0 and p["current_hp"] > 0 and status_block_reason(p, "slp", field, p) is None:
            inflict_status(p, "slp", log)
    for key, label in (("taunt", "taunt"), ("disable_turns", "disable"), ("encore_turns", "encore")):
        if p[key] > 0:
            p[key] -= 1
            if p[key] == 0:
                if key == "disable_turns":
                    p["disable_slug"] = None
                log.append(f"{who}'s {label} wore off.")
    if p["perish"] > 0 and p["current_hp"] > 0:
        p["perish"] -= 1
        log.append(f"{who}'s perish count fell to {p['perish']}!")
        if p["perish"] == 0:
            p["current_hp"] = 0
    check_berry_trigger(p, log)


def field_end_of_turn(field, log):
    if field["weather"] and not field.get("primal"):
        field["weather_turns"] -= 1
        if field["weather_turns"] <= 0:
            log.append(WEATHER_END.get(field["weather"], "The weather cleared."))
            field["weather"] = None
    if field.get("terrain"):
        field["terrain_turns"] -= 1
        if field["terrain_turns"] <= 0:
            log.append(WEATHER_END.get(field["terrain"], "The terrain faded."))
            field["terrain"] = None
    if field["trick_room"] > 0:
        field["trick_room"] -= 1
        if field["trick_room"] == 0:
            log.append("The twisted dimensions returned to normal!")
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
    for s in field["sides"].values():
        if s.get("lucky_chant"):
            s["lucky_chant"] -= 1
            if s["lucky_chant"] <= 0:
                log.append("The Lucky Chant wore off!")
    if field.get("gravity"):
        field["gravity"] -= 1
        if field["gravity"] <= 0:
            set_gravity(field, False)
            log.append("Gravity returned to normal!")
    for key, s in field["sides"].items():
        for k, label in SIDE_TIMERS:
            if s[k] > 0:
                s[k] -= 1
                if s[k] == 0:
                    who = (field.get("names") or {}).get(key) or ("your" if key == "player" else "the wild")
                    log.append(f"{label} wore off on {who} side.")
    for key, s in field["sides"].items():
        future = s.get("future")
        if not future:
            continue
        future["turns"] -= 1
        if future["turns"] > 0:
            continue
        s["future"] = None
        target = (field.get("active") or {}).get(key)
        if not target or target["current_hp"] <= 0:
            continue
        dmg, mult, _ = hit_damage(future["att"], target, future["move"], False, field)
        if mult == 0 or dmg <= 0:
            log.append(f"It doesn't affect {target['label']}...")
        else:
            lose_hp(target, dmg, log, f"{target['label']} took the {future['move']['name']} attack!")
    if not field.get("echoed_voice_used"):
        field["echoed_voice_count"] = 0
    field["echoed_voice_used"] = False


def end_turn(player, opp, log, field):
    apply_end_of_turn_effects(player, opp, log, field)
    apply_end_of_turn_effects(opp, player, log, field)
    field_end_of_turn(field, log)
    update_forecast(player, field)
    update_forecast(opp, field)
    run_form_checks(field, log)
    announce_paradox_boost(player, field, log)
    announce_paradox_boost(opp, field, log)
    note_faints(field, player, opp)


def begin_turn(player, opp, field):
    field["events"].clear()
    field["turn_open"], field["pending_move"] = False, None
    field["ally_fainted_prev"], field["ally_fainted"] = field["ally_fainted"], {"player": False, "opp": False}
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


def decide_order(player, opp, p_move, o_move, log, field):
    """True if the player moves first this turn."""
    p_prio, o_prio = move_priority(player, p_move), move_priority(opp, o_move)
    if p_prio != o_prio:
        return p_prio > o_prio
    p_quick = ab(player) == "quick-draw" and random.random() < 0.3
    o_quick = ab(opp) == "quick-draw" and random.random() < 0.3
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


def play_turn(player, opp, p_move, o_move, log, field):
    begin_turn(player, opp, field)
    p_move, o_move = locked_move(player, p_move), locked_move(opp, o_move)
    player["chosen_move"], opp["chosen_move"] = p_move, o_move
    player_first = decide_order(player, opp, p_move, o_move, log, field)

    (first_p, first_m, second_p, second_m) = (player, p_move, opp, o_move) if player_first else (opp, o_move, player, p_move)
    execute_move(first_p, second_p, first_m, log, field)
    ev = field["events"]
    if ev & STOP_EVENTS:
        field_end_of_turn(field, log)
        return
    if second_p["current_hp"] > 0:
        pivoted = {s for s, e in PIVOT_EVENT.items() if e in ev}
        if side_key(first_p) in pivoted:      # U-turn & co: the slower side still has to move after the switch
            field["turn_open"], field["pending_move"], field["pending_side"] = True, second_m, side_key(second_p)
            return
        if side_key(second_p) in pivoted:     # Emergency Exit / Wimp Out: leaves before it can move
            field["turn_open"], field["pending_move"], field["pending_side"] = True, None, None
            return
        if first_p["current_hp"] <= 0 and second_m and (second_m.get("class") != "status"
                                                         or second_m.get("target") == "target"):
            # the first mover fainted by itself (Memento, Explosion, Healing Wish): nothing left to aim at
            log.append(f"{second_p['label']} used {second_m['name']}... but there was no target!")
        else:
            execute_move(second_p, first_p, second_m, log, field)
    if ev & STOP_EVENTS:
        field_end_of_turn(field, log)
        return
    end_turn(player, opp, log, field)


def resume_turn(player, opp, log, field):
    field["turn_open"] = False
    pending = field.get("pending_move")
    if pending:
        att, dfn = (player, opp) if field.get("pending_side") == "player" else (opp, player)
        if att["current_hp"] > 0 and dfn["current_hp"] > 0:     # the replacement may have fainted to hazards
            execute_move(att, dfn, pending, log, field)
    field["pending_move"], field["pending_side"] = None, None
    if not field["events"] & STOP_EVENTS:
        end_turn(player, opp, log, field)
