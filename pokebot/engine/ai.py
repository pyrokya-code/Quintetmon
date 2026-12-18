"""Battle state helpers and the wild-Pokemon AI."""

from __future__ import annotations

import math
import random

from pokebot.engine.core import PIVOT_EVENT, STOP_EVENTS, avoids_move, hp_frac, side, status_block_reason, wx
from pokebot.engine.execution import hit_damage
from pokebot.engine.restrictions import locked_move, usable_moves
from pokebot.engine.stats import exp_for_level, get_type_multiplier
from pokebot.engine.status_moves import execute_move
from pokebot.engine.turn import begin_turn, end_turn, late_move
from pokebot.gamedata import SIDE_TIMERS, WEATHER_NAMES


def new_side():
    return {"spikes": 0, "toxic-spikes": 0, "stealth-rock": False, "sticky-web": False,
            "reflect": 0, "light-screen": 0, "aurora-veil": 0, "safeguard": 0,
            "mist": 0, "tailwind": 0, "wish": [0, 0]}


def new_field(party, opp):
    return {"weather": None, "weather_turns": 0, "primal": None, "terrain": None, "terrain_turns": 0, "trick_room": 0,
            "sides": {"player": new_side(), "opp": new_side()},
            "parties": {"player": party, "opp": [opp]},
            "active": {"player": party[0], "opp": opp},
            "events": set(), "turn_open": False, "pending_move": None, "pending_side": None,
            "ally_fainted": {"player": False, "opp": False}, "ally_fainted_prev": {"player": False, "opp": False},
            "echoed_voice_count": 0, "echoed_voice_used": False}


def exp_progress(p):
    if p.get("true_level"):                 # fighting below its real level (!set): no EXP bar
        return None
    cur, nxt = exp_for_level(p["growth"], p["level"]), exp_for_level(p["growth"], p["level"] + 1)
    if nxt <= cur:
        return 1.0
    return max(0.0, min(1.0, (p["exp"] - cur) / (nxt - cur)))


def trim_log(log):
    return "\n".join(log[-10:]) if log else "Battle started!"


def describe_field(field):
    parts = []
    if field.get("weather"):
        suppressed = " (suppressed)" if wx(field) is None else ""
        parts.append(f"{WEATHER_NAMES.get(field['weather'], field['weather'])} ({'primal' if field.get('primal') else field['weather_turns']}){suppressed}")
    if field.get("terrain"):
        parts.append(f"{WEATHER_NAMES.get(field['terrain'], field['terrain'])} ({'permanent' if field.get('terrain_locked') else field['terrain_turns']})")
    if field.get("trick_room"):
        parts.append(f"Trick Room ({field['trick_room']})")
    if field.get("gravity"):
        parts.append(f"Gravity ({field['gravity']})")
    names = field.get("names")
    for key, label in (("player", f"{names['player']} side" if names else "Your side"),
                       ("opp", f"{names['opp']} side" if names else "Wild side")):
        s, items = field["sides"][key], []
        if s["spikes"]:
            items.append(f"Spikes x{s['spikes']}")
        if s["toxic-spikes"]:
            items.append(f"Toxic Spikes x{s['toxic-spikes']}")
        if s["stealth-rock"]:
            items.append("Stealth Rock")
        if s["sticky-web"]:
            items.append("Sticky Web")
        for k, name in SIDE_TIMERS:
            if s[k]:
                items.append(f"{name} ({s[k]})")
        if items:
            parts.append(f"{label}: " + ", ".join(items))
    return "\n".join(parts)


# Critical capture (Gen 5+): the more species a trainer has caught, the likelier; the ball then shakes once and one
# check decides it. Multipliers by species caught, from the top.
CRITICAL_CAPTURE = ((600, 2.5), (450, 2.0), (300, 1.5), (150, 1.0), (30, 0.5), (0, 0.0))


def critical_multiplier(species_caught):
    return next(m for floor_, m in CRITICAL_CAPTURE if species_caught > floor_) if species_caught > 0 else 0.0


