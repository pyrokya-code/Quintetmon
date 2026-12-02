"""The ranked bots' brain: how a bot plays and what it learns, on top of the planning AI (engine/planner.py).

What it knows before its first battle - Smogon's high ladder (data/bot_knowledge.json, dev/tools/build_bot_knowledge.py):
    counters    which Pokemon beat which in real games at 1760+ ("Checks and Counters"): leads against the rival's team,
                replacements after a faint, switches, and the switch-ins it expects from the rival
    leads       how often each Pokemon leads there: what the rival will probably open with
How it plays a turn (decide):
    1. it guesses the rival's turn: its scouting report on that rival (what it did before in this very matchup: the
       move it clicked, or the Pokemon it switched to) or, without one, the competitive default - staying in with its
       best move, or switching out of a losing matchup into its best counter (from the Smogon data);
    2. it simulates every option it has (moves, Tera, a Z-Move, switches) against those guesses with the real engine
       (planner.score_actions) and weighs the results by how likely each guess is: so it hits the expected switch-in
       with coverage, sets up or lays hazards on a predicted switch, and doesn't throw an attack into an immunity;
    3. it adds what it learned from its own battles (each option's value in this matchup, and in this situation: both
       HP bands and whether it is boosted), and Smogon's counter data for switches.
What it learns (lessons, after each battle; ranked_bots.learn keeps the running averages per bot):
    each decision's value = the position gained that turn (planner.evaluate from its side: Pokemon, HP, status, boosts,
    hazards) + the battle's result, discounted by how far it was from the end (OUTCOME_WEIGHT, GAMMA): so a move that
    looks good now but loses games ends up rated low (credit assignment), and setting up / hazards / pivots that win
    games later end up rated high. Leads are learned against each rival lead ("L:<mine>|<theirs>"), replacements per
    matchup ("r:"), Tera and Z-Moves as their own options ("m:...*" / "m:...z").
Scouting (bot_scout, shared by every bot): each opponent's leads, the moves it picks and the switches it makes in each
matchup, players and bots alike, so every bot reads the rival like a replay before it plays.
"""

from __future__ import annotations

import json
import math
import os
import random

from pokebot.api import normalize_name

LEARN_WEIGHT = 0.6        # how much a learned value (relative to the other options) moves a decision
PRIOR_WEIGHT = 0.1        # how much Smogon's counter data moves a replacement / lead (a tie-breaker: the simulations of
                          # this very position know more; measured, a heavier weight lost games)
CONFIDENT = 8             # a learned value is fully trusted after this many tries
CONTEXT_MIN = 3           # the situation-specific value takes over from the matchup one after this many tries
UCB = 0.12                # bot-vs-bot only: a bonus for options rarely tried (they learn by trying)
OUTCOME_WEIGHT = 0.8      # the battle's result in each lesson...
GAMMA = 0.92              # ...worth less the further the decision was from the end
SWITCH_GUESS = 0.35       # how likely a rival is to switch out of a clearly losing matchup, without a scouting report
MAX_SWITCH_GUESS = 0.65
SCOUT_MIN = 3             # observations of a rival in a matchup before its report replaces the default guess
_KNOW = {}


# ---- Smogon's knowledge -----------------------------------------------------------------------------------------------
def knowledge():
    if not _KNOW:
        try:
            with open(os.path.join(os.path.dirname(__file__), "data", "bot_knowledge.json"), encoding="utf-8") as f:
                _KNOW.update(json.load(f).get("species") or {})
        except (OSError, ValueError):
            _KNOW["_none"] = {}
    return _KNOW


def sp(mon):
    """The Pokemon's name as the knowledge (and the lessons) know it: its current form (Mega, Primal...) if listed."""
    if mon is None:
        return "?"
    know = knowledge()
    for name in (mon.get("name"), mon.get("label"), mon.get("species")):
        if name:
            key = normalize_name(name)
            if key in know:
                return key
    return normalize_name(mon.get("species") or mon.get("name") or "?")


def beats(a, b):
    """How reliably `a` beats `b` in real games (0..1): Smogon's score of `a` as a check / counter to `b`."""
    return (knowledge().get(sp(b)) or {}).get("counters", {}).get(sp(a), 0.0)


