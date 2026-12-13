"""Terastallization: Tera Type data, engine maths faithful to the games, the once-per-battle / Mega Stone rules, the
buttons in wild and trainer battles, restarts, the HUD badge and Tera Shards."""
import asyncio, json, random
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import api
from pokebot.bot import bot
from pokebot.builder import build_pokemon, pokemon_from_row, OWNED_COLS
from pokebot.engine.ai import new_field
from pokebot.engine.core import can_tera, change_form, move_type_for, reset_volatile, terastallize
from pokebot.engine.damage import calc_damage
from pokebot.gamedata import MEGA_STONES
from pokebot.movedata import make_move
from pokebot.rendering import battle_tags

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

api.MOVE_CACHE["water-gun"] = make_move(slug="water-gun", name="Water Gun", power=40, type="Water", **{"class": "special"})
api.MOVE_CACHE["hydro-pump"] = make_move(slug="hydro-pump", name="Hydro Pump", power=60, type="Water", **{"class": "special"})
api.MOVE_CACHE["tera-blast"] = make_move(slug="tera-blast", name="Tera Blast", power=80, type="Normal", **{"class": "special"})
api.MOVE_CACHE["earthquake"] = make_move(slug="earthquake", name="Earthquake", power=100, type="Ground", **{"class": "physical"})


def mon(name="pikachu", **kw):
    if name == "pikachu":
        kw.setdefault("moves", ["thunderbolt", "tackle"])
    p = run(build_pokemon(name, level=50, nature="Hardy", **kw)); p["current_hp"] = p["max_hp"] = 9999; return p


def damage(att, dfn, slug, seed=7):
    random.seed(seed)
    return calc_damage(att, dfn, api.MOVE_CACHE[slug], field=new_field([att], dfn))

# ---- Tera Type: one of the species' own types, kept when given ----
assert mon()["tera_type"] == "Electric"
assert {run(build_pokemon("gengar", level=5))["tera_type"] for _ in range(30)} == {"Ghost", "Poison"}
assert mon(tera_type="Water")["tera_type"] == "Water"
print("tera type ok")

# ---- the rules: once, not with a Mega Stone, not after Mega Evolving ----
p = mon()
stone = sorted(MEGA_STONES)[0]
p["held_item"] = stone; assert not can_tera(p)
p["held_item"] = None; p["mega_done"] = True; assert not can_tera(p)
p["mega_done"] = False; assert can_tera(p)
log = []
assert terastallize(p, log) and log == ["Pikachu terastallized into the Electric type!"]
assert not terastallize(p, []) and p["types"] == ["Electric"]
print("rules ok")

# ---- STAB: Tera Type = original type -> 2x; original types keep 1.5x; Adaptability 2.25x / 2x ----
foe = mon("hariyama", ability="Guts")
same = mon(); terastallize(same, [])
assert damage(same, foe, "thunderbolt")[2] == 2.0
water = mon(tera_type="Water"); terastallize(water, [])
assert damage(water, foe, "thunderbolt")[2] == 1.5 and damage(water, foe, "water-gun")[2] == 1.5
plain = mon()
assert damage(plain, foe, "thunderbolt")[2] == 1.5 and damage(plain, foe, "water-gun")[2] == 1.0
adapt = mon(ability="Adaptability"); terastallize(adapt, [])
assert damage(adapt, foe, "thunderbolt")[2] == 2.25
adapt_w = mon(ability="Adaptability", tera_type="Water"); terastallize(adapt_w, [])
assert damage(adapt_w, foe, "water-gun")[2] == 2.0 and damage(adapt_w, foe, "thunderbolt")[2] == 2.0
print("stab ok")

