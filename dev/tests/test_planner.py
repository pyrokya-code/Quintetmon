"""The AI's brain (engine/planner.py): it knows the player's move, uses the real damage rolls and plans ahead. Each case is a
position where only the clever answer is right."""
import asyncio, random, time
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import api
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.core import set_terrain, set_weather
from pokebot.engine.planner import BOSS_TURNS, ai_view, best_action, best_lead, best_switch_in, clone
from pokebot.movedata import make_move

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

IVS = {k: 31 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")}
species(18, "pidgeot", ["Normal", "Flying"], [83, 80, 75, 70, 70, 101], abil=("Keen Eye",))
species(28, "sandslash", ["Ground"], [75, 100, 110, 45, 55, 65], abil=("Sand Veil",))
for slug, typ, power, cls, extra in (
        ("close-combat", "Fighting", 120, "physical", {}), ("quick-attack", "Normal", 40, "physical", {"priority": 1}),
        ("earthquake", "Ground", 100, "physical", {}), ("splash", "Normal", 0, "status", {}),
        ("recover", "Normal", 0, "status", {"effect": "heal", "arg": 0.5}),
        ("reflect", "Psychic", 0, "status", {"effect": "screen", "arg": "reflect"})):
    api.MOVE_CACHE[slug] = make_move(slug=slug, name=slug.replace("-", " ").title(), power=power, type=typ, **{"class": cls}, **extra)
api.MOVE_CACHE["swords-dance"] = make_move(slug="swords-dance", name="Swords Dance", power=0, type="Normal", effect="stats",
                                           stat_changes=[{"stat": "atk", "change": 2}], stat_target="user", target="user",
                                           **{"class": "status"})
M = api.MOVE_CACHE


def mon(name, moves, side, level=50, **kw):
    p = run(build_pokemon(name, level=level, nature="Hardy", ivs=dict(IVS), moves=moves, **kw))
    p["side"] = side
    return p


def battle(player_party, opp_party):
    f = new_field(player_party, opp_party[0])
    f["parties"]["opp"] = opp_party
    f["trainer"] = len(opp_party) > 1
    return f


def picks(field, player_move, n=5, **kw):
    """What the AI chose in n independent decisions (its own luck differs each time)."""
    out = []
    for seed in range(n):
        random.seed(seed)
        a = best_action(field, player_move, **kw)
        out.append(("switch", field["parties"]["opp"][a["idx"]]["name"]) if a["kind"] == "switch"
                   else (a["move"]["slug"], a.get("tera", False)))
    return out


# ---- 1. it knows the player's move and the turn order: a slow Pokemon about to be KO'd finishes first with priority ----
slow = mon("hariyama", ["close-combat", "quick-attack"], "opp"); slow["current_hp"] = 1
fast = mon("pikachu", ["thunderbolt"], "player"); fast["current_hp"] = 5
f = battle([fast], [slow])
assert all(p[0] == "quick-attack" for p in picks(f, M["thunderbolt"])), picks(f, M["thunderbolt"])
print("priority finish ok")

# ---- 2. it uses the damage rolls: when the strong move is needed it takes it; with a sure KO either way it still wins ----
wall = mon("hariyama", ["close-combat", "tackle"], "opp")
target = mon("alakazam", ["splash"], "player"); target["current_hp"] = target["max_hp"]
f = battle([target], [wall])
assert all(p[0] == "close-combat" for p in picks(f, M["splash"])), picks(f, M["splash"])
print("damage ok")

# ---- 3. it doesn't waste turns: its attack can't touch a Ghost, so at low HP it heals ----
healer = mon("alakazam", ["recover", "tackle"], "opp"); healer["current_hp"] = healer["max_hp"] // 4
ghost = mon("gengar", ["tackle"], "player", level=30)
f = battle([ghost], [healer])
assert all(p[0] == "recover" for p in picks(f, M["tackle"])), picks(f, M["tackle"])
print("heal ok")

# ---- 4. a trainer switches to the Pokemon that is immune to the move the player chose ----
zapper = mon("pikachu", ["thunderbolt"], "opp")
bird = mon("pidgeot", ["tackle"], "opp")
digger = mon("sandslash", ["earthquake"], "player", level=60)
f = battle([digger], [zapper, bird])
assert all(p == ("switch", "Pidgeot") for p in picks(f, M["earthquake"], allow_switch=True)), picks(f, M["earthquake"], allow_switch=True)
print("switch ok")

# ---- 5. it Terastallizes to dodge: Tera Flying makes the chosen Earthquake miss entirely ----
zapper = mon("pikachu", ["thunderbolt"], "opp", tera_type="Flying")
f = battle([mon("sandslash", ["earthquake"], "player", level=60)], [zapper])
assert all(p == ("thunderbolt", True) for p in picks(f, M["earthquake"], allow_tera=True)), picks(f, M["earthquake"], allow_tera=True)
print("tera ok")

# ---- 6. after a faint it sends the Pokemon that walls the player's Pokemon ----
fainted = mon("alakazam", ["tackle"], "opp"); fainted["current_hp"] = 0
f = battle([mon("pikachu", ["thunderbolt"], "player")], [fainted, mon("pidgeot", ["tackle"], "opp"), mon("sandslash", ["earthquake"], "opp")])
random.seed(1)
assert f["parties"]["opp"][best_switch_in(f)]["name"] == "Sandslash"
print("replacement ok")

# ---- 7. bosses plan 9 turns: an 8-turn Light Clay Reflect against three physical attackers is worth more than a hit now,
# which a one-turn lookahead can't see ----
def screen_battle():
    lead = mon("pikachu", ["reflect", "close-combat"], "opp", held_item="light-clay")
    return battle([mon("hariyama", ["close-combat"], "player", level=65) for _ in range(3)],
                  [lead, mon("hariyama", ["close-combat"], "opp"), mon("sandslash", ["earthquake"], "opp")])
assert all(p[0] == "close-combat" for p in picks(screen_battle(), M["close-combat"])), picks(screen_battle(), M["close-combat"])
f = screen_battle()
t = time.perf_counter(); deep = picks(f, M["close-combat"], turns=BOSS_TURNS); took = (time.perf_counter() - t) / 5
assert all(p[0] == "reflect" for p in deep), deep
assert took < 1.5, took
print("9-turn plan ok")

# ---- 8. the fastest way to win: when the player's team can't stop it, Swords Dance first if it wins sooner (each hit
# then OHKOs instead of 2HKOing), but no setup when its attack already OHKOs everything (setting up would only be slower) ----
def sweep(level):
    f = battle([mon("pidgeot", ["splash"], "player", level=level) for _ in range(3)],
               [mon("hariyama", ["swords-dance", "close-combat"], "opp")])
    f["ai_view"] = True              # (as if it knew their whole sets: only Splash. Normally it can't: see ai_view below)
    return f
assert all(p[0] == "swords-dance" for p in picks(sweep(50), M["splash"], turns=BOSS_TURNS)), picks(sweep(50), M["splash"], turns=BOSS_TURNS)
assert all(p[0] == "close-combat" for p in picks(sweep(40), M["splash"], turns=BOSS_TURNS)), picks(sweep(40), M["splash"], turns=BOSS_TURNS)
print("fastest win ok")

# ---- 9. team preview: against a team of Flying types it leads with the Electric attacker, not the Ground one ----
f = battle([mon("pidgeot", ["tackle"], "player"), mon("pidgeot", ["tackle"], "player")],
           [mon("sandslash", ["earthquake"], "opp"), mon("pikachu", ["thunderbolt"], "opp")])
f["ai_view"] = True                  # (knowing they only have Tackle; unseen, it must fear a strong STAB on frail Pikachu)
random.seed(3)
assert f["parties"]["opp"][best_lead(f)]["name"] == "Pikachu"
print("lead ok")

# ---- weather rocks and Terrain Extender: 8 turns when the Pokemon that starts it holds the right one ----
holder = mon("pikachu", ["tackle"], "opp", held_item="damp-rock")
f = new_field([mon("pikachu", ["tackle"], "player")], holder)
set_weather(f, "rain", [], "rain", setter=holder); assert f["weather_turns"] == 8
f = new_field([mon("pikachu", ["tackle"], "player")], holder)
set_weather(f, "sun", [], "sun", setter=holder); assert f["weather_turns"] == 5          # wrong rock: normal length
holder["held_item"] = "terrain-extender"
set_terrain(f, "electric", [], "terrain", setter=holder); assert f["terrain_turns"] == 8
print("rocks ok")

# ---- the real battle is never touched, and a decision is quick ----
f = battle([mon("pikachu", ["thunderbolt", "tackle"], "player")], [mon("hariyama", ["close-combat", "quick-attack"], "opp")])
before = repr(f)
t = time.perf_counter(); best_action(f, M["thunderbolt"]); took = time.perf_counter() - t
assert repr(f) == before and f["active"]["opp"]["current_hp"] == f["active"]["opp"]["max_hp"]
assert took < 1.0, took
c = clone(f); assert c["active"]["opp"] is not f["active"]["opp"] and c["active"]["opp"]["moves"][0] is f["active"]["opp"]["moves"][0]

# ---- matchups and win conditions (analyze) ----
from pokebot.engine import planner as PL
assert PL.is_setup(M["swords-dance"]) and not PL.is_setup(M["close-combat"]) and not PL.is_setup(M["recover"])
strong = mon("hariyama", ["close-combat"], "opp", level=70)
weak = mon("pikachu", ["tackle"], "opp", level=10)
f = battle([mon("pidgeot", ["tackle"], "player", level=30), mon("sandslash", ["tackle"], "player", level=30)], [weak, strong])
a = PL.analyze(f)
assert a["matchup"][(1, 0)] > 0 and a["matchup"][(1, 1)] > 0, a       # the big Hariyama beats both 1v1
assert a["matchup"][(0, 0)] < 0, a                                     # the level 10 Pikachu doesn't
assert 1 in a["wincons"]["opp"] and 0 not in a["wincons"]["opp"], a    # Hariyama is the wincon
assert not a["wincons"]["player"], a
assert a["utility"]["opp"] == {0: 0.0, 1: 1.0}, a["utility"]                # the weak Pikachu is the fodder
# inside the plans, the replacement is the one that wins the matchup, not the one with the strongest move
token = PL._ANALYSIS.set({"matchup": {(1, 0): -1.0, (2, 0): 1.5}, "wincons": {"opp": {}, "player": {}}})
try:
    f2 = battle([mon("pikachu", ["thunderbolt"], "player")],
                [mon("pidgeot", ["tackle"], "opp"), mon("hariyama", ["close-combat"], "opp"), mon("sandslash", ["tackle"], "opp")])
    f2["active"]["opp"]["current_hp"] = 0
    assert PL.quick_pick(f2, "opp")["name"] == "Sandslash"
    # a wincon standing is worth WINCON_VALUE; the player's wincon counts against the AI
    PL._ANALYSIS.set({"matchup": {}, "wincons": {"opp": {2: {"hp": f2["parties"]["opp"][2]["current_hp"], "setup": False}},
                                                "player": {}}})
    up = PL.evaluate(f2)
    f2["parties"]["opp"][2]["current_hp"] = 0
    assert up - PL.evaluate(f2) > PL.WINCON_VALUE
finally:
    PL._ANALYSIS.reset(token)
# a wincon that needs to set up uses its setup move in the plans' follow-ups
sweeper = mon("hariyama", ["swords-dance", "close-combat"], "opp")
f3 = battle([mon("pidgeot", ["tackle"], "player")], [sweeper])
token = PL._ANALYSIS.set({"matchup": {}, "wincons": {"opp": {0: {"hp": 1, "setup": True}}, "player": {}}})
try:
    assert PL.follow_up_move(sweeper, f3["active"]["player"], f3)["slug"] == "swords-dance"
    sweeper["stat_stages"]["atk"] = 2
    assert PL.follow_up_move(sweeper, f3["active"]["player"], f3)["slug"] == "close-combat"
finally:
    PL._ANALYSIS.reset(token)
print("wincons ok")

# ---- the AI only knows the player's moves it saw and abilities that showed (one-ability species: known) ------------
seen_mon = mon("pikachu", ["thunderbolt", "tackle"], "player")
seen_mon["ability"] = "Static"
f = battle([seen_mon], [mon("hariyama", ["close-combat"], "opp")])
v = ai_view(f)
pv = v["parties"]["player"][0]
assert [m["slug"] for m in pv["moves"]] == ["guess-electric"] and pv["moves"][0]["power"] == 80, pv["moves"]
assert pv["moves"][0]["class"] == "physical", pv["moves"]   # (Atk 55 > SpA 50; it learns none of Smogon's moves here)
assert pv["ability"] == "Lightning Rod", pv["ability"]      # Static or Lightning Rod: Smogon's most used one
assert seen_mon["ability"] == "Static" and len(seen_mon["moves"]) == 2           # the real battle is untouched
seen_mon["revealed"] = ["tackle"]
pv = ai_view(f)["parties"]["player"][0]
assert [m["slug"] for m in pv["moves"]] == ["tackle", "guess-electric"], pv["moves"]  # Tackle is Normal: Electric still a guess
seen_mon["revealed"] = ["tackle", "thunderbolt"]
pv = ai_view(f)["parties"]["player"][0]
assert [m["slug"] for m in pv["moves"]] == ["thunderbolt", "tackle"], pv["moves"]     # (its own order)
seen_mon["ability_revealed"] = True
assert ai_view(f)["parties"]["player"][0]["ability"] == "Static"
one = mon("hariyama", ["close-combat"], "player")
one["forms"] = {"base": {"std_abilities": ["Thick Fat"], "hidden_abilities": []}}; one["ability"] = "Thick Fat"
assert ai_view(battle([one], [mon("pikachu", ["tackle"], "opp")]))["parties"]["player"][0]["ability"] == "Thick Fat"
assert ai_view(v) is v                                                              # (already the AI's view)
held = mon("pikachu", ["tackle"], "player", held_item="leftovers")
f = battle([held], [mon("hariyama", ["close-combat"], "opp")])
assert ai_view(f)["parties"]["player"][0]["held_item"] == "light-ball" and held["held_item"] == "leftovers"  # the usual
held["item_revealed"] = "leftovers"                                                  # "Pikachu's Leftovers restored..."
assert ai_view(f)["parties"]["player"][0]["held_item"] == "leftovers"
held["item_revealed"] = None; held["start_item"], held["held_item"] = "leftovers", None    # knocked off: known to be gone
assert ai_view(f)["parties"]["player"][0]["held_item"] is None
# Smogon's moves fill the unknown slots (those it can learn, loaded ones), most used first
from pokebot import api as API
from pokebot.engine import smogon_sets as SS
from pokebot.movedata import make_move
for slug, typ, power in (("fake-out", "Normal", 40), ("volt-tackle", "Electric", 120), ("thunderbolt", "Electric", 90),
                         ("surf", "Water", 90), ("grass-knot", "Grass", 0)):
    API.MOVE_CACHE[slug] = make_move(slug=slug, name=slug.title(), type=typ, power=power)
sm = mon("pikachu", ["thunderbolt", "tackle"], "player")
sm["levelup"], sm["other_moves"] = {"thunderbolt": 1, "volt-tackle": 90}, ["fake-out", "surf", "grass-knot"]
sm["revealed"] = ["tackle"]
pv = ai_view(battle([sm], [mon("hariyama", ["close-combat"], "opp")]))["parties"]["player"][0]
assert [m["slug"] for m in pv["moves"]] == ["tackle", "fake-out", "thunderbolt", "surf"], pv["moves"]  # (Volt Tackle: lv 90)
nodata = mon("pikachu", ["tackle"], "player", held_item="leftovers"); nodata["species"] = nodata["name"] = "nosuchmon"
pv = ai_view(battle([nodata], [mon("hariyama", ["close-combat"], "opp")]))["parties"]["player"][0]
assert pv["ability"] == "" and pv["held_item"] is None and [m["slug"] for m in pv["moves"]] == ["guess-electric"], pv
assert SS.item({"species": "pikachu", "name": "Pikachu"}) == "light-ball"
assert SS.item({"species": "lucario", "name": "Lucario"}) not in ("lucarionite",)              # no Mega Stones
assert SS.ability({"species": "pikachu", "name": "Pikachu"}, ["Static", "Lightning Rod"]) == "Lightning Rod"
assert SS.entry({"species": "zoroark", "name": "Pikachu", "illusion": {"name": "Pikachu"}}) is None
print("hidden info ok")
print("PLANNER TESTS PASSED")
