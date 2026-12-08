"""What was left after the audit: the double-battle moves (Wide / Quick Guard, Crafty Shield, Mat Block, After You,
Quash, Instruct, Teatime, Sketch, Follow Me, Rage Powder, Spotlight, Dragon Cheer), the Legends Z-A Mega abilities,
the raid teammates' abilities (Commander, Costar, Hospitality, Curious Medicine, Symbiosis, Flower Veil), Pickup (the wild drop chance) and
Illusion."""
import asyncio, random
from fakes import *  # noqa: F401,F403
from fakes import species
from pokebot.database import init_db
init_db()
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.core import (announce_faints, apply_on_entry_abilities, change_stages, inflict_status, on_ko,
                                 on_switch_out, status_block_reason)
from pokebot.engine.damage import calc_damage
from pokebot.engine.execution import use_attack
from pokebot.engine.extra_moves import EXTRA_HANDLERS as H
from pokebot.engine.restrictions import crit_chance_for
from pokebot.engine import turn as T
from pokebot.movedata import make_move

species(52, "tatsugiri", ["Dragon", "Water"], [68, 50, 60, 120, 95, 82], abil=("Commander",))
species(977, "dondozo", ["Water"], [150, 100, 115, 65, 65, 35], abil=("Unaware",))
species(571, "zoroark", ["Dark"], [60, 105, 60, 120, 60, 105], abil=("Illusion",))
species(1, "bulbasaur", ["Grass", "Poison"], [45, 49, 49, 65, 65, 45])


def run(c): return asyncio.new_event_loop().run_until_complete(c)
def mon(name="pikachu", **kw): return run(build_pokemon(name, level=50, **kw))
def mv(slug, name=None, power=None, cls="physical", **kw):
    return make_move(slug=slug, name=name or slug.replace("-", " ").title(), power=power, **{"class": cls}, **kw)


tackle = mv("tackle", power=40, type="Normal")

# ---- Legends Z-A Mega abilities ----
a, d = mon(), mon("hariyama"); f = new_field([a], d)
a["ability"] = "Dragonize"; random.seed(3)
plain = calc_damage(dict(a, ability="Static"), d, tackle, f)
a["ability"] = "Dragonize"
assert calc_damage(a, d, tackle, f) != plain                      # Normal -> Dragon, x1.2
a["ability"] = "Fire Mane"
ember = mv("ember", power=40, type="Fire", cls="special")
fm = calc_damage(a, d, ember, f); a["ability"] = "Static"
assert fm[0] > calc_damage(a, d, ember, f)[0]
d["ability"] = "Spicy Spray"; a["ability"] = "Static"; a["status"] = None
random.seed(1); log = []; use_attack(a, d, tackle, log, f)
assert a["status"] == "brn", log
a["status"] = None; a["ability"] = "Eelevate"; d["current_hp"] = 0; log = []
on_ko(a, d, log, f)
assert any(v > 0 for v in a["stat_stages"].values()), log
print("z-a abilities ok")

# ---- Wide Guard, Quick Guard, Crafty Shield, Mat Block ----
a, d = mon(), mon("hariyama"); f = new_field([a], d)
d["side"] = "opp"
guard = mv("wide-guard", cls="status", effect="team-guard", arg="wide_guard", target="user")
log = []; assert H["team-guard"](d, a, guard, log, f) and f["sides"]["opp"]["wide_guard"], log
quake = mv("earthquake", power=100, type="Ground", pk_target="all-other-pokemon")
hp = d["current_hp"]; log = []; random.seed(2); use_attack(a, d, quake, log, f)
assert d["current_hp"] == hp and any("Wide Guard protected" in l for l in log), log
T.begin_turn(a, d, f); assert not f["sides"]["opp"].get("wide_guard")
d["protect_count"] = 0                                   # (in a row, it's like Protect: it can fail)
assert H["team-guard"](d, a, mv("quick-guard", cls="status", effect="team-guard", arg="quick_guard"), [], f)
qa = mv("quick-attack", power=40, type="Normal", priority=1)
hp = d["current_hp"]; log = []; use_attack(a, d, qa, log, f)
assert d["current_hp"] == hp, log
T.begin_turn(a, d, f)
H["team-guard"](d, a, mv("crafty-shield", cls="status", effect="team-guard", arg="crafty_shield"), [], f)
from pokebot.engine.execution import team_guard_against
assert team_guard_against(a, d, mv("growl", cls="status"), f) == "Crafty Shield"
assert team_guard_against(a, d, tackle, f) is None
print("guards ok")

