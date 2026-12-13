"""Raids (raids.py, raid_combat.py): groups (create, invite, join, pick, start with bots in the empty seats, one
raid per window), the shared HP pool with Gen 9 multipliers, the bots' share, the turn limit, losing when everyone is
out, the shield (damage x0.20 / x0.35 / x0.75, blocks status moves, breaks and stuns), the Tera Orb (always ready, once per floor), cheers
and the boss's extra actions, the raid ball (floors 85%, the final boss always), the final boss's perfect IVs."""
import asyncio, json, random
from fakes import *  # noqa: F401,F403
from discord.ext import commands as dcmds
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import raids as R
from pokebot.builder import build_pokemon
from pokebot.movedata import make_move
from pokebot.engine.ai import new_field
from pokebot.engine.damage import calc_damage
from pokebot.views import wild_battle as WB

async def render_file(self): return None
WB.BattleView.render_file = render_file
def run(c): return asyncio.new_event_loop().run_until_complete(c)
class Ctx(dcmds.Context):
    def __init__(self, uid, name):
        self.author = Obj(id=uid, name=name, display_name=name, mention=f"<@{uid}>"); self.guild = None; self.sent = []
    def typing(self):
        class T:
            async def __aenter__(s): return s
            async def __aexit__(s, *a): return False
        return T()
    async def send(self, content=None, **kw): self.sent.append((content, kw)); return Obj(id=1, edit=None)

# (every floor plays as a 4-star one here: the 4-star rules below)
RAID = {"window": R.raid_window(), "stars": 4, "floors": [
    {"dex": 25, "tier": "common", "level": 75, "tera": "Electric", "stars": 4},
    {"dex": 94, "tier": "uncommon", "level": 80, "tera": "Ghost", "stars": 4},
    {"dex": 65, "tier": "rare", "level": 85, "tera": "Psychic", "stars": 4},
    {"dex": 297, "tier": "very_rare", "level": 90, "tera": "Fighting", "stars": 4}]}
async def fixed(now=None): return dict(RAID)
R.current_raid = fixed
OPEN_FOR, CLOSE_BEFORE = R.RAID_OPEN, R.CLOSE_BEFORE
R.RAID_OPEN, R.CLOSE_BEFORE = R.RAID_INTERVAL, 0   # the tests below don't depend on the time of day (checked at the end)
with db() as c:
    for uid, name in ((1, "Ash"), (2, "Misty"), (3, "Brock")):
        c.execute("INSERT INTO trainers (user_id, name, coins, next_poke_id) VALUES (?, ?, 0, 2)", (uid, name))
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES "
                  "(?, 1, 297, 'hariyama', 100, 1, ?, '{}', '[\"tackle\", \"close-combat\"]')",
                  (uid, json.dumps({k: 31 for k in R.STAT_KEYS})))

# ---- the stars: after a 1-2 star raid the next one is 4-5 stars ------------------------------------------------------
_r = random.Random(4)
assert all(R.roll_stars(1, _r) in (4, 5) and R.roll_stars(2, _r) in (4, 5) for _ in range(300))
assert {R.roll_stars(3, _r) for _ in range(400)} == {1, 2, 3, 4, 5}
assert {R.roll_stars(None, _r) for _ in range(400)} == {1, 2, 3, 4, 5}
print("pity ok")

# ---- groups ----------------------------------------------------------------------------------------------------------
g = run(R.create(1, "Ash"))
for bad in (lambda: R.join(2, "Misty", g.id),            # not invited
            lambda: R.start(1),                          # no Pokemon picked
            lambda: R.invite(2, 1)):                     # not the leader
    try:
        bad(); raise AssertionError("should be refused")
    except R.RaidError:
        pass
R.invite(1, 2); R.join(2, "Misty", g.id)
assert [x.id for x in R.invites_for(2)] == [] and g.members == [1, 2]
R.pick(1, 1); R.pick(2, 1)
R.start(1)
assert g.bots == 2 and g.state == "ready" and R.ran_this_window(1, g.window)
try:
    run(R.create(1, "Ash")); raise AssertionError("already in a group")
except R.RaidError:
    pass
print("groups ok")

# ---- a floor: ONE battle, the boss against the whole team (raid_combat.py) ---------------------------------------------
from pokebot.raid_combat import CHOICE_TIME
R.BOT_MONS = (65, 94)                                                                # the fakes' species
c = run(g.open_floor(now=1000))
for s_ in c.seats[:2]:                                                               # (the fakes only know Tackle)
    s_.mon["moves"].append(make_move(slug="close-combat", name="Close Combat", power=120, type="Fighting"))