def edge(a, b):
    """`a`'s matchup against `b` from real games: > 0 when it wins it, < 0 when it loses it (-1..1)."""
    return beats(a, b) - beats(b, a)


def lead_rate(mon):
    return (knowledge().get(sp(mon)) or {}).get("lead", 0.0)


# ---- the battle seen from either side -------------------------------------------------------------------------------
SWAP = {"player": "opp", "opp": "player"}


def mirror(field):
    """A copy of the battle with the sides swapped: the planner always plays "opp", so a bot on the "player" side
    thinks on this copy (party indexes and move objects are the same as in the real battle)."""
    from pokebot.engine.planner import clone
    sim = clone(field)
    for key in ("active", "parties", "sides", "ally_fainted", "ally_fainted_prev", "names"):
        if isinstance(sim.get(key), dict) and set(sim[key]) >= {"player", "opp"}:
            sim[key] = {**sim[key], "player": sim[key]["opp"], "opp": sim[key]["player"]}
    if sim.get("pending_side") in SWAP:
        sim["pending_side"] = SWAP[sim["pending_side"]]
    for party in sim["parties"].values():
        for mon in party:
            if mon.get("side") in SWAP:
                mon["side"] = SWAP[mon["side"]]
    sim["ai_switch_streak"] = sim.get("_streaks", {}).get("player", 0)
    return sim


def view_of(field, side):
    if side == "opp":
        field["ai_switch_streak"] = field.get("_streaks", {}).get("opp", field.get("ai_switch_streak", 0))
        return field
    return mirror(field)


def value_for(field, side):
    """The position from `side`'s point of view (the planner's judgement: Pokemon, HP, status, boosts, hazards)."""
    from pokebot.engine.planner import evaluate
    v = evaluate(field)
    return v if side == "opp" else -v


# ---- keys of what is learned ------------------------------------------------------------------------------------------
def _band(mon):
    f = mon["current_hp"] / max(1, mon["max_hp"])
    return 0 if f < 0.34 else 1 if f < 0.67 else 2


def situation(me, foe):
    boosted = sum(v for v in (me.get("stat_stages") or {}).values())
    return f"{_band(me)}{_band(foe)}{'+' if boosted > 0 else '-' if boosted < 0 else '0'}"


def action_keys(me, foe, action, party):
    """(matchup key, situation key, general key) of an option: the general one ("m:<mine>|*|<move>", "s:*|<foe>|<to>")
    learns from every battle the option is used in, so even a matchup never seen before has a value."""
    if action["kind"] == "switch":
        to = sp(party[action["idx"]])
        base, general = f"s:{sp(me)}|{sp(foe)}|{to}", f"s:*|{sp(foe)}|{to}"
    else:
        tail = f"{move_slug(action['move'])}{'*' if action.get('tera') else ''}{'z' if action.get('z') else ''}"
        base, general = f"m:{sp(me)}|{sp(foe)}|{tail}", f"m:{sp(me)}|*|{tail}"
    return base, f"{base}#{situation(me, foe)}", general


def learned(mem, keys):
    """(value, tries) of an option: the general value, refined by the matchup's and then the situation's as they get
    tried enough (keys: matchup[, situation[, general]])."""
    n_mu, v_mu = mem.get(keys[0], (0, 0.0))
    n_sit, v_sit = mem.get(keys[1], (0, 0.0)) if len(keys) > 1 and keys[1] else (0, 0.0)
    n_gen, v_gen = mem.get(keys[2], (0, 0.0)) if len(keys) > 2 else (0, 0.0)
    value = v_gen if n_gen else 0.0
    if n_mu:
        w = min(1.0, n_mu / CONFIDENT)
        value = w * v_mu + (1 - w) * value if n_gen else v_mu
    if n_sit >= CONTEXT_MIN:
        w = min(1.0, n_sit / CONFIDENT)
        value = w * v_sit + (1 - w) * value
    return value, n_mu + n_gen


# ---- scouting: what a rival does --------------------------------------------------------------------------------------
def scout_keys(their, mine):
    return f"{sp(their)}|{sp(mine)}"