# ---- Instruct, Teatime, Sketch, Happy Hour; After You / Quash outside raids ----
a, d = mon(), mon("hariyama"); f = new_field([a], d); d["side"] = "opp"
d["moves"] = [tackle]; d["pp"] = {"tackle": 35}; d["last_move"] = "tackle"
hp = a["current_hp"]; log = []; random.seed(5)
assert H["instruct"](a, d, mv("instruct", cls="status"), log, f) and a["current_hp"] < hp and d["pp"]["tackle"] == 34, log
d["last_move"] = "sketch"; assert not H["instruct"](a, d, mv("instruct", cls="status"), [], f)
a["held_item"], d["held_item"] = "sitrus-berry", "oran-berry"; a["current_hp"] = a["max_hp"] // 2
log = []; assert H["teatime"](a, d, mv("teatime", cls="status"), log, f)
assert a["held_item"] is None and d["held_item"] is None and a["current_hp"] > a["max_hp"] // 2, log
sk = mv("sketch", cls="status"); a["moves"] = [sk, tackle]; d["moves"] = [qa]; d["last_move"] = "quick-attack"
log = []; assert H["sketch"](a, d, sk, log, f) and [m["slug"] for m in a["moves"]] == ["quick-attack", "tackle"], log
assert H["happy-hour"](a, d, mv("happy-hour", cls="status"), [], f)
d["moved"] = True; assert not H["quash"](a, d, mv("quash", cls="status"), [], f)
print("move handlers ok")

# ---- Dragon Cheer crits ----
x = mon(); y = mon("hariyama"); base = crit_chance_for(x, y, tackle); x["dragon_cheer"] = 1
assert crit_chance_for(x, y, tackle) > base
print("dragon cheer ok")

# ---- raids: Follow Me / Rage Powder / Spotlight pull the boss's hits; After You, Quash; teammates' abilities ----
from pokebot.raid_combat import RaidCombat, Seat
class G:
    pool_max, shield, charges, tera_used, cheers, raid = 5000, False, {}, set(), {}, {"stars": 1}
    shield_hp, actions_done, state, pool = 0, 0, "floor", 5000


def raid(names, boss_name="gengar", setup=None):
    team = [mon(n) for n in names]
    boss = mon(boss_name)
    if setup:
        setup(team, boss)
    c = RaidCombat(G(), boss, [Seat(f"a{i}", m, f"T{i}", i + 1) for i, m in enumerate(team)])
    return c, team, boss


c, team, boss = raid(["pikachu", "hariyama", "alakazam"])
c.center = ("a1", "follow-me")
punch = mv("shadow-punch", power=60, type="Ghost", target="target")
hp = {m["label"]: m["current_hp"] for m in team}
random.seed(1); log = []; c.do_boss({"move": punch, "target": "a2"}, log)
assert team[2]["current_hp"] == hp["Alakazam"], log            # Alakazam was the target: Hariyama took it
c.center = ("a1", "rage-powder"); boss["types"] = ["Grass"]
random.seed(1); log = []; c.do_boss({"move": punch, "target": "a2"}, log)
assert team[2]["current_hp"] < hp["Alakazam"], log              # a Grass boss ignores Rage Powder
boss["types"] = ["Ghost", "Poison"]
log = []; c.ally_effect(team[0], "dragon-cheer", [team[1]], log)
assert team[1]["dragon_cheer"] == 1, log
log = []; c.ally_effect(team[0], "spotlight", [team[2]], log); assert c.center == ("a2", "spotlight")
q = [(0, 0, 0, "move", c.seat("a0"), {}), (0, 0, 0, "boss", None, {}), (0, 0, 0, "move", c.seat("a2"), {})]
c.field["after_you"] = team[2]; c.reorder(q); assert q[0][4] is c.seat("a2")
c.field["quash"] = boss; c.reorder(q); assert q[-1][3] == "boss"
print("raid redirection ok")

# Commander, Costar, Hospitality, Curious Medicine at the start
def setup(team, boss):
    team[1]["stat_stages"]["atk"] = 2                                         # someone to copy / reset
c, team, boss = raid(["tatsugiri", "dondozo", "pikachu", "hariyama"], setup=setup)
team[2]["ability"], team[3]["ability"] = "Costar", "Hospitality"
team[1]["current_hp"] = team[1]["max_hp"] // 2
log = []
for s in c.seats:
    c.team_entry(s, log)
assert team[0]["commanding"] == "a1" and team[1]["stat_stages"]["spe"] == 2, log
assert c.seat("a0") not in c.targets() and team[2]["stat_stages"]["atk"] >= 2, log
assert team[1]["current_hp"] > team[1]["max_hp"] // 2, log
team[1]["current_hp"] = 0; log = []; c.note_faints(log)
assert not team[0].get("commanding") and any("came out" in l for l in log), log
c, team, boss = raid(["pikachu", "hariyama"]); team[0]["stat_stages"]["atk"] = 3; team[1]["ability"] = "Curious Medicine"
c.team_entry(c.seat("a1"), []); assert team[0]["stat_stages"]["atk"] == 0
print("team entry ok")

# Symbiosis
c, team, boss = raid(["pikachu", "hariyama"])
team[1]["ability"], team[1]["held_item"] = "Symbiosis", "leftovers"
team[0]["held_item"], team[0]["consumed_item"] = None, "sitrus-berry"
log = []; c.symbiosis(log)
assert team[0]["held_item"] == "leftovers" and team[1]["held_item"] is None, log
print("symbiosis ok")