# A non-legendary is almost a sure catch: its catch value never goes under this (about 95% per throw, any HP, any
# ball). Legendaries and mythicals use the main games' formula, made easier but never sure: their capture rate is at
# least LEGEND_MIN_RATE (most are 3) and the catch value at most LEGEND_CAP (~70% per throw at best). Per throw, about:
# full HP 10%, 1 HP 29%, 1 HP + Ultra Ball 59%, 1 HP asleep 70%.
COMMON_CATCH_FLOOR = 243
LEGEND_MIN_RATE = 75
LEGEND_CAP = 180


def attempt_catch(hp, max_hp, rate, status, ball_bonus=1.0, species_caught=0, legendary=False):
    """(shakes shown, caught, critical). A critical capture always catches, with no shake: straight to "Gotcha!"."""
    bonus = {"slp": 2.5, "frz": 2.5, "tox": 1.5, "psn": 1.5, "brn": 1.5, "par": 1.5}.get(status, 1.0) * ball_bonus
    if legendary:
        rate = max(rate, LEGEND_MIN_RATE)
    a = math.floor(((3 * max_hp - 2 * hp) * rate * bonus) / (3 * max_hp))
    value = min(255, a)                      # the main games' catch rate (Gen 5+)
    if legendary and ball_bonus < 255:       # (the Master Ball still catches anything)
        value = min(value, LEGEND_CAP)
    elif not legendary:
        value = max(value, COMMON_CATCH_FLOOR)
    critical = random.randint(0, 255) < math.floor(value * critical_multiplier(species_caught) / 6)
    if critical:
        return 0, True, True
    if value >= 255:
        return 3, True, False
    b = math.floor(65535 * (value / 255) ** 0.25)
    shakes = sum(1 for _ in range(4) if random.randint(0, 65535) < b)
    return min(3, shakes), shakes == 4, False


_AI_SCORES = {"volatile": 20, "block": 20, "pain-split": 20, "haze": 20, "wish": 30, "cure-team": 10,
              "terrain": 30, "ingrain": 15, "aqua-ring": 15, "swagger": 35}


# engine/extra_moves.py effects: when each is worth a turn (0 = never now)
EXTRA_SCORES = {
    "ally": lambda a, d, hp: 0,                      # an ally move with no ally (1 v 1): never
    "splash": lambda a, d, hp: 0, "celebrate": lambda a, d, hp: 0,
    "sleep-talk": lambda a, d, hp: 90 if a["status"] == "slp" else 0,
    "destiny-bond": lambda a, d, hp: 50 if hp < 0.35 and not a.get("destiny_bond_used") else 0,
    "nightmare": lambda a, d, hp: 40 if d["status"] == "slp" and not d.get("nightmare") else 0,
    "recycle": lambda a, d, hp: 30 if a.get("consumed_item") and not a.get("held_item") else 0,
    "refresh": lambda a, d, hp: 50 if a["status"] in ("brn", "par", "psn", "tox") else 0,
    "purify": lambda a, d, hp: 40 if d["status"] and hp < 0.6 else 0,
    "heal-cure": lambda a, d, hp: 70 if hp < 0.5 else 0,
    "take-heart": lambda a, d, hp: 45 if a["stat_stages"]["spa"] < 2 else 0,
    "fillet-away": lambda a, d, hp: 45 if hp > 0.6 and a["stat_stages"]["atk"] < 2 else 0,
    "tidy-up": lambda a, d, hp: 40 if a["stat_stages"]["atk"] < 2 else 0,
    "stockpile": lambda a, d, hp: 30 if a.get("stockpile", 0) < 3 else 0,
    "psycho-shift": lambda a, d, hp: 40 if a["status"] and not d["status"] else 0,
    "psych-up": lambda a, d, hp: 40 if sum(d["stat_stages"].values()) > sum(a["stat_stages"].values()) + 1 else 0,
    "topsy-turvy": lambda a, d, hp: 45 if sum(d["stat_stages"].values()) >= 2 else 0,
    "heal-block": lambda a, d, hp: 0 if d.get("heal_block") else 15,
    "magnet-rise": lambda a, d, hp: 0 if a.get("magnet_rise") else 15,
    "transform": lambda a, d, hp: 0 if a.get("transform_backup") else 35,
    "shed-tail": lambda a, d, hp: 30 if hp > 0.6 else 0,
    "spite": lambda a, d, hp: 10 if d.get("last_move") else 0,
}


