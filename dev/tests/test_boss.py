"""World bosses: the Showdown parser, the new engine mechanics (plates, Judgment, Spectral Thief, Choice lock, trainer
switching), boss levels, the boss battle AI and rewards, spawns, one try per trainer and !boss."""
import asyncio, random, time
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import api
from pokebot import bosses as B
from pokebot.bot import bot
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.core import FORCE_EVENT, PIVOT_EVENT, can_pivot, force_out, move_type_for, reset_volatile
from pokebot.engine.damage import calc_damage
from pokebot.engine.execution import use_attack
from pokebot.engine.restrictions import usable_moves
from pokebot.movedata import make_move

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

# ---- the Showdown parser, on the real paste ----
team = B.parse_showdown(B.BOSSES["primordial-champion"]["team"])
assert [m["species"] for m in team] == ["Groudon-Primal", "Yveltal", "Arceus-Ground", "Zacian-Crowned", "Marshadow", "Kyogre-Primal"]
g, arc, ky = team[0], team[2], team[5]
assert g["item"] == "Red Orb" and g["ability"] == "Drought" and g["tera_type"] == "Ground" and g["nature"] == "Relaxed"
assert g["evs"] == {"hp": 248, "attack": 0, "defense": 68, "special-attack": 0, "special-defense": 192, "speed": 0}
assert g["moves"] == ["stealth-rock", "precipice-blades", "rock-tomb", "overheat"]
assert arc["ivs"]["attack"] == 0 and arc["ivs"]["speed"] == 31 and team[1]["moves"][2] == "u-turn"
assert ky["tera_type"] is None and ky["moves"] == ["calm-mind", "rest", "scald", "ice-beam"]
assert [B.species_slug(m["species"]) for m in team] == ["groudon", "yveltal", "arceus", "zacian-crowned", "marshadow", "kyogre"]
nick = B.parse_showdown("Sparky (Pikachu) (F) @ Light Ball\nAbility: Static\n- Thunderbolt")[0]
assert nick["species"] == "Pikachu" and nick["gender"] == "F" and nick["item"] == "Light Ball"
print("parser ok")

# ---- level 110 only when asked ----
assert run(build_pokemon("pikachu", level=110))["level"] == 100
assert run(build_pokemon("pikachu", level=110, level_cap=110))["level"] == 110
print("level ok")

# ---- plates, Multitype, Judgment ----
species(493, "arceus", ["Normal"], [120, 120, 120, 120, 120, 120], abil=("Multitype",))
for slug, typ, power, cls in (("judgment", "Normal", 100, "special"), ("earthquake", "Ground", 100, "physical"),
                              ("spectral-thief", "Ghost", 90, "physical"), ("u-turn", "Bug", 70, "physical")):
    api.MOVE_CACHE[slug] = make_move(slug=slug, name=slug.replace("-", " ").title(), power=power, type=typ, **{"class": cls})
api.MOVE_CACHE["u-turn"]["pivot"] = True
arceus = run(build_pokemon("arceus", level=100, ability="Multitype", held_item="earth-plate", moves=["judgment"]))
assert arceus["types"] == ["Ground"] and move_type_for(arceus, api.MOVE_CACHE["judgment"]) == "Ground"
assert run(build_pokemon("arceus", level=100, ability="Multitype"))["types"] == ["Normal"]
foe = run(build_pokemon("hariyama", level=50)); foe["current_hp"] = foe["max_hp"] = 9999
holder, plain = run(build_pokemon("hariyama", level=50, nature="Hardy")), run(build_pokemon("hariyama", level=50, nature="Hardy"))
holder["held_item"] = "earth-plate"
for p in (holder, plain):
    p["attack"] = 200
random.seed(3); a = calc_damage(holder, foe, api.MOVE_CACHE["earthquake"])[0]
random.seed(3); b = calc_damage(plain, foe, api.MOVE_CACHE["earthquake"])[0]
assert a > b, (a, b)                                       # the plate powers its type's moves
print("plates ok")

