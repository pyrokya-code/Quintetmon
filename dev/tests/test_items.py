"""The competitive held items the trainers' teams can carry (engine/more_items.py): end of turn, move order, power,
accuracy, critical hits, contact, hits taken and dealt, stat changes, trapping, weather, and the Berries."""
import asyncio, random
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.core import apply_on_entry_abilities, change_stages, inflict_status, is_grounded, is_trapped
from pokebot.engine.damage import calc_damage, effective_speed
from pokebot.engine.execution import use_attack
from pokebot.engine.restrictions import check_berry_trigger, crit_chance_for, hit_check
from pokebot.engine.status_moves import execute_move
from pokebot.engine import turn as T
from pokebot.movedata import make_move, spend_pp


def run(c): return asyncio.new_event_loop().run_until_complete(c)
def mon(name="pikachu", **kw): return run(build_pokemon(name, level=50, **kw))
def mv(slug, power=None, cls="physical", typ="Normal", **kw):
    return make_move(slug=slug, name=slug.replace("-", " ").title(), power=power, type=typ, **{"class": cls}, **kw)
def pair(item_a=None, item_d=None):
    a, d = mon(), mon("hariyama")
    a["held_item"], d["held_item"] = item_a, item_d
    d["side"] = "opp"
    return a, d, new_field([a], d)


tackle = mv("tackle", 40, makes_contact=True)

# ---- end of turn: Flame Orb, Toxic Orb, Sticky Barb ----
a, d, f = pair("flame-orb")
log = []; T._eot_items(a, d, log, f); assert a["status"] == "brn", log
a, d, f = pair("toxic-orb"); T._eot_items(a, d, [], f); assert a["status"] == "tox"
a, d, f = pair("sticky-barb"); hp = a["current_hp"]; T._eot_items(a, d, [], f); assert a["current_hp"] == hp - a["max_hp"] // 8
print("end of turn ok")

# ---- move order: Quick Claw, Custap Berry, Lagging Tail ----
a, d, f = pair("lagging-tail")
a["speed"], d["speed"] = 500, 10
assert T.decide_order(a, d, tackle, tackle, [], f) is False
a["held_item"], d["held_item"] = None, "custap-berry"; d["current_hp"] = d["max_hp"] // 5
log = []; assert T.decide_order(a, d, tackle, tackle, log, f) is False and d["held_item"] is None, log
d["held_item"] = "quick-claw"; random.seed(3)
firsts = sum(T.decide_order(a, d, tackle, tackle, [], f) is False for _ in range(400))
assert 40 < firsts < 130, firsts                                  # about 20%
print("order ok")

# ---- power and stats ----
random.seed(1); a, d, f = pair(); base = calc_damage(a, d, tackle, False, f)[0]
a["held_item"] = "muscle-band"; random.seed(1); assert calc_damage(a, d, tackle, False, f)[0] > base
a, d, f = pair(None, "iron-ball"); s0 = effective_speed(d, f)
d["held_item"] = None; assert effective_speed(d, f) == 2 * s0 or effective_speed(d, f) - 2 * s0 in (0, 1)
d["held_item"] = "iron-ball"; d["types"] = ["Flying"]; assert is_grounded(d)
quake = mv("earthquake", 100, typ="Ground")
assert calc_damage(a, d, quake, False, f)[0] > 0                    # an Iron Ball: Ground moves hit a Flying type
d["held_item"] = "ring-target"; d["types"] = ["Ghost"]
assert calc_damage(a, d, tackle, False, f)[0] > 0                   # Ring Target: no immunities
print("power and stats ok")

# ---- accuracy and critical hits ----
a, d, f = pair("wide-lens")
miss = mv("focus-blast", 120, "special", "Fighting", accuracy=70)
random.seed(5); hits = sum(hit_check(a, d, miss, f) for _ in range(2000))
a["held_item"] = None; random.seed(5); plain = sum(hit_check(a, d, miss, f) for _ in range(2000))
assert hits > plain
a["held_item"] = "scope-lens"; assert crit_chance_for(a, d, tackle) > 1 / 24
print("accuracy and crits ok")

# ---- contact: Protective Pads, Punching Glove ----
a, d, f = pair("protective-pads", "rocky-helmet"); hp = a["current_hp"]
random.seed(2); use_attack(a, d, tackle, [], f); assert a["current_hp"] == hp
a["held_item"] = None; random.seed(2); use_attack(a, d, tackle, [], f); assert a["current_hp"] < hp
print("contact ok")