# ---- hazards: what they are worth (the planner's position value and the quick move scores both use this) ----------------
HAZARD_ENTRIES = 1.5      # how many times, on average, each Pokemon still in the back comes in again
SPIKES_DAMAGE = {1: 1 / 8, 2: 1 / 6, 3: 1 / 4}
HAZARD_MOVES = ("stealth-rock", "spikes", "toxic-spikes", "sticky-web")


def entry_cost(mon, hazards):
    """What coming in once over these hazards costs `mon`, as a share of its HP (status and Speed counted as HP)."""
    from pokebot.engine.core import ab, is_grounded, it
    if it(mon) == "heavy-duty-boots" or ab(mon) == "magic-guard":
        return 0.0
    cost = 0.0
    if hazards.get("stealth-rock"):
        cost += get_type_multiplier("Rock", mon["types"]) / 8
    if is_grounded(mon):
        cost += SPIKES_DAMAGE.get(int(hazards.get("spikes") or 0), 0.0)
        if hazards.get("toxic-spikes") and not mon.get("status") \
                and not {"Poison", "Steel"} & set(mon["types"]):
            cost += 0.15 if int(hazards["toxic-spikes"]) < 2 else 0.25
        if hazards.get("sticky-web"):
            cost += 0.05
    return cost


def hazard_cost(field, side_name):
    """What the hazards on `side_name`'s field will cost it from now on: every Pokemon it still has in the back pays them
    each time it comes in (HAZARD_ENTRIES), the active one when it comes back. So hazards are worth the most early, while
    the other side still has its whole team, and nothing once it's down to its last Pokemon."""
    hazards = field["sides"][side_name]
    if not any(hazards.get(h) for h in HAZARD_MOVES):
        return 0.0
    active = field["active"].get(side_name)
    total = 0.0
    for mon in field["parties"][side_name]:
        if mon["current_hp"] > 0:
            total += entry_cost(mon, hazards) * (0.5 if mon is active else HAZARD_ENTRIES)
    return total


def _side_name(p):
    return "player" if p.get("side", "player") == "player" else "opp"


def hazard_move_score(att, move, field):
    """Setting up a hazard: worth more the more Pokemon the foe has left to send in (so early, as long as it can)."""
    foe_name = "opp" if _side_name(att) == "player" else "player"
    hazards = field["sides"][foe_name]
    arg = move.get("arg")
    if hazards.get(arg, 0) >= {"spikes": 3, "toxic-spikes": 2}.get(arg, 1):
        return 0
    before = hazard_cost(field, foe_name)
    trial = {**hazards, arg: (hazards.get(arg) or 0) + 1 if arg in ("spikes", "toxic-spikes") else True}
    field["sides"][foe_name], saved = trial, hazards
    try:
        gain = hazard_cost(field, foe_name) - before
    finally:
        field["sides"][foe_name] = saved
    return int(min(95, 120 * gain)) if gain > 0 else 0


def clear_score(att, field, both=True):
    """Defog (both sides' hazards go) / Rapid Spin (only its own side's): worth it when its own side's hazards cost more
    than the ones it would take off the foe."""
    mine = _side_name(att)
    gain = hazard_cost(field, mine) - (hazard_cost(field, "opp" if mine == "player" else "player") if both else 0)
    return int(min(90, 120 * gain)) if gain > 0.05 else 0