def guesses(view, report, rng=random):
    """What the rival ("player" in `view`) will probably do this turn: [(probability, its move or None, the party
    index it switches to or None)]."""
    from pokebot.engine.planner import player_follow_up
    from pokebot.engine.restrictions import usable_moves
    foe, me = view["active"]["player"], view["active"]["opp"]
    moves = usable_moves(foe)
    party = view["parties"]["player"]
    alive = [i for i, m in enumerate(party) if m is not foe and m["current_hp"] > 0]
    pair = scout_keys(foe, me)
    seen_moves = {k.split("|")[-1]: n for k, n in (report or {}).items() if k.startswith(f"mv:{pair}|")}
    seen_switch = {k.split("|")[-1]: n for k, n in (report or {}).items() if k.startswith(f"sw:{pair}|")}
    total = sum(seen_moves.values()) + sum(seen_switch.values())
    best = player_follow_up(view, None)
    move = best
    if seen_moves and total >= SCOUT_MIN:                    # the move it clicks here
        slug = max(seen_moves, key=seen_moves.get)
        move = next((m for m in moves if m["slug"] == slug), best)
    target, p_switch = None, 0.0
    from pokebot.engine.core import is_trapped
    if alive and not is_trapped(foe, me):
        if total >= SCOUT_MIN and seen_switch:
            name = max(seen_switch, key=seen_switch.get)
            target = next((i for i in alive if sp(party[i]) == name), None)
            p_switch = sum(seen_switch.values()) / total
        elif edge(me, foe) > 0.25:                           # it loses this matchup: a good player goes to a counter
            target = max(alive, key=lambda i: edge(party[i], me))
            p_switch = SWITCH_GUESS if edge(party[target], me) > 0 else 0.0
    p_switch = min(MAX_SWITCH_GUESS, p_switch)
    if target is None or p_switch < 0.15:
        return [(1.0, move, None)]
    return [(1 - p_switch, move, None), (p_switch, None, target)]


# ---- deciding ---------------------------------------------------------------------------------------------------------
def move_slug(move):
    """The move a key names: a Z-Move by the move it was made from."""
    base = move.get("z_base")
    if isinstance(base, dict):
        return base.get("slug") or move["slug"]
    return base or move["slug"]


def _action_id(action):
    if action["kind"] == "switch":
        return ("switch", action["idx"])
    return ("move", move_slug(action["move"]), bool(action.get("tera")), bool(action.get("z")))


def decide(field, side, mem=None, report=None, known_move=None, known=False, allow_tera=True, allow_z=True,
           samples=4, turns=2, explore=False, rng=random, allow_switch=True):
    """The bot's action for `side` this turn: {"kind": "move", "move", "tera", "z"?} or {"kind": "switch", "idx"}.
    `known`: the rival's move is known (`known_move`, None when it switched) - else it is guessed from `report`.
    Returns (action, the keys to learn it under)."""
    from pokebot.engine.planner import clone, score_actions, switch_in
    mem = mem or {}
    view = view_of(field, side)
    me, foe = view["active"]["opp"], view["active"]["player"]
    scenarios = [(1.0, known_move, None)] if known else guesses(view, report, rng)
    totals, actions = {}, {}
    for p, their_move, their_switch in scenarios:
        sim = view
        if their_switch is not None:
            sim = clone(view)
            switch_in(sim, "player", sim["parties"]["player"][their_switch], [])
            if sim["active"]["opp"]["current_hp"] <= 0:
                continue
        for value, action in score_actions(sim, their_move, allow_switch, allow_tera, samples, turns, allow_z):
            aid = _action_id(action)
            totals[aid] = totals.get(aid, 0.0) + p * value
            if aid not in actions or sim is view:
                actions[aid] = action
    if not actions:
        return None, None
    party = view["parties"]["opp"]
    known_values = {}
    for aid, action in actions.items():
        keys = action_keys(me, foe, action, party)
        known_values[aid] = (learned(mem, keys), keys)
    tried = [v for (v, n), _k in known_values.values() if n]
    mean = sum(tried) / len(tried) if tried else 0.0
    total_n = sum(n for (_v, n), _k in known_values.values()) + 1
    best, best_score = None, None
    for aid, action in actions.items():
        (v, n), _keys = known_values[aid]
        score = totals.get(aid, 0.0)
        if n:
            score += LEARN_WEIGHT * min(1.0, n / CONFIDENT) * (v - mean)
        if explore:
            score += UCB * math.sqrt(math.log(total_n) / (n + 1))
        score += rng.random() * 1e-6
        if best_score is None or score > best_score:
            best, best_score = aid, score
    action = actions[best]
    if action["kind"] == "move" and view is not field:        # the move objects are shared: the same in the battle
        action = dict(action)
    return action, known_values[best][1]


