"""The night audit against Pokemon Showdown's Gen 9 data: move flags (contact, sound, wind...) and the moves PokeAPI
gets wrong (movedata.MOVE_FIXES); Heal Block (no healing moves, Rest included; Psychic Noise's 2 turns), Throat Chop;
abilities that were missing: Unnerve / As One, Harvest, Cud Chew, Opportunist, Soul-Heart, Battle Bond, Illuminate,
Mimicry, Power Construct, Zero to Hero; Telepathy between raid teammates."""
import asyncio, random
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot.api import is_contact_move, parse_move
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.core import announce_faints, change_stages, check_forms, on_ko, on_switch_out, apply_on_entry_abilities
from pokebot.engine.execution import use_attack
from pokebot.engine.restrictions import check_berry_trigger, usable_moves, move_blocker
from pokebot.engine.status_moves import execute_move
from pokebot.engine import turn as T
from pokebot.movedata import SOUND_MOVES, WIND_MOVES, PUNCHING_MOVES, BULLET_MOVES, SLICING_MOVES, make_move

def run(c): return asyncio.new_event_loop().run_until_complete(c)
def mon(name="pikachu", **kw):
    p = run(build_pokemon(name, level=50, **kw)); return p

# ---- move flags from Showdown; the moves PokeAPI gets wrong ----
assert "heal-bell" in SOUND_MOVES and "tailwind" in WIND_MOVES and "whirlwind" in WIND_MOVES and "razor-wind" not in WIND_MOVES
assert "dizzy-punch" in PUNCHING_MOVES and "rock-blast" in BULLET_MOVES and "aerial-ace" in SLICING_MOVES
assert not is_contact_move("fusion-bolt", "physical") and is_contact_move("triple-dive", "physical")
assert not is_contact_move("glacial-lance", "physical") and is_contact_move("tackle", "physical")
def raw(name, cls="physical", power=80):
    return {"name": name, "damage_class": {"name": cls}, "power": power, "accuracy": 100, "priority": 0, "pp": 10,
            "type": {"name": "normal"}, "target": {"name": "selected-pokemon"}, "effect_chance": None,
            "meta": {"category": {"name": "damage"}}, "stat_changes": []}
assert parse_move(raw("wave-crash"))["drain"] == -33
assert parse_move(raw("twin-beam", "special"))["max_hits"] == 2 and parse_move(raw("triple-dive"))["max_hits"] == 3
m = parse_move(raw("triple-arrows"))
assert m["flinch_chance"] == 30 and m["crit_rate"] == 1 and m["stat_changes"] == [{"stat": "def", "change": -1}]
assert parse_move(raw("barb-barrage"))["status_effect"] == "psn" and parse_move(raw("bitter-blade"))["drain"] == 50
print("moves ok")

# ---- Heal Block: no healing moves (Rest too); Psychic Noise 2 turns; Throat Chop: no sound moves ----
a, d = mon(), mon("hariyama"); f = new_field([a], d)
recover = make_move(slug="recover", name="Recover", **{"class": "status"}, power=None, effect="heal", arg=0.5, target="user")
rest = make_move(slug="rest", name="Rest", **{"class": "status"}, power=None, effect="rest", target="user")
a["moves"] = [recover, rest, make_move(slug="tackle", name="Tackle", power=40)]
a["heal_block"], a["current_hp"] = 3, 10
assert [m["slug"] for m in usable_moves(a)] == ["tackle"]
log = []; execute_move(a, d, rest, log, f)
assert a["current_hp"] == 10 and a["status"] is None, log
assert move_blocker(a, recover) == "heal_blocked"
noise = make_move(slug="psychic-noise", name="Psychic Noise", power=75, type="Psychic", **{"class": "special"})
a["heal_block"] = 0; d["heal_block"] = 0
random.seed(1); use_attack(a, d, noise, [], f)
assert d["heal_block"] == 2
d["heal_block"] = 1                                                    # a turn already gone: the next hit sets it back to 2
log = []; random.seed(1); use_attack(a, d, noise, log, f)
assert d["heal_block"] == 2 and not any("prevented from healing" in l for l in log), log
d["heal_block"] = 5                                                    # the Heal Block move's 5 turns aren't cut short
random.seed(1); use_attack(a, d, noise, [], f)
assert d["heal_block"] == 5
d["heal_block"] = 2; d["current_hp"] = d["max_hp"]                    # (the extra Noise hits above: back to full)
chop = make_move(slug="throat-chop", name="Throat Chop", power=80, type="Dark")
random.seed(1); use_attack(a, d, chop, [], f)
assert d["throat_chop"] == 2 and move_blocker(d, make_move(slug="hyper-voice", name="Hyper Voice", power=90)) == "throat_chopped"
for _ in range(2): T._eot_timers(d, a, [], f)
assert d["heal_block"] == 0 and d["throat_chop"] == 0
print("heal block ok")

