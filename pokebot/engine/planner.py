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

import contextvars
import copy
import random

from pokebot.battle_items import apply_on_entry_item
from pokebot.engine.ai import ai_score, hazard_cost
from pokebot.engine.core import (
    FORCE_EVENT, PIVOT_EVENT, STOP_EVENTS, apply_on_entry_abilities, can_tera, is_trapped, on_switch_out, refresh_gas, reset_volatile, side_key,
    terastallize,
)
from pokebot.engine.restrictions import apply_hazards, forced_move, locked_move, usable_moves, z_base_moves
from pokebot.engine.status_moves import execute_move
from pokebot.engine.turn import begin_turn, end_turn, late_move, play_turn, resume_turn
from pokebot.zmoves import z_options

SAMPLES = 8
TURNS = 2                 # turns simulated per sample: this one plus one lookahead (bosses plan BOSS_TURNS)
BOSS_TURNS = 9            # long enough to see 8-turn screens (Light Clay) and weather / terrain (rocks, Terrain Extender) out
DISCOUNT = 0.85           # in long plans every later turn counts a bit less: the further ahead, the less sure the guess
STATIC_KEYS = ("forms", "levelup", "other_moves", "base_stats")
STATUS_PENALTY = {"slp": 0.45, "frz": 0.45, "par": 0.3, "tox": 0.3, "brn": 0.25, "psn": 0.15}
STAGE_VALUE = {"atk": 0.08, "spa": 0.08, "spe": 0.08, "def": 0.05, "spd": 0.05}
WIN_VALUE = 5.0          # a won (or lost) battle outweighs any material lead: a sure win beats a risky faster one
FAST_BONUS = 1.5         # ...and among wins, the sooner the better (a loss is pushed as far away as possible)
# Hazards are scored by what they will cost each side from now on (ai.hazard_cost): every Pokemon still in the back pays
# them each time it comes in, so they are worth the most early, while the other side has its whole team. That is what
# makes the AI set them up first and keep them up (and clear its own side: Defog, Rapid Spin, Court Change) for as long
# as it pays. A hazard setter with a Focus Sash or Sturdy makes a natural lead: it lives to set them (HAZARD_LEAD).
HAZARD_LEAD = 0.6         # the lead's bonus for setting hazards (a third more with Focus Sash / Sturdy), per matchup
# A switch hands the player a free turn, and the Pokemon it saves still has to come back in later against the same
# threat, which the simple follow-ups of a plan never show. So a switch costs SWITCH_COST, and more after a switch the
# turn before (field["ai_switch_streak"]): the AI switches when it really pays (an immunity, a clear counter) instead of
# ping-ponging, and can let a doomed Pokemon go down and revenge-kill with the next one (free after a faint).
SWITCH_COST = 0.4
# Matchups and win conditions (trainers only: plans longer than 2 turns). Once per decision the AI duels each of its
# Pokemon against each of the player's (short 1v1 simulations, with and without setting up first) and checks which of
# its Pokemon could beat all of the player's remaining ones alone - its "wincon" (e.g. Dragonite: one Dragon Dance and
# it outspeeds and KOs everything left). Inside the plans, replacements are picked by that matchup (not by the strongest
# move), a wincon sets up when it needs to, keeping one alive is worth WINCON_VALUE more, and a player's Pokemon that
# would sweep the AI's team counts as much against it (so the AI goes after it).
WINCON_VALUE = 1.0
FODDER_DISCOUNT = 0.2     # a Pokemon that beats none of the other side's counts this much less: it is the one to sacrifice
DUEL_TURNS = 8
SETUP_LIMIT = 2           # setup moves a Pokemon uses in a duel before attacking
_ANALYSIS = contextvars.ContextVar("planner_analysis", default=None)     # per decision (each worker thread has its own)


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


GUESS_POWER = 80             # an unseen move of the player's, as the AI imagines it: a STAB attack of this power