assert g.state == "floor" and g.pool_max == g.base_hp * 12 and c.boss["current_hp"] == g.pool_max   # 4 stars: x12
assert c.boss["terastallized"] and c.boss["types"] == ["Electric"]
c.boss["max_hp"] = c.boss["current_hp"] = g.pool = g.pool_max = 60000              # (a sturdier boss for the tests below)
assert [s.user_id for s in c.seats] == [1, 2, None, None] and all(s.mon["current_hp"] > 0 for s in c.seats)
assert {s.mon.get("species", s.mon.get("name", "")).lower() for s in c.seats[2:]} <= {"alakazam", "gengar"}, [s.mon.get("species") for s in c.seats]             # the bots bring their own Pokemon
c.choose(1, "tackle")
assert not c.ready(now=1001) and [s.user_id for s in c.waiting_for()] == [2]
for bad in (lambda: c.choose(3, "tackle"), lambda: c.choose(2, "hyper-beam")):
    try:
        bad(); raise AssertionError("refused")
    except R.RaidError:
        pass
c.choose(2, "close-combat")
assert c.ready(now=1002)
pool0 = g.pool
random.seed(3)
events = c.play_turn(now=1002)
lines = [l for e in events for l in e["lines"]]
assert g.pool < pool0 and c.boss["current_hp"] == g.pool and c.turn == 1, lines
boss_name = c.boss["label"]
assert sum(1 for l in lines if l.startswith(boss_name) and " used " in l) == 2, lines     # the boss moves twice
assert any(l.startswith(c.seats[2].mon["label"]) for l in lines), lines                   # the bots fight too
assert set(events[-1]["hp"]) == {"boss", "a0", "a1", "a2", "a3"}
# the timer: whoever hasn't picked gets an automatic move
c.choose(1, "tackle")
assert not c.ready(now=1003) and c.ready(now=1002 + CHOICE_TIME)
assert g.tick(now=1002 + CHOICE_TIME) and c.turn == 2
print("shared battle ok")

# ---- a restart in the middle of the floor: the group comes back from raid_groups as it was ----------------------------
import time as _t
R.save_group(g); R.sync([g])
c.choose(1, "tackle")                                     # a pick made before the restart
R.save_group(g)
saved = {"pool": g.pool, "turn": c.turn, "hp": [s.mon["current_hp"] for s in c.seats], "charges": dict(g.charges),
         "names": dict(g.names), "turns": len(c.turns)}
R.GROUPS.clear(); R.MEMBER_OF.clear(); R._next_id[0] = 1
assert R.restore_groups(now=_t.time()) == 1
g2 = R.group_of(1); c2 = g2.combat
assert g2 is not g and g2.id == g.id and R.group_of(2) is g2 and R._next_id[0] == g.id + 1
assert g2.names == saved["names"] and 1 in g2.names and g2.charges == saved["charges"]       # user ids stay numbers
assert g2.pool == saved["pool"] and c2.turn == saved["turn"] and len(c2.turns) == saved["turns"]
assert [s.mon["current_hp"] for s in c2.seats] == saved["hp"] and c2.group is g2 and c2.R is R
assert c2.field["raid_boss"] is c2.boss and c2.field["raid_allies"][0] is c2.seats[0].mon     # still one graph
assert "a0" in c2.choices and [s.user_id for s in c2.waiting_for()] == [2]                  # the pick survived
assert c2.deadline > _t.time() + CHOICE_TIME - 5                                               # a fresh timer
c2.choose(2, "close-combat")
c2.play_turn(now=1500)
assert c2.turn == saved["turn"] + 1 and c2.boss["current_hp"] == g2.pool
R.disband(g2); R.sync()
with db() as _c:
    assert _c.execute("SELECT COUNT(*) FROM raid_groups").fetchone()[0] == 0
R.GROUPS[g.id] = g                                        # (the rest of the tests go on with the original group)
for uid in g.members:
    R.MEMBER_OF[uid] = g.id
R.save_group(g)
print("raid restart ok")

# ---- ally moves, spread moves, allies' abilities ----------------------------------------------------------------------
hh = make_move(slug="helping-hand", name="Helping Hand", **{"class": "status"}, power=None, priority=5, pk_target="ally")
pulse = make_move(slug="heal-pulse", name="Heal Pulse", **{"class": "status"}, power=None, pk_target="any")
c.seats[0].mon["moves"].extend([hh, pulse])
try:
    c.choose(1, "helping-hand", target="a0"); raise AssertionError("Helping Hand needs a teammate")
except R.RaidError:
    pass