# ---- Unnerve: no Berries; Harvest; Cud Chew ----
a, d = mon(), mon("hariyama"); f = new_field([a], d)
d["ability"] = "Unnerve"; a["held_item"] = "sitrus-berry"; a["current_hp"] = a["max_hp"] // 3
T.begin_turn(a, d, f)
log = []; check_berry_trigger(a, log)
assert a["held_item"] == "sitrus-berry" and a["unnerved"], log
d["ability"] = "Guts"; T.begin_turn(a, d, f)
check_berry_trigger(a, log); assert a["held_item"] is None and a["consumed_item"] == "sitrus-berry"
a["ability"] = "Harvest"; f["weather"] = "sun"; f["weather_turns"] = 5
hp = a["current_hp"]; log = []
T._eot_abilities(a, d, log, f)
assert any("harvested" in l for l in log), log
c = mon(); c["ability"] = "Cud Chew"; c["held_item"] = "sitrus-berry"; c["current_hp"] = c["max_hp"] // 3
check_berry_trigger(c, [])
hp = c["current_hp"]; log = []
T._eot_abilities(c, d, log, f); assert c["current_hp"] == hp                # the turn it ate it
T._eot_abilities(c, d, log, f); assert c["current_hp"] > hp and any("chewed" in l for l in log), log
print("berries ok")

# ---- Opportunist, Soul-Heart, Battle Bond, Illuminate, Mimicry ----
a, d = mon(), mon("hariyama"); d["side"] = "opp"; f = new_field([a], d); f["active"] = {"player": a, "opp": d}
d["ability"] = "Opportunist"; log = []
change_stages(a, a, [{"stat": "atk", "change": 2}], log, f)
assert d["stat_stages"]["atk"] == 2 and a["stat_stages"]["atk"] == 2, log
a2, d2 = mon(), mon("hariyama"); d2["ability"] = "Soul-Heart"; a2["current_hp"] = 0
announce_faints([], a2, d2); assert d2["stat_stages"]["spa"] == 1
g = mon(); g["ability"] = "Battle Bond"; foe = mon("hariyama"); foe["current_hp"] = 0
on_ko(g, foe, [], new_field([g], foe)); on_ko(g, foe, [], new_field([g], foe))
assert (g["stat_stages"]["atk"], g["stat_stages"]["spa"], g["stat_stages"]["spe"]) == (1, 1, 1)              # once
i = mon(); i["ability"] = "Illuminate"; src = mon("hariyama"); log = []
change_stages(src, i, [{"stat": "acc", "change": -1}], log, new_field([i], src))
assert i["stat_stages"]["acc"] == 0, log
mm = mon(); mm["ability"] = "Mimicry"; f = new_field([mm], d); f["terrain"] = "psychic"
T.begin_turn(mm, d, f); assert mm["types"] == ["Psychic"]
f["terrain"] = None; T.begin_turn(mm, d, f); assert mm["types"] == ["Electric"]
print("abilities ok")