# Flower Veil: the Grass teammates are safe from the boss's stat drops and status
c, team, boss = raid(["bulbasaur", "pikachu"]); team[1]["ability"] = "Flower Veil"
boss["side"] = "opp"
log = []; change_stages(boss, team[0], [{"stat": "atk", "change": -1}], log, c.field)
assert team[0]["stat_stages"]["atk"] == 0 and "Flower Veil" in log[0], log
assert status_block_reason(team[0], "slp", c.field, boss) == "ability"
assert status_block_reason(team[1], "slp", c.field, boss) is None         # not Grass
print("flower veil ok")

# ---- Pickup: out of battle, a 50% item chance after a wild win (instead of 33%) ----
from pokebot import loot
class R:
    def __init__(self, x): self.x = x
    def random(self): return self.x
    def choice(self, seq): return seq[0]
    def choices(self, seq, weights=None, k=1): return [seq[0]]
from pokebot.database import db
with db() as conn:
    conn.execute("INSERT OR IGNORE INTO trainers (user_id) VALUES (77)")
assert loot.roll(77, "wild", rng=R(0.4)) is None
assert loot.roll(77, "wild", rng=R(0.3), chance=loot.PICKUP_CHANCE) is not None
assert loot.PICKUP_ABILITIES == {"pickup", "compound-eyes", "super-luck"}
print("pickup ok")

# ---- Synchronize / Cute Charm in the party: the wild Pokemon's nature / gender ----
from pokebot import wild as W
async def one_pool(route): return [25]
W.route_pool = one_pool
sy = mon("alakazam", nature="Timid"); sy["ability"] = sy["original_ability"] = "Synchronize"
cc = mon("hariyama"); cc["ability"] = cc["original_ability"] = "Cute Charm"; cc["gender"] = "M"
W.SYNCHRONIZE_CHANCE = W.CUTE_CHARM_CHANCE = 1.0
for _ in range(5):
    w = run(W.generate_wild(party=[mon(), sy, cc]))
    assert w["nature"] == "Timid" and w["gender"] == "F", (w["nature"], w["gender"])
W.SYNCHRONIZE_CHANCE = W.CUTE_CHARM_CHANCE = 0.0
assert len({run(W.generate_wild(party=[sy])) ["nature"] for _ in range(12)}) > 1
print("synchronize / cute charm ok")

# ---- Hidden Ability: 1/50 base, likelier the rarer the wild Pokemon --------------------------------------------------
from pokebot.config import HIDDEN_ODDS, WILD_HIDDEN_ODDS
assert HIDDEN_ODDS == 50 and WILD_HIDDEN_ODDS["common"] == 50
odds = [WILD_HIDDEN_ODDS[t] for t in ("common", "uncommon", "rare", "very_rare", "legendary")]
assert odds == sorted(odds, reverse=True) and len(set(odds)) == 5
w = run(W.generate_wild(party=[mon()]))
tier = W.rarity_of(25, run(W.get_species(w["species"])) or {})
assert w["hidden_odds"] == WILD_HIDDEN_ODDS[tier], (w["hidden_odds"], tier)
import pokebot.builder as B
from pokebot import api as _api
_api.POKEMON_CACHE["pikachu"]["hidden_abilities"] = ["Lightning Rod"]
_randint = B.random.randint
seen = []
B.random.randint = lambda a, b: (seen.append(b), _randint(a, b))[1]
run(B.build_pokemon("pikachu", 5)); run(B.build_pokemon("pikachu", 5, hidden_odds=10))
B.random.randint = _randint
_api.POKEMON_CACHE["pikachu"]["hidden_abilities"] = []
assert 50 in seen and 10 in seen, seen
print("hidden ability odds ok")

# ---- Illusion ----
z, other, foe = mon("zoroark"), mon("alakazam"), mon("hariyama")
f = new_field([z, other], foe); foe["side"] = "opp"
log = []; apply_on_entry_abilities(z, foe, log, f)
assert z["label"] == "Alakazam" and z["illusion"]["species"] == "alakazam", z["label"]
from pokebot.activity_scene import _mon
assert _mon(z, False, "en", False)["name"] == "Alakazam" and _mon(z, True, "en", False)["name"] == "Zoroark"
log = []; random.seed(1); use_attack(foe, z, tackle, log, f)
assert z["label"] == "Zoroark" and "Zoroark's illusion wore off!" in log, log
apply_on_entry_abilities(z, foe, [], f); assert z["label"] == "Alakazam"
on_switch_out(z); assert z["label"] == "Zoroark" and not z.get("illusion")
apply_on_entry_abilities(z, foe, [], f); z["current_hp"] = 0
log = []; announce_faints(log, z); assert log == ["Zoroark's illusion wore off!", "Zoroark fainted!"], log
print("illusion ok")

print("DOUBLES TESTS PASSED")