# ---- weak Tera-type moves hit with at least 60 power ----
assert damage(water, foe, "water-gun")[0] == damage(water, foe, "hydro-pump")[0]       # 40 -> 60, same roll
assert damage(mon(tera_type="Water"), foe, "water-gun")[0] < damage(mon(tera_type="Water"), foe, "hydro-pump")[0]
# Showdown's getDamage: the floor comes after the BasePower modifiers, so Technician makes 40 -> 60, not 60 -> 90
from pokebot.engine.damage import shown_power
api.MOVE_CACHE["water-pledge-50"] = make_move(slug="water-pledge-50", name="Weak Water", power=50, type="Water", **{"class": "special"})
tech = mon(tera_type="Water"); tech["ability"] = "Technician"; terastallize(tech, [])
assert damage(tech, foe, "water-gun")[0] == damage(water, foe, "hydro-pump")[0]           # 40 x1.5 = 60: no more
assert shown_power(tech, foe, api.MOVE_CACHE["water-gun"]) == 60 and shown_power(water, foe, api.MOVE_CACHE["water-gun"]) == 60
assert shown_power(tech, foe, api.MOVE_CACHE["water-pledge-50"]) == 75                    # 50 x1.5, above the floor
assert shown_power(tech, foe, api.MOVE_CACHE["hydro-pump"]) == 90                         # 60: Technician still applies
print("60 power floor ok")

# ---- defensive type = Tera Type, also after switching out and after a form change ----
assert damage(foe, water, "earthquake")[1] == 1.0 and damage(foe, mon(), "earthquake")[1] == 2.0
reset_volatile(water)
assert water["types"] == ["Water"] and water["terastallized"]
water.setdefault("forms", {})["base"] = {"stats": water["base_stats"], "weight": 60, "types": ["Electric"], "front": None, "back": None}
water["forms"]["alt"] = {"stats": water["base_stats"], "weight": 60, "types": ["Electric", "Flying"], "front": None, "back": None}
change_form(water, "alt")
assert water["types"] == ["Water"] and water["pre_tera_types"] == ["Electric", "Flying"]
print("defence ok")

# ---- Tera Blast: Tera Type, and physical when Attack is higher ----
blaster = mon(tera_type="Fire"); terastallize(blaster, [])
assert move_type_for(blaster, api.MOVE_CACHE["tera-blast"]) == "Fire"
assert move_type_for(mon(), api.MOVE_CACHE["tera-blast"]) == "Normal"
wall = mon("hariyama"); wall["defense"], wall["special-defense"] = 500, 50
blaster["attack"], blaster["special-attack"] = 300, 50
phys = damage(blaster, wall, "tera-blast")[0]
blaster["attack"], blaster["special-attack"] = 50, 300
spec = damage(blaster, wall, "tera-blast")[0]
assert spec > phys * 3, (phys, spec)                       # special hits the weak Sp. Def, physical the huge Defense
print("tera blast ok")

# ---- the HUD badge ----
assert battle_tags(same)[0][0] == "Tera Electric" and not any(b[0].startswith("Tera") for b in battle_tags(plain))
print("badge ok")

# ---- stored Pokemon: the rolled type is saved once, then kept ----
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (301, 'Tia', 50000)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, exp, moves, ivs, evs, nature, friendship, "
              "slot, shiny, ability, gender) VALUES (301, 1, 25, 'Pikachu', 30, 0, '[\"thunderbolt\", \"tackle\"]', '{}', '{}', "
              "'Hardy', 70, 1, 0, 'Static', '-')")
    row = c.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = 301").fetchone()
assert row["tera_type"] is None
assert run(pokemon_from_row(row))["tera_type"] == "Electric"
with db() as c:
    row = c.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = 301").fetchone()
assert row["tera_type"] == "Electric"
print("storage ok")

# ---- the Tera Type: no Tera Shards; it changes for free on the Training page (quintetos.plan) ----
from pokebot.items import ITEMS
from pokebot import quintetos as QT
assert not any(s.endswith("-tera-shard") for s in ITEMS)


class Ctx:
    def __init__(self, uid): self.author = Obj(id=uid, name="t", display_name="t"); self.guild = None; self.sent = []
    async def send(self, content=None, **kw): self.sent.append(content)


_row = {"pokemon_id": 25, "pokemon_name": "Pikachu", "nickname": None, "tera_type": "Electric", "ivs": "{}", "nature": "Hardy",
        "ability": "Static", "is_hidden_ability": 0, "gender": "M"}