# ---- Power Construct, Zero to Hero (forms) ----
z = mon(); z["ability"] = "Power Construct"
big = dict(z["forms"]["base"]); big["stats"] = dict(big["stats"], hp=big["stats"]["hp"] + 100); big["name"] = "zygarde-complete"
z["forms"]["complete"] = big
z["current_hp"] = z["max_hp"] // 2; old_max, old_hp = z["max_hp"], z["current_hp"]; log = []
check_forms(z, new_field([z], d), log)
assert z["form"] == "complete" and z["current_hp"] == old_hp + (z["max_hp"] - old_max) and "Complete Forme" in log[-1], log
pal = mon(); pal["ability"] = "Zero to Hero"; pal["forms"]["hero"] = dict(pal["forms"]["base"], name="palafin-hero")
log = []; apply_on_entry_abilities(pal, d, log, new_field([pal], d)); assert pal.get("form", "base") == "base"
on_switch_out(pal)
log = []; apply_on_entry_abilities(pal, d, log, new_field([pal], d))
assert pal["form"] == "hero" and any("heroic" in l for l in log), log
print("forms ok")
# ---- items: Assault Vest's +50% Sp. Def; Life Orb x1.3 on the final damage ----
from pokebot.engine.damage import calc_damage
atk, dfn = mon(), mon("hariyama"); fd = new_field([atk], dfn)
tb = make_move(slug="thunderbolt", name="Thunderbolt", power=90, type="Electric", **{"class": "special"})
random.seed(3); base = calc_damage(atk, dfn, tb, False, fd)[0]
dfn["held_item"] = "assault-vest"
random.seed(3); av = calc_damage(atk, dfn, tb, False, fd)[0]
assert av < base * 0.75, (av, base)
dfn["held_item"] = None; atk["held_item"] = "life-orb"
random.seed(3); lo = calc_damage(atk, dfn, tb, False, fd)[0]
assert abs(lo - base * 1.3) <= 2, (lo, base)
print("items ok")
# ---- item moves: Knock Off (x1.5, removes), Thief / Covet (steal), Incinerate (Berries), Bug Bite / Pluck (eat) ----
ko = make_move(slug="knock-off", name="Knock Off", power=65, type="Dark")
atk, dfn = mon(), mon("hariyama"); fd = new_field([atk], dfn)
random.seed(4); plain = calc_damage(atk, dfn, ko, False, fd)[0]
dfn["held_item"] = "leftovers"
random.seed(4); boosted = calc_damage(atk, dfn, ko, False, fd)[0]
assert abs(boosted - plain * 1.5) <= 2, (boosted, plain)
dfn["current_hp"] = dfn["max_hp"] = 999; log = []
random.seed(4); use_attack(atk, dfn, ko, log, fd)
assert dfn["held_item"] is None and any("knocked off Hariyama's Leftovers" in l for l in log), log
dfn["held_item"] = "garchompite"; dfn["ability"] = "Guts"
random.seed(4); use_attack(atk, dfn, ko, [], fd); assert dfn["held_item"] is None     # another species' Mega Stone: off
dfn["held_item"], species = "garchompite", dfn["species"]; dfn["species"] = "garchomp"
random.seed(4); use_attack(atk, dfn, ko, [], fd); assert dfn["held_item"] == "garchompite"        # its own: stays
dfn["species"] = species
dfn["held_item"], dfn["ability"] = "leftovers", "Sticky Hold"
random.seed(4); use_attack(atk, dfn, ko, [], fd); assert dfn["held_item"] == "leftovers"          # Sticky Hold
dfn["ability"] = "Guts"
thief = make_move(slug="thief", name="Thief", power=60, type="Dark")
random.seed(4); use_attack(atk, dfn, thief, [], fd); assert atk["held_item"] == "leftovers" and dfn["held_item"] is None
dfn["held_item"] = "sitrus-berry"
inc = make_move(slug="incinerate", name="Incinerate", power=60, type="Fire", **{"class": "special"})
random.seed(4); use_attack(atk, dfn, inc, [], fd); assert dfn["held_item"] is None
dfn["held_item"] = "sitrus-berry"; atk["held_item"] = None; atk["current_hp"] = atk["max_hp"] // 2; before = atk["current_hp"]
bb = make_move(slug="bug-bite", name="Bug Bite", power=60, type="Bug")
log = []; random.seed(4); use_attack(atk, dfn, bb, log, fd)
assert dfn["held_item"] is None and atk["current_hp"] > before and any("stole and ate" in l for l in log), log
print("item moves ok")

