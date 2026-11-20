"""The AI opponents' brain: it sees what the player chose this turn, plays every option it has on copies of the battle with
the real engine (damage rolls, crits, accuracy, abilities, items, weather...) and plans ahead (one turn further, bosses
nine), then picks the option with the best average outcome.

    options     every usable move (with and without Terastallizing, when allowed) and, for trainers, every switch
    samples     each option is simulated SAMPLES times: the rolls differ every time, so a 70%-KO counts as one
    two turns   after the simulated turn the AI plays its best simple follow-up while the player repeats their move (or
                their strongest one): setting up, healing in time and finishing with priority all show up in the result
    score       the AI side's material minus the player's: 1 per Pokemon standing plus its HP fraction, status, the active
                Pokemon's stat stages and the hazards on each side; a won battle is worth far more than any lead, and the
                sooner it is won the better, so the AI takes the fastest sure path to victory (a sweep, a setup that wins)

It never touches the real battle: everything happens on deep copies (static data such as learnsets and move data is shared,
not copied, which keeps one simulated turn around 1 ms). Battle views call it from a worker thread.
"""

from __future__ import annotations

import copy
import random

from pokebot.battle_items import apply_on_entry_item
from pokebot.engine.ai import ai_score
from pokebot.engine.core import (
    FORCE_EVENT, PIVOT_EVENT, STOP_EVENTS, apply_on_entry_abilities, can_tera, is_trapped, on_switch_out, refresh_gas, reset_volatile, side_key,
    terastallize,
)
from pokebot.engine.restrictions import apply_hazards, forced_move, locked_move, usable_moves, z_base_moves
from pokebot.engine.status_moves import execute_move
from pokebot.engine.turn import begin_turn, end_turn, play_turn, resume_turn
from pokebot.zmoves import z_options

SAMPLES = 8
TURNS = 2                 # turns simulated per sample: this one plus one lookahead (bosses plan BOSS_TURNS)
BOSS_TURNS = 9            # long enough to see 8-turn screens (Light Clay) and weather / terrain (rocks, Terrain Extender) out
DISCOUNT = 0.85           # in long plans every later turn counts a bit less: the further ahead, the less sure the guess
STATIC_KEYS = ("forms", "levelup", "other_moves", "base_stats", "ev_yield")
STATUS_PENALTY = {"slp": 0.45, "frz": 0.45, "par": 0.3, "tox": 0.3, "brn": 0.25, "psn": 0.15}
STAGE_VALUE = {"atk": 0.08, "spa": 0.08, "spe": 0.08, "def": 0.05, "spd": 0.05}
WIN_VALUE = 5.0          # a won (or lost) battle outweighs any material lead: a sure win beats a risky faster one
FAST_BONUS = 1.5         # ...and among wins, the sooner the better (a loss is pushed as far away as possible)
HAZARD_VALUE = {"stealth-rock": 0.2, "spikes": 0.1, "toxic-spikes": 0.1, "sticky-web": 0.1}
# A switch hands the player a free turn, and the Pokemon it saves still has to come back in later against the same
# threat, which the simple follow-ups of a plan never show. So a switch costs SWITCH_COST, and more after a switch the
# turn before (field["ai_switch_streak"]): the AI switches when it really pays (an immunity, a clear counter) instead of
# ping-ponging, and can let a doomed Pokemon go down and revenge-kill with the next one (free after a faint).
SWITCH_COST = 0.4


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
        move = locked_move(att, move)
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


def outcome(field):
    """1 if the AI has won (the player has nobody left), -1 if it has lost, 0 while the battle goes on."""
    out = {s: any(m["current_hp"] > 0 for m in field["parties"][s]) for s in ("opp", "player")}
    return 0 if out["opp"] == out["player"] else (1 if out["opp"] else -1)


def evaluate(field):
    """How good the position is for the AI ("opp"): its material minus the player's, plus WIN_VALUE for a decided battle."""
    return side_value(field, "opp") - side_value(field, "player") + WIN_VALUE * outcome(field)


def speed_bonus(field, turn, turns):
    """A win on `turn` of `turns` simulated ones gets up to FAST_BONUS more the sooner it came (a loss, that much less)."""
    return outcome(field) * FAST_BONUS * (turns - turn) / max(1, turns - 1)


# ---------------------------------------------------------------------------------------------- choosing
def options(field, allow_switch, allow_tera, allow_z=False):
    me, foe = field["active"]["opp"], field["active"]["player"]
    moves = usable_moves(me)
    out = [{"kind": "move", "move": m, "tera": False} for m in moves]
    if allow_tera and can_tera(me):
        out += [{"kind": "move", "move": m, "tera": True} for m in moves if m.get("class") != "status"]
    if allow_z:                                       # each move that can become a Z-Move (bosses, once per battle)
        out += [{"kind": "move", "move": z, "tera": False, "z": True} for z in z_options(me, z_base_moves(me)).values()]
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


def quick_pick(field, side_name):
    """Inside a long plan: the replacement a side sends after a faint / switch - the one with the best-scoring move."""
    foe = field["active"]["opp" if side_name == "player" else "player"]
    me = field["active"][side_name]
    alive = [m for m in field["parties"][side_name] if m is not me and m["current_hp"] > 0]
    if not alive:
        return None
    return max(alive, key=lambda m: max((ai_score(m, foe, mv, field) for mv in usable_moves(m)), default=0))