_pika = {"name": "pikachu", "species": "pikachu", "std_abilities": ["Static"], "hidden_abilities": []}
cost, up, lines = QT.plan(_row, _pika, 4, {"tera": "Fire"})
assert cost == 0 and up == {"tera_type": "Fire"} and lines == ["Tera Type: Fire"], (cost, up, lines)
assert QT.plan(_row, _pika, 4, {"tera": "Stellar"})[1] == {"tera_type": "Stellar"}
for bad, msg in (({"tera": "Cosmic"}, "That type doesn't exist."), ({"tera": "Electric"}, "Nothing to change.")):
    try: QT.plan(_row, _pika, 4, bad); raise AssertionError(bad)
    except QT.EditError as e: assert str(e) == msg, e
_oger = {"name": "ogerpon-wellspring-mask", "species": "ogerpon"}
try: QT.plan({**_row, "pokemon_name": "Ogerpon"}, _oger, 8, {"tera": "Fire"}); raise AssertionError("ogerpon")
except QT.EditError as e: assert "can't be changed" in str(e)
assert not QT.tera_choosable(_row, _oger) and QT.tera_choosable(_row, _pika)
# old shards in bags / on the market: a Quinteto each, once
from pokebot.items import add_item as _add
_had = QT.balance(301)
with db() as c:
    c.execute("INSERT INTO items (user_id, item_slug, quantity) VALUES (301, 'fire-tera-shard', 3)")
assert QT.convert_tera_shards_once()[301] == 3 and QT.balance(301) == _had + 3 and QT.convert_tera_shards_once() is None
with db() as c: assert not c.execute("SELECT 1 FROM items WHERE item_slug LIKE '%tera-shard'").fetchone()
print("shards ok")

# ---- wild battle: Terastallize button, once per battle, never with a Mega Stone ----
from pokebot.views import wild_battle as WB
async def no_file(self, *a, **k): return None
WB.BattleView.render_file = no_file
user = Obj(id=301, name="Tia", display_name="Tia", mention="<@301>")
me, wild = mon(), mon("hariyama")
wild["moves"] = [api.MOVE_CACHE["tackle"]]
view = WB.BattleView(user, [me], wild, route_name="x"); view.message = None
labels = [b.label for b in view.children]
assert "Terastallize (Electric)" in labels, labels
toggle = next(b for b in view.children if b.label == "Terastallize (Electric)")


class Inter:
    _n = 0
    def __init__(self):
        Inter._n += 1; self.id = 9000 + Inter._n; self.user = user; self.response = self; self.followup = self; self.data = {}
    async def edit_message(self, **k): pass
    async def send_message(self, *a, **k): pass
    async def defer(self, **k): pass
    async def send(self, *a, **k): pass
    async def edit_original_response(self, **k): pass


run(toggle.callback(Inter()))
assert view.tera_armed and "Terastallize (Electric): ON" in [b.label for b in view.children]
move = next(b for b in view.children if b.label.startswith("Thunderbolt"))
run(move.callback(Inter()))
assert view.tera_used and me["terastallized"] and any("terastallized into the Electric type" in l for l in view.log)
assert not any(b.label.startswith("Terastallize") for b in view.children)
stone_holder = mon(); stone_holder["held_item"] = stone
v2 = WB.BattleView(user, [stone_holder], mon("hariyama"), route_name="x"); v2.message = None
assert not any(b.label.startswith("Terastallize") for b in v2.children)
from pokebot import battle_store as BS
state = BS.decode(json.loads(json.dumps(BS.encode({k: getattr(view, k) for k in view.PERSIST}))))
assert state["tera_used"] is True and state["party"][0]["terastallized"]
print("wild ok")

# ---- trainer battle: controls right on each DM, Tera once per trainer ----
from pokebot.pvp import PvPBattleView
PvPBattleView.render_file = no_file
foe_user = Obj(id=302, name="Ivo", display_name="Ivo", mention="<@302>")
pa, pb = [mon()], [mon("hariyama")]
pb[0]["moves"] = [api.MOVE_CACHE["tackle"]]
battle = PvPBattleView(user, foe_user, pa, pb)
battle.messages = {}
# team preview first: only the lead menu (and Forfeit) until both trainers picked
panel = battle.panel("player")
assert [getattr(c, "placeholder", None) or c.label for c in panel.children] == ["Choose your lead!", "Forfeit"]
for side, who in (("player", user), ("opp", foe_user)):
    pick = Inter(); pick.user = who; pick.data = {"values": ["0"]}
    run(battle.panel(side).children[0].callback(pick))
