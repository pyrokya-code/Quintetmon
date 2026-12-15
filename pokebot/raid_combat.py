"""A raid floor as ONE battle (raids.py): the floor's Terastallized Pokemon against the team - up to four trainers'
Pokemon, bots in the empty seats - on the same field.

A turn: every trainer picks a move (and a target for a move aimed at an ally), Terastallizes when their Tera Orb is
full, or cheers; bots pick by themselves; a trainer who hasn't picked when the CHOICE_TIME timer runs out gets the
bots' pick. Then everything plays in order of priority and Speed (Trick Room: slowest first; ties are a coin flip):
the team's moves and the boss's BOSS_MOVES moves (each at the teammate it chooses; a spread move hits the whole team
at x0.75). The team shares its side of the field (screens, Tailwind, Safeguard...), ally moves work on teammates
(Helping Hand, Heal Pulse, Life Dew, Coaching, Decorate...) and allies' abilities help (Friend Guard, Battery, Power
Spot, Steely Spirit, Plus / Minus, Flower Gift, Healer). Then the end of the turn, for all five.

Gen 9 rules on top (raids.py has the numbers): the boss's HP is its HP x the stars' multiplier; from 4 stars a Tera
shield at half HP (damage cut by the attacker's Tera - a Mega Evolved Pokemon counts as Terastallized into its types, a
Z-Crystal holder into the crystal's type -, status moves at the boss blocked; broken, the boss loses its next turn);
the Tera Orb (charged by direct hits, once per floor); cheers (per floor); the boss's extra actions at 75% and 35%.
Mega Evolution and Z-Moves work as in any battle (one Z-Move per trainer per floor). A move aimed at one Pokemon can
target the boss or, as in doubles, a teammate. A teammate that faints misses one action and comes back healed (as
in Gen 9) and costs the team FAINT_COST turns: a floor is lost only when its turns (raids.TURNS_PER_FLOOR, minus the
faints) run out.
"""

from __future__ import annotations

import random
import re
import time

from pokebot.engine.ai import ai_score, choose_ai_move, new_field
from pokebot.engine.core import (
    ab, announce_faints, can_mega, change_stages, heal_hp, mega_evolve, move_priority, reset_volatile, terastallize,
)
from pokebot.engine.damage import effective_speed
from pokebot.engine.execution import use_attack
from pokebot.engine.more_items import order_bracket
from pokebot.engine.restrictions import check_berry_trigger, locked_move, usable_moves, z_base_moves
from pokebot.engine.status_moves import execute_move, spend_pp
from pokebot.zmoves import z_move_for, z_options
from pokebot.engine.turn import (
    EOT_AFTER_FIELD, EOT_BEFORE_FIELD, _eot_leech_seed, _future_sight, _weather_tick, begin_turn, field_end_of_turn,
)

# the first line of an action that changes HP (the hit, recoil, a heal...): the screen moves the HP bars on it
HP_LINE = re.compile(r"\bDMG\b|\(\s*[-+]\s*\d+%? HP\)|fainted!|HP was restored|restored its HP|was hurt|lost some of its HP"
                     r"|recoil|drained|had its energy drained|is hit|was buffeted|was seeded|sapped", re.I)


def hp_line(lines):
    """The index of the first line that changes HP in an action's (English) lines, or None."""
    return next((i for i, line in enumerate(lines) if HP_LINE.search(line)), None)



def tera_ok(mon):
    """Can still Terastallize: not yet, and not Mega Evolved (a Mega keeps its form when it comes back from fainting,
    and Mega Evolution and Terastallization are one or the other)."""
    return not mon.get("terastallized") and not mon.get("mega_done")


def mega_ok(mon):
    """Can still Mega Evolve: not Terastallized already."""
    return can_mega(mon) and not mon.get("terastallized")

def spread_lines(log, start, who, name, foe, first):
    """A boss's spread move reads as one move, not one per target: "Golem used Earthquake! Kingambit took 96 DMG!",
    then "Gardevoir took 106 DMG! It's super effective!" for the rest (no repeated "used", no repeated STAB)."""
    used = f"{who} used {name} for "
    for i in range(start, len(log)):
        line = log[i]
        if not isinstance(line, str):
            continue
        if line.startswith(used):
            rest = line[len(used):]
            took = f"{foe} took {rest}"
            if not first:
                took = took.replace(" (STAB)", "")
            log[i] = f"{who} used {name}! {took}" if first else took
            return
        if line == f"{who} used {name}... it doesn't affect {foe}!" and not first:
            log[i] = f"It doesn't affect {foe}..."
            return


class TrackLog(list):
    """An action's log that remembers how everyone stood after each line that changed something (HP, stat changes,
    status...): the screen shows a multi-hit move hit by hit, Twin Magnum's drops one at a time."""

    def __init__(self, combat):
        super().__init__()
        self.combat, self.steps = combat, []
        self.last = self.first = combat.state_now()       # (first: how everyone stood before the event's first line)

    def _mark(self):
        now = self.combat.state_now()
        if now != self.last:
            self.steps.append([len(self) - 1, *now])
            self.last = now

    def append(self, line):
        super().append(line)
        self._mark()

    def extend(self, lines):
        for line in lines:
            self.append(line)

    def __iadd__(self, lines):
        self.extend(lines)
        return self


CHOICE_TIME = 60
REVIVE_AFTER = 2          # a fainted teammate misses one action, always: fainted before it moved, it's back, healed,
FAINT_COST = 1            # next turn; after it moved, it sits out the next turn and is back on the one after (REVIVE_AFTER)
                          # - and each faint takes FAINT_COST turns off the limit
SPREAD = {"all-opponents", "all-other-pokemon"}
STAGES = ("atk", "def", "spa", "spd", "spe", "acc", "eva")

# moves aimed at a teammate: who they can target
ALLY_TARGET = {"spotlight": "ally", "hold-hands": "ally", "helping-hand": "ally", "aromatic-mist": "ally", "decorate": "ally", "heal-pulse": "ally",
               "floral-healing": "ally", "pollen-puff": "foe_or_ally", "acupressure": "self_or_ally"}
TEAM_MOVES = {"dragon-cheer": "allies", "coaching": "allies", "magnetic-flux": "team", "gear-up": "team", "life-dew": "team",
              "jungle-healing": "team", "lunar-blessing": "team", "heal-bell": "team", "aromatherapy": "team",
              "howl": "team"}