c.seats[1].mon["current_hp"] = c.seats[1].mon["max_hp"] // 4
c.choose(1, "heal-pulse", target="a1"); c.choose(2, "close-combat")
low = c.seats[1].mon["current_hp"]
events = c.play_turn(now=5000)
lines = [l for e in events for l in e["lines"]]
assert any("used Heal Pulse!" in l for l in lines) and (c.seats[1].mon["current_hp"] > low or c.seats[1].mon["current_hp"] == 0), lines
c.choose(1, "helping-hand", target="a1"); c.choose(2, "close-combat")
events = c.play_turn(now=6000)
lines = [l for e in events for l in e["lines"]]
assert any("is ready to help" in l for l in lines), lines
hh_at = next(i for i, l in enumerate(lines) if "is ready to help" in l)
assert all("Close Combat" not in l for l in lines[:hh_at]), lines                    # priority +5: before the rest
# a spread move hits the whole team at x0.75
eq = make_move(slug="earthquake", name="Earthquake", power=100, type="Ground", pk_target="all-other-pokemon")
for s in c.seats:
    s.mon["current_hp"] = s.mon["max_hp"]
log = []
c.do_boss({"move": eq, "target": "a0"}, log)
assert sum(1 for s in c.seats if s.mon["current_hp"] < s.mon["max_hp"]) >= 3, log    # (a Ghost/Psychic doesn't care)
a = run(build_pokemon("hariyama", level=50)); b = run(build_pokemon("hariyama", level=50)); d = run(build_pokemon("pikachu", level=50))
f = new_field([a, b], d); f["raid_allies"] = [a, b]
random.seed(9); single = calc_damage(d, a, eq, False, f)[0]
f["spread"] = True
random.seed(9); assert calc_damage(d, a, eq, False, f)[0] == int(single * 0.75) or abs(calc_damage(d, a, eq, False, f)[0] - single * 0.75) <= 2
b["ability"] = "Friend Guard"
random.seed(9); assert calc_damage(d, a, eq, False, f)[0] < single * 0.7
print("ally moves ok")

# ---- the shield: x0.20 without Tera, x0.35 Tera of another type, x0.75 Tera of the move's type -----------------------
a = run(build_pokemon("hariyama", level=50)); d = run(build_pokemon("pikachu", level=50))
f = new_field([a], d); cc = make_move(slug="close-combat", name="Close Combat", power=120, type="Fighting")
random.seed(5); plain = calc_damage(a, d, cc, False, f)[0]
d["raid_shield"] = True
random.seed(5); assert calc_damage(a, d, cc, False, f)[0] in (int(plain * 0.20), int(plain * 0.20) + 1, max(1, int(plain * 0.2)))
a.update(terastallized=True, tera_type="Fighting")
random.seed(5); full = calc_damage(a, d, cc, False, {**f})[0]
assert full >= int(plain * 0.7)                                                     # x0.75 (and Tera STAB)
a.update(tera_type="Water")
random.seed(5); assert calc_damage(a, d, cc, False, f)[0] < full
# a Mega Evolved Pokemon counts as Terastallized into its own types, a Z-Crystal holder into the crystal's type
from pokebot.engine.damage import shield_mult
mega = {"mega_done": True, "form": "mega", "types": ["Fighting", "Steel"]}
assert shield_mult(mega, "Fighting") == 0.75 and shield_mult(mega, "Steel") == 0.75 and shield_mult(mega, "Fire") == 0.35
assert shield_mult({"types": ["Fighting"]}, "Fighting") == 0.20
crystal = {"types": ["Electric"], "held_item": "fightinium-z"}
assert shield_mult(crystal, "Fighting") == 0.75 and shield_mult(crystal, "Electric") == 0.35
a.update(terastallized=False, tera_type="Water", held_item="fightinium-z")
zcc = dict(cc, z_base=cc, name="All-Out Pummeling")
random.seed(5); z_dmg = calc_damage(a, d, zcc, False, f)[0]
assert z_dmg < plain * 0.9                                                         # a Z-Move is cut like any move
a["held_item"] = None
print("shield damage ok")

# the shield goes up at half HP (4 stars) with the extra action at 75%, blocks status moves, breaks and stuns the boss
boss = c.boss
boss["current_hp"] = int(boss["max_hp"] * 0.51)
log = []
c.after_action(c.seats[0], "move", {"move": cc}, boss["current_hp"] + int(boss["max_hp"] * 0.02), log)
boss["current_hp"] -= int(boss["max_hp"] * 0.02); g.pool = boss["current_hp"]
c.after_action(c.seats[0], "move", {"move": cc}, boss["current_hp"], log)
assert g.shield and any("shield" in l for l in log) and g.actions_done >= 1, log
growl = make_move(slug="growl", name="Growl", **{"class": "status"}, power=None, target="target")
log = []
c.do_move(c.seats[0], {"move": growl}, log)
assert "blocked" in log[-1], log
before = boss["current_hp"]; boss["current_hp"] -= g.shield_hp + 1
log = []
c.after_action(c.seats[0], "move", {"move": cc}, before, log)
assert not g.shield and c.skip_turns == 1 and any("broke" in l for l in log), log
c.choose(1, "tackle"); c.choose(2, "tackle")
lines = [l for e in c.play_turn(now=7000) for l in e["lines"]]
assert any("can't move this turn" in l for l in lines) and not any(l.startswith(boss["label"] + " used") for l in lines), lines
print("shield ok")