# ---- Spectral Thief steals raised stats ----
thief = run(build_pokemon("gengar", level=50)); target = run(build_pokemon("hariyama", level=50))
target["current_hp"] = target["max_hp"] = 9999; target["stat_stages"]["atk"] = 2; target["stat_stages"]["spe"] = -1
log = []; use_attack(thief, target, api.MOVE_CACHE["spectral-thief"], log, new_field([thief], target))
assert thief["stat_stages"]["atk"] == 2 and target["stat_stages"]["atk"] == 0 and target["stat_stages"]["spe"] == -1
assert "Gengar stole the target's boosted stats!" in log, log
normal = run(build_pokemon("hariyama", level=50)); normal["types"] = ["Normal"]
normal["current_hp"] = normal["max_hp"] = 9999; normal["stat_stages"]["atk"] = 2
thief["stat_stages"]["atk"] = 0
log = []; use_attack(thief, normal, api.MOVE_CACHE["spectral-thief"], log, new_field([thief], normal))
assert thief["stat_stages"]["atk"] == 0 and normal["stat_stages"]["atk"] == 2, log    # immune: nothing stolen
assert not any("stole" in l for l in log), log
print("spectral thief ok")

# ---- nothing happens through a type immunity: Brick Break keeps Reflect, Feint keeps Protect, High Jump Kick crashes ----
ghost = run(build_pokemon("gengar", level=50)); ghost["current_hp"] = ghost["max_hp"] = 9999
fighter = run(build_pokemon("hariyama", level=50))
f = new_field([fighter], ghost); f["sides"]["opp"]["reflect"] = 5
for slug, typ, pw in (("brick-break", "Fighting", 75), ("feint", "Normal", 30), ("high-jump-kick", "Fighting", 130)):
    api.MOVE_CACHE[slug] = make_move(slug=slug, name=slug.replace("-", " ").title(), power=pw, type=typ,
                                     **{"class": "physical"})
log = []; use_attack(fighter, ghost, api.MOVE_CACHE["brick-break"], log, f)
assert f["sides"]["opp"]["reflect"] == 5 and not any("shattered" in l for l in log), log
ghost["protected"] = "protect"
log = []; use_attack(fighter, ghost, api.MOVE_CACHE["feint"], log, f)
assert ghost["protected"] and not any("broke through" in l for l in log), log
ghost["protected"] = None; hp = fighter["current_hp"]
log = []; use_attack(fighter, ghost, {**api.MOVE_CACHE["high-jump-kick"], "accuracy": None}, log, f)
assert fighter["current_hp"] < hp and any("crashed" in l for l in log), log
print("immunity blocks side effects ok")

# ---- Choice items lock the holder into its first move until it switches out ----
from pokebot.engine.status_moves import execute_move
sc = run(build_pokemon("pikachu", level=50, moves=["thunderbolt", "tackle"])); sc["held_item"] = "choice-scarf"
dummy = run(build_pokemon("hariyama", level=50)); dummy["current_hp"] = dummy["max_hp"] = 9999
assert len(usable_moves(sc)) == 2
execute_move(sc, dummy, api.MOVE_CACHE["thunderbolt"], [], new_field([sc], dummy))
assert [m["slug"] for m in usable_moves(sc)] == ["thunderbolt"]
reset_volatile(sc)
assert len(usable_moves(sc)) == 2
print("choice lock ok")

# ---- a trainer opponent switches instead of fleeing ----
f = new_field([foe], target); target["side"] = "opp"; f["parties"]["opp"] = [target, run(build_pokemon("gengar", level=5))]
assert force_out(target, [], f) and "wild_fled" in f["events"]
f = new_field([foe], target); f["parties"]["opp"] = [target, run(build_pokemon("gengar", level=5))]; f["trainer"] = True
assert force_out(target, [], f) and FORCE_EVENT["opp"] in f["events"] and can_pivot(f, target)
print("trainer ok")