# ---- what shows itself: Frisk shows the item, announced abilities, Skill Swap names both abilities ----
fr, foe = mon(), mon("hariyama"); fr["ability"] = "Frisk"; foe["held_item"] = "leftovers"
apply_on_entry_abilities(fr, foe, [], new_field([fr], foe))
assert foe["item_revealed"] == "leftovers" and fr["ability_revealed"]
pr = mon(); pr["ability"] = "Pressure"; apply_on_entry_abilities(pr, foe, [], new_field([pr], foe)); assert pr["ability_revealed"]
from pokebot.engine.extra_moves import EXTRA_HANDLERS as H
x, y = mon(), mon("hariyama"); x["ability"], y["ability"] = "Static", "Guts"; log = []
H["skill-swap"](x, y, {"name": "Skill Swap", "slug": "skill-swap"}, log, new_field([x], y))
assert x["ability_revealed"] and y["ability_revealed"] and "Pikachu acquired Guts!" in log, log
print("reveals ok")
# ---- raids: the boss's Growl-like moves and its Intimidate reach the whole team ----
from pokebot.raid_combat import RaidCombat, Seat
class G:
    pool_max, shield, charges, tera_used, cheers, raid = 5000, False, {}, set(), {}, {"stars": 1}
team = [mon(n) for n in ("hariyama", "pikachu", "alakazam")]
boss = mon("gengar"); boss["ability"] = "Intimidate"
c = RaidCombat(G(), boss, [Seat(f"a{i}", m, f"T{i}", i + 1) for i, m in enumerate(team)])
c.open()
assert all(m["stat_stages"]["atk"] == -1 for m in team), [m["stat_stages"]["atk"] for m in team]
growl = make_move(slug="growl", name="Growl", **{"class": "status"}, power=None, pk_target="all-opponents",
                  effect="stats", stat_changes=[{"stat": "atk", "change": -1}], stat_target="target", target="target")
log = []; c.do_boss({"move": growl, "target": "a0"}, log)
assert all(m["stat_stages"]["atk"] == -2 for m in team), ([m["stat_stages"]["atk"] for m in team], log)
print("raid spread ok")
# Geomancy charges a turn first (Power Herb skips it), also for moves read from the cache before the fix
from pokebot.movedata import TWO_TURN_MOVES, MOVE_FIXES
assert "geomancy" in TWO_TURN_MOVES and MOVE_FIXES["geomancy"]["two_turn"]
# Last Resort: it fails until every other move has been used since it came in
_lr = make_move(slug="last-resort", name="Last Resort", power=140, type="Normal")
_tk = make_move(slug="tackle", name="Tackle", power=40, type="Normal")
x, y = mon(), mon("hariyama"); x["moves"], x["pp"] = [_tk, _lr], {"tackle": 30, "last-resort": 5}; fx = new_field([x], y)
log = []; execute_move(x, y, _lr, log, fx); assert "But it failed!" in log[0], log
execute_move(x, y, _tk, [], fx); log = []; execute_move(x, y, _lr, log, fx); assert "for" in log[0] and "DMG" in log[0], log
# ---- Protect / Substitute / Magic Bounce follow Showdown's move flags ----
from pokebot.movedata import PROTECT_IGNORERS, PROTECTED_SWAPS, BYPASS_SUB, REFLECTABLE, MOVE_FIXES
from pokebot.engine.status_moves import is_reflectable
st = lambda slug, eff, arg=None, target="target", **kw: make_move(slug=slug, name=slug.title(), power=None,
                                                                **{"class": "status"}, effect=eff, arg=arg, target=target, **kw)