def ai_view(field):
    """The battle as the AI knows it: a copy where the player's Pokemon only have what it has seen, and a guess for the
    rest, the way a player reads a foe from the usual sets (engine/smogon_sets: Smogon's ladder):
        moves    the ones seen used (p["revealed"]), then its most used moves on Smogon that it can learn, then (no data
                 left) an 80-power STAB attack for each of its types not covered yet, up to 4
        ability  the real one once it showed (ability_revealed) or when the species can only have one (hints); else
                 the most used one of the ones it can have, or none without data
        item     the real one once it showed (hints.item_known: item_revealed, from the log); else its most held item
                 on Smogon, or none"""
    if field.get("ai_view"):
        return field
    from pokebot.engine import smogon_sets
    from pokebot.engine.hints import item_known, possible_abilities
    from pokebot.movedata import make_move
    sim = clone(field)
    sim["ai_view"] = True
    for mon in sim["parties"]["player"]:
        seen = set(mon.get("revealed") or ())
        known = [m for m in mon.get("moves") or [] if m.get("slug") in seen]
        if len(known) < 4:
            known += smogon_sets.moves(mon, known)
        if len(known) < 4:
            stats = mon.get("base_stats") or {}
            cls = "physical" if stats.get("attack", 0) >= stats.get("special-attack", 0) else "special"
            covered = {m.get("type") for m in known if m.get("power")}
            for t in mon.get("types") or []:
                if t not in covered and len(known) < 4:
                    known.append(make_move(slug=f"guess-{t.lower()}", name=f"{t} attack", power=GUESS_POWER, type=t,
                                           accuracy=100, pp=15, **{"class": cls}))
        mon["moves"] = known
        if not mon.get("ability_revealed"):
            names = possible_abilities(mon)
            if not names or len(names) > 1:
                mon["ability"] = smogon_sets.ability(mon, names) or ""
        if not item_known(mon):
            mon["held_item"] = smogon_sets.item(mon)
    return sim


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
    if att["current_hp"] > 0:              # (the foe's switch-in may have fainted to hazards: only an attack fails)
        move = locked_move(att, move)
        att["chosen_move"] = move
        late_move(att, dfn, move, log, field)
        if field["events"] & STOP_EVENTS:
            return
        if PIVOT_EVENT[side_key(att)] in field["events"]:      # Teleport / U-turn: the switch comes before the end of
            field["turn_open"], field["pending_move"], field["pending_side"] = True, None, None   # the turn (resume_turn)
            return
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


# ---------------------------------------------------------------------------------------------- matchups, wincons
def is_setup(move):
    """Dragon Dance, Swords Dance, Nasty Plot, Calm Mind, Shell Smash, Belly Drum...: boosts its user's own stats."""
    if not move or move.get("class") != "status":
        return False
    if move.get("effect") == "belly-drum":
        return True
    return move.get("effect") == "stats" and move.get("target") == "user" \
        and any(c["change"] > 0 for c in move.get("stat_changes") or [])


def best_attack(me, foe, field, setup_left=0):
    """A duel's move: a setup move while `setup_left` (and not already +2 in what it boosts), else the best-scoring
    non-setup move."""
    moves = usable_moves(me)
    if not moves:
        return None
    if setup_left:
        for m in moves:
            if is_setup(m) and (m.get("effect") == "belly-drum" and me["stat_stages"].get("atk", 0) < 6 or any(
                    c["change"] > 0 and me["stat_stages"].get(c["stat"], 0) < 2 for c in m.get("stat_changes") or [])):
                return m
    attacks = [m for m in moves if not is_setup(m)] or moves
    return max(attacks, key=lambda m: ai_score(me, foe, m, field))