# ---- the boss battle: AI sends its best answer, U-turn, Tera once, rewards ----
B.BOSSES["test-boss"] = {"name": "Test Boss", "level": 100, "coins": 50_000, "team": """
Gengar @ Life Orb
Ability: Cursed Body
Tera Type: Ghost
EVs: 252 SpA / 252 Spe
Timid Nature
- Tackle
- U-turn

Alakazam
Ability: Magic Guard
Tera Type: Psychic
- Tackle

Hariyama
Ability: Guts
- Tackle
"""}
boss_team = run(B.build_boss_team("test-boss"))
assert [p["level"] for p in boss_team] == [100, 100, 100] and all(p["is_boss"] for p in boss_team)
from pokebot.views.boss_battle import BossBattleView
from pokebot.views import wild_battle as WB
async def no_file(self, *a, **k): return None
WB.BattleView.render_file = no_file
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (401, 'Bea', 0)")
    c.execute("INSERT INTO boss_attempts (spawn_id, user_id, status) VALUES (999, 401, 'fought')")
user = Obj(id=401, name="Bea", display_name="Bea", mention="<@401>")
me = run(build_pokemon("pikachu", level=100, moves=["thunderbolt", "tackle"])); me["current_hp"] = me["max_hp"] = 9999
view = BossBattleView(user, [me], boss_team, "test-boss", 999, route_name="World boss: Test Boss"); view.message = None
assert view.field["trainer"] and [b.label for b in view.children][-1] == "Give up"
assert not any(b.label == "Catch" for b in view.children)

# the AI may Terastallize once: after it does, the planner is no longer offered Tera
assert view.ai_options() == {"allow_switch": True, "allow_tera": True, "turns": 9, "allow_z": True}
view.opp["tera_type"] = "Normal"
log = []; view.play_ai_turn({"kind": "move", "move": api.MOVE_CACHE["tackle"], "tera": True}, None, log)
assert view.ai_tera_used and view.opp["terastallized"] and "Gengar terastallized into the Normal type!" in log, log
assert view.ai_options()["allow_tera"] is False
view.opp["current_hp"] = view.opp["max_hp"]; me["current_hp"] = me["max_hp"]

# U-turn: the AI's best pick comes in
view.field["events"].add(PIVOT_EVENT["opp"])
log = []; view.handle_events(log)
assert view.opp is not boss_team[0] and any(l.startswith("Test Boss sent out") for l in log), log


class Inter:
    def __init__(self): self.id = 1; self.user = user; self.response = self; self.followup = self; self.data = {}
    async def defer(self, **k): pass
    async def send(self, *a, **k): pass
    async def edit_original_response(self, **k): pass


# knock them all out: each faint brings the next one, the last one pays
for p in boss_team:
    p["current_hp"] = 0 if p is view.opp else p["current_hp"]
run(view.resolve(Inter(), []))
assert not view.over and view.opp["current_hp"] > 0
for p in boss_team:
    p["current_hp"] = 0
run(view.resolve(Inter(), []))
assert view.over and view.won
with db() as c:
    coins = c.execute("SELECT coins FROM trainers WHERE user_id = 401").fetchone()["coins"]
    items = {r["item_slug"] for r in c.execute("SELECT item_slug FROM items WHERE user_id = 401 AND quantity > 0")}
    status = c.execute("SELECT status FROM boss_attempts WHERE spawn_id = 999 AND user_id = 401").fetchone()["status"]
from pokebot.loot import RARITY
from pokebot.quintetos import balance as _qt
assert coins == 50_000 and len(items) <= 1 and status == "won", (coins, items, status)
assert all(RARITY[i] in ("rare", "epic", "legendary") for i in items)         # the boss drops a rare or better (loot "boss")
assert view.log[-3] == "You defeated Test Boss! You got 50,000 coins!" and view.log[-2].startswith("Item found: **")
assert view.log[-1].startswith("Boss roulette: **") and "Quintetos**" in view.log[-1] and _qt(401) >= 5   # the vote's roulette
print("boss battle ok")