assert {"roar", "mean-look", "curse", "hyper-drill"} <= PROTECT_IGNORERS and "spider-web" not in PROTECT_IGNORERS
x, y = mon(), mon("hariyama"); fx = new_field([x], y)
y["protected"] = "protect"
log = []; execute_move(x, y, st("mean-look", "block"), log, fx)
assert y["no_escape"] and not any("protected itself" in l for l in log), log          # Mean Look goes through Protect
y["no_escape"] = False
log = []; execute_move(x, y, st("guard-split", "guard-split", target="user"), log, fx)
assert any("protected itself from" in l for l in log), log                            # Guard Split doesn't
y["protected"] = "kings-shield"                                                       # King's Shield: attacks only
log = []; random.seed(2); execute_move(x, y, st("thunder-wave", "ailment", "par", type="Electric"), log, fx)
assert y["status"] == "par", log
y["status"], y["protected"] = None, None
y["substitute"] = 30                                                                  # a Substitute takes no status move
for move in (st("gastro-acid", "gastro-acid"), st("soak", "soak"), st("heal-pulse", "heal-target", 0.5)):
    log = []; execute_move(x, y, move, log, fx)
    assert log == [f"{x['label']} used {move['name']}... But it failed!"], log
log = []; execute_move(x, y, st("taunt", "volatile", "taunt"), log, fx)                # ...but Taunt goes through
assert y["taunt"] > 0, log
assert "taunt" in BYPASS_SUB and "gastro-acid" not in BYPASS_SUB
assert is_reflectable(st("roar", "force-switch")) and is_reflectable(st("soak", "soak")) and "defog" in REFLECTABLE
assert not is_reflectable(make_move(slug="teeter-dance", effect="ailment", arg="conf", target="target", **{"class": "status"}))
assert MOVE_FIXES["rototiller"]["effect"] == "rototiller"
print("move flags ok")
# Liquid Ooze isn't "breakable": Mold Breaker drains still hurt; Strength Sap is oozed too
from pokebot.engine.status_moves import STATUS_HANDLERS
x, y = mon(ability="mold-breaker"), mon("hariyama", ability="liquid-ooze"); fx = new_field([x], y)
x["current_hp"] = 50
drain = make_move(slug="drain-punch", name="Drain Punch", power=75, type="Fighting", drain=50)
log = []; random.seed(1); use_attack(x, y, drain, log, fx)
assert x["current_hp"] < 50 and any("liquid ooze" in l for l in log), log
x["current_hp"] = 50
log = []; STATUS_HANDLERS["strength-sap"](x, y, st("strength-sap", "strength-sap"), log, fx)
assert x["current_hp"] < 50 and any("liquid ooze" in l for l in log), log
# Mold Breaker ignores Suction Cups (Roar) and Sticky Hold (Corrosive Gas)
from pokebot.engine.core import force_out
y["ability"], y["side"] = "suction-cups", "opp"; fz = new_field([x], y); fz["trainer"] = True; fz["parties"]["opp"] = [y, mon("hariyama")]
assert not force_out(y, [], fz) and force_out(y, [], fz, x)
print("breakable abilities ok")
# a plate / memory / Rusted Sword is stuck only on its own Pokemon (Showdown's onTakeItem); Z-Crystals always
from pokebot.engine.status_moves import _locked_item
holder = mon("hariyama", held_item="rusted-sword"); other = mon()
assert not _locked_item(holder, other)
assert _locked_item(dict(holder, species="zacian"), other) and _locked_item(holder, dict(other, species="zacian"))
assert _locked_item(dict(holder, held_item="firium-z"), other) and _locked_item(dict(holder, held_item="iron-plate"), other)
print("locked items ok")
# Lash Out doubles / Burning Jealousy burns / Alluring Voice confuses only after a stat change this turn
from pokebot.engine.core import change_stages, stats_changed_this_turn, try_inflict_status
from pokebot.engine.damage import dynamic_power
from pokebot.movedata import MOVE_FIXES as MF
x, y = mon(), mon("hariyama"); fz = new_field([x], y); fz["turn_id"] = 4
lash = make_move(slug="lash-out", name="Lash Out", power=75, type="Dark")
assert dynamic_power(lash, x, y, fz) == 75
change_stages(y, x, [{"stat": "atk", "change": -1}], [], fz)
assert stats_changed_this_turn(x, fz, raised=False) and dynamic_power(lash, x, y, fz) == 150
fz["turn_id"] = 5
assert dynamic_power(lash, x, y, fz) == 75                                       # next turn: back to normal
bj = make_move(slug="burning-jealousy", name="Burning Jealousy", power=70, type="Fire", status_effect="brn", effect_chance=100)
try_inflict_status(x, y, bj, [], fz); assert not y.get("status")
change_stages(y, y, [{"stat": "atk", "change": 1}], [], fz); try_inflict_status(x, y, bj, [], fz); assert y.get("status") == "brn"
assert MF["axe-kick"]["status_effect"] == "conf" and MF["alluring-voice"]["effect_chance"] == 100
print("this-turn stat changes ok")
# Stomping Tantrum / Temper Flare double after the user's move failed last turn; Axe Kick / Supercell Slam crash
from pokebot.engine.status_moves import execute_move
from pokebot.movedata import CRASH_MOVES
x, y = mon(), mon("hariyama"); fz = new_field([x], y); fz["turn_id"] = 7
log = []; execute_move(x, y, make_move(slug="dream-eater", name="Dream Eater", power=100, type="Psychic"), log, fz)
assert x["failed_turn"] == 7, log
st_ = make_move(slug="stomping-tantrum", name="Stomping Tantrum", power=75, type="Ground")
fz["turn_id"] = 8; assert dynamic_power(st_, x, y, fz) == 150
fz["turn_id"] = 9; assert dynamic_power(st_, x, y, fz) == 75
assert {"axe-kick", "supercell-slam"} <= CRASH_MOVES
print("failed-move moves ok")
# Clear Smog / Fell Stinger / Ice Spinner / Steel Roller / Comeuppance / Dragon Energy / Aura Wheel
x, y = mon(), mon("hariyama"); fz = new_field([x], y); y["stat_stages"]["atk"] = 2
log = []; random.seed(2); use_attack(x, y, make_move(slug="clear-smog", name="Clear Smog", power=50, type="Poison"), log, fz)
assert y["stat_stages"]["atk"] == 0 and any("stat changes were removed" in l for l in log), log
fz["terrain"], fz["terrain_turns"] = "psychic", 4
log = []; use_attack(x, y, make_move(slug="ice-spinner", name="Ice Spinner", power=80, type="Ice"), log, fz)
assert fz["terrain"] is None and "The psychic terrain faded." in log, log
log = []; execute_move(x, y, make_move(slug="steel-roller", name="Steel Roller", power=130, type="Steel"), log, fz)
assert log[-1].endswith("But it failed!"), log
y["current_hp"] = 1
log = []; use_attack(x, y, make_move(slug="fell-stinger", name="Fell Stinger", power=50, type="Bug"), log, fz)
assert x["stat_stages"]["atk"] == 3, log
x["current_hp"] = x["max_hp"] // 2
assert dynamic_power(make_move(slug="dragon-energy", power=150, type="Dragon"), x, y, fz) == 75
assert MF["comeuppance"]["counter"] == "both"
log = []; execute_move(x, mon("hariyama"), make_move(slug="aura-wheel", name="Aura Wheel", power=110, type="Electric"), log, fz)
assert "can't use the move" in log[-1], log
print("special moves ok")
# a terrain Seed works when its terrain starts mid-battle too, not only on entry
from pokebot.engine.core import set_terrain
from pokebot.activity_scene import USED
x, y = mon(), mon("hariyama", held_item="psychic-seed"); fz = new_field([x], y)
log = []; set_terrain(fz, "psychic", log, "The battlefield got weird!")
assert y["stat_stages"]["spd"] == 1 and y["held_item"] is None and f"{y['label']} used its Psychic Seed!" in log, log
assert not USED.search(log[1]) and USED.search("Pikachu used Thunderbolt!")      # an item line is no move
print("terrain seeds ok")
# Syrup Bomb: -1 Speed at the end of 3 turns; Blood Moon can't be used twice in a row
from pokebot.engine.restrictions import move_blocker
from pokebot.engine.turn import _eot_syrup_bomb
x, y = mon(), mon("hariyama"); fz = new_field([x], y)
log = []; random.seed(1); use_attack(x, y, make_move(slug="syrup-bomb", name="Syrup Bomb", power=60, type="Grass"), log, fz)
assert y["syrup_bomb"] == 3 and y["stat_stages"]["spe"] == 0, log
for _ in range(4):
    _eot_syrup_bomb(y, x, log, fz)
