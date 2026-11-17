"""The AI opponents' brain: it sees what the player chose this turn, plays every option it has on copies of the battle with
the real engine (damage rolls, crits, accuracy, abilities, items, weather...) and plans one turn further, then picks the
option with the best average outcome.

    options     every usable move (with and without Terastallizing, when allowed) and, for trainers, every switch
    samples     each option is simulated SAMPLES times: the rolls differ every time, so a 70%-KO counts as one
    two turns   after the simulated turn the AI plays its best simple follow-up while the player repeats their move (or
                their strongest one): setting up, healing in time and finishing with priority all show up in the result
    score       the AI side's material minus the player's: 1 per Pokemon standing plus its HP fraction, status, the active
                Pokemon's stat stages and the hazards on each side

It never touches the real battle: everything happens on deep copies (static data such as learnsets and move data is shared,
not copied, which keeps one simulated turn around 1 ms). Battle views call it from a worker thread.
"""

from __future__ import annotations

import copy
import random

from pokebot.battle_items import apply_on_entry_item
from pokebot.engine.ai import ai_score
from pokebot.engine.core import (
    STOP_EVENTS, apply_on_entry_abilities, can_tera, is_trapped, on_switch_out, refresh_gas, reset_volatile, side_key,
    terastallize,
)
from pokebot.engine.restrictions import apply_hazards, forced_move, usable_moves
from pokebot.engine.status_moves import execute_move
from pokebot.engine.turn import begin_turn, end_turn, play_turn

SAMPLES = 8
STATIC_KEYS = ("forms", "levelup", "other_moves", "base_stats", "ev_yield")
STATUS_PENALTY = {"slp": 0.45, "frz": 0.45, "par": 0.3, "tox": 0.3, "brn": 0.25, "psn": 0.15}
STAGE_VALUE = {"atk": 0.08, "spa": 0.08, "spe": 0.08, "def": 0.05, "spd": 0.05}
HAZARD_VALUE = {"stealth-rock": 0.2, "spikes": 0.1, "toxic-spikes": 0.1, "sticky-web": 0.1}


# ---------------------------------------------------------------------------------------------- copies
def clone(field):
    """A deep copy of the battle (both parties, actives, sides, weather...) sharing the static data."""
    memo = {}
    for party in field["parties"].values():
        for mon in party:
            for key in STATIC_KEYS:
                if key in mon:
                    memo[id(mon[key])] = mon[key]
            for move in mon.get("moves", []):
                memo[id(move)] = move
    return copy.deepcopy(field, memo)


def switch_in(field, side_name, mon, log, dragged=False):
    """Sends `mon` out for `side_name` (hazards, entry abilities and items), the way a trainer switches."""
    old = field["active"][side_name]
    if old["current_hp"] > 0:
        on_switch_out(old)
        reset_volatile(old)
    field["active"][side_name] = mon
    reset_volatile(mon)
    refresh_gas(field)
    apply_hazards(mon, field, log)
    foe = field["active"]["player" if side_name == "opp" else "opp"]
    if mon["current_hp"] > 0:
        apply_on_entry_abilities(mon, foe, log, field)
        apply_on_entry_item(mon, field, log)


def one_sided_turn(att, dfn, move, log, field):
    """Only `att` attacks this turn (the other side switched or did something that takes no move)."""
    player, opp = (att, dfn) if side_key(att) == "player" else (dfn, att)
    begin_turn(player, opp, field)
    if att["current_hp"] > 0 and dfn["current_hp"] > 0:
        move = forced_move(att) or move
        att["chosen_move"] = move
        execute_move(att, dfn, move, log, field)
        if not field["events"] & STOP_EVENTS:
            end_turn(player, opp, log, field)


def run_turn(field, ai_action, player_move):
    """Plays one turn on a copy: the AI's action (move / Tera + move / switch) against the player's move (or nothing)."""
    log = []
    me, foe = field["active"]["opp"], field["active"]["player"]
    if ai_action["kind"] == "switch":
        switch_in(field, "opp", field["parties"]["opp"][ai_action["idx"]], log)
        if player_move is not None:
            one_sided_turn(foe, field["active"]["opp"], player_move, log, field)
        return
    if ai_action.get("tera"):
        terastallize(me, log, field)
    if player_move is None:
        one_sided_turn(me, foe, ai_action["move"], log, field)
    else:
        play_turn(foe, me, player_move, ai_action["move"], log, field)