# the last boss Pokemon fainting on entry hazards (Stealth Rock) ends the battle at once, no extra turn
with db() as c:
    c.execute("INSERT INTO boss_attempts (spawn_id, user_id, status) VALUES (998, 401, 'fought')")
team2 = run(B.build_boss_team("test-boss"))
view2 = BossBattleView(user, [me], team2, "test-boss", 998, route_name="x"); view2.message = None
view2.field["sides"]["opp"]["stealth-rock"] = True
team2[0]["current_hp"] = 0
for p in team2[1:]:
    p["current_hp"], p["ability"] = 1, "Pressure"
log = []; run(view2.resolve(Inter(), log))
assert view2.over and view2.won, log
assert sum(1 for l in log if l.endswith("fainted!")) == 3, log
print("hazard faint ok")

# a boss's first-win prize (Ash: his Greninja): given the first time this trainer beats that boss, never again
B.BOSSES["test-boss"]["first_win"] = {"species": 25, "level": 5, "name": "Pikachu (gift)"}
user3 = Obj(id=403, name="Ash", display_name="Ash", mention="<@403>")
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (403, 'Ash', 0)")
    for sid in (5001, 5002):
        c.execute("INSERT INTO boss_spawns (id, boss_key, started_at, ends_at) VALUES (?, 'test-boss', 0, 0)", (sid,))
        c.execute("INSERT INTO boss_attempts (spawn_id, user_id, status) VALUES (?, 403, 'fought')", (sid,))
    before = c.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = 403").fetchone()[0]
for sid, gets in ((5001, True), (5002, False)):
    t3 = run(B.build_boss_team("test-boss"))
    v3 = BossBattleView(user3, [me], t3, "test-boss", sid, route_name="x"); v3.message = None
    for p in t3:
        p["current_hp"] = 0
    log = []; run(v3.resolve(Inter(), log))
    assert v3.won and any("Pikachu (gift) joined you" in l for l in log) == gets, (sid, log)
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = 403").fetchone()[0] == before + 1
    g = c.execute("SELECT ivs, no_breed, favorite FROM pokedex WHERE user_id = 403 ORDER BY id DESC LIMIT 1").fetchone()
    assert set(json.loads(g["ivs"]).values()) == {31} and g["no_breed"] == 1 and g["favorite"] == 0, dict(g)
del B.BOSSES["test-boss"]["first_win"]
# the Greninjas given before the rule: made 6x31 and bound once; a normal Greninja is left alone
from pokebot.battlepass import fix_boss_gifts_once
with db() as c:
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, ivs, ability, no_breed, favorite, box_slot) "
              "VALUES (403, 901, 658, 'greninja', 50, '{\"hp\": 3}', 'battle-bond', 0, 0, 901)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, ivs, ability, no_breed, favorite, box_slot) "
              "VALUES (403, 902, 658, 'greninja', 50, '{\"hp\": 3}', 'protean', 0, 0, 902)")
assert fix_boss_gifts_once() == 1 and fix_boss_gifts_once() is None
with db() as c:
    r = {x["id"]: x for x in c.execute("SELECT id, ivs, no_breed FROM pokedex WHERE id IN (901, 902) AND user_id = 403")}
    assert json.loads(r[901]["ivs"])["speed"] == 31 and r[901]["no_breed"] == 1 and r[902]["no_breed"] == 0