assert not battle.preview and any(l == "Ivo sent out Hariyama!" for l in battle.log), battle.log
panel = battle.panel("player")
labels = [getattr(c, "label", None) or getattr(c, "placeholder", None) for c in panel.children]
assert "Fight" not in labels and any(l and l.startswith("Thunderbolt") for l in labels), labels
assert "Terastallize (Electric)" in labels and "Forfeit" in labels
assert not any(getattr(c, "ephemeral", False) for c in panel.children)
tera_btn = next(c for c in panel.children if getattr(c, "label", "") == "Terastallize (Electric)")
run(tera_btn.callback(Inter()))
assert battle.tera_armed["player"]
mv = next(c for c in battle.panel("player").children if (getattr(c, "label", "") or "").startswith("Thunderbolt"))
run(mv.callback(Inter()))
assert battle.actions["player"]["tera"] is True
assert not any((getattr(c, "label", "") or "").startswith("Thunderbolt") for c in battle.panel("player").children)   # locked in
foe_inter = Inter(); foe_inter.user = foe_user
tackle = next(c for c in battle.panel("opp").children if (getattr(c, "label", "") or "").startswith("Tackle"))
run(tackle.callback(foe_inter))
assert battle.tera_used == {"player": True, "opp": False} and pa[0]["terastallized"]
assert any("terastallized into the Electric type" in l for l in battle.log)
assert not any((getattr(c, "label", "") or "").startswith("Terastallize") for c in battle.panel("player").children)
async def stop(v): v.cancel_timer()
run(stop(battle))
print("pvp ok")

# ---- Ogerpon: Tera Type fixed by its mask, Embody Aspect raises the mask's stat; Ivy Cudgel follows the mask ----
from pokebot.engine.core import apply_on_entry_abilities
from pokebot.builder import attach_forms
species(1017, "ogerpon", ["Grass"], [80, 120, 84, 60, 96, 110], abil=("Defiant",))
species(1017, "ogerpon-cornerstone-mask", ["Grass", "Rock"], [80, 120, 84, 60, 96, 110], abil=("Sturdy",))
api.POKEMON_CACHE["ogerpon-cornerstone-mask"]["species"] = "ogerpon"
api.SPECIES_CACHE["ogerpon"] = dict(api.SPECIES_CACHE["ogerpon-cornerstone-mask"], name="ogerpon")
api.MOVE_CACHE["ivy-cudgel"] = make_move(slug="ivy-cudgel", name="Ivy Cudgel", power=100, type="Grass", **{"class": "physical"})
for _ in range(10):
    assert run(build_pokemon("ogerpon", level=50, held_item="cornerstone-mask"))["tera_type"] == "Rock"
    assert run(build_pokemon("ogerpon", level=50, tera_type="Fire"))["tera_type"] == "Grass"      # a stored type can't override it
    assert run(build_pokemon("ogerpon-cornerstone-mask", level=50))["tera_type"] == "Grass"    # no mask: Teal Mask
cs, teal = mon("ogerpon", held_item="cornerstone-mask"), mon("ogerpon")
assert move_type_for(cs, api.MOVE_CACHE["ivy-cudgel"]) == "Rock" and move_type_for(teal, api.MOVE_CACHE["ivy-cudgel"]) == "Grass"
log = []
assert terastallize(cs, log, new_field([cs], foe)) and cs["types"] == ["Rock"] and cs["ability"] == "Embody Aspect"
assert cs["stat_stages"]["def"] == 1 and log[1] == "Ogerpon's Embody Aspect awakened!", log
terastallize(teal, [], new_field([teal], foe)); assert teal["stat_stages"]["spe"] == 1
from pokebot.training import tera_change as use_tera_shard
assert use_tera_shard("Rock", "Fire", "Ogerpon", "ogerpon")[0] is False
print("ogerpon ok")