def duel_chain(field, side_name, idx, foe_idxs, setup):
    """`side_name`'s Pokemon at party index `idx` alone against the other side's `foe_idxs`, one after another (the
    biggest threat first), both playing their best attack (it sets up first when `setup`). Returns (how many it beats,
    its HP fraction left)."""
    other = "player" if side_name == "opp" else "opp"
    sim = clone(field)
    sim["events"], sim["turn_open"] = set(), False
    me = sim["parties"][side_name][idx]
    if sim["active"][side_name] is not me:
        switch_in(sim, side_name, me, [])
    foes = [sim["parties"][other][j] for j in foe_idxs]
    foes.sort(key=lambda f: -max((ai_score(f, me, m, sim) for m in usable_moves(f)), default=0))
    beaten, setups = 0, SETUP_LIMIT if setup else 0
    for foe in foes:
        if foe["current_hp"] <= 0:
            beaten += 1
            continue
        if sim["active"][other] is not foe:
            switch_in(sim, other, foe, [])
        for _turn in range(DUEL_TURNS):
            if me["current_hp"] <= 0 or foe["current_hp"] <= 0:
                break
            sim["events"] = set()
            mine = best_attack(me, foe, sim, setups)
            theirs = best_attack(foe, me, sim)
            if mine is None:
                return beaten, me["current_hp"] / max(1, me["max_hp"])
            if is_setup(mine):
                setups -= 1
            ai_move, pl_move = (mine, theirs) if side_name == "opp" else (theirs, mine)
            if ai_move is None:
                break
            run_turn(sim, {"kind": "move", "move": ai_move, "tera": False}, pl_move)
            if sim.get("turn_open"):
                resume_turn(sim["active"]["player"], sim["active"]["opp"], [], sim)
        if me["current_hp"] <= 0:
            return beaten, 0.0
        if foe["current_hp"] > 0:                    # neither fell in time: no clear win
            return beaten, me["current_hp"] / max(1, me["max_hp"])
        beaten += 1
    return beaten, me["current_hp"] / max(1, me["max_hp"])


def analyze(field):
    """Once per decision: matchup[(ai idx, player idx)] (> 0: the AI's Pokemon wins that 1v1), and the wincons of each
    side {party idx: {"hp": its HP now, "setup": whether it needs to set up}}."""
    alive = {s: [i for i, m in enumerate(field["parties"][s]) if m["current_hp"] > 0] for s in ("opp", "player")}
    matchup = {}
    for i in alive["opp"]:
        for j in alive["player"]:
            best = None
            for setup in (False, True):
                won, hp = duel_chain(field, "opp", i, [j], setup)
                score = (1 + hp) if won else -1.0
                best = score if best is None else max(best, score)
            matchup[(i, j)] = best
    wincons = {"opp": {}, "player": {}}
    for s, other in (("opp", "player"), ("player", "opp")):
        if not alive[other]:
            continue
        for i in alive[s]:
            for setup in (False, True):
                beaten, hp = duel_chain(field, s, i, alive[other], setup)
                if beaten >= len(alive[other]):
                    wincons[s][i] = {"hp": field["parties"][s][i]["current_hp"], "setup": setup}
                    break
    # utility: the share of the other side's Pokemon it beats 1v1. A Pokemon useful against nothing is cheap to lose,
    # so it is the one the AI sacrifices (to bring a wincon in for free, to take a hit) and the player's least
    # useful ones are the AI's least urgent targets.
    utility = {"opp": {}, "player": {}}
    for i in alive["opp"]:
        utility["opp"][i] = sum(1 for j in alive["player"] if matchup[(i, j)] > 0) / max(1, len(alive["player"]))
    for j in alive["player"]:
        utility["player"][j] = sum(1 for i in alive["opp"] if matchup[(i, j)] < 0) / max(1, len(alive["opp"]))
    return {"matchup": matchup, "wincons": wincons, "utility": utility}