print("first-win gift bound ok")
assert B.BOSSES["ash"]["first_win"]["ability"] == "Battle Bond" and "Greninja-Bond" in B.BOSSES["ash"]["team"]
assert sum(B.BOSSES["ash"]["base_stats"]["pikachu"].values()) == 650
# a boss that keeps its Tera for one Pokemon (Ash: Pikachu, Tera Normal) only Terastallizes with it, and always does
assert B.BOSSES["ash"]["tera_on"] == "pikachu" and "Tera Type: Normal" in B.BOSSES["ash"]["team"] and "Light Ball" in B.BOSSES["ash"]["team"]
B.BOSSES["test-boss"]["tera_on"] = "hariyama"
t4 = run(B.build_boss_team("test-boss"))
v4 = BossBattleView(user3, [me], t4, "test-boss", 5002, route_name="x"); v4.message = None
assert v4.ai_options()["allow_tera"] is False                       # Gengar is out
v4.opp = t4[2]; v4.opp["tera_type"] = "Normal"
assert v4.ai_options()["allow_tera"] is True
log = []; v4.play_ai_turn({"kind": "move", "move": api.MOVE_CACHE["tackle"], "tera": False}, None, log)
assert v4.ai_tera_used and v4.opp["terastallized"], log
del B.BOSSES["test-boss"]["tera_on"]
print("first-win prize ok")

# the turn the AI Mega Evolves it can't also switch out (like a player); the next turn it may again
import pokebot.views.boss_battle as BB
seen = []
def fake_best(field, player_move, **opts):
    seen.append(opts["allow_switch"]); return None
WB.best_action = fake_best
BB.can_mega = lambda p: not view2.__dict__.get("ai_mega_used")
BB.mega_evolve = lambda *a, **k: True
team3 = run(B.build_boss_team("test-boss"))
view3 = BossBattleView(user, [me], team3, "test-boss", 997, route_name="x"); view3.message = None
view2 = view3
run(view3.plan_opponent(None)); run(view3.plan_opponent(None))
assert seen == [False, True] and view3.ai_mega_used, seen
print("mega no switch ok")

# ---- spawns, one try, !boss ----
from pokebot.cmds import boss as C
day = 86400
t = 1_000_000
assert C.active_spawn(now=t) is None and C.next_spawn_time(now=t) == t        # none up: one appears at once
spawn = C.spawn_boss(now=t, key="test-boss")
midnight = t - t % day + day                                                  # it stays the rest of the UTC day
assert C.active_spawn(now=t + 60)["id"] == spawn["id"] and C.active_spawn(now=midnight - 1)["id"] == spawn["id"]
assert C.active_spawn(now=midnight) is None and C.next_spawn_time(now=t + 60) == midnight
assert C.claim_attempt(spawn["id"], 401) and not C.claim_attempt(spawn["id"], 401)
C.give_attempt_back(spawn["id"], 401); assert C.claim_attempt(spawn["id"], 401)
C.give_attempt_back(spawn["id"], 401)


class Ctx:
    def __init__(self, uid): self.author = Obj(id=uid, name="t", display_name="t"); self.guild = None; self.interaction = None; self.sent = []
    async def send(self, content=None, **kw): self.sent.append((content, kw))


from pokebot.views import team_preview as TP
real_time = C.time.time
C.time.time = lambda: t + 60                                # the boss is up
boss = bot.get_command("boss").callback
ctx = Ctx(401); run(boss(ctx))
e, view_b = ctx.sent[0][1]["embed"], ctx.sent[0][1]["view"]
assert e.title == "World boss: Test Boss" and [f.name for f in e.fields] == ["Reward"] and view_b.children[0].label == "Fight!"
assert "Gengar" not in str(e.to_dict() if hasattr(e, "to_dict") else e.__dict__)          # no team spoilers before the fight
started = []
async def fake_start(ctx, route, slot, opp_factory=None, view_factory=None):
    started.append(route["name"]); return False
TP.start_wild_battle = fake_start


class FightInter:
    def __init__(self, values=None):
        self.user = user; self.channel = Obj(id=7); self.guild = None; self.response = self; self.followup = self
        self.said = []; self.data = {"values": values or []}
    async def edit_message(self, **k): self.said.append(k)
    async def send_message(self, *a, **k): self.said.append(a)
    async def send(self, *a, **k): self.said.append(a)
    async def defer(self, **k): pass
    async def edit_original_response(self, **k): self.said.append(k)