# ---------------------------------------------------------------------------------------------- judging a position
def side_value(field, side_name):
    value = 0.0
    for mon in field["parties"][side_name]:
        if mon["current_hp"] > 0:
            value += 1 + mon["current_hp"] / max(1, mon["max_hp"])
            value -= STATUS_PENALTY.get(mon.get("status"), 0) * 0.5
    active = field["active"][side_name]
    if active["current_hp"] > 0:
        for stat, weight in STAGE_VALUE.items():
            value += weight * max(-4, min(4, active["stat_stages"].get(stat, 0)))
    hazards = field["sides"][side_name]
    value -= sum(weight * (int(hazards.get(h) or 0)) for h, weight in HAZARD_VALUE.items())
    return value


def evaluate(field):
    """How good the position is for the AI ("opp"): its material minus the player's."""
    return side_value(field, "opp") - side_value(field, "player")


# ---------------------------------------------------------------------------------------------- choosing
def options(field, allow_switch, allow_tera):
    me, foe = field["active"]["opp"], field["active"]["player"]
    moves = usable_moves(me)
    out = [{"kind": "move", "move": m, "tera": False} for m in moves]
    if allow_tera and can_tera(me):
        out += [{"kind": "move", "move": m, "tera": True} for m in moves if m.get("class") != "status"]
    if allow_switch and not is_trapped(me, foe) and not forced_move(me):
        out += [{"kind": "switch", "idx": i} for i, mon in enumerate(field["parties"]["opp"])
                if mon is not me and mon["current_hp"] > 0]
    return out


def follow_up_move(mon, foe, field):
    """The AI's simple next-turn move inside the lookahead: its best-scoring usable move."""
    moves = usable_moves(mon)
    return max(moves, key=lambda m: ai_score(mon, foe, m, field)) if moves else None


def player_follow_up(field, player_move):
    """What the player is assumed to do next turn: the same move if it can, else its best-scoring one."""
    foe, me = field["active"]["player"], field["active"]["opp"]
    moves = usable_moves(foe)
    if player_move is not None and any(m["slug"] == player_move["slug"] for m in moves):
        return next(m for m in moves if m["slug"] == player_move["slug"])
    return max(moves, key=lambda m: ai_score(foe, me, m, field)) if moves else None


def simulate(field, action, player_move, lookahead=True):
    """One sample: this turn with `action`, then (if both actives still stand) one more simple turn. Returns the score."""
    sim = clone(field)                                # move data is shared with the copy, so `action` applies as is
    sim["events"] = set()
    run_turn(sim, action, player_move)
    me, foe = sim["active"]["opp"], sim["active"]["player"]
    if lookahead and me["current_hp"] > 0 and foe["current_hp"] > 0:
        sim["events"] = set()
        mine, theirs = follow_up_move(me, foe, sim), player_follow_up(sim, player_move)
        if mine is not None:
            run_turn(sim, {"kind": "move", "move": mine, "tera": False}, theirs)
    return evaluate(sim)


def best_action(field, player_move=None, allow_switch=False, allow_tera=False, samples=SAMPLES):
    """The AI's choice for "opp" this turn, knowing the player's move (None when the player switched / did not attack).
    Returns {"kind": "move", "move": m, "tera": bool} or {"kind": "switch", "idx": i}."""
    choices = options(field, allow_switch, allow_tera)
    if not choices:
        return None
    if len(choices) == 1:
        return choices[0]
    scored = []
    for action in choices:
        total = sum(simulate(field, action, player_move) for _ in range(samples))
        scored.append((total / samples, random.random(), action))          # random: ties broken at random
    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return scored[0][2]


def best_switch_in(field, samples=4):
    """After an AI Pokemon fainted: the index (in its party) of the replacement with the best simulated next turn."""
    me = field["active"]["opp"]
    candidates = [i for i, mon in enumerate(field["parties"]["opp"]) if mon is not me and mon["current_hp"] > 0]
    if len(candidates) <= 1:
        return candidates[0] if candidates else None
    best, best_score = None, None
    for idx in candidates:
        total = 0.0
        for _ in range(samples):
            sim = clone(field)
            sim["events"] = set()
            switch_in(sim, "opp", sim["parties"]["opp"][idx], [])
            mine, foe = sim["active"]["opp"], sim["active"]["player"]
            if mine["current_hp"] > 0 and foe["current_hp"] > 0:
                move = follow_up_move(mine, foe, sim)
                if move is not None:
                    run_turn(sim, {"kind": "move", "move": move, "tera": False}, player_follow_up(sim, None))
            total += evaluate(sim)
        score = total / samples + random.random() * 1e-6
        if best_score is None or score > best_score:
            best, best_score = idx, score
    return best