# ---- the Tera Orb, cheers ---------------------------------------------------------------------------------------------
g.tera_used.discard(1)
g.charges[1], g.charges[2] = 3, 0
assert g.can_tera(1)
for s in c.seats:
    s.mon["stat_stages"]["atk"] = 0
g.tera_used.add(2)
c.choose(1, None, cheer="attack"); c.choose(2, "tackle", tera=True)
assert c.choices["a1"]["tera"] is False                                               # Misty already used hers this floor
g.tera_used.discard(2)
assert g.can_tera(2) and g.charges.get(2, 0) == 0                                     # no charges needed: whenever
c.play_turn(now=8000)
assert g.cheers[1] == 2 and all(s.mon["stat_stages"]["atk"] >= 1 for s in c.seats if s.alive)
c.choose(1, "tackle", tera=True); c.choose(2, "tackle")
c.play_turn(now=9000)
assert c.seats[0].mon["terastallized"] and 1 in g.tera_used and not g.can_tera(1)        # once per floor
print("orb and cheers ok")

# Leech Seed on the boss feeds the teammate who planted it
for s_ in c.seats:
    s_.mon["current_hp"] = s_.mon["max_hp"] // 2
    s_.mon["seeded"] = False
c.field["weather"] = None
c.boss["seeded"], c.boss["seeded_by"] = True, "a1"
hp = [s_.mon["current_hp"] for s_ in c.seats]
log = []
c.end_of_turn(log)
assert c.seats[1].mon["current_hp"] > hp[1] and c.seats[0].mon["current_hp"] <= hp[0], log
c.boss["seeded"] = False
print("leech seed ok")

# ---- leaving mid-floor: a bot takes the seat; losing: the whole team down ------------------------------------------------
R.invite  # (Misty leaves and comes back below via the state)
R.leave(2)
assert c.seats[1].bot and c.seats[1].user_id is None and g.members == [1] and R.group_of(2) is None
g.members.append(2); R.MEMBER_OF[2] = g.id; c.seats[1].user_id, c.seats[1].bot = 2, False; g.bots -= 1
# fainting: back after REVIVE_AFTER turns at full HP, each faint costs FAINT_COST turns; only the clock loses a floor
import pokebot.raid_combat as RC
c.faints = 0
for s_ in c.seats:
    s_.back_on = None
limit0 = c.turn_limit()
for s_ in c.seats:
    s_.mon["current_hp"] = 0
c.note_faints(); c.check_over()
assert c.over is None and g.state == "floor" and c.faints == 4 and c.turn_limit() == max(c.turn, limit0 - 4)
assert all(s_.back_on == c.turn + RC.REVIVE_AFTER for s_ in c.seats)
c.note_faints(); assert c.faints == 4                                                 # counted once
log = []; c.revive(log); assert not log                                              # not yet
c.turn += RC.REVIVE_AFTER; log = []; c.revive(log)
assert all(s_.mon["current_hp"] == s_.mon["max_hp"] and s_.back_on is None for s_ in c.seats) and len(log) == 4, log
st = c.state_json(1)
assert st["turns_max"] == c.turn_limit() and all(x["back_in"] is None for x in st["seats"])
# the move buttons: power with STAB; with the Tera Orb ready, each move also carries how it'd hit Terastallized
_me = c.seat_of(1)
_used = set(g.tera_used); g.tera_used.discard(c.orb_key(_me)); _me.mon.pop("terastallized", None)
if c.state_json(1)["me"]["tera_ready"]:
    _mon = _me.mon
    _was = (_mon.get("tera_type"), list(_mon["types"]))
    _mon["tera_type"] = "Fire" if "Fire" not in _mon["types"] else "Water"
    _st = c.state_json(1)
    for _m, _raw in zip(_st["me"]["moves"], _mon["moves"]):
        assert "tera" in _m and set(_m["tera"]) >= {"type", "power", "stab"}, _m
        if _raw.get("class") != "status" and _raw.get("power") and _raw["type"] == _mon["tera_type"]:
            assert _m["tera"]["stab"] and _m["tera"]["power"] >= _raw["power"] * 1.5 - 1, _m
    assert not _mon.get("terastallized") and _mon["types"] == _was[1]            # the real one didn't change
    _mon["tera_type"] = _was[0]
    print("raid tera preview ok")