def ai_score(att, dfn, move, field):
    if not move:
        return 0
    if move["class"] == "status":
        kind, hp = move.get("effect"), hp_frac(att)
        if kind in ("heal", "rest"):
            return 95 if hp < 0.5 else 0
        if kind == "ailment":
            arg = move.get("arg")
            if arg == "seed":
                return 0 if dfn.get("seeded") or "Grass" in dfn["types"] else 50
            if arg == "yawn":
                return 0 if dfn.get("status") or dfn.get("yawn") else 35
            return 0 if status_block_reason(dfn, arg, field, att) else 55
        if kind == "stats":
            if move.get("target") == "user":
                return 45 if all(att["stat_stages"][c["stat"]] < 2 for c in move["stat_changes"] if c["change"] > 0) else 0
            return 30 if all(dfn["stat_stages"][c["stat"]] > -2 for c in move["stat_changes"]) else 0
        if kind == "weather":
            return 0 if field.get("weather") == move.get("arg") else 35
        if kind in ("screen", "field"):
            return 0 if (move.get("arg") == "trick-room" or side(field, att).get(move.get("arg"))) else 30
        if kind == "hazard":
            return hazard_move_score(att, move, field)
        if kind == "clear-hazards":                     # Defog: both sides' hazards go
            return clear_score(att, field)
        if kind == "court-change":                      # Court Change: the hazards swap sides
            mine, theirs = _side_name(att), "opp" if _side_name(att) == "player" else "player"
            gain = hazard_cost(field, mine) - hazard_cost(field, theirs)
            return int(min(90, 120 * gain)) if gain > 0.05 else 0
        if kind == "substitute":
            return 40 if hp > 0.5 and not att.get("substitute") else 0
        if kind == "belly-drum":
            return 45 if hp > 0.6 and att["stat_stages"]["atk"] < 3 else 0
        if kind == "protect":
            return 25 if att.get("protect_count", 0) == 0 else 0
        if kind == "curse":                     # a Ghost's curse costs half its HP; anyone else's is a slow setup
            if "Ghost" in att["types"]:
                return 30 if hp > 0.6 and not dfn.get("cursed") else 0
            return 40 if att["stat_stages"]["atk"] < 2 else 0
        if kind == "memento":                   # a parting gift when it is about to go down anyway
            return 45 if hp < 0.3 else 0
        if kind == "revival-blessing":          # worth it once somebody on its side has fainted
            mine = field.get("parties", {}).get("player" if att.get("side", "player") == "player" else "opp", [])
            return 60 if any(m["current_hp"] <= 0 for m in mine) else 0
        if kind in EXTRA_SCORES:
            return EXTRA_SCORES[kind](att, dfn, hp)
        if kind in ("teleport", "baton-pass", "force-switch", "heal-target"):     # heal-target: it would heal the foe
            return 0
        return _AI_SCORES.get(kind, 10)
    if move.get("slug") == "last-resort":            # it fails until every other move has been used
        others = {m["slug"] for m in att.get("moves", []) if m["slug"] != "last-resort"}
        if not others or not others <= set(att.get("moves_used") or ()):
            return 0
    dmg, mult, _ = hit_damage(att, dfn, move, False, field)
    if dmg <= 0 or mult == 0 or avoids_move(att, dfn, move, field):
        return 0
    score = max(1, int(dmg * (1.5 if mult >= 2.0 else 1.0)))
    if move.get("slug") in ("rapid-spin", "mortal-spin") and field.get("sides"):     # it also clears its own side
        score += clear_score(att, field, both=False)
    return score


def choose_ai_move(att, dfn, field):
    scripted = att.get("scripted_move")           # EV Tower dummies: always their one harmless move, never Struggle
    if scripted:
        return scripted
    options = usable_moves(att)
    if len(options) == 1:
        return options[0]
    scored = [(ai_score(att, dfn, m, field), m) for m in options]
    best_score, best = max(scored, key=lambda x: x[0])
    if best_score <= 0:                           # nothing useful: anything but healing the foe
        return random.choice([m for m in options if m.get("effect") != "heal-target"] or options)
    if random.random() < 0.7:
        return best
    return random.choice([m for score, m in scored if score > 0] or options)


def opponent_turn(player, opp, log, field, move=None):
    """The opponent acts alone (after catch attempts and voluntary switches). `move`: what the planner chose."""
    begin_turn(player, opp, field)
    if opp["current_hp"] > 0:          # (the player's switch-in may have fainted to hazards: only an attack fails)
        move = locked_move(opp, move) or choose_ai_move(opp, player, field)
        opp["chosen_move"] = move
        late_move(opp, player, move, log, field)
        if field["events"] & STOP_EVENTS:
            return
        if PIVOT_EVENT["opp"] in field["events"]:              # its U-turn / Teleport: the switch comes before the end of
            field["turn_open"], field["pending_move"], field["pending_side"] = True, None, None   # the turn (resume_turn)
            return
    end_turn(player, opp, log, field)