# ---- hits: Kee Berry, Jaboca Berry, Focus Band, Shell Bell, Throat Spray, Loaded Dice, Blunder Policy ----
a, d, f = pair(None, "kee-berry"); random.seed(2); use_attack(a, d, tackle, [], f)
assert d["stat_stages"]["def"] == 1 and d["held_item"] is None
a, d, f = pair(None, "jaboca-berry"); hp = a["current_hp"]; random.seed(2); use_attack(a, d, tackle, [], f)
assert a["current_hp"] == hp - a["max_hp"] // 8
a, d, f = pair("shell-bell"); a["current_hp"] = 10; random.seed(2); use_attack(a, d, tackle, [], f); assert a["current_hp"] > 10
a, d, f = pair("throat-spray"); voice = mv("hyper-voice", 90, "special")
random.seed(2); use_attack(a, d, voice, [], f); assert a["stat_stages"]["spa"] == 1 and a["held_item"] is None
a, d, f = pair("loaded-dice"); bullet = mv("bullet-seed", 25, typ="Grass", min_hits=2, max_hits=5)
random.seed(7); log = []; use_attack(a, d, bullet, log, f)
assert any("Hit 4 times" in l or "Hit 5 times" in l for l in log), log
# one line per hit, each with its own damage (the scene plays each), the effects of a hit right after it
per_hit = [l for l in log if "Bullet Seed for" in l]
assert len(per_hit) in (4, 5) and all(l.endswith(f"(hit {i + 1})") or f"(hit {i + 1})" in l for i, l in enumerate(per_hit)), log
assert log.index(per_hit[-1]) < log.index(next(l for l in log if l.startswith("Hit ")))
a, d, f = pair(None, "rocky-helmet"); fury = mv("double-hit", 35, min_hits=2, max_hits=2, makes_contact=True)
random.seed(3); log = []; use_attack(a, d, fury, log, f)
first, second = (log.index(l) for l in log if "Double Hit for" in l)
assert any("Rocky Helmet" in l for l in log[first + 1:second]), log     # the helmet hurt it between the hits
a, d, f = pair("blunder-policy"); zap = mv("zap-cannon", 120, "special", "Electric", accuracy=1)
random.seed(1); use_attack(a, d, zap, [], f); assert a["stat_stages"]["spe"] == 2
a, d, f = pair(None, "focus-band"); d["current_hp"] = 1
big = mv("explosion-test", 250); hung = 0
for i in range(300):
    d["current_hp"], d["held_item"], d["faint_logged"] = 5, "focus-band", False
    random.seed(i); use_attack(a, d, big, [], f)
    hung += d["current_hp"] == 1
assert 10 < hung < 60, hung                                        # about 10%
print("hits ok")

# ---- stat changes: Clear Amulet, Mirror Herb, Eject Pack, Adrenaline Orb, Room Service ----
a, d, f = pair(None, "clear-amulet")
log = []; change_stages(a, d, [{"stat": "atk", "change": -1}], log, f)
assert d["stat_stages"]["atk"] == 0 and "Clear Amulet" in log[0], log
a, d, f = pair(None, "mirror-herb"); f["active"] = {"player": a, "opp": d}
change_stages(a, a, [{"stat": "atk", "change": 2}], [], f); assert d["stat_stages"]["atk"] == 2 and d["held_item"] is None
a, d, f = pair("eject-pack"); f["parties"]["player"].append(mon("gengar"))
change_stages(d, a, [{"stat": "def", "change": -1}], [], f); assert "pivot" in f["events"] and a["held_item"] is None
a, d, f = pair(None, "adrenaline-orb"); a["ability"] = "Intimidate"
apply_on_entry_abilities(a, d, [], f); assert d["stat_stages"]["spe"] == 1
a, d, f = pair("room-service"); f["active"] = {"player": a, "opp": d}
tr = mv("trick-room", None, "status", "Psychic", effect="field", target="user")
execute_move(d, a, tr, [], f); assert a["stat_stages"]["spe"] == -1
print("stat changes ok")