assert y["stat_stages"]["spe"] == -3, log
x["last_move"] = "blood-moon"
assert move_blocker(x, make_move(slug="blood-moon", name="Blood Moon", power=140, type="Normal"))
print("syrup bomb / blood moon ok")
# Toxic Thread poisons, Tar Shot makes Fire hit x2, Venom Drench needs a poisoned target (PokeAPI files them as Swagger)
from pokebot.engine.extra_moves import EXTRA_HANDLERS as XH
from pokebot.engine.damage import type_immune, _base_type_mult
x, y = mon(), mon("hariyama"); fz = new_field([x], y)
assert MF["toxic-thread"]["effect"] == "toxic-thread" and MF["tar-shot"]["effect"] == "tar-shot"
log = []; XH["toxic-thread"](x, y, st("toxic-thread", "toxic-thread"), log, fz)
assert y["status"] == "psn" and y["stat_stages"]["spe"] == -1 and not y["confused"], log
fire = make_move(slug="flamethrower", name="Flamethrower", power=90, type="Fire")
m0 = _base_type_mult(x, y, fire, "Fire", "", fz)[1]
log = []; XH["tar-shot"](x, y, st("tar-shot", "tar-shot"), log, fz)
assert y["tar_shot"] and _base_type_mult(x, y, fire, "Fire", "", fz)[1] == 2 * m0 and not y["confused"], log
z = mon("hariyama"); assert not XH["venom-drench"](x, z, st("venom-drench", "venom-drench"), [], fz)
z["status"] = "psn"; assert XH["venom-drench"](x, z, st("venom-drench", "venom-drench"), [], fz) and z["stat_stages"]["spa"] == -1
print("swagger-filed moves ok")
# Charge powers the next Electric move, Clangorous Soul costs 1/3 HP, No Retreat traps once, Growth x2 in sun,
# Stuff Cheeks eats the Berry (fails without one)
from pokebot.engine.status_moves import _h_stats
from pokebot.engine.core import is_trapped
def sm(slug, changes):
    return make_move(slug=slug, name=slug, effect="stats", target="user", stat_changes=[{"stat": a, "change": b} for a, b in changes], **{"class": "status"})