g.tera_used = type(g.tera_used)(_used)
turn_was = c.turn
c.turn = c.turn_limit(); c.check_over()
assert c.over == "failed" and g.state == "failed"
c.turn, c.over, g.state = turn_was, None, "floor"
c.faints = 0
# it always misses one action: fainted before it moved this turn, it's back next turn
c.acted = {c.seats[0].key}
c.seats[0].mon["current_hp"] = c.seats[1].mon["current_hp"] = 0
c.note_faints()
assert c.seats[0].back_on == c.turn + 2 and c.seats[1].back_on == c.turn + 1
c.turn += 1; log = []; c.revive(log)
assert c.seats[1].alive and not c.seats[0].alive and len(log) == 1, log
c.turn += 1; c.revive([]); assert c.seats[0].alive
c.faints = 0
# back for the next turn when this one ends, so its trainer picks its move (no automatic one); events carry the looks
c.acted = set(); c.seats[0].mon["current_hp"] = 0; c.note_faints()
assert c.seats[0].back_on == c.turn + 1
c.choices = {}; _faints_before = c.faints
c.deadline = 0; evs = c.play_turn()
if c.over is None:
    assert c.seats[0].alive or c.seats[0].back_on is not None, c.seats[0].back_on
    assert c.seats[0].alive and c.seats[0].back_on is None or c.seats[0].back_on > c.turn
    _st = c.state_json(c.seats[0].user_id or 1)
    assert all("boss" in e["looks"] for e in _st["turns"][-1]["events"])
    # nothing shows before its line: each event says how everyone stood before it, and each step carries the looks
    for e in _st["turns"][-1]["events"]:
        if e["lines"] and "reeling" not in e["lines"][0]:
            assert e["start"] and "boss" in e["start"][0] and "boss" in e["start"][2], e
        for st_ in e["steps"]:
            assert len(st_) == 4 and "boss" in st_[3], st_
    import json as _json; _json.dumps(_st)
c.over, g.state = None, "floor"; c.faints = 0
for s_ in c.seats:
    s_.mon["current_hp"], s_.back_on = s_.mon["max_hp"], None
    s_.mon["status"], s_.mon["status_turns"], s_.mon["confused"] = None, 0, False
    s_.mon["stat_stages"] = {k: 0 for k in s_.mon["stat_stages"]}
print("faint and revive ok")
# the move buttons show the type a move really is (Judgment with a plate: the plate's type)
from pokebot.engine.core import move_type_for
_m = {"slug": "judgment", "name": "Judgment", "type": "Normal", "class": "special"}
assert move_type_for({"held_item": "pixie-plate", "ability": "Multitype"}, _m) == "Fairy"
# the screen: the HP bars move on the hit's line; ability banners like in singles
from pokebot.raid_combat import hp_line
assert hp_line(["X used Dragon Ascent for 80 DMG!", "X's Defense fell!"]) == 0
assert hp_line(["X used Swords Dance!", "X's Attack rose sharply!"]) is None
c.boss["ability"] = "Intimidate"
lines = ["Something happened.", f"{c.boss['label']}'s Intimidate cuts {c.seats[0].mon['label']}'s Attack!"]
assert c.abilities_shown(lines) == [[1, "boss", c.boss["name"], "Intimidate"]], c.abilities_shown(lines)
ev = c.state_json(1)["turns"]
assert all("hp_line" in e and "abilities" in e for t_ in ev for e in t_["events"])