# ---- Covert Cloak, Ability Shield, trapping (Binding Band, Grip Claw, Shed Shell), Utility Umbrella ----
a, d, f = pair(None, "covert-cloak")
fang = mv("bite", 60, typ="Dark", flinch_chance=100)
random.seed(1); use_attack(a, d, fang, [], f); assert not d["flinched"]
a, d, f = pair(None, "ability-shield")
gastro = mv("gastro-acid", None, "status", "Poison", effect="gastro-acid", target="target")
log = []; execute_move(a, d, gastro, log, f); assert not d.get("gastro_acid") and any("Ability Shield" in l for l in log), log
a, d, f = pair("grip-claw"); wrap = mv("wrap", 15, is_trapping=True)
random.seed(1); use_attack(a, d, wrap, [], f); assert d["trapped_turns"] == 7
d["held_item"] = "shed-shell"; assert not is_trapped(d, a)
a["held_item"] = "binding-band"; d["held_item"] = None; hp = d["current_hp"]
T._eot_binding(d, a, [], f); assert d["current_hp"] == hp - d["max_hp"] // 6
a, d, f = pair(None, "utility-umbrella"); f["weather"] = "rain"; f["weather_turns"] = 5
surf = mv("surf", 90, "special", "Water")
random.seed(1); wet = calc_damage(a, d, surf, False, f)[0]
d["held_item"] = None; random.seed(1); assert calc_damage(a, d, surf, False, f)[0] > wet
print("other items ok")

# ---- Berries: pinch, flavour, status, Leppa ----
p = mon(); p["held_item"] = "salac-berry"; p["current_hp"] = p["max_hp"] // 5
check_berry_trigger(p, []); assert p["stat_stages"]["spe"] == 1 and p["held_item"] is None
p = mon(); p["held_item"], p["nature"] = "figy-berry", "Modest"; p["current_hp"] = p["max_hp"] // 5
check_berry_trigger(p, []); assert p["current_hp"] > p["max_hp"] // 5 and p["confused"]
p = mon(); p["held_item"] = "lansat-berry"; p["current_hp"] = 1; check_berry_trigger(p, []); assert p["lansat"]
p = mon(); p["held_item"] = "cheri-berry"; inflict_status(p, "par", []); assert p["status"] is None and p["held_item"] is None
p = mon(); p["held_item"] = "persim-berry"; inflict_status(p, "conf", []); assert not p["confused"]
p = mon(); p["held_item"] = "leppa-berry"; m = p["moves"][0]; p["pp"][m["slug"]] = 1
spend_pp(p, m); assert p["pp"][m["slug"]] == 10 and p["held_item"] is None
print("berries ok")

# Moongeist Beam / Sunsteel Strike / Photon Geyser ignore the target's ability (MOVE_FIXES, also on cached moves)
from pokebot.api import _with_fixes
assert _with_fixes("moongeist-beam", {"slug": "moongeist-beam"})["ignores_abilities"]
print("ITEM TESTS PASSED")

# ---- the raid screen: a multi-hit move's state after every hit (TrackLog), Twin Magnum-like drops one at a time ----
from pokebot.raid_combat import TrackLog
a, d, f = pair()
class Combat:
    def state_now(self): return ({"a": [a["current_hp"]], "d": [d["current_hp"]]}, {"d": dict(d["stat_stages"])})
log = TrackLog(Combat())
twin = mv("twin-hit", 40, min_hits=2, max_hits=2, crit_drop=[{"stat": "spd", "change": -1}])
random.seed(4); use_attack(a, d, twin, log, f)
hits = [i for i, l in enumerate(log) if "Twin Hit for" in l]
assert len(hits) == 2 and [s[0] for s in log.steps][:2] == hits, (list(log), log.steps)   # HP moves on each hit line
assert log.steps[0][1]["d"][0] > log.steps[1][1]["d"][0]
print("RAID TRACKLOG OK")

# ---- (custom) Born to Rule's Royal Winds can't be replaced, not even by a primal weather ----
from pokebot.engine.core import set_weather
from pokebot.i18n import tr
f = new_field([mon()], mon("hariyama"))
assert set_weather(f, "royal", [], "royal winds", turns=999, primal="royal")
log = []
assert not set_weather(f, "sun", log, "Desolate Land!", turns=999, primal="sun")         # Primal Groudon comes in
assert f["weather"] == "royal" and f["primal"] == "royal" and log == ["The royal winds can't be replaced!"]
assert not set_weather(f, "rain", [], "rain", turns=5)                                    # ordinary weather: no either
assert f["weather"] == "royal"
f2 = new_field([mon()], mon("hariyama"))                                                  # the games' rule still holds
set_weather(f2, "wind", [], "Delta Stream", turns=999, primal="wind")                     # for the real primal weathers
assert set_weather(f2, "sun", [], "Desolate Land", turns=999, primal="sun") and f2["weather"] == "sun"
assert set_weather(f2, "royal", [], "royal", turns=999, primal="royal") and f2["weather"] == "royal"   # and it takes over
assert tr("The royal winds can't be replaced!", "es") == "¡Los vientos reales no se pueden reemplazar!"
print("ROYAL WINDS OK")