x, y = mon(), mon("hariyama"); fz = new_field([x], y)
_h_stats(x, y, sm("charge", [("spd", 1)]), [], fz); assert x["charged"]
hp = x["current_hp"]; assert _h_stats(x, y, sm("clangorous-soul", [("atk", 1)]), [], fz) and x["current_hp"] == hp - x["max_hp"] // 3
x["current_hp"] = 5; assert not _h_stats(x, y, sm("clangorous-soul", [("atk", 1)]), [], fz)
assert _h_stats(x, y, sm("no-retreat", [("atk", 1)]), [], fz) and is_trapped(x) and not _h_stats(x, y, sm("no-retreat", [("atk", 1)]), [], fz)
fz["weather"] = "sun"; z = mon(); _h_stats(z, y, sm("growth", [("atk", 1), ("spa", 1)]), [], fz); assert z["stat_stages"]["atk"] == 2
z = mon(); assert not _h_stats(z, y, sm("stuff-cheeks", [("def", 2)]), [], fz)
z["held_item"] = "sitrus-berry"; assert _h_stats(z, y, sm("stuff-cheeks", [("def", 2)]), [], fz) and z["held_item"] is None and z["stat_stages"]["def"] == 2
print("special stat moves ok")
# grounding: Gravity / Smack Down / Thousand Arrows let Ground moves hit Flying types and Levitate; trapping attacks;
# Sparkling Aria / Smelling Salts cures; Fling's orbs; Burn Up needs a Fire type
from pokebot.engine.core import set_gravity, avoids_move
from pokebot.engine.execution import _after_hit_rules
eq = make_move(slug="earthquake", name="Earthquake", power=100, type="Ground")
x, y = mon(), mon("hariyama"); y["types"] = ["Fighting", "Flying"]; fz = new_field([x], y)
assert type_immune(x, y, eq, fz)
y["smacked_down"] = True; assert not type_immune(x, y, eq, fz) and _base_type_mult(x, y, eq, "Ground", "", fz)[1] == 1
y["smacked_down"] = False; y["ability"] = "levitate"; assert avoids_move(x, y, eq, fz)
set_gravity(fz, True); assert not avoids_move(x, y, eq, fz) and not type_immune(x, y, eq, fz)
fl = mon("hariyama"); fl["types"] = ["Flying"]
assert not type_immune(x, fl, make_move(slug="thousand-arrows", name="Thousand Arrows", power=90, type="Ground"), fz)
x, y = mon(), mon("hariyama"); fz = new_field([x], y)
y["types"] = ["Flying"]; log = []; _after_hit_rules(x, y, make_move(slug="smack-down"), log, fz, False); assert y["smacked_down"], log
log = []; _after_hit_rules(x, y, make_move(slug="jaw-lock"), log, fz, False); assert x["no_escape"] and y["no_escape"], log
z = mon("hariyama"); z["status"] = "brn"; _after_hit_rules(x, z, make_move(slug="sparkling-aria"), [], fz, False); assert z["status"] is None
z = mon("hariyama"); z["status"] = "par"; _after_hit_rules(x, z, make_move(slug="smelling-salts"), [], fz, False); assert z["status"] is None
z = mon("hariyama"); x["consumed_item"] = "flame-orb"; _after_hit_rules(x, z, make_move(slug="fling"), [], fz, False); assert z["status"] == "brn"
log = []; execute_move(mon(), mon("hariyama"), make_move(slug="burn-up", name="Burn Up", power=130, type="Fire"), log, fz)
assert log[-1].endswith("But it failed!"), log
print("grounding / trapping / cures ok")
# terrain / weather powers are part of dynamic_power, so the move buttons show them too
fz = new_field([x], y); fz["terrain"] = "psychic"
assert dynamic_power(make_move(slug="expanding-force", power=80, type="Psychic"), mon(), y, fz) == 120
fz["terrain"] = "electric"; assert dynamic_power(make_move(slug="psyblade", power=80, type="Psychic"), mon(), y, fz) == 120
fz["terrain"], fz["weather"] = None, "rain"; assert dynamic_power(make_move(slug="solar-beam", power=120, type="Grass"), mon(), y, fz) == 60
print("field powers ok")
print("AUDIT TESTS PASSED")