# a move aimed at one Pokemon can hit a teammate (as in doubles); the default stays the boss
assert c.target_kind(next(m for m in c.seats[0].mon["moves"] if m["slug"] == "tackle")) == "foe_or_ally"
c.choose(1, "tackle", target="a1")
assert c.choices["a0"]["target"] == "a1"
hp = c.seats[1].mon["current_hp"]; boss_hp = c.boss["current_hp"]; log = []
c.do_move(c.seats[0], c.choices["a0"], log)
assert c.seats[1].mon["current_hp"] < hp and c.boss["current_hp"] == boss_hp, log
c.seats[1].mon["current_hp"] = c.seats[1].mon["max_hp"]
c.choose(1, "tackle")
assert c.choices["a0"]["target"] is None
# Mega Evolution and Z-Moves: chosen like Tera, used before the moves; one Z-Move per trainer per floor
megas, real = [], (RC.can_mega, RC.mega_evolve, RC.z_move_for)
RC.can_mega = lambda m: not m.get("mega_done")
def fake_mega(p, foe, field, log): p["mega_done"] = True; megas.append(p["label"]); log.append(f"{p['label']} Mega Evolved!")
RC.mega_evolve = fake_mega
zpow = make_move(slug="all-out-pummeling", name="All-Out Pummeling", power=180, type="Fighting")
RC.z_move_for = lambda p, m: zpow if m["slug"] == "close-combat" else None
c.seats[0].mon.pop("terastallized", None)                       # (Terastallized above: a Tera'd one can't Mega Evolve)
c.choose(1, "close-combat", mega=True, z=True); c.choose(2, "tackle", z=True)
assert c.choices["a0"]["mega"] and c.choices["a0"]["z"] and not c.choices["a1"]["z"]
lines = [l for e in c.play_turn(now=20000) for l in e["lines"]]
assert megas[0] == c.seats[0].mon["label"] and any("All-Out Pummeling" in l for l in lines) and c.seats[0].z_used, lines
c.choose(1, "close-combat", z=True)
assert not c.choices["a0"]["z"]                                                       # spent for this floor
# a Mega (still Mega after fainting and coming back) never Terastallizes; Mega and Tera are one or the other
mon0 = c.seats[0].mon
saved_orbs = (set(c.group.tera_used), dict(c.group.charges))
assert mon0.get("mega_done") and not RC.tera_ok(mon0)
c.group.charges[c.orb_key(c.seats[0])] = c.R.TERA_CHARGES
c.group.tera_used.discard(c.orb_key(c.seats[0]))
c.choose(1, "tackle", tera=True)
assert not c.choices["a0"]["tera"] and not c.state_json(1)["me"]["tera_ready"]
mon1 = c.seats[1].mon
mon1.pop("mega_done", None); mon1.pop("terastallized", None)
c.group.charges[c.orb_key(c.seats[1])] = c.R.TERA_CHARGES
c.group.tera_used.discard(c.orb_key(c.seats[1]))
c.choose(2, "tackle", tera=True, mega=True)
assert c.choices["a1"]["mega"] and not c.choices["a1"]["tera"]                       # both asked: the Mega
mon1["terastallized"] = True
assert not RC.mega_ok(mon1)
mon1.pop("terastallized")
c.group.tera_used, c.group.charges = saved_orbs
RC.can_mega, RC.mega_evolve, RC.z_move_for = real
c.choices = {}
print("mega, z and ally targets ok")

# ---- clearing a floor and the raid ball ---------------------------------------------------------------------------
c.boss["current_hp"] = 1; g.pool = 1
c.choose(1, "close-combat"); c.choose(2, "close-combat")
c.play_turn(now=10000)
assert c.over == "cleared" and g.state == "cleared" and g.pool == 0
assert len(g.drops[1]) == 1 and len(g.drops[2]) == 1 and "(Common)" in g.drops[1][0], g.drops   # floor 1: a common
from pokebot import loot as L
assert L.SOURCES["raid_legendary"][1] == {"epic": 75, "legendary": 25} and L.SOURCES["wild"][0] == 0.25
class Lucky:
    def random(self): return 0.0
    def sample(self, pop, k): return list(pop)[:k]
    def randint(self, a, b): return a
    def choice(self, seq): return seq[0]
caught, name = run(R.throw(1, rng=Lucky()))
assert caught and g.caught[1] == [name]
try:
    run(R.throw(1)); raise AssertionError("one ball per floor")
except R.RaidError:
    pass
try:
    R.advance(2); raise AssertionError("waiting for Misty's throw")
except R.RaidError:
    pass
R.advance(1)                                                                         # the leader moves on
assert g.state == "ready" and g.floor == 1
assert 1 in g.tera_used
run(g.open_floor(now=30000))
assert not g.tera_used and not g.cheers                                                # a new floor: a new orb, new cheers
# the final floor: always caught, PERFECT_IVS[4] = 3 IVs at 31
g.floor, g.state, g.thrown = 3, "cleared", {}
class Unlucky(Lucky):
    def random(self): return 0.99
    def randint(self, a, b): return 0
caught, name = run(R.throw(2, rng=Unlucky()))
assert caught                                                                        # FINAL_CATCH = 1.0
with db() as c:
    row = c.execute("SELECT ivs FROM pokedex WHERE user_id = 2 ORDER BY id DESC LIMIT 1").fetchone()
