"""Z-Moves: type and signature Z-Moves with their powers, Z status moves and their bonuses, Protect, the once-per-battle
rule and no Tera with a Z-Crystal, the buttons in wild and trainer battles, the boss AI and the bag."""
import asyncio, json, random
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import api
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.core import can_tera
from pokebot.engine.planner import options
from pokebot.engine.status_moves import execute_move
from pokebot.movedata import make_move, max_pp
from pokebot.zmoves import Z_STATUS_EFFECTS, z_move_for, z_options, z_power

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

for slug, typ, power, cls, extra in (
        ("flamethrower", "Fire", 90, "special", {}), ("volt-tackle", "Electric", 120, "physical", {}),
        ("swords-dance", "Normal", 0, "status", {"effect": "stats", "stat_changes": [{"stat": "atk", "change": 2}],
                                                 "stat_target": "user", "target": "user"}),
        ("splash", "Normal", 0, "status", {"effect": "celebrate", "target": "user"}),
        ("protect", "Normal", 0, "status", {"effect": "protect", "target": "user"}),
        ("natures-madness", "Fairy", 0, "special", {"fixed": "half"}),
        ("last-resort", "Normal", 140, "physical", {})):
    api.MOVE_CACHE[slug] = make_move(slug=slug, name=slug.replace("-", " ").title(), power=power, type=typ,
                                     **{"class": cls}, **extra)
M = api.MOVE_CACHE
species(133, "eevee", ["Normal"], [55, 55, 50, 45, 65, 55], abil=("Run Away",))
species(786, "tapu-lele", ["Psychic", "Fairy"], [70, 85, 75, 130, 115, 95], abil=("Psychic Surge",))


def mon(name="pikachu", moves=("thunderbolt", "tackle"), item=None, hp=9999, **kw):
    p = run(build_pokemon(name, level=50, nature="Hardy", moves=list(moves), held_item=item, **kw))
    p["current_hp"] = p["max_hp"] = hp
    return p


def duel(a, b):
    a["side"], b["side"] = "player", "opp"
    return new_field([a], b)


# ---- the Z-Move a move becomes: type crystal, power table, signature moves ----
assert [z_power({"slug": "x", "power": p}) for p in (40, 60, 75, 90, 100, 110, 120, 130, 150)] == \
    [100, 120, 140, 175, 180, 185, 190, 195, 200]
assert z_power({"slug": "v-create", "power": 180}) == 220 and z_power({"slug": "seismic-toss", "power": 0}) == 100
pika = mon(item="electrium-z")
z = z_move_for(pika, M["thunderbolt"])
assert (z["name"], z["power"], z["type"], z["class"], z["accuracy"], z["makes_contact"]) == \
    ("Gigavolt Havoc", 175, "Electric", "special", None, False)
assert z_move_for(pika, M["tackle"]) is None and list(z_options(pika)) == ["thunderbolt"]
assert z_move_for(mon(), M["thunderbolt"]) is None                                   # no crystal, no Z-Move
sig = mon(moves=("volt-tackle", "thunderbolt"), item="pikanium-z")
assert z_move_for(sig, M["volt-tackle"])["name"] == "Catastropika" and z_move_for(sig, M["volt-tackle"])["power"] == 210
assert z_move_for(sig, M["thunderbolt"]) is None                                     # Pikanium Z: only Volt Tackle
assert z_move_for(mon("gengar", moves=("volt-tackle",), item="pikanium-z"), M["volt-tackle"]) is None   # only Pikachu
print("z-moves ok")

# ---- the rules: no Tera with a Z-Crystal ----
assert not can_tera(mon(item="electrium-z", tera_type="Electric")) and can_tera(mon(tera_type="Electric"))
print("rules ok")