# ---- Stellar: own types kept, a one-time boost per move type (2x own types, 1.2x others) ----
from pokebot.engine.execution import use_attack
st = mon(tera_type="Stellar"); terastallize(st, [])
assert st["types"] == ["Electric"] and battle_tags(st)[0][0] == "Tera Stellar"
assert damage(st, foe, "thunderbolt")[2] == 2.0 and damage(st, foe, "water-gun")[2] == 1.2
f = new_field([st], foe)
use_attack(st, foe, api.MOVE_CACHE["thunderbolt"], [], f)
use_attack(st, foe, api.MOVE_CACHE["water-gun"], [], f)
assert st["stellar_used"] == {"Electric", "Water"}
assert damage(st, foe, "thunderbolt")[2] == 1.5 and damage(st, foe, "water-gun")[2] == 1.0
assert damage(st, foe, "water-gun")[0] < damage(st, foe, "hydro-pump")[0]                 # no 60 power floor for Stellar
assert damage(foe, st, "earthquake")[1] == 2.0                                            # still Electric when hit
ad = mon(tera_type="Stellar", ability="Adaptability"); terastallize(ad, []); ad["stellar_used"] = {"Electric"}
assert damage(ad, foe, "thunderbolt")[2] == 2.0
print("stellar ok")

# ---- Stellar Tera Blast: 100 power, super effective only on Terastallized targets, then -1 Atk / -1 Sp. Atk ----
sb = mon(tera_type="Stellar"); terastallize(sb, [])
assert move_type_for(sb, api.MOVE_CACHE["tera-blast"]) == "Stellar"
plain_foe, tera_foe = mon("hariyama"), mon("hariyama"); terastallize(tera_foe, [])
assert damage(sb, plain_foe, "tera-blast")[1] == 1.0 and damage(sb, tera_foe, "tera-blast")[1] == 2.0
log = []; use_attack(sb, plain_foe, api.MOVE_CACHE["tera-blast"], log, new_field([sb], plain_foe))
assert sb["stat_stages"]["atk"] == -1 and sb["stat_stages"]["spa"] == -1, log
print("stellar tera blast ok")

# ---- Terapagos: Tera Shift on entry; Terastallizes only into Stellar -> Stellar Form, Teraform Zero, boost every time ----
species(1024, "terapagos", ["Normal"], [90, 65, 85, 65, 85, 60], abil=("Tera Shift",))
species(10276, "terapagos-terastal", ["Normal"], [95, 95, 110, 105, 110, 85], abil=("Tera Shell",))
species(10277, "terapagos-stellar", ["Normal"], [160, 105, 110, 130, 110, 85], abil=("Teraform Zero",))
for form in ("terapagos-terastal", "terapagos-stellar"):
    api.POKEMON_CACHE[form]["species"] = "terapagos"
api.MOVE_CACHE["tera-starstorm"] = make_move(slug="tera-starstorm", name="Tera Starstorm", power=120, type="Normal", **{"class": "special"})
tp = mon("terapagos", ability="Tera Shift", tera_type="Water"); run(attach_forms(tp))
assert tp["tera_type"] == "Stellar"                                     # fixed, whatever was stored
log = []; f = new_field([tp], foe); apply_on_entry_abilities(tp, foe, log, f)
assert tp["form"] == "terastal" and tp["ability"] == "Tera Shell" and "Terapagos transformed into its Terastal Form!" in log
f["weather"], f["weather_turns"], f["terrain"], f["terrain_turns"] = "rain", 5, "grassy", 5
log = []; assert can_tera(tp) and terastallize(tp, log, f)
assert tp["form"] == "stellar" and tp["ability"] == "Teraform Zero" and tp["types"] == ["Normal"] and tp["base_stats"]["hp"] == 160
assert f["weather"] is None and f["terrain"] is None and "Terapagos's Teraform Zero cleared the weather and terrain!" in log, log
assert move_type_for(tp, api.MOVE_CACHE["tera-starstorm"]) == "Stellar"
use_attack(tp, foe, api.MOVE_CACHE["tackle"], [], f)
assert damage(tp, foe, "tackle")[2] == 2.0                              # Terapagos keeps the boost every time
assert use_tera_shard("Stellar", "Fire", "Terapagos", "terapagos")[0] is False
assert "Stellar" in QT.TERA_TYPES                                       # (chosen on the Training page)
print("TERA TESTS PASSED")