def _replacement_keys(mon, foe):
    return f"r:{sp(mon)}|{sp(foe)}", None, f"r:{sp(mon)}|*"


def replacement(field, side, mem=None, samples=3, turns=2, explore=False, rng=random):
    """After a faint (or a U-turn): the party index the bot sends in, with its keys."""
    from pokebot.engine.planner import switch_in_scores
    view = view_of(field, side)
    me, foe = view["active"]["opp"], view["active"]["player"]
    party = view["parties"]["opp"]
    alive = [i for i, m in enumerate(party) if m is not me and m["current_hp"] > 0]
    if not alive:
        return None, None
    if len(alive) == 1:
        return alive[0], _replacement_keys(party[alive[0]], foe)
    mem = mem or {}
    best, best_score, best_keys = None, None, None
    scored = switch_in_scores(view, samples, turns, alive)
    for value, _r, idx in scored:
        keys = _replacement_keys(party[idx], foe)
        v, n = learned(mem, keys)
        score = value + PRIOR_WEIGHT * edge(party[idx], foe) + (LEARN_WEIGHT * min(1.0, n / CONFIDENT) * v if n else 0)
        if explore:
            score += UCB * math.sqrt(1 / (n + 1))
        score += rng.random() * 1e-6
        if best_score is None or score > best_score:
            best, best_score, best_keys = idx, score, keys
    return best, best_keys


def choose_lead(team, rival_team, mem=None, rival_leads=None, explore=False, rng=random):
    """Team preview: the index of the bot's lead against this rival team. Each candidate is judged against each lead the
    rival may open with (its scouted leads, else how often each of them leads on Smogon's ladder): by what the bot
    learned (L:<mine>|<theirs>), Smogon's matchup data and the planner's short simulated openings; hazard setters that
    live to set them (Focus Sash, Sturdy) get the planner's bonus."""
    from pokebot.engine.ai import new_field
    from pokebot.engine.planner import best_lead, hazard_lead_bonus
    mem = mem or {}
    if explore and rng.random() < 0.15:
        return rng.randrange(len(team))
    seen = {k: n for k, n in (rival_leads or {}).items()}
    weights = []
    for mon in rival_team:
        w = seen.get(sp(mon), 0) if sum(seen.values()) >= SCOUT_MIN else lead_rate(mon) + 0.02
        weights.append(w)
    total = sum(weights) or 1.0
    probs = [w / total for w in weights]
    try:
        field = new_field(list(rival_team), team[0])
        field["parties"]["opp"] = list(team)
        sim_pick = best_lead(field, samples=1)
    except Exception:
        sim_pick = None
    scored = []
    for i, mon in enumerate(team):
        score = 0.0
        for p, theirs in zip(probs, rival_team):
            v, n = learned(mem, (f"L:{sp(mon)}|{sp(theirs)}",))
            score += p * (PRIOR_WEIGHT * edge(mon, theirs) + (LEARN_WEIGHT * min(1.0, n / CONFIDENT) * v if n else 0))
        v, n = learned(mem, (f"L:{sp(mon)}",))
        score += 0.3 * min(1.0, n / CONFIDENT) * v if n else 0
        score += 0.4 * lead_rate(mon) / 0.1                  # Smogon's usual leads (hazard setters, fast taunters)
        score += 0.25 * hazard_lead_bonus(mon, len(rival_team))
        score += 0.3 if i == sim_pick else 0.0
        scored.append((score + rng.random() * 1e-6, i))
    return max(scored)[1]