assert sum(1 for v in json.loads(row["ivs"]).values() if v == 31) == 3, row["ivs"]
R.advance(1)
assert g.state == "done"
# ---- the global queue: 4 waiting -> a group that starts at once; after QUEUE_WAIT, whoever is there + bots ---------------
R.GROUPS.clear(); R.MEMBER_OF.clear()
with db() as c:
    c.execute("DELETE FROM raid_runs")
    for uid, name in ((4, "Gary"), (5, "Erika"), (6, "Koga"), (7, "Sabrina"), (8, "Blaine")):
        c.execute("INSERT INTO trainers (user_id, name, coins, next_poke_id) VALUES (?, ?, 0, 2)", (uid, name))
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES "
                  "(?, 1, 25, 'pikachu', 50, 1, '{}', '{}', '[\"tackle\"]')", (uid,))
t0 = 400 * R.RAID_INTERVAL + 60
for k, uid in enumerate((4, 5, 6)):
    R.queue_join(uid, f"P{uid}", 1, now=t0 + k)
assert R.queue_count(t0 + 5) == 3 and run(R.match_queue(t0 + 5)) == []          # 3 waiting: not yet
R.queue_join(7, "P7", 1, now=t0 + 6)
made = run(R.match_queue(t0 + 7))
assert len(made) == 1 and made[0].members == [4, 5, 6, 7] and made[0].bots == 0 and made[0].state == "ready"
assert R.queue_count(t0 + 7) == 0 and R.group_of(5) is made[0]
R.queue_join(8, "P8", 1, now=t0 + 10)
assert run(R.match_queue(t0 + 20)) == []                                         # alone, waiting
R.queue_seen(8, now=t0 + 100)
made = run(R.match_queue(t0 + 10 + R.QUEUE_WAIT))
assert len(made) == 1 and made[0].members == [8] and made[0].bots == 3          # waited long enough: bots fill
print("queue ok")
# ---- open only for the first 50 minutes of each window ----------------------------------------------------------------
R.RAID_OPEN, R.CLOSE_BEFORE = OPEN_FOR, CLOSE_BEFORE
w0 = 500 * R.RAID_INTERVAL
assert R.is_open(w0 + 60) and R.is_open(w0 + 169 * 60) and not R.is_open(w0 + 171 * 60)
assert R.closes_at(w0 + 60) == w0 + 170 * 60 and R.opens_at(w0 + 171 * 60) == w0 + R.RAID_INTERVAL
R.GROUPS.clear(); R.MEMBER_OF.clear(); R.QUEUE.clear()
for bad in (lambda: run(R.create(4, "Gary", now=w0 + 171 * 60)), lambda: R.queue_join(4, "Gary", 1, now=w0 + 171 * 60)):
    try:
        bad(); raise AssertionError("closed")
    except R.RaidError:
        pass
R.QUEUE[4] = {"name": "Gary", "mon": 1, "since": w0, "seen": w0}
assert run(R.match_queue(w0 + 171 * 60)) == [] and not R.QUEUE                   # closing empties the queue
print("open window ok")

# ---- developers: a test raid (closed window, already ran: still fine; nothing spent, nothing given) and spawnraid -----
async def fake_make(window, rng=None, previous=None, stars=None):
    return {**RAID, "window": window, "stars": stars or 3}
R.make_raid = fake_make
R.GROUPS.clear(); R.MEMBER_OF.clear(); R.QUEUE.clear()
closed = w0 + 171 * 60
with db() as c:
    c.execute("DELETE FROM raid_runs WHERE user_id = 5")
    c.execute("INSERT OR IGNORE INTO raid_runs (window, user_id) VALUES (?, 4)", (R.raid_window(closed),))
tg = run(R.create(4, "Gary", now=closed, test_stars=5))
assert tg.test and tg.raid["stars"] == 5 and tg.json(4)["test"]
R.invite(4, 5); R.join(5, "Erika", tg.id)                                        # joining a test raid: any time too
R.pick(4, 1); R.pick(5, 1); R.start(4, now=closed)
with db() as c:
    assert not c.execute("SELECT 1 FROM raid_runs WHERE user_id = 5").fetchone()    # nobody's raid spent
tg.state = "floor"; tg.floor_drops()
assert not tg.drops                                                                 # no items
tg.state, tg.floor, tg.thrown = "cleared", 3, {}
with db() as c: before = c.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = 4").fetchone()[0]
caught, name = run(R.throw(4, rng=Lucky()))
with db() as c: after = c.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = 4").fetchone()[0]
assert caught and "test" in name and after == before                               # no Pokemon given
R.disband(tg)
# spawnraid: a new roll for this window, open from now, everyone's run forgotten
raid = run(R.spawn_raid(2, now=closed))
assert raid["stars"] == 2 and R.is_open(closed + 60) and R.closes_at(closed) == closed + R.RAID_OPEN
with db() as c:
    assert not c.execute("SELECT 1 FROM raid_runs WHERE window = ?", (R.raid_window(closed),)).fetchone()