class Seat:
    """One place in the team: a trainer's (user_id) or a bot's Pokemon."""

    def __init__(self, key, mon, name, user_id=None):
        self.key, self.mon, self.name, self.user_id = key, mon, name, user_id
        self.bot = user_id is None
        self.left = False
        self.z_used = False                  # one Z-Move per trainer per floor
        self.back_on = None                  # fainted: the turn it comes back on (REVIVE_AFTER)

    @property
    def alive(self):
        return self.mon["current_hp"] > 0 and not self.left


class RaidCombat:
    def __init__(self, group, boss, seats, now=None):
        from pokebot import raids as R
        self.R, self.group, self.boss, self.seats = R, group, boss, seats
        mons = [s.mon for s in seats]
        for s in seats:
            s.mon["side"], s.mon["raid_key"] = "player", s.key
        boss["side"] = "opp"
        self.field = new_field(mons, boss)
        self.field["trainer"] = True
        self.field["raid_allies"] = mons
        self.field["raid_boss"] = boss
        self.center = None                   # (seat key, move): Follow Me / Rage Powder / Spotlight this turn
        boss["raid_base_hp"] = boss.get("raid_base_hp") or boss["max_hp"]    # its real HP: percentage damage
        boss["max_hp"] = boss["current_hp"] = group.pool_max
        self.turn = 0
        self.choices = {}                    # seat key -> {"move": dict, "target": seat key | None, "tera": bool} / {"cheer": kind}
        self.deadline = (now or time.time()) + CHOICE_TIME
        self.turns = []                      # every turn: [{"lines": [...], "hp": {...}, "actor": key}]
        self.shield_done = False
        self.skip_turns = 0
        self.faints = 0
        self.over = None                     # None / "cleared" / "failed"
        self.acted = set()                   # seats that already had their action this turn (a faint costs one action)

    @property
    def guild(self):
        return getattr(self.group, "guild", None)

    def bar_state(self):
        """The guild boss: (bars broken this week, HP left in the current bar, its size)."""
        from pokebot import guild_weekly as GW
        g = self.group
        return GW.bars_at(g.start_total + max(0, g.pool_max - self.boss["current_hp"]), getattr(g, "bar_base", GW.BAR_BASE))

    def bar_check(self, log):
        """The guild boss lost bars (a hit can break several): "xN" and it grows stronger (a hidden multiplier on the
        damage it deals and takes, guild_weekly.power_for; never its stats or Speed). After every action: whatever
        changed its stat stages or PP anyway is undone (they never change, its PP is infinite)."""
        if not self.guild:
            return
        from pokebot import guild_weekly as GW
        from pokebot.movedata import max_pp
        g, boss = self.group, self.boss
        boss["guild_boss"] = True
        boss["stat_stages"] = {k: 0 for k in boss["stat_stages"]}
        boss["pp"] = {m["slug"]: max_pp(m) for m in boss.get("moves") or []}
        bars = self.bar_state()[0]
        boss["guild_power"] = GW.power_for(max(bars, g.bars_seen))
        if bars <= g.bars_seen:
            return
        stronger = GW.power_for(bars) > GW.power_for(g.bars_seen)
        broken, g.bars_seen = bars - g.bars_seen, bars
        log.append(f"{boss['label']} lost {broken} HP bar{'s' if broken > 1 else ''}! x{bars}")
        if stronger:
            log.append(f"{boss['label']} grows stronger!")

    # ---- who's who ----------------------------------------------------------------------------------------------
    def seat_of(self, user_id):
        return next((s for s in self.seats if s.user_id == user_id), None)

    def seat(self, key):
        return next((s for s in self.seats if s.key == key), None)

    def team(self):
        return [s for s in self.seats if s.alive]

    def targets(self):
        """The teammates the boss can hit: not a Tatsugiri inside its Dondozo (Commander)."""
        return [s for s in self.team() if not s.mon.get("commanding")]

    def waiting_for(self):
        """Trainers (seats) who still have to pick this turn."""
        return [s for s in self.seats if not s.bot and s.alive and s.key not in self.choices]

    # ---- the opening ---------------------------------------------------------------------------------------------
    def open(self):
        from pokebot.battle_items import apply_on_entry_item
        from pokebot.engine.core import apply_on_entry_abilities
        log = TrackLog(self)
        if not self.guild:                                   # (the guild boss is a plain Pokemon: no Tera)
            terastallize(self.boss, log, self.field)
        everyone = [s.mon for s in self.seats] + [self.boss]
        random.shuffle(everyone)
        everyone.sort(key=lambda m: effective_speed(m, self.field), reverse=True)
        for m in everyone:
            foe = self.boss if m is not self.boss else self.seats[0].mon
            self.field["active"]["player"] = m if m is not self.boss else self.seats[0].mon
            apply_on_entry_abilities(m, foe, log, self.field)
            if m is self.boss and ab(m) == "intimidate":   # the boss's Intimidate: the whole team, not just one
                for s in self.seats[1:]:
                    if s.alive:
                        self.field["active"]["player"] = s.mon
                        change_stages(m, s.mon, [{"stat": "atk", "change": -1}], log, self.field)
        for m in everyone:
            apply_on_entry_item(m, self.field, log)
        for s in self.seats:
            self.team_entry(s, log)
        self.turns.append({"n": 0, "events": [{"lines": list(log), "hp": self.hp_snapshot(), "looks": self.looks(), "actor": "boss",
                                               "steps": log.steps, "start": log.first}]})

    # ---- choices ----------------------------------------------------------------------------------------------------
    def target_kind(self, move):
        slug = move.get("slug", "")
        if slug in ALLY_TARGET:
            return ALLY_TARGET[slug]
        if slug in TEAM_MOVES:
            return TEAM_MOVES[slug]
        if move.get("pk_target") == "selected-pokemon":       # aimed at one Pokemon: the boss or, as in doubles, a teammate
            return "foe_or_ally"
        return None

    def choose(self, user_id, move_slug=None, target=None, tera=False, cheer=None, mega=False, z=False):
        seat = self.seat_of(user_id)
        if seat is None or not seat.alive:
            raise self.R.RaidError("You're not fighting on this floor.")
        if self.over:
            raise self.R.RaidError("This floor is over.")
        if cheer:
            if cheer not in ("attack", "defense", "heal"):
                raise self.R.RaidError("Unknown cheer.")
            if self.group.cheers.get(user_id, self.R.CHEERS) <= 0:
                raise self.R.RaidError("You have no cheers left.")
            self.choices[seat.key] = {"cheer": cheer}
            return
        options = usable_moves(seat.mon)
        if z and not seat.z_used:                      # a Z-Move gets past Encore / Disable like in any battle
            options = options + [m for m in z_base_moves(seat.mon) if m not in options]
        move = next((m for m in options if m["slug"] == move_slug), None)
        if move is None:
            raise self.R.RaidError("That move can't be used now.")
        kind = self.target_kind(move)
        if kind in ("ally", "self_or_ally"):
            t = self.seat(target)
            if t is None or not t.alive or (kind == "ally" and t is seat):
                raise self.R.RaidError("Pick a teammate for that move.")
        elif kind == "foe_or_ally":
            target = target if self.seat(target) and self.seat(target) is not seat else None
        else:
            target = None
        mega = bool(mega) and mega_ok(seat.mon)
        self.choices[seat.key] = {"move": move, "target": target,
                                  "tera": bool(tera) and not mega and self.group.can_tera(user_id) and tera_ok(seat.mon),
                                  "mega": mega,
                                  "z": bool(z) and not seat.z_used and z_move_for(seat.mon, move) is not None}

    def ready(self, now=None):
        """True when the turn can be played: everyone picked, or the timer ran out."""
        if self.over:
            return False
        return not self.waiting_for() or (now or time.time()) >= self.deadline

    # ---- the bots' / AFK picks and the boss's plan -----------------------------------------------------------------
    def auto_pick(self, seat):
        move = locked_move(seat.mon, None) or choose_ai_move(seat.mon, self.boss, self.field)
        mega = mega_ok(seat.mon)                         # one or the other: a Mega never Terastallizes
        tera = not mega and tera_ok(seat.mon) and self.orb_full(seat)
        return {"move": move, "target": None, "tera": tera, "mega": mega,
                "z": not seat.z_used and z_move_for(seat.mon, move) is not None}

    def bot_order(self, seat):
        """A bot's order from the raid chat (chat.raid_order), when it can follow it: a move (each turn) or a cheer
        (once). None: it picks by itself."""
        orders = self.group.__dict__.get("orders") or {}
        order = orders.get(seat.name) if seat.bot else None
        if not order:
            return None
        if "cheer" in order:
            then = order.get("then")
            if then:
                orders[seat.name] = then                 # back to the move it was told before
            else:
                orders.pop(seat.name, None)
            if self.group.cheers.get(seat.key, self.R.CHEERS) > 0:
                return {"cheer": order["cheer"]}
            return None
        if locked_move(seat.mon, None):                 # locked into a move (Outrage, Encore...): no choice
            return None
        move = next((m for m in usable_moves(seat.mon) if m["slug"] == order.get("move")), None)
        if move is None:
            return None
        target = None
        if self.target_kind(move) in ("ally", "self_or_ally"):
            t = self.seat(order.get("target"))
            if t is None or not t.alive or (t is seat and self.target_kind(move) == "ally"):
                t = next((s for s in self.team() if s is not seat), None)
                if t is None:
                    return None
            target = t.key
        return {**self.auto_pick(seat), "move": move, "target": target,
                "z": not seat.z_used and z_move_for(seat.mon, move) is not None}

    def orb_full(self, seat):
        if self.guild:                                   # the guild boss: no Tera at all
            return False
        key = seat.user_id if seat.user_id is not None else seat.key
        return self.group.charges.get(key, 0) >= self.R.TERA_CHARGES and key not in self.group.tera_used

    def orb_key(self, seat):
        return seat.user_id if seat.user_id is not None else seat.key

    def boss_plan(self):
        """The boss's move and target: its best scoring move against the teammate it hurts most (sometimes another)."""
        team = self.targets()
        if not team:
            return None
        self.R.strip_raid_moves(self.boss)              # (a raid saved before the rule: no Fly / Dig... from now on)
        scored = []
        for s in team:
            best = max((ai_score(self.boss, s.mon, m, self.field) for m in usable_moves(self.boss)), default=0)
            scored.append((best, s))
        scored.sort(key=lambda x: x[0], reverse=True)
        target = scored[0][1] if random.random() < 0.7 else random.choice(team)
        self.field["active"]["player"] = target.mon
        move = locked_move(self.boss, None) or choose_ai_move(self.boss, target.mon, self.field)
        return {"move": move, "target": target.key}

    # ---- a turn -----------------------------------------------------------------------------------------------------
    def play_turn(self, now=None):
        """Plays the turn (everyone's picks, then the boss's moves, in order). Returns the turn's events."""
        f, boss = self.field, self.boss
        events, log = [], TrackLog(self)
        self.turn += 1
        self.center = None
        self.acted = set()
        self.revive(log)
        for s in self.team():
            begin_turn(s.mon, boss, f)
            s.mon["helping_hand"] = False
        actions = []                                     # (priority, speed, tie, kind, seat | None, choice)
        for s in self.team():
            if s.mon.get("commanding"):                  # inside its Dondozo: it gives the orders, it doesn't move
                continue
            choice = self.choices.get(s.key) or self.bot_order(s) or self.auto_pick(s)
            if "cheer" in choice:
                actions.append((7, 0, random.random(), "cheer", s, choice))
                continue
            if choice.get("mega") and mega_ok(s.mon):  # Mega Evolution / Terastallizing come before any move
                f["active"]["player"] = s.mon
                mega_evolve(s.mon, boss, f, log)
            if choice.get("tera") and tera_ok(s.mon) and self.orb_full(s):
                terastallize(s.mon, log, f)
                self.group.tera_used.add(self.orb_key(s))
                self.group.charges[self.orb_key(s)] = 0        # the orb is spent: it fills again for the next floor
            if choice.get("z") and not s.z_used:
                zmove = z_move_for(s.mon, choice["move"])
                if zmove is not None:                    # the Z-Move replaces the move
                    s.z_used = True
                    choice = {**choice, "move": zmove}
            s.mon["chosen_move"] = choice["move"]
            bracket = order_bracket(s.mon, log) * 0.5           # Quick Claw / Custap first, Lagging Tail last (same priority)
            actions.append((move_priority(s.mon, choice["move"], f) + bracket, effective_speed(s.mon, f), random.random(),
                            "move", s, choice))
        if log:
            events.append({"lines": list(log), "hp": self.hp_snapshot(), "looks": self.looks(), "actor": None, "steps": log.steps, "start": log.first})
        if self.skip_turns > 0:
            self.skip_turns -= 1
            events.append({"lines": [f"{boss['label']} is reeling from its broken shield and can't move this turn!"],
                           "hp": self.hp_snapshot(), "looks": self.looks(), "actor": "boss"})
        else:
            for _ in range(self.R.BOSS_MOVES):
                plan = self.boss_plan()
                if plan:
                    actions.append((move_priority(boss, plan["move"], f), effective_speed(boss, f), random.random(),
                                    "boss", None, plan))
        trick = f.get("trick_room", 0) > 0
        actions.sort(key=lambda a: (-a[0], a[1] if trick else -a[1], a[2]))
        queue = list(actions)
        while queue:
            _prio, _spe, _tie, kind, seat, choice = queue.pop(0)
            if boss["current_hp"] <= 0 or not self.team():
                break
            if kind != "boss" and (seat is None or not seat.alive):
                continue
            log = TrackLog(self)
            before = boss["current_hp"]
            boss["raid_shield"] = self.group.shield
            if kind == "cheer":
                self.do_cheer(seat, choice["cheer"], log)
            elif kind == "move":
                self.do_move(seat, choice, log)
            else:
                self.do_boss(choice, log)
            if seat is not None:
                self.acted.add(seat.key)
            self.after_action(seat, kind, choice, before, log)
            if self.guild:
                if seat is not None and seat.user_id is not None:
                    self.group.dealt[seat.user_id] = self.group.dealt.get(seat.user_id, 0) + max(0, before - boss["current_hp"])
                self.bar_check(log)
            self.symbiosis(log)
            self.receive_abilities(log)
            self.note_faints(log)
            self.reorder(queue)
            events.append({"lines": list(log), "hp": self.hp_snapshot(), "looks": self.looks(),
                           "actor": seat.key if seat else "boss", "steps": log.steps, "start": log.first})
        self.acted = {s.key for s in self.seats}            # the end of the turn: everyone's action is behind them
        if boss["current_hp"] > 0 and self.team():
            log = TrackLog(self)
            self.end_of_turn(log)
            self.bar_check(log)
            self.symbiosis(log)
            self.receive_abilities(log)
            self.note_faints(log)
            if log:
                events.append({"lines": list(log), "hp": self.hp_snapshot(), "looks": self.looks(), "actor": None,
                               "steps": log.steps, "start": log.first})
        if boss["current_hp"] > 0:                          # back for the next turn now, so its trainer picks its move
            log = TrackLog(self)
            self.revive(log, upcoming=True)
            if log:
                events.append({"lines": list(log), "hp": self.hp_snapshot(), "looks": self.looks(), "actor": None,
                               "steps": log.steps, "start": log.first})
        self.choices = {}
        self.deadline = (now or time.time()) + CHOICE_TIME
        self.check_over()
        self.turns.append({"n": self.turn, "events": events})
        return events

    def reorder(self, queue):
        """After You: the target's action comes next; Quash: the target's actions go last (the boss: both of its)."""
        f, boss = self.field, self.boss
        mine = lambda a, who: (a[4] is not None and a[4].mon is who) or (a[3] == "boss" and who is boss)
        who = f.pop("after_you", None)
        if who is not None:
            first = [a for a in queue if mine(a, who)][:1]
            queue[:] = first + [a for a in queue if a not in first]
        who = f.pop("quash", None)
        if who is not None:
            queue[:] = [a for a in queue if not mine(a, who)] + [a for a in queue if mine(a, who)]

    def do_cheer(self, seat, kind, log):
        uid = seat.user_id if seat.user_id is not None else seat.key      # a bot's cheers are its own
        self.group.cheers[uid] = self.group.cheers.get(uid, self.R.CHEERS) - 1
        lines = {"attack": "{0} cheered: Go all-out! The whole team's Attack and Sp. Atk rose!",
                 "defense": "{0} cheered: Hang tough! The whole team's Defense and Sp. Def rose!",
                 "heal": "{0} cheered: Heal up! The whole team got half its HP back and its status cured!"}
        log.append(lines[kind].format(seat.name))          # one line for the whole team (each Pokemon's own is left out)
        quiet = []
        for s in self.team():
            m = s.mon
            if kind == "attack":
                change_stages(m, m, [{"stat": "atk", "change": 1}, {"stat": "spa", "change": 1}], quiet, self.field)
            elif kind == "defense":
                change_stages(m, m, [{"stat": "def", "change": 1}, {"stat": "spd", "change": 1}], quiet, self.field)
            else:
                m["status"] = None
                heal_hp(m, m["max_hp"] // 2, quiet, "")

    def do_move(self, seat, choice, log):
        f, mon, move = self.field, seat.mon, choice["move"]
        f["active"]["player"] = mon
        slug = move["slug"]
        kind = self.target_kind(move)
        target = self.seat(choice.get("target")) if choice.get("target") else None
        if slug in ("follow-me", "rage-powder", "ally-switch"):
            spend_pp(mon, move)
            mon["moved"] = True
            if slug == "ally-switch":
                log.append(f"{mon['label']} used {move['name']}! It switched places with its ally!")
            else:
                self.center = (seat.key, slug)
                log.append(f"{mon['label']} used {move['name']}! {mon['label']} became the center of attention!")
            return
        if self.group.shield and move.get("class") == "status" and move.get("target") == "target" \
                and (kind is None or (kind == "foe_or_ally" and target is None)):
            spend_pp(mon, move)
            log.append(f"{mon['label']} used {move['name']}... but the shield blocked it!")
            return
        if kind == "foe_or_ally" and target is not None and slug not in ALLY_TARGET:
            if not target.alive:                         # a move at a teammate (Beat Up on Justified, a Weakness Policy...)
                spend_pp(mon, move)
                log.append(f"{mon['label']} used {move['name']}... But there was no target!")
                return
            if ab(target.mon) == "telepathy" and move.get("class") != "status":     # Telepathy: allies' attacks miss it
                spend_pp(mon, move)
                log.append(f"{mon['label']} used {move['name']}! {target.mon['label']} avoids attacks by its ally Pokemon!")
                return
            f["active"]["player"] = mon
            execute_move(mon, target.mon, move, log, f)
            announce_faints(log, target.mon, mon)
            return
        if kind in ("ally", "self_or_ally") or (kind == "foe_or_ally" and target is not None):
            if target is None or not target.alive:
                spend_pp(mon, move)
                log.append(f"{mon['label']} used {move['name']}... But it failed!")
                return
            spend_pp(mon, move)
            mon["moved"] = True
            log.append(f"{mon['label']} used {move['name']}!")
            self.ally_effect(mon, slug, [target.mon], log)
            return
        if kind in ("team", "allies"):
            spend_pp(mon, move)
            mon["moved"] = True
            log.append(f"{mon['label']} used {move['name']}!")
            team = [s.mon for s in self.team() if kind == "team" or s is not seat]
            self.ally_effect(mon, slug, team, log)
            return
        execute_move(mon, self.boss, move, log, f)
        announce_faints(log, self.boss, mon)

    def ally_effect(self, user, slug, targets, log):
        f = self.field
        for t in targets:
            if slug == "dragon-cheer":
                if t.get("dragon_cheer"):
                    log.append("But it failed!")
                else:
                    t["dragon_cheer"] = 2 if "Dragon" in t["types"] else 1
                    log.append(f"{t['label']} is getting pumped!")
                continue
            if slug == "hold-hands":
                log.append(f"{user['label']} and {t['label']} held hands!")
                continue
            if slug == "spotlight":
                seat_t = next((s for s in self.seats if s.mon is t), None)
                if seat_t:
                    self.center = (seat_t.key, "spotlight")
                    log.append(f"{t['label']} became the center of attention!")
                continue
            if slug == "helping-hand":
                if t.get("moved"):
                    log.append("But it failed!")
                else:
                    t["helping_hand"] = True
                    log.append(f"{user['label']} is ready to help {t['label']}!")
            elif slug in ("heal-pulse", "pollen-puff"):
                share = 0.75 if slug == "heal-pulse" and ab(user) == "mega-launcher" else 0.5
                heal_hp(t, int(t["max_hp"] * share), log, f"{t['label']}'s HP was restored!")
            elif slug == "floral-healing":
                heal_hp(t, int(t["max_hp"] * (2 / 3 if f.get("terrain") == "grassy" else 0.5)), log, f"{t['label']}'s HP was restored!")
            elif slug == "decorate":
                change_stages(user, t, [{"stat": "atk", "change": 2}, {"stat": "spa", "change": 2}], log, f)
            elif slug == "aromatic-mist":
                change_stages(user, t, [{"stat": "spd", "change": 1}], log, f)
            elif slug == "acupressure":
                ups = [k for k in STAGES if t["stat_stages"][k] < 6]
                if ups:
                    change_stages(user, t, [{"stat": random.choice(ups), "change": 2}], log, f)
            elif slug == "coaching":
                change_stages(user, t, [{"stat": "atk", "change": 1}, {"stat": "def", "change": 1}], log, f)
            elif slug in ("magnetic-flux", "gear-up"):
                if ab(t) in ("plus", "minus"):
                    stats = ("def", "spd") if slug == "magnetic-flux" else ("atk", "spa")
                    change_stages(user, t, [{"stat": s, "change": 1} for s in stats], log, f)
            elif slug == "life-dew":
                heal_hp(t, max(1, t["max_hp"] // 4), log, f"{t['label']}'s HP was restored!")
            elif slug in ("jungle-healing", "lunar-blessing"):
                heal_hp(t, max(1, t["max_hp"] // 4), log, f"{t['label']}'s HP was restored!")
                t["status"] = None
            elif slug in ("heal-bell", "aromatherapy"):
                if t.get("status"):
                    t["status"] = None
                    log.append(f"{t['label']}'s status was cured!")
            elif slug == "howl":
                change_stages(user, t, [{"stat": "atk", "change": 1}], log, f)

    def do_boss(self, plan, log):
        f, boss = self.field, self.boss
        move = plan["move"]
        target = self.seat(plan["target"])
        if self.center and move.get("pk_target") not in SPREAD and move.get("target") == "target":
            center = self.seat(self.center[0])
            powder_proof = "Grass" in boss["types"] or ab(boss) == "overcoat" or boss.get("held_item") == "safety-goggles"
            if center is not None and center.alive and not (self.center[1] == "rage-powder" and powder_proof):
                target = center
        if target is None or not target.alive or target.mon.get("commanding"):
            team = self.targets()
            if not team:
                return
            target = random.choice(team)
        f["active"]["player"] = target.mon
        others = [s for s in self.targets() if s is not target]
        spread = move.get("pk_target") in SPREAD and others and move.get("class") != "status"
        f["spread"] = bool(spread)
        try:
            before = {s.key: dict(s.mon["stat_stages"]) for s in others}
            first = len(log)
            execute_move(boss, target.mon, move, log, f)
            if spread:
                spread_lines(log, first, boss["label"], move["name"], target.mon["label"], True)
            changes = move.get("stat_changes") or []
            if move.get("class") == "status" and move.get("pk_target") in SPREAD and changes \
                    and move.get("stat_target") == "target" and boss.get("moved") and boss.get("last_move") == move["slug"]:
                for s in others:                         # Growl, Leer, String Shot...: the whole team
                    if s.alive and s.mon["stat_stages"] == before[s.key]:
                        f["active"]["player"] = s.mon
                        change_stages(boss, s.mon, changes, log, f)
            if spread and boss["current_hp"] > 0 and boss.get("moved") and boss.get("last_move") == move["slug"]:
                for s in others:                         # the same move, at the rest of the team
                    if s.alive:
                        f["active"]["player"] = s.mon
                        start = len(log)
                        use_attack(boss, s.mon, move, log, f)
                        spread_lines(log, start, boss["label"], move["name"], s.mon["label"], False)
        finally:
            f["spread"] = False
        announce_faints(log, boss, *[s.mon for s in self.seats])

    def after_action(self, seat, kind, choice, before, log):
        """The shield, the Tera Orb and the boss's extra actions, after every action."""
        g, boss, R = self.group, self.boss, self.R
        damage = max(0, before - boss["current_hp"])
        g.pool = boss["current_hp"]
        if kind == "move" and damage > 0 and choice["move"].get("class") != "status":
            key = self.orb_key(seat)
            g.charges[key] = min(R.TERA_CHARGES, g.charges.get(key, 0) + 1)
        if g.shield and damage > 0:
            g.shield_hp -= damage
            if g.shield_hp <= 0:
                g.shield = False
                boss["raid_shield"] = False
                self.skip_turns = 1
                log.append(f"{boss['label']}'s shield broke! It is stunned.")
        stars = 0 if self.guild else g.floor_stars       # each floor plays as its own stars (the guild boss: no shield)
        if boss["current_hp"] > 0 and stars >= R.SHIELD_STARS and not self.shield_done \
                and boss["current_hp"] <= boss["max_hp"] * R.SHIELD_AT:
            self.shield_done = g.shield = True
            g.shield_hp = int(boss["max_hp"] * R.SHIELD_HP)
            boss["raid_shield"] = True
            log.append(f"{boss['label']} put up a Tera shield! Attacks deal much less damage now.")
            if boss.get("status"):                       # as in Tera Raids: the shield cures its status
                boss["status"] = None
                log.append(f"The shield cured {boss['label']}'s status!")
        while boss["current_hp"] > 0 and stars >= R.EXTRA_STARS and g.actions_done < len(R.BOSS_ACTIONS) \
                and boss["current_hp"] <= boss["max_hp"] * R.BOSS_ACTIONS[g.actions_done]:
            g.actions_done += 1
            if g.actions_done == 1:
                log.append(f"{boss['label']} is gathering its power! It cleared its stat drops and status!")
                boss["stat_stages"] = {k: max(0, v) for k, v in boss["stat_stages"].items()}
                boss["status"], boss["confused"] = None, 0
                log.append("It drained some of the Tera Orbs' energy!")
                for s in self.seats:
                    k = self.orb_key(s)
                    g.charges[k] = max(0, g.charges.get(k, 0) - 1)
            else:
                log.append(f"{boss['label']} unleashed a wave of energy! The team's stat boosts were wiped out!")
                for s in self.team():
                    s.mon["stat_stages"] = {k: min(0, v) for k, v in s.mon["stat_stages"].items()}

    def team_entry(self, seat, log):
        """The abilities that work on teammates when a Pokemon comes in (the battle's start, a revive): Commander,
        Costar, Hospitality, Curious Medicine."""
        m, f = seat.mon, self.field
        if not seat.alive:
            return
        allies = [s for s in self.team() if s is not seat]
        hab = ab(m)
        if hab == "commander" and m["species"].startswith("tatsugiri") and not m.get("commanding"):
            zozo = next((s for s in allies if s.mon["species"] == "dondozo" and not s.mon.get("commanded")), None)
            if zozo is not None:
                m["commanding"], zozo.mon["commanded"] = zozo.key, seat.key
                log.append(f"{m['label']} went inside {zozo.mon['label']}'s mouth and is giving it orders!")
                change_stages(zozo.mon, zozo.mon, [{"stat": k, "change": 2} for k in ("atk", "def", "spa", "spd", "spe")], log, f)
        elif hab == "costar":
            src = next((s for s in allies if any(s.mon["stat_stages"].values())), None)
            if src is not None:
                m["stat_stages"] = dict(src.mon["stat_stages"])
                if src.mon.get("dragon_cheer"):
                    m["dragon_cheer"] = src.mon["dragon_cheer"]
                log.append(f"{m['label']} copied {src.mon['label']}'s stat changes!")
        elif hab == "hospitality":
            hurt = [s for s in allies if s.mon["current_hp"] < s.mon["max_hp"]]
            if hurt:
                t = min(hurt, key=lambda s: s.mon["current_hp"] / s.mon["max_hp"]).mon
                heal_hp(t, max(1, t["max_hp"] // 4), log, f"{t['label']} drank down all the matcha that {m['label']} made!")
        elif hab == "curious-medicine":
            for s in allies:
                if any(s.mon["stat_stages"].values()):
                    s.mon["stat_stages"] = {k: 0 for k in s.mon["stat_stages"]}
                    log.append(f"{s.mon['label']}'s stat changes were removed!")

    def commander_check(self, log):
        """A Tatsugiri comes out when its Dondozo faints (or the other way round)."""
        for s in self.seats:
            m = s.mon
            if m.get("commanding"):
                zozo = self.seat(m["commanding"])
                if zozo is None or not zozo.alive or not s.alive:
                    m["commanding"] = None
                    if zozo is not None:
                        zozo.mon["commanded"] = None
                    if s.alive:
                        log.append(f"{m['label']} came out of {zozo.mon['label'] if zozo else 'its partner'}'s mouth!")

    def symbiosis(self, log):
        """Symbiosis: a teammate that just used up its item gets the Symbiosis Pokemon's."""
        from pokebot.items import item_name
        for s in self.team():
            m = s.mon
            if m.get("held_item") or not m.get("consumed_item") or m.get("consumed_item") == m.get("symbiosis_seen"):
                continue
            m["symbiosis_seen"] = m["consumed_item"]
            giver = next((o for o in self.team() if o is not s and ab(o.mon) == "symbiosis" and o.mon.get("held_item")), None)
            if giver is not None:
                m["held_item"], giver.mon["held_item"] = giver.mon["held_item"], None
                m.pop("item_revealed", None)
                log.append(f"{giver.mon['label']} shared its {item_name(m['held_item'])} with {m['label']}!")

    def receive_abilities(self, log):
        """Receiver / Power of Alchemy: a teammate that just fainted passes its ability to an ally that has one of them
        (not the abilities ability_flags.NO_RECEIVER lists)."""
        from pokebot.engine.ability_flags import no_receiver
        for gone in self.seats:
            m = gone.mon
            if m["current_hp"] > 0 or m.get("receiver_done"):
                continue
            m["receiver_done"] = True
            if no_receiver(m.get("ability")):
                continue
            for s in self.team():
                if ab(s.mon) in ("receiver", "power-of-alchemy"):
                    log.append(f"{s.mon['label']} took on {m['label']}'s {m['ability']}!")
                    s.mon["ability"] = m["ability"]
                    break

    def end_of_turn(self, log):
        f, boss = self.field, self.boss
        for m in [s.mon for s in self.seats] + [boss]:
            if m.get("roost_types"):
                m["types"], m["roost_types"] = m["roost_types"], None
        team = self.team()
        everyone = [s.mon for s in team] + [boss]
        random.shuffle(everyone)
        trick = f.get("trick_room", 0) > 0
        everyone.sort(key=lambda m: effective_speed(m, f), reverse=not trick)
        _weather_tick(f, log)

        def run(steps):
            for step in steps:
                if step == "future":
                    _future_sight(everyone, log, f)
                    continue
                for m in everyone:
                    if m["current_hp"] <= 0:
                        continue
                    foe = boss if m is not boss else next((s.mon for s in self.team()), None)
                    if m is boss and step is _eot_leech_seed:        # the seeded boss feeds whoever planted it
                        seeder = self.seat(boss.get("seeded_by"))
                        foe = seeder.mon if seeder and seeder.alive else foe
                    if foe is None:
                        continue
                    f["active"]["player"] = m if m is not boss else foe
                    step(m, foe, log, f)
                for m in everyone:
                    check_berry_trigger(m, log)
                announce_faints(log, *everyone)
        run(EOT_BEFORE_FIELD)
        field_end_of_turn(f, log)
        run(EOT_AFTER_FIELD)
        for s in self.team():                       # Healer: a 30% chance to cure each teammate's status
            if ab(s.mon) == "healer":
                for o in self.team():
                    if o is not s and o.mon.get("status") and random.random() < 0.3:
                        o.mon["status"] = None
                        log.append(f"{s.mon['label']}'s Healer cured {o.mon['label']}'s status!")
        for m in [s.mon for s in self.seats] + [boss]:
            m["turns_out"] = m.get("turns_out", 0) + 1
            m["fresh"] = False
        self.group.pool = boss["current_hp"]

    def check_over(self):
        g = self.group
        if self.guild:                                       # the guild boss: only the clock ends an attempt
            if self.turn >= self.turn_limit() or self.boss["current_hp"] <= 0 or not self.team():
                self.over = "failed"
                g.state = "failed"
                self.R.guild_boss_over(g)
            return
        if self.boss["current_hp"] <= 0:
            self.over = "cleared"
            g.pool = 0
            if g.state == "floor":
                g.state = "cleared"
                g.floor_drops()
                self.R.count_raid(g)                          # the battle pass: taking part counts (won or lost)
        elif self.turn >= self.turn_limit():                # only the clock loses a floor (faints cost turns)
            self.over = "failed"
            if g.state != "failed":
                self.R.count_raid(g)
            g.state = "failed"

    def turn_limit(self):
        if self.guild:                                       # the guild boss: a fixed number of turns
            from pokebot.guild_weekly import BOSS_TURNS
            return max(self.turn, BOSS_TURNS)               # fixed: a faint doesn't cost turns here
        return max(self.turn, self.R.TURNS_PER_FLOOR - self.faints * FAINT_COST)

    def note_faints(self, log=None):
        """Teammates that just fainted: they miss exactly one action (this turn's, when they hadn't moved yet; else the
        next turn's), and the limit loses FAINT_COST turns."""
        self.commander_check(log if log is not None else [])
        for s in self.seats:
            if s.mon["current_hp"] <= 0 and s.back_on is None and not s.left:
                s.back_on = self.turn + (REVIVE_AFTER if s.key in self.acted else REVIVE_AFTER - 1)
                self.faints += 1

    def revive(self, log, upcoming=False):
        """Fainted teammates whose time is up come back at full HP, as fresh as a Pokemon sent out (stat changes and
        status gone; a Mega Evolution or Terastallization stays)."""
        for s in self.seats:
            if s.back_on is not None and self.turn + (1 if upcoming else 0) >= s.back_on and not s.left:
                m = s.mon
                tera_types = list(m["types"]) if m.get("terastallized") else None
                reset_volatile(m, keep=[k for k in ("terastallized", "mega_done", "stellar_used") if k in m])
                if tera_types:                          # still Terastallized
                    m["types"] = tera_types
                m["stat_stages"] = {k: 0 for k in m["stat_stages"]}
                m["status"], m["status_turns"] = None, 0
                m["current_hp"] = m["max_hp"]
                m["faint_logged"] = m["receiver_done"] = False
                s.back_on = None
                log.append(f"{m['label']} is back in the fight!")
                self.team_entry(s, log)

    # ---- what the screens show --------------------------------------------------------------------------------------
    def looks(self):
        """How each one looks right after an event (a Mega Evolution, Transform, a form change...): {key: [sprite, name]}."""
        from pokebot.activity_api import sprite_url
        from pokebot.pvp import plain_text
        from pokebot.activity_scene import _hex
        from pokebot.rendering import battle_tags
        def tags(m):                                       # stat changes, status, Tera...: as they are after the event
            return [[text, _hex(color)] for text, color in battle_tags(m)]
        out = {"boss": [sprite_url(self.boss.get("front_sprite")), plain_text(self.boss.get("name") or self.boss.get("label") or "?"),
                        tags(self.boss), list(self.boss.get("types") or [])]}
        for s in self.seats:
            m = s.mon
            out[s.key] = [sprite_url(m.get("back_sprite") or m.get("front_sprite")), plain_text(m.get("name") or m.get("label") or "?"),
                          tags(m), list(m.get("types") or [])]     # (Protean, Libero, Soak, Tera...: the types now)
        return out

    def state_now(self):
        """(HP, stat-change / status tags) of everyone: what TrackLog compares line by line."""
        from pokebot.activity_scene import _hex
        from pokebot.rendering import battle_tags
        mons = [("boss", self.boss)] + [(s.key, s.mon) for s in self.seats]
        looks = {k: [v[0], v[1], v[3]] for k, v in self.looks().items()}
        return (self.hp_snapshot(), {k: [[text, _hex(color)] for text, color in battle_tags(m)] for k, m in mons}, looks)

    def hp_snapshot(self):
        out = {"boss": [self.boss["current_hp"], self.boss["max_hp"]]}
        if self.guild:                                       # the guild boss: its current bar, and how many are gone
            bars, left, size = self.bar_state()
            out["boss"] = [left, size, bars]
        for s in self.seats:
            out[s.key] = [s.mon["current_hp"], s.mon["max_hp"]]
        return out

    def state_json(self, viewer, lang=None, since=None):
        def real_power(att, boss, move, field):       # with its abilities and items (Tough Claws, Choice items...)
            from pokebot.engine.damage import shown_power
            try:
                return shown_power(att, boss, move, field) or move.get("power")
            except Exception:
                return move.get("power")

        def hint_vs(att, boss, move, field):          # effectiveness against the boss, as far as it's known
            from pokebot.engine.hints import move_hint
            try:
                h = move_hint(att, boss, move, field)
                return {"mult": h["mult"], "immune": h["immune"]}
            except Exception:
                return {}
        """What the Raid tab's battle screen shows `viewer` (a trainer's user id): the boss, the team, their own moves and
        Tera Orb, who the turn is waiting for, and the turns played after `since` (all kept ones without it)."""
        from pokebot.activity_scene import _mon
        from pokebot.i18n import tr
        from pokebot.movedata import max_pp, pp_left
        from pokebot.activity_api import move_desc
        g, mine = self.group, self.seat_of(viewer)
        boss = {**_mon(self.boss, False, lang, False), "shield": bool(g.shield), "cur": self.boss["current_hp"], "max": self.boss["max_hp"]}
        if self.guild:                                       # the guild boss: its current bar, "xN" bars broken
            bars, left, size = self.bar_state()
            boss.update(cur=left, max=size, bars=bars, pct=round(100 * left / size, 1),
                        dealt=max(0, g.pool_max - self.boss["current_hp"]))
        seats = []
        for s in self.seats:
            m = _mon(s.mon, True, lang, False)
            seats.append({"key": s.key, "name": s.name, "bot": s.bot, "me": s is mine, "mon": m, "out": not s.alive,
                          "picked": s.bot or s.key in self.choices, "tera_ready": tera_ok(s.mon) and self.orb_full(s),
                          "back_in": max(1, s.back_on - self.turn) if s.back_on is not None else None})
        me = None
        if mine is not None:
            usable = {m["slug"] for m in usable_moves(mine.mon)}
            from pokebot.engine.core import move_type_for
            def facts(att, m, boss, field):           # what a move button shows: type, power (STAB in), effectiveness
                from pokebot.engine.damage import stab_of
                mtype = move_type_for(att, m, field)       # the type it really is (Judgment + a plate...)
                power, stab = real_power(att, boss, m, field), 1.0
                if power and m.get("class") != "status":
                    try:
                        stab = stab_of(att, mtype)[0]
                    except Exception:                      # noqa: BLE001
                        stab = 1.0
                    power = round(power * stab)
                return {"type": mtype, "power": power, "stab": stab if stab != 1.0 else None,
                        **hint_vs(att, boss, m, field)}

            def preview(mega=False, tera=False):       # the moves as they'd be with the Mega / Tera box ticked
                from pokebot.engine.hints import gimmick_preview
                try:
                    att, boss, field = gimmick_preview(mine.mon, self.boss, self.field, mega=mega, tera=tera)
                    return [facts(att, m, boss, field) for m in att["moves"]]
                except Exception:                      # noqa: BLE001 - a preview never breaks the screen
                    return None

            alive = mine.alive
            tera_view = preview(tera=True) if alive and tera_ok(mine.mon) and self.orb_full(mine) else None
            mega_view = preview(mega=True) if alive and mega_ok(mine.mon) else None
            moves = [{"slug": m["slug"], "name": tr(m["name"], lang), "class": m.get("class"), "base": m.get("power") or None,
                      **facts(mine.mon, m, self.boss, self.field), "pp": pp_left(mine.mon, m), "max_pp": max_pp(m),
                      "ok": m["slug"] in usable, "target": self.target_kind(m), "acc": m.get("accuracy"),
                      "desc": move_desc(m["slug"], lang or "en"),
                      **({"tera": tera_view[i]} if tera_view else {}), **({"mega": mega_view[i]} if mega_view else {})}
                     for i, m in enumerate(mine.mon["moves"])]
            if usable == {"struggle"}:
                moves = [{"slug": "struggle", "name": "Struggle", "type": "Normal", "class": "physical", "power": 50,
                          "pp": 1, "max_pp": 1, "ok": True, "target": None}]
            choice = self.choices.get(mine.key)
            picked = None
            if choice:
                picked = {"cheer": choice["cheer"]} if "cheer" in choice else \
                    {"move": tr(choice["move"]["name"], lang), "target": choice.get("target"), "tera": choice.get("tera"),
                     "mega": choice.get("mega"), "z": choice.get("z")}
            key = self.orb_key(mine)
            zs = {} if mine.z_used or not mine.alive else z_options(mine.mon, z_base_moves(mine.mon))
            for m in moves:
                if m["slug"] in zs:
                    m["z"] = tr(zs[m["slug"]]["name"], lang)
            me = {"key": mine.key, "alive": mine.alive, "moves": moves, "picked": picked, "back_in": None if mine.alive
                  else (max(1, mine.back_on - self.turn) if mine.back_on is not None else None),
                  "mega_ready": mine.alive and mega_ok(mine.mon), "z_ready": bool(zs),
                  "charges": g.charges.get(key, 0), "tera_ready": tera_ok(mine.mon) and self.orb_full(mine),
                  "tera_type": mine.mon.get("tera_type"), "tera_used": key in g.tera_used,
                  "cheers": g.cheers.get(viewer, self.R.CHEERS)}
        turns = [t for t in self.turns[-4:] if since is None or t["n"] > since]
        return {"turn": self.turn, "turns_max": self.turn_limit(), "deadline": self.deadline, "now": time.time(),
                "over": self.over, "boss": boss, "seats": seats, "me": me,
                "waiting": [s.name for s in self.waiting_for()],
                "turns": [{"n": t["n"], "events": [{"lines": [tr(l, lang) for l in e["lines"]], "hp": e["hp"], "actor": e["actor"],
                                                     "looks": {k: [v[0], v[1], [{"text": tr(x, lang), "color": c} for x, c in (v[2] if len(v) > 2 else [])],
                                                                   v[3] if len(v) > 3 else None]
                                                               for k, v in (e.get("looks") or {}).items()},
                                                     "abilities": self.abilities_shown(e["lines"]),
                                                     "hp_line": hp_line(e["lines"]),
                                                     "steps": [[st[0], st[1], {k: [{"text": tr(x, lang), "color": c} for x, c in tg]
                                                                              for k, tg in st[2].items()}]
                                                               + ([st[3]] if len(st) > 3 else [])
                                                               for st in e.get("steps") or []],
                                                     "start": [e["start"][0], {k: [{"text": tr(x, lang), "color": c} for x, c in tg]
                                                                               for k, tg in e["start"][1].items()}, e["start"][2]]
                                                              if e.get("start") else None}
                                                    for e in t["events"]]} for t in turns]}

    def abilities_shown(self, lines):
        """The ability banners of an event, as in singles: [[line index, seat key or "boss", who, ability]] for each line
        that shows an ability at work ("Gyarados's Intimidate cuts...", "Gardevoir traced Gengar's Cursed Body!")."""
        from pokebot.pvp import plain_text
        mons = [(s.key, s.mon) for s in self.seats] + [("boss", self.boss)]
        out = []
        for i, line in enumerate(lines):
            for key, m in mons:
                ability, label = m.get("ability"), m.get("label") or ""
                if label and ability and (f"{label}'s {ability}" in line or line.startswith(f"{label} traced ")):
                    out.append([i, key, plain_text(m.get("name") or label), ability])
                    break
        return out