def wincon_value(field, analysis):
    """+WINCON_VALUE for each of the AI's wincons still standing (scaled by the HP it kept), minus the same for the
    player's; and each Pokemon standing counts less the less useful it is in this battle (FODDER_DISCOUNT)."""
    value = 0.0
    for s, sign in (("opp", 1), ("player", -1)):
        party = field["parties"][s]
        for i, util in (analysis.get("utility") or {}).get(s, {}).items():
            if i < len(party) and party[i]["current_hp"] > 0:
                value -= sign * FODDER_DISCOUNT * (1 - util)
    for s, sign in (("opp", 1), ("player", -1)):
        party = field["parties"][s]
        for i, info in analysis["wincons"][s].items():
            mon = party[i] if i < len(party) else None
            if mon and mon["current_hp"] > 0:
                value += sign * WINCON_VALUE * min(1.0, mon["current_hp"] / max(1, info["hp"]))
    return value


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
    value -= hazard_cost(field, side_name)            # what its hazards will cost it (more while it has Pokemon in the back)
    return value


def outcome(field):
    """1 if the AI has won (the player has nobody left), -1 if it has lost, 0 while the battle goes on."""
    out = {s: any(m["current_hp"] > 0 for m in field["parties"][s]) for s in ("opp", "player")}
    return 0 if out["opp"] == out["player"] else (1 if out["opp"] else -1)


def evaluate(field):
    """How good the position is for the AI ("opp"): its material minus the player's, plus WIN_VALUE for a decided battle."""
    value = side_value(field, "opp") - side_value(field, "player") + WIN_VALUE * outcome(field)
    analysis = _ANALYSIS.get()
    if analysis and not outcome(field):
        value += wincon_value(field, analysis)
    return value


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
    """The AI's simple next-turn move inside the lookahead: its best-scoring usable move - or, for a wincon that needs to
    set up, its setup move until it is boosted (see analyze)."""
    moves = usable_moves(mon)
    if not moves:
        return None
    analysis = _ANALYSIS.get()
    if analysis:
        party = field["parties"]["opp"]
        idx = next((i for i, m in enumerate(party) if m is mon), None)
        info = analysis["wincons"]["opp"].get(idx)
        if info and info["setup"]:
            return best_attack(mon, foe, field, setup_left=1)
    return max(moves, key=lambda m: ai_score(mon, foe, m, field))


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
    analysis = _ANALYSIS.get()
    if analysis:                                      # the one that wins this matchup (for the player: the AI's worst)
        other = "player" if side_name == "opp" else "opp"
        party, foes = field["parties"][side_name], field["parties"][other]
        f = next((i for i, m in enumerate(foes) if m is foe), None)
        def score(m):
            i = next(k for k, x in enumerate(party) if x is m)
            key = (i, f) if side_name == "opp" else (f, i)
            got = analysis["matchup"].get(key)
            return None if got is None else (got if side_name == "opp" else -got)
        scored = [(score(m), m) for m in alive]
        if all(sc is not None for sc, _ in scored):
            return max(scored, key=lambda t: t[0])[1]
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


PREDICT = "predict"          # best_action's player_move when the AI doesn't know it: it assumes the player's best move


def predicted_player_move(field):
    """What the AI expects the player to do this turn, without seeing their choice: the best-scoring move of the
    player's Pokemon against the AI's (None when it has nothing usable)."""
    return player_follow_up(field, None)


def best_action(field, player_move=None, allow_switch=False, allow_tera=False, samples=SAMPLES, turns=TURNS, allow_z=False):
    """The AI's choice for "opp" this turn against the player's move: PREDICT (the battles: the AI never sees the
    player's choice, it assumes their best move), a move (tests, tools), or None (the player does nothing).
    Returns {"kind": "move", "move": m, "tera": bool} or {"kind": "switch", "idx": i}."""
    field = ai_view(field)                            # only what it has seen of the player's Pokemon
    if player_move == PREDICT:
        player_move = predicted_player_move(field)
    choices = options(field, allow_switch, allow_tera, allow_z)
    if not choices:
        return None
    if len(choices) == 1:
        return choices[0]
    return score_actions(field, player_move, allow_switch, allow_tera, samples, turns, allow_z, choices)[0][1]