import json
with db() as c:                                             # Bea's party: Pikachu (slot 1) and Hariyama (slot 2)
    for i, (pid, name) in enumerate(((25, "Pikachu"), (297, "Hariyama")), start=1):
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, nature, ivs, evs, moves, exp, "
                  "shiny, ability, is_hidden_ability, gender) VALUES (401,?,?,?,50,?,'Hardy',?,?,?,0,0,'Static',0,'Male')",
                  (900 + i, pid, name, i, json.dumps({k: 31 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")}), json.dumps({}), json.dumps(["tackle"])))
async def no_sprite(url): return None
TP.load_sprite = no_sprite
fi = FightInter(); run(view_b.fight(fi))                    # Fight!: the team preview and the lead menu, no try spent yet
shown = fi.said[-1]
assert shown["attachments"][0].filename == "preview.png" and C.attempt_status(spawn["id"], 401) is None, fi.said
menu = view_b.children[0]
assert menu.placeholder == "Choose your lead!" and [o.value for o in menu.options] == ["1", "2"]
assert sorted(m["name"] for m in view_b.team) == ["Alakazam", "Gengar", "Hariyama"]          # the boss picked its lead
picked = []
async def fake_start(ctx, route, slot, opp_factory=None, view_factory=None):
    picked.append(slot); started.append(route["name"]); return False
TP.start_wild_battle = fake_start
run(view_b.choose_lead(FightInter(["2"])))
assert picked == ["2"] and started == ["World boss: Test Boss"] and C.attempt_status(spawn["id"], 401) is None     # failed start: try given back
C.claim_attempt(spawn["id"], 401)
ctx = Ctx(401); run(boss(ctx)); assert ctx.sent[0][0] == "You already used your try against this boss."
C.time.time = lambda: t + C.BOSS_DURATION + 5                 # gone
ctx = Ctx(401); run(boss(ctx)); assert ctx.sent[0][0].startswith("There is no world boss right now. The next one appears <t:")
C.time.time = real_time
assert bot.get_command("spawnboss").hidden
from pokebot.i18n import tr
assert tr("World boss: Test Boss", "es") == "Jefe mundial: Test Boss" and tr("Give up", "es") == "Rendirse"
print("BOSS TESTS PASSED")

# catches go straight to the box, party room or not; other additions still fill the party
from pokebot.ownership import add_pokemon
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (404, 'Box', 0)")
    mon = {"id": 25, "name": "pikachu", "level": 5, "exp": 0, "moves": [], "ivs": {}, "evs": {}, "nature": "hardy",
           "shiny": False, "ability": "static", "is_hidden_ability": False, "gender": "M"}
    assert add_pokemon(c, 404, mon, to_box=True)[1:] == (None, 1)
    assert add_pokemon(c, 404, mon)[1:] == (1, None)
print("catch to box ok")

# a 🎁 reward can't be released (one or several), and the old ♥ on rewards goes once
from pokebot import activity_actions as AA
from pokebot.battlepass import unfavorite_rewards_once
with db() as c:
    c.execute("UPDATE pokedex SET favorite = 1 WHERE user_id = 403 AND id = 901")
status, msgs = AA.release_many(403, {"ids": [901]}, "en")
assert status == 400 and "Reward" in msgs[0], msgs
assert unfavorite_rewards_once() >= 1 and unfavorite_rewards_once() is None
with db() as c:
    assert c.execute("SELECT favorite FROM pokedex WHERE user_id = 403 AND id = 901").fetchone()[0] == 0
status, msgs = AA.release_many(403, {"ids": [901]}, "en")
assert status == 400 and "Reward" in msgs[0], msgs
status, msgs = run(AA.release(403, {"box_slot": 901}, "en"))
assert "Reward" in " ".join(msgs), msgs
with db() as c:
    assert c.execute("SELECT 1 FROM pokedex WHERE user_id = 403 AND id = 901").fetchone()
status, msgs = AA.release_many(403, {"ids": [902]}, "en")
assert status == 200, msgs
print("gift release refused ok")