# ---- a battle between two bots, played out with the brain ------------------------------------------------------------
def play(team_a, team_b, mem_a, mem_b, report_a=None, report_b=None, rng=random, max_turns=150, samples=3,
         explore=True):
    """A full battle between two bots (a = "player", b = "opp"), both playing with the brain: team preview leads, Mega
    Evolution, Tera, a Z-Move once each, switches, U-turn / Roar replacements. `report_a` is what A knows of B.
    Returns {"result": "a" | "b", "turns", "lessons": {"a": [(key, value)], "b": [...]}, "seen": {"a": [keys], "b":
    [...]}, "lead_a", "lead_b"} - "seen" is what each side was seen doing (for the other side's scouting reports)."""
    from pokebot.battle_items import apply_on_entry_item
    from pokebot.engine.ai import new_field
    from pokebot.engine.core import (
        FORCE_EVENT, PIVOT_EVENT, apply_on_entry_abilities, can_mega, mega_evolve, terastallize,
    )
    from pokebot.engine.planner import one_sided_turn, switch_in
    from pokebot.engine.turn import play_turn, resume_turn
    side_of = {"a": "player", "b": "opp"}
    other = {"a": "b", "b": "a"}
    mems = {"a": mem_a or {}, "b": mem_b or {}}
    reports = {"a": report_a or {}, "b": report_b or {}}
    la = choose_lead(team_a, team_b, mems["a"], _leads(reports["a"]), explore, rng)
    lb = choose_lead(team_b, team_a, mems["b"], _leads(reports["b"]), explore, rng)
    team_a = [team_a[la]] + [m for i, m in enumerate(team_a) if i != la]
    team_b = [team_b[lb]] + [m for i, m in enumerate(team_b) if i != lb]
    for p in team_a:
        p["side"] = "player"
    for p in team_b:
        p["side"] = "opp"
    field = new_field(team_a, team_b[0])
    field["parties"]["opp"] = team_b
    field["trainer"] = True
    field["_streaks"] = {"player": 0, "opp": 0}
    log = []
    a, b = team_a[0], team_b[0]
    first = (a, b)
    for m in first:
        foe = b if m is a else a
        apply_on_entry_abilities(m, foe, log, field)
    for m in first:
        apply_on_entry_item(m, field, log)
    steps = {"a": [], "b": []}                       # (keys, value before) of each decision
    seen = {"a": [f"lead:{sp(a)}"], "b": [f"lead:{sp(b)}"]}
    used = {"a": {"tera": False, "z": False, "mega": False}, "b": {"tera": False, "z": False, "mega": False}}
    lead_keys = {"a": (sp(a), sp(b)), "b": (sp(b), sp(a))}

    def send(s, idx, dragged=False):
        side = side_of[s]
        switch_in(field, side, field["parties"][side][idx], log, dragged=dragged)

    def replace(s):
        side = side_of[s]
        idx, keys = replacement(field, side, mems[s], samples, 2, explore, rng)
        if idx is None:
            return False
        if keys:
            steps[s].append((keys, value_for(field, side)))
        send(s, idx)
        return True

    turns = 0
    for turns in range(1, max_turns + 1):
        field["events"] = set()
        field["turn_open"] = False
        del log[:]
        for s in ("a", "b"):                         # Mega Evolution first, as soon as one is out (like the bosses)
            side = side_of[s]
            mon, foe = field["active"][side], field["active"][side_of[other[s]]]
            if not used[s]["mega"] and can_mega(mon):
                used[s]["mega"] = True
                mega_evolve(mon, foe, field, log)
        choice = {}
        for s in ("a", "b"):
            side = side_of[s]
            action, keys = decide(field, side, mems[s], reports[s], allow_tera=not used[s]["tera"],
                                  allow_z=not used[s]["z"], samples=samples, turns=2, explore=explore, rng=rng)
            if action is None:
                break
            choice[s] = (action, keys, value_for(field, side))
        if len(choice) < 2:
            break
        for s in ("a", "b"):
            action, keys, before = choice[s]
            steps[s].append((keys, before))
            me, foe = field["active"][side_of[s]], field["active"][side_of[other[s]]]
            pair = scout_keys(me, foe)
            if action["kind"] == "switch":
                seen[s].append(f"sw:{pair}|{sp(field['parties'][side_of[s]][action['idx']])}")
            else:
                seen[s].append(f"mv:{pair}|{move_slug(action['move'])}")
            field["_streaks"][side_of[s]] = field["_streaks"].get(side_of[s], 0) + 1 if action["kind"] == "switch" else 0
        for s in ("a", "b"):                         # switches happen before any move
            action = choice[s][0]
            if action["kind"] == "switch":
                send(s, action["idx"])
        acting = [s for s in ("a", "b") if choice[s][0]["kind"] == "move"]
        for s in acting:
            action = choice[s][0]
            if action.get("tera"):
                used[s]["tera"] = True
                terastallize(field["active"][side_of[s]], log, field)
            if action.get("z"):
                used[s]["z"] = True
        pa, pb = field["active"]["player"], field["active"]["opp"]
        if len(acting) == 2:
            play_turn(pa, pb, choice["a"][0]["move"], choice["b"][0]["move"], log, field)
        elif len(acting) == 1:
            s = acting[0]
            att, dfn = field["active"][side_of[s]], field["active"][side_of[other[s]]]
            one_sided_turn(att, dfn, choice[s][0]["move"], log, field)
        for _ in range(4):                           # U-turn / Volt Switch / Roar, then the rest of the turn
            ev = field["events"]
            moved = False
            for s in ("a", "b"):
                side = side_of[s]
                if PIVOT_EVENT[side] in ev and field["active"][side]["current_hp"] > 0:
                    ev.discard(PIVOT_EVENT[side])
                    idx, keys = replacement(field, side, mems[s], samples, 2, explore, rng)
                    if idx is not None:
                        send(s, idx)
                        moved = True
                if FORCE_EVENT[side] in ev and field["active"][side]["current_hp"] > 0:
                    ev.discard(FORCE_EVENT[side])
                    others = [i for i, m in enumerate(field["parties"][side])
                              if m is not field["active"][side] and m["current_hp"] > 0]
                    if others:
                        send(s, rng.choice(others), dragged=True)
                        moved = True
            if moved and field.get("turn_open"):
                resume_turn(field["active"]["player"], field["active"]["opp"], log, field)
                continue
            break
        over = None
        for _ in range(6):                           # faints: replacements (a hazard can KO one as it comes in)
            fainted = [s for s in ("a", "b") if field["active"][side_of[s]]["current_hp"] <= 0]
            if not fainted:
                break
            for s in fainted:
                if not replace(s):
                    over = other[s]
            if over:
                break
        if over:
            return _finish(over, turns, steps, seen, field, lead_keys, la, lb, team_a, team_b)
    share = lambda party: sum(p["current_hp"] / max(1, p["max_hp"]) for p in party)
    winner = "a" if share(field["parties"]["player"]) >= share(field["parties"]["opp"]) else "b"
    return _finish(winner, turns, steps, seen, field, lead_keys, la, lb, team_a, team_b)