R.OPEN_UNTIL[0] = 0
print("dev raids ok")
# a trainer who already did this window's raid can still be invited: they help, with no catches and no items
import time as _t
R.OPEN_UNTIL[0] = _t.time() + 600
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins, next_poke_id) VALUES (88, 'Lance', 0, 2)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES "
              "(88, 1, 297, 'hariyama', 100, 1, '{}', '{}', '[\"tackle\"]')")
for uid in (1, 88):
    R.MEMBER_OF.pop(uid, None)
with db() as c:
    c.execute("INSERT OR IGNORE INTO raid_runs (window, user_id) VALUES (?, 1)", (R.raid_window(),))
assert R.ran_this_window(1, R.raid_window())
hg = run(R.create(88, "Lance"))
R.invite(88, 1); R.join(1, "Ash", hg.id)
assert 1 in hg.helpers and 88 not in hg.helpers and hg.json(1)["helper"]
hg.state, hg.floor = "cleared", 0
hg.floor_drops()
assert 1 not in hg.drops
try:
    run(R.throw(1)); raise AssertionError("a helper can't throw")
except R.RaidError:
    pass
run(R.throw(88))
R.advance(1)                                            # nobody waits for the helper's ball
R.disband(hg); R.OPEN_UNTIL[0] = 0
print("helpers ok")
# the battle pass: "take part in a raid" counts once per raid and trainer, when their first floor ends (no "next" needed)
from types import SimpleNamespace as _NS
from pokebot import battlepass as _BP
_seen = []
_orig = _BP.event
_BP.event = lambda uid, kind, **kw: _seen.append((uid, kind)) or []
_g = _NS(test=False, members=[1, 2, 3], helpers={3})
R.count_raid(_g); R.count_raid(_g)
assert _seen == [(1, "raid_fought"), (2, "raid_fought")], _seen
_seen.clear(); R.count_raid(_NS(test=True, members=[1], helpers=set()))
assert _seen == []
_BP.event = _orig
print("raid pass ok")
# ---- no Fly / Dig / Dive / Bounce / Phantom Force / Shadow Force / Sky Drop on a boss (it would charge one at the end of
# every turn and be out of reach); a raid saved with one loses it; this window's attempts were given back once ----
fly = {"moves": [make_move(slug="fly", name="Fly"), make_move(slug="dig", name="Dig"), make_move(slug="tackle", name="Tackle")]}
assert [m["slug"] for m in R.strip_raid_moves(fly)["moves"]] == ["tackle"]
only = {"moves": [make_move(slug="dig", name="Dig")]}
assert [m["slug"] for m in R.strip_raid_moves(only)["moves"]] == ["dig"]            # (never left with nothing)
now = R.RESET_RUNS_UNTIL - 3600
w = R.raid_window(now)
with db() as c:
    c.execute("DELETE FROM market_meta WHERE key = ?", (R.RESET_RUNS_MARK,))
    c.execute("DELETE FROM raid_runs WHERE window = ?", (w,))          # (runs from the tests above, on the same date)
    c.executemany("INSERT OR IGNORE INTO raid_runs (window, user_id) VALUES (?, ?)", [(w, 501), (w, 502), (w - 1, 503)])
assert R.reset_runs_once(R.RESET_RUNS_UNTIL + 1) is None                             # too late: nothing
assert R.reset_runs_once(now) == 2 and not R.ran_this_window(501, w) and R.ran_this_window(503, w - 1)
with db() as c:
    c.execute("INSERT INTO raid_runs (window, user_id) VALUES (?, 501)", (w,))
assert R.reset_runs_once(now) is None and R.ran_this_window(501, w)                  # once
print("no semi-invulnerable bosses ok")
print("RAID TESTS PASSED")

# ---- a boss's spread move reads as one move ----
from pokebot.raid_combat import spread_lines
log = ["Golem used Earthquake for 96 DMG! (STAB)", "Kingambit flinched!"]
spread_lines(log, 0, "Golem", "Earthquake", "Kingambit", True)
assert log[0] == "Golem used Earthquake! Kingambit took 96 DMG! (STAB)", log
log += ["Golem used Earthquake for 192 DMG! It's super effective! (STAB)"]
spread_lines(log, 2, "Golem", "Earthquake", "Gardevoir", False)
assert log[2] == "Gardevoir took 192 DMG! It's super effective!", log
log += ["Golem used Earthquake... it doesn't affect Corviknight!"]
spread_lines(log, 3, "Golem", "Earthquake", "Corviknight", False)
assert log[3] == "It doesn't affect Corviknight...", log
print("spread lines ok")