def settle(field):
    """Inside a long plan, between turns: switches (Roar, U-turn...) and faints are resolved so the battle can go on.
    Returns False when a side has nobody left."""
    ev = field["events"]
    for side_name in ("opp", "player"):
        if FORCE_EVENT[side_name] in ev or PIVOT_EVENT[side_name] in ev:
            nxt = quick_pick(field, side_name)
            if nxt is not None and field["active"][side_name]["current_hp"] > 0:
                switch_in(field, side_name, nxt, [], dragged=FORCE_EVENT[side_name] in ev)
    if field.get("turn_open"):
        resume_turn(field["active"]["player"], field["active"]["opp"], [], field)
    for side_name in ("opp", "player"):
        if field["active"][side_name]["current_hp"] <= 0:
            nxt = quick_pick(field, side_name)
            if nxt is None:
                return False
            switch_in(field, side_name, nxt, [])
    return all(field["active"][s]["current_hp"] > 0 for s in ("opp", "player"))


def simulate(field, action, player_move, turns=TURNS):
    """One sample: this turn with `action`, then simple follow-up turns (the AI's best-scoring move, the player repeating
    theirs). With the usual 2 turns the score is the position after the lookahead turn; longer plans (bosses) go on through
    faints and switches and score the discounted average of every turn, so lasting effects (screens, weather, setup) pay
    off over the turns they really last."""
    sim = clone(field)                                # move data is shared with the copy, so `action` applies as is
    sim["events"] = set()
    run_turn(sim, action, player_move)
    if turns <= 2:
        me, foe = sim["active"]["opp"], sim["active"]["player"]
        if outcome(sim):                              # decided this very turn: the fastest possible result
            return evaluate(sim) + speed_bonus(sim, 1, turns)
        if turns == 2 and me["current_hp"] > 0 and foe["current_hp"] > 0:
            sim["events"] = set()
            mine, theirs = follow_up_move(me, foe, sim), player_follow_up(sim, player_move)
            if mine is not None:
                run_turn(sim, {"kind": "move", "move": mine, "tera": False}, theirs)
        return evaluate(sim)
    total, weights, weight = 0.0, 0.0, 1.0
    for turn in range(1, turns + 1):
        going = settle(sim)
        value = evaluate(sim)
        total, weights = total + weight * value, weights + weight
        if not going or turn == turns:
            break
        weight *= DISCOUNT
        sim["events"] = set()
        me, foe = sim["active"]["opp"], sim["active"]["player"]
        mine = follow_up_move(me, foe, sim)
        theirs = player_follow_up(sim, player_move if turn == 1 else None)    # repeats its move once, then plays its best
        if mine is None:
            break
        run_turn(sim, {"kind": "move", "move": mine, "tera": False}, theirs)
    if not going:                                     # someone ran out of Pokemon: that result holds for the rest
        rest = sum(DISCOUNT ** k for k in range(turn, turns))
        total, weights = total + rest * value, weights + rest
    return total / weights + speed_bonus(sim, turn, turns)


def best_action(field, player_move=None, allow_switch=False, allow_tera=False, samples=SAMPLES, turns=TURNS, allow_z=False):
    """The AI's choice for "opp" this turn, knowing the player's move (None when the player switched / did not attack).
    Returns {"kind": "move", "move": m, "tera": bool} or {"kind": "switch", "idx": i}."""
    choices = options(field, allow_switch, allow_tera, allow_z)
    if not choices:
        return None
    if len(choices) == 1:
        return choices[0]
    scored = []
    streak = field.get("ai_switch_streak", 0)
    for action in choices:
        total = sum(simulate(field, action, player_move, turns) for _ in range(samples))
        cost = SWITCH_COST * (1 + streak) if action["kind"] == "switch" else 0.0
        scored.append((total / samples - cost, random.random(), action))  # random: ties broken at random
    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return scored[0][2]


def best_switch_in(field, samples=4, turns=TURNS):
    """After an AI Pokemon fainted: the index (in its party) of the replacement with the best simulated next turns."""
    me = field["active"]["opp"]
    candidates = [i for i, mon in enumerate(field["parties"]["opp"]) if mon is not me and mon["current_hp"] > 0]
    if len(candidates) <= 1:
        return candidates[0] if candidates else None
    scored = []
    for idx in candidates:
        total = sum(simulate(field, {"kind": "switch", "idx": idx}, None, turns) for _ in range(samples))
        scored.append((total / samples, random.random(), idx))
    return max(scored)[2]


def best_lead(field, samples=2):
    """Before a battle with team preview: the index (in its party) of the AI's lead. It doesn't know the player's lead, so
    each candidate opens a short simulated battle against every Pokemon the player could lead with, and the one with the
    best average comes out first."""
    party, theirs = field["parties"]["opp"], field["parties"]["player"]
    if len(party) <= 1:
        return 0
    scored = []
    for i in range(len(party)):
        total = 0.0
        for j in range(len(theirs)):
            for _ in range(samples):
                sim = clone(field)
                sim["events"] = set()
                me, foe = sim["parties"]["opp"][i], sim["parties"]["player"][j]
                sim["active"]["opp"], sim["active"]["player"] = me, foe
                for a, b in ((me, foe), (foe, me)):
                    apply_on_entry_abilities(a, b, [], sim)
                    apply_on_entry_item(a, sim, [])
                for _turn in range(2):
                    if me["current_hp"] <= 0 or foe["current_hp"] <= 0:
                        break
                    sim["events"] = set()
                    mine = follow_up_move(me, foe, sim)
                    if mine is None:
                        break
                    run_turn(sim, {"kind": "move", "move": mine, "tera": False}, player_follow_up(sim, None))
                total += evaluate(sim)
        scored.append((total, random.random(), i))
    return max(scored)[2]