# ---- using one: PP from the base move, through Protect for a quarter, always hits ----
a, b = mon(item="electrium-z"), mon("hariyama", moves=("tackle",))
f = duel(a, b)
random.seed(1); log = []
execute_move(a, b, z_move_for(a, M["thunderbolt"]), log, f)
full = 9999 - b["current_hp"]
assert log[:2] == ["Pikachu surrounded itself with its Z-Power!", "Pikachu unleashed its full-force Z-Move!"], log
assert a["pp"]["thunderbolt"] == max_pp(M["thunderbolt"]) - 1 and a["last_move"] == "thunderbolt", a["pp"]
b["current_hp"] = 9999; b["protected"] = "protect"
random.seed(1); log = []
execute_move(a, b, z_move_for(a, M["thunderbolt"]), log, f)
assert "Hariyama couldn't fully protect itself and got hurt!" in log and 9999 - b["current_hp"] == max(1, full // 4), log
assert not a.get("z_through_protect")
print("use ok")

# ---- Z status moves: the move plus its bonus ----
assert Z_STATUS_EFFECTS["swords-dance"] == {"kind": "reset"} and Z_STATUS_EFFECTS["splash"]["stats"] == {"atk": 3}
sd = mon(moves=("swords-dance",), item="normalium-z"); foe = mon("hariyama")
f = duel(sd, foe)
sd["stat_stages"]["def"] = -2
log = []; execute_move(sd, foe, z_move_for(sd, M["swords-dance"]), log, f)
assert sd["stat_stages"]["def"] == 0 and sd["stat_stages"]["atk"] == 2, (sd["stat_stages"], log)
assert "Pikachu returned its decreased stats to normal using its Z-Power!" in log
sp = mon(moves=("splash",), item="normalium-z"); f = duel(sp, mon("hariyama"))
execute_move(sp, f["active"]["opp"], z_move_for(sp, M["splash"]), [], f)
assert sp["stat_stages"]["atk"] == 3
eevee = mon("eevee", moves=("last-resort", "tackle"), item="eevium-z"); f = duel(eevee, mon("hariyama"))
evo = z_move_for(eevee, M["last-resort"]); assert evo["name"] == "Extreme Evoboost"
execute_move(eevee, f["active"]["opp"], evo, [], f)
assert all(eevee["stat_stages"][s] == 2 for s in ("atk", "def", "spa", "spd", "spe"))
tapu = mon("tapu-lele", moves=("natures-madness",), item="tapunium-z"); target = mon("hariyama", hp=400)
f = duel(tapu, target)
execute_move(tapu, target, z_move_for(tapu, M["natures-madness"]), [], f)
assert target["current_hp"] == 100, target["current_hp"]                          # Guardian of Alola: 3/4 of its HP
print("status and signature ok")

# ---- wild battle: the Z-Move button shows the Z-Moves, once per battle ----
from pokebot.views import wild_battle as WB
async def no_file(self, *a, **k): return None
WB.BattleView.render_file = no_file
user = Obj(id=501, name="Zed", display_name="Zed", mention="<@501>")


class Inter:
    _n = 0
    def __init__(self, who=None):
        Inter._n += 1; self.id = 9500 + Inter._n; self.user = who or user; self.response = self; self.followup = self
        self.data = {}
    async def edit_message(self, **k): pass
    async def send_message(self, *a, **k): pass
    async def defer(self, **k): pass
    async def send(self, *a, **k): pass
    async def edit_original_response(self, **k): pass


me, wild = mon(item="electrium-z"), mon("hariyama", moves=("tackle",))
view = WB.BattleView(user, [me], wild, route_name="x"); view.message = None
labels = [b.label for b in view.children]
assert "Z-Move" in labels and not any(l.startswith("Terastallize") for l in labels), labels
run(next(b for b in view.children if b.label == "Z-Move").callback(Inter()))
buttons = {b.label: b for b in view.children}
assert "Gigavolt Havoc (175 PWR)" in buttons and buttons["Tackle"].disabled and "Z-Move: ON" in buttons, list(buttons)
run(buttons["Gigavolt Havoc (175 PWR)"].callback(Inter()))
assert view.z_used and any(l == "Pikachu used Gigavolt Havoc for" or l.startswith("Pikachu used Gigavolt Havoc") for l in view.log), view.log
assert "Z-Move" not in [b.label for b in view.children] and me["pp"]["thunderbolt"] == max_pp(M["thunderbolt"]) - 1
from pokebot import battle_store as BS
state = BS.decode(json.loads(json.dumps(BS.encode({k: getattr(view, k) for k in view.PERSIST}))))
assert state["z_used"] is True
print("wild ok")

# ---- trainer battle: Z toggle on the DM panel, once per trainer ----
from pokebot.pvp import PvPBattleView
PvPBattleView.render_file = no_file
foe_user = Obj(id=502, name="Ivo", display_name="Ivo", mention="<@502>")
pa, pb = [mon(item="electrium-z")], [mon("hariyama", moves=("tackle",))]
battle = PvPBattleView(user, foe_user, pa, pb); battle.messages = {}
battle.preview, battle.leads = False, {"player": 0, "opp": 0}
panel = battle.panel("player")
ztoggle = next(c for c in panel.children if getattr(c, "label", "") == "Z-Move")
run(ztoggle.callback(Inter()))
zbtn = next(c for c in battle.panel("player").children if (getattr(c, "label", "") or "").startswith("Gigavolt Havoc"))
run(zbtn.callback(Inter()))
assert battle.z_used["player"] and battle.actions["player"]["move"]["name"] == "Gigavolt Havoc"
tackle = next(c for c in battle.panel("opp").children if (getattr(c, "label", "") or "").startswith("Tackle"))
run(tackle.callback(Inter(foe_user)))
assert any(l.endswith("surrounded itself with its Z-Power!") for l in battle.log), battle.log
assert not any(getattr(c, "label", "") == "Z-Move" for c in battle.panel("player").children)
print("pvp ok")

# ---- the boss AI may use one Z-Move: the planner offers it only when allowed ----
boss = mon("pikachu", item="electrium-z"); boss["side"] = "opp"
f = new_field([mon("hariyama")], boss)
assert not any(o.get("z") for o in options(f, False, False))
assert [o["move"]["name"] for o in options(f, False, False, allow_z=True) if o.get("z")] == ["Gigavolt Havoc"]
print("boss ok")

# ---- Z-Crystals: a bag category, holdable, rare drops, in Spanish ----
from pokebot.battle_items import HELD_ITEMS
from pokebot.items import ITEMS, ITEM_CATEGORIES
from pokebot.loot import RARITY
from pokebot.i18n import tr
assert ITEM_CATEGORIES["z"] == "Z-Crystals" and sum(1 for m in ITEMS.values() if m["category"] == "z") == 18 + 17
assert all(RARITY[s] == "rare" for s, m in ITEMS.items() if m["category"] == "z")
assert ITEMS["firium-z"]["name"] == "Firium Z" and ITEMS["firium-z"]["price"] == 8000 and "firium-z" in HELD_ITEMS
assert ITEMS["pikanium-z"]["price"] == 15000
assert tr("Z-Crystals", "es") == "Cristales Z" and tr(ITEMS["firium-z"]["desc"], "es").startswith("Convierte un movimiento")
print("ZMOVE TESTS PASSED")

# ---- powers from Showdown's data: the moves priced apart from the table ----
assert [z_power({"slug": s, "power": p}) for s, p in (("counter", 0), ("triple-kick", 10), ("double-kick", 30),
        ("bullet-seed", 25), ("eruption", 150), ("hex", 65), ("multi-attack", 120))] == [100, 120, 100, 140, 200, 160, 185]
assert z_power({"slug": "x", "power": 85}) == 160 and z_power({"slug": "x", "power": 90}) == 175
print("showdown powers ok")

# ---- Encore, Disable and Taunt don't stop a Z-Move; Encore / Disable fail after one ----
from pokebot.engine.restrictions import locked_move, move_blocker, usable_moves, z_base_moves
from pokebot.engine.turn import play_turn
api.MOVE_CACHE["encore"] = make_move(slug="encore", name="Encore", power=0, type="Normal", effect="volatile", arg="encore",
                                     **{"class": "status"})
api.MOVE_CACHE["disable"] = make_move(slug="disable", name="Disable", power=0, type="Normal", effect="volatile",
                                      arg="disable", **{"class": "status"})
enc = mon(item="electrium-z"); enc["last_move"], enc["encore_turns"] = "tackle", 3
assert [m["slug"] for m in usable_moves(enc)] == ["tackle"] and [m["slug"] for m in z_base_moves(enc)] == ["thunderbolt", "tackle"]
zt = z_move_for(enc, M["thunderbolt"])
assert move_blocker(enc, zt) is None and locked_move(enc, zt) is zt and locked_move(enc, M["thunderbolt"])["slug"] == "tackle"
foe = mon("hariyama", moves=("tackle",)); f = duel(enc, foe); log = []
play_turn(enc, foe, zt, M["tackle"], log, f)
assert any("used Gigavolt Havoc" in l for l in log), log
taunted = mon(moves=("swords-dance",), item="normalium-z"); taunted["taunt"] = 3
assert move_blocker(taunted, M["swords-dance"]) == "taunted" and move_blocker(taunted, z_move_for(taunted, M["swords-dance"])) is None
user_z = mon(item="electrium-z"); target = mon("hariyama", moves=("encore", "disable")); f = duel(user_z, target)
execute_move(user_z, target, z_move_for(user_z, M["thunderbolt"]), [], f)
log = []; execute_move(target, user_z, M["encore"], log, f)
assert user_z["encore_turns"] == 0, log
log = []; execute_move(target, user_z, M["disable"], log, f)
assert not user_z["disable_turns"], log
execute_move(user_z, target, M["tackle"], [], f)                                     # a normal move: Encore works again
execute_move(target, user_z, M["encore"], [], f); assert user_z["encore_turns"] == 3
print("encore ok")

# ---- Z-Memento / Z-Parting Shot: the next Pokemon comes in fully healed ----
from pokebot.engine.restrictions import apply_hazards
from pokebot.engine.status_moves import apply_z_effect
assert Z_STATUS_EFFECTS["memento"] == {"kind": "heal-next"} and Z_STATUS_EFFECTS["parting-shot"] == {"kind": "heal-next"}
leaver, nxt = mon(), mon("hariyama", hp=200); nxt["current_hp"] = 50
f = duel(leaver, mon("gengar")); apply_z_effect(leaver, Z_STATUS_EFFECTS["memento"], [], f)
nxt["side"] = "player"; log = []; apply_hazards(nxt, f, log)
assert nxt["current_hp"] == 200 and log == ["Hariyama's HP was restored by the Z-Power! (+150 HP)"], log
apply_hazards(nxt, f, log := []); assert log == []                                  # only once
print("heal next ok")

# ---- Ultra Burst: Dusk Mane Necrozma + Ultranecrozium Z ----
from pokebot.engine.core import can_mega, is_ultra_burst, mega_info
species(800, "necrozma", ["Psychic", "Steel"], [97, 157, 127, 113, 109, 77], abil=("Prism Armor",))
api.MOVE_CACHE["photon-geyser"] = make_move(slug="photon-geyser", name="Photon Geyser", power=100, type="Psychic",
                                            **{"class": "special"})
nec = mon("necrozma", moves=("photon-geyser",), item="ultranecrozium-z")
assert mega_info(nec) is None                                                      # plain Necrozma can't Ultra Burst
nec["forms"]["base"]["name"] = "necrozma-dusk"; nec["mega_info"] = mega_info(nec)
assert is_ultra_burst(nec) and nec["mega_info"]["form"] == "necrozma-ultra"
ultra = dict(nec["forms"]["base"]); ultra.update(name="necrozma-ultra", types=["Psychic", "Dragon"], std_abilities=["Neuroforce"])
nec["forms"]["mega"] = ultra
assert can_mega(nec)
ltbts = z_move_for(nec, M["photon-geyser"])
assert ltbts["name"] == "Light That Burns the Sky" and ltbts.get("needs_ultra_burst")
f = duel(nec, mon("hariyama")); log = []
execute_move(nec, f["active"]["opp"], ltbts, log, f)
assert log[0] == "Bright light is about to burst out of Necrozma!" and nec["mega_done"] and nec["label"] == "Ultra Necrozma", log
assert z_move_for(mon("necrozma", moves=("photon-geyser",), item="ultranecrozium-z"), M["photon-geyser"]) is None   # base Necrozma: no
print("ultra burst ok")
print("ZMOVE EXTRA TESTS PASSED")