def score_actions(field, player_move=None, allow_switch=False, allow_tera=False, samples=SAMPLES, turns=TURNS,
                  allow_z=False, choices=None):
    """Every option of the AI ("opp") with its simulated value, best first: [(value, action)]."""
    field = ai_view(field)
    if player_move == PREDICT:
        player_move = predicted_player_move(field)
    choices = choices if choices is not None else options(field, allow_switch, allow_tera, allow_z)
    if not choices:
        return []
    streak = field.get("ai_switch_streak", 0)
    token = _ANALYSIS.set(analyze(field) if turns > 2 else None)
    try:
        return _choose(field, choices, player_move, samples, turns, streak)
    finally:
        _ANALYSIS.reset(token)


def _choose(field, choices, player_move, samples, turns, streak):
    from pokebot.ai_brain import action_bonuses
    learned = action_bonuses(field, choices)          # what the old ranked bots learned in this matchup (ai_brain.py)
    scored = []
    for action, bonus in zip(choices, learned):
        total = sum(simulate(field, action, player_move, turns) for _ in range(samples))
        cost = SWITCH_COST * (1 + streak) if action["kind"] == "switch" else 0.0
        scored.append((total / samples - cost + bonus, random.random(), action))  # random: ties broken at random
    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [(value, action) for value, _r, action in scored]


def best_switch_in(field, samples=4, turns=TURNS):
    """After an AI Pokemon fainted: the index (in its party) of the replacement with the best simulated next turns."""
    field = ai_view(field)
    me = field["active"]["opp"]
    candidates = [i for i, mon in enumerate(field["parties"]["opp"]) if mon is not me and mon["current_hp"] > 0]
    if len(candidates) <= 1:
        return candidates[0] if candidates else None
    from pokebot.ai_brain import replacement_bonus
    party, foe = field["parties"]["opp"], field["active"]["player"]
    return max((v + replacement_bonus(party[i], foe), r, i) for v, r, i in switch_in_scores(field, samples, turns, candidates))[2]


def switch_in_scores(field, samples=4, turns=TURNS, candidates=None):
    """[(value, tiebreak, party index)] of each replacement the AI could send in now."""
    field = ai_view(field)
    me = field["active"]["opp"]
    if candidates is None:
        candidates = [i for i, mon in enumerate(field["parties"]["opp"]) if mon is not me and mon["current_hp"] > 0]
    token = _ANALYSIS.set(analyze(field) if turns > 2 else None)
    try:
        scored = []
        for idx in candidates:
            total = sum(simulate(field, {"kind": "switch", "idx": idx}, None, turns) for _ in range(samples))
            scored.append((total / samples, random.random(), idx))
        return scored
    finally:
        _ANALYSIS.reset(token)


def best_lead(field, samples=2):
    """Before a battle with team preview: the index (in its party) of the AI's lead. It doesn't know the player's lead, so
    each candidate opens a short simulated battle against every Pokemon the player could lead with, and the one with the
    best average comes out first."""
    field = ai_view(field)
    party, theirs = field["parties"]["opp"], field["parties"]["player"]
    if len(party) <= 1:
        return 0
    from pokebot.ai_brain import lead_bonus as brain_lead_bonus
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
        bonus = hazard_lead_bonus(party[i], len(theirs)) + brain_lead_bonus(party[i], theirs)
        scored.append((total + bonus * len(theirs) * samples, random.random(), i))
    return max(scored)[2]


def hazard_lead_bonus(mon, foes):
    """A suicide lead: a Pokemon with a hazard move (best of all, one sure to live long enough to use it: Focus Sash,
    Sturdy) opens the battle, while the foe still has every Pokemon to send in over them."""
    from pokebot.engine.core import ab, it
    if foes < 3 or not any(m.get("effect") == "hazard" for m in mon["moves"]):
        return 0.0
    sure = it(mon) == "focus-sash" or ab(mon) == "sturdy"
    return HAZARD_LEAD * (4 / 3 if sure else 1)