def _leads(report):
    return {k[5:]: n for k, n in (report or {}).items() if k.startswith("lead:")}


def lessons_from(steps, final_value, won, gamma=GAMMA):
    """Each decision's lesson: what the position gained until the next decision, plus the result, discounted from the
    end. `steps` is [(keys, value before)], `final_value` the position at the end."""
    out = []
    n = len(steps)
    for k, (keys, before) in enumerate(steps):
        after = steps[k + 1][1] if k + 1 < n else final_value
        value = max(-3.0, min(3.0, after - before)) + OUTCOME_WEIGHT * (1 if won else -1) * gamma ** (n - 1 - k)
        for key in keys:
            if key:
                out.append((key, round(value, 4)))
    return out


def _finish(winner, turns, steps, seen, field, lead_keys, la, lb, team_a, team_b):
    result = {"result": winner, "turns": turns, "lessons": {}, "seen": seen,
              "lead_a": sp(team_a[0]), "lead_b": sp(team_b[0])}
    for s, side in (("a", "player"), ("b", "opp")):
        won = s == winner
        lessons = lessons_from(steps[s], value_for(field, side), won)
        mine, theirs = lead_keys[s]
        lessons += [(f"L:{mine}|{theirs}", 1.0 if won else -1.0), (f"L:{mine}", 1.0 if won else -1.0)]
        result["lessons"][s] = lessons
    return result
