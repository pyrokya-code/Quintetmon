"""Bugs from a play session: False Swipe / Hold Back never knock out (they leave 1 HP, before Sturdy / Focus Sash);
Ogerpon's form follows its mask and Arceus' look its plate (not !form); Smeargle can learn almost any move."""
import asyncio, random
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot.builder import build_pokemon, held_item_form, arceus_sprite
from pokebot.engine.ai import new_field
from pokebot.engine.execution import use_attack
from pokebot.formchange import plan_form_change
from pokebot.movedata import make_move

def run(c): return asyncio.new_event_loop().run_until_complete(c)

# ---- False Swipe / Hold Back ---------------------------------------------------------------------------------------
for slug in ("false-swipe", "hold-back"):
    a, d = run(build_pokemon("hariyama", level=100)), run(build_pokemon("pikachu", level=5))
    f = new_field([a], d)
    move = make_move(slug=slug, name=slug.title(), power=40, type="Normal")
    for _ in range(5):
        random.seed(_); use_attack(a, d, move, [], f)
        assert d["current_hp"] == 1, (slug, d["current_hp"])
    d["ability"] = "Sturdy"; d["current_hp"] = d["max_hp"]; log = []
    use_attack(a, d, move, log, f)
    assert d["current_hp"] == 1 and not any("Sturdy" in l for l in log), log      # no Sturdy message: it held back
tackle = make_move(slug="tackle", name="Tackle", power=400, type="Normal")
a, d = run(build_pokemon("hariyama", level=100)), run(build_pokemon("pikachu", level=5))
use_attack(a, d, tackle, [], new_field([a], d))
assert d["current_hp"] == 0                                                         # any other move still knocks out
print("false swipe ok")

# ---- Ogerpon / Arceus ----------------------------------------------------------------------------------------------
assert held_item_form({"species": "ogerpon", "name": "ogerpon"}, "hearthflame-mask") == "ogerpon-hearthflame-mask"
assert held_item_form({"species": "ogerpon", "name": "ogerpon-wellspring-mask"}, None) == "ogerpon"       # no mask: Teal
assert held_item_form({"species": "ogerpon", "name": "ogerpon"}, "leftovers") is None
assert held_item_form({"species": "pikachu", "name": "pikachu"}, "hearthflame-mask") is None
ok, msg, _ = plan_form_change("ogerpon", None, "hearthflame", set())
assert not ok and "mask" in msg
u = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/showdown/shiny/493.gif"
assert arceus_sprite(u, "Fire").endswith("/shiny/493-fire.gif") and arceus_sprite(u, "Normal") == u
print("forms ok")
# ---- the same species on both sides: the rival's is "(rival)", and the battle screen follows the right one ---------
from pokebot.views.wild_battle import mark_rivals
from pokebot.activity_scene import _subject, _named
mine, theirs = {"label": "Calyrex"}, {"label": "Calyrex"}
mark_rivals([mine], [theirs])
assert mine["label"] == "Calyrex" and theirs["label"] == "Calyrex (rival)"
mark_rivals([mine], [theirs]); assert theirs["label"] == "Calyrex (rival)"              # once
other = {"label": "Pikachu"}; mark_rivals([mine], [other]); assert other["label"] == "Pikachu"
labels = {"me": ["Calyrex"], "foe": ["Calyrex (rival)"]}
assert _subject("Calyrex (rival) used Energy Ball for 50 DMG!", labels) == "foe"
assert _subject("Calyrex used Energy Ball for 50 DMG!", labels) == "me"
by = {"Calyrex": ("player", mine), "Calyrex (rival)": ("opp", theirs)}
assert _named("Calyrex (rival)'s health is sapped by Leech Seed!", by) == "Calyrex (rival)"
print("rival names ok")
# ---- wild Pokemon never get stalling moves (Protect & co., Endure, Fake Out); trainers' and others' do --------------
import pokebot.builder as B
async def stub_move(n): return {"slug": n, "name": n, "class": "status" if n in B.STALL_MOVES else "physical"}
real_get = B.get_move; B.get_move = stub_move
base = {"levelup": {"protect": 50, "fake-out": 49, "endure": 48, "kings-shield": 47, "tackle": 10, "bite": 20,
                    "slam": 30, "ember": 40}}
wild = {m["slug"] for m in run(B.default_moves(base, 50, B.STALL_MOVES))}
assert wild == {"tackle", "bite", "slam", "ember"}, wild
tame = {m["slug"] for m in run(B.default_moves(base, 50))}
assert {"protect", "fake-out"} <= tame, tame                                          # (a trainer's still does)
B.get_move = real_get
assert {"protect", "detect", "endure", "fake-out", "spiky-shield", "baneful-bunker", "silk-trap"} <= B.STALL_MOVES
print("wild moves ok")
# ---- PvP: a switch goes before Mega Evolution / Terastallization (and a Pokemon that switches doesn't Mega Evolve) ------
import pokebot.pvp as PV
order = []
real = (PV.mega_evolve, PV.terastallize, PV.single_move_turn)
PV.mega_evolve = lambda m, foe, f, log: order.append(("mega", m["side"])) or True
PV.terastallize = lambda m, log, f=None: order.append(("tera", m["side"])) or True
async def no_after(log): order.append(("after",))
def single(att, dfn, move, log, f): order.append(("move", att["side"]))
PV.single_move_turn = single
ua, ub = Obj(id=1, name="A", display_name="A", mention="<@1>"), Obj(id=2, name="B", display_name="B", mention="<@2>")
pa = [run(build_pokemon("pikachu", level=50)), run(build_pokemon("hariyama", level=50))]
pb = [run(build_pokemon("gengar", level=50))]
battle = PV.PvPBattleView(ua, ub, pa, pb)
battle.preview = False
battle.after_action = no_after
battle.cancel_timer = lambda: None
switches = []
battle.do_switch = lambda s, idx, log, **k: order.append(("switch", s))
battle.actions = {"player": {"kind": "switch", "idx": 1, "mega": True, "tera": True},
                  "opp": {"kind": "move", "move": make_move(slug="tackle", name="Tackle", power=40, type="Normal"), "mega": True, "tera": True}}
run(battle.run_turn())
assert order[:3] == [("switch", "player"), ("mega", "opp"), ("tera", "opp")] and ("mega", "player") not in order, order
PV.mega_evolve, PV.terastallize, PV.single_move_turn = real
print("pvp order ok")
# wild Pokemon (and legendaries) never get moves that knock themselves out: recoil, self-KO, crash
from pokebot.builder import harms_itself
from pokebot.movedata import make_move as _mk
assert harms_itself(_mk(slug="double-edge", name="Double-Edge", power=120, drain=-33))
assert harms_itself(_mk(slug="explosion", name="Explosion", power=250, self_ko=True))
assert harms_itself(_mk(slug="outrage", name="Outrage", power=120)) and harms_itself(_mk(slug="petal-dance", name="Petal Dance", power=120))
assert harms_itself(_mk(slug="high-jump-kick", name="High Jump Kick", power=130))
assert not harms_itself(_mk(slug="tackle", name="Tackle", power=40))
from pokebot.builder import heals_itself
assert heals_itself(_mk(slug="recover", name="Recover", effect="heal", arg=0.5)) and heals_itself(_mk(slug="leech-seed", name="Leech Seed"))
assert not heals_itself(_mk(slug="giga-drain", name="Giga Drain", power=75, drain=50))
# a rival's Mega Evolution / Primal Reversion keeps its "(rival)" tag (the trainer may have the same Pokemon), and a
# nicknamed Pokemon keeps its nickname
from pokebot.engine.core import mega_label_for
assert mega_label_for({"label": "Groudon (rival)"}, {"label": "Primal Groudon"}) == "Primal Groudon (rival)"
assert mega_label_for({"label": "Groudon"}, {"label": "Primal Groudon"}) == "Primal Groudon"
assert mega_label_for({"label": "Rocky", "nickname": "Rocky"}, {"label": "Mega Tyranitar"}) == "Rocky"
# Transform / Imposter: it looks like the target (its sprites), and like itself again once it's over
from pokebot.engine.core import transform_into, restore_transform
_a = {"attack": 1, "defense": 1, "special-attack": 1, "special-defense": 1, "speed": 1, "weight": 1, "ability": "Imposter",
      "types": ["Normal"], "moves": [], "pp": {}, "stat_stages": {}, "label": "Ditto", "front_sprite": "d.png", "back_sprite": "db.png"}
_d = {**_a, "ability": "Levitate", "types": ["Ghost"], "label": "Gengar", "substitute": 0, "front_sprite": "g.png", "back_sprite": "gb.png"}
assert transform_into(_a, _d, []) and _a["front_sprite"] == "g.png" and _a["back_sprite"] == "gb.png"
restore_transform(_a); assert _a["front_sprite"] == "d.png"
# Zygarde's Complete Forme isn't a form to choose (Power Construct turns it Complete in battle); stored ones go back
from pokebot.formchange import FORMS as _FORMS
assert "complete" not in _FORMS["zygarde"]["forms"] and "10" in _FORMS["zygarde"]["forms"]
# forms that follow the held item (no form button): Crowned with the Rusted Sword / Shield, Origin with the Griseous Core
# (or Orb) / Adamant Crystal / Lustrous Globe; their usual form without it. Meloetta: Pirouette only with Relic Song.
from pokebot.builder import held_item_form
assert held_item_form({"species": "zacian", "name": "zacian"}, "rusted-sword") == "zacian-crowned"
assert held_item_form({"species": "zacian", "name": "zacian-crowned"}, None) == "zacian"
assert held_item_form({"species": "giratina", "name": "giratina-altered"}, "griseous-core") == "giratina-origin"
assert held_item_form({"species": "giratina", "name": "giratina-altered"}, "griseous-orb") in (None, "giratina-altered")   # the Orb: only the STAB boost
assert held_item_form({"species": "dialga", "name": "dialga"}, "adamant-orb") is None
assert held_item_form({"species": "palkia", "name": "palkia"}, "lustrous-globe") == "palkia-origin"
assert not any(k in _FORMS for k in ("zacian", "zamazenta", "giratina", "dialga", "palkia", "meloetta"))
from pokebot.loot import POOLS
assert {"adamant-crystal", "lustrous-globe", "griseous-core"} <= set(POOLS["legendary"])
# EVs: 508 in total (252 + 252 + 4); an old 510 spread loses the extra 2 from its smallest stat
from pokebot.evs import clean_evs
_e = clean_evs({"attack": 252, "speed": 252, "hp": 6})
assert _e["attack"] == 252 and _e["speed"] == 252 and _e["hp"] == 4 and sum(_e.values()) == 508
# Zygarde 50% / 10%: Aura Break or Power Construct (PokeAPI only lists the first)
from pokebot.api import ABILITY_FIXES
assert "Power Construct" in ABILITY_FIXES["zygarde-50"] and "Power Construct" in ABILITY_FIXES["zygarde-10"]
# a bounced move (Magic Bounce / Magic Coat) meets its new target's immunities: no bounced Thunder Wave on a Ground type
from pokebot.engine.status_moves import bounce_reaches
from pokebot.movedata import make_move as _mm
_tw = _mm(slug="thunder-wave", name="Thunder Wave", power=None, type="Electric", **{"class": "status"})
_g = {"label": "Groudon", "types": ["Ground"], "ability": "Drought", "held_item": None}
_u = {"label": "Diancie", "types": ["Rock", "Fairy"], "ability": "Magic Bounce", "held_item": None}
_l = []; assert not bounce_reaches(_u, _g, _tw, _l, {}) and "doesn't affect" in _l[0], _l
assert bounce_reaches(_u, {**_g, "types": ["Fire"]}, _tw, [], {})
# exploring: the items each battle dropped add up in the session's list, rarest first, each battle counted once
from pokebot.activity_play import collect_loot, loot_json
class _V: pass
class _M: pass
class _S: pass
_scr = _S(); _scr.hunt = {"command": "explore"}; _scr.main = _M(); _v = _V(); _v.over = True
_v._drops = [["poke-ball", "common", 20], ["life-orb", "epic", 1]]; _scr.main.battle = _v
collect_loot(_scr); assert not _scr.hunt.get("loot")          # (no spoilers: only when the next one starts)
collect_loot(_scr, True); collect_loot(_scr, True)           # (twice: still counted once)
_v2 = _V(); _v2.over = True; _v2._drops = [["poke-ball", "common", 20]]; _scr.main.battle = _v2; collect_loot(_scr, True)
_l = loot_json(_scr, "en")
assert [(x["tier"], x["qty"]) for x in _l] == [("epic", 1), ("common", 40)], _l
assert _scr.hunt["battled"] == 2 and _scr.hunt.get("legends", 0) == 0, _scr.hunt
# revealed moves and PP: Pressure costs one more, Sleep Talk's pick costs nothing (but is revealed), a charge move once
from pokebot.engine.status_moves import execute_move as _ex
from pokebot.engine.ai import new_field as _nf
from pokebot.movedata import make_move as _mk, pp_left as _ppl, max_pp as _mx
from pokebot.activity_scene import _mon as _scene_mon
def _fresh(name, side):
    m = asyncio.new_event_loop().run_until_complete(build_pokemon(name, level=50)); m["side"] = side; return m
_a, _d = _fresh("pikachu", "player"), _fresh("hariyama", "opp")
_tk = _mk(slug="tackle", name="Tackle", power=40, type="Normal", **{"class": "physical"}, pp=35)
_a["moves"] = [_tk]; _a["pp"] = {}; _d["ability"] = "Pressure"; _f = _nf([_a], _d)
_ex(_a, _d, _tk, [], _f); assert _ppl(_a, _tk) == _mx(_tk) - 2 and _a["revealed"] == ["tackle"]
_d["ability"] = "Inner Focus"; _ex(_a, _d, _tk, [], _f); assert _ppl(_a, _tk) == _mx(_tk) - 3
_st = _mk(slug="sleep-talk", name="Sleep Talk", type="Normal", **{"class": "status"}, effect="sleep-talk", target="user", pp=10)
_s, _o = _fresh("gengar", "opp"), _fresh("pikachu", "player")
_s["moves"] = [_st, _tk]; _s["pp"] = {}; _s["status"], _s["status_turns"] = "slp", 3; _f = _nf([_o], _s)
_ex(_s, _o, _st, [], _f)
assert _s["revealed"] == ["sleep-talk", "tackle"] and _ppl(_s, _tk) == _mx(_tk), (_s.get("revealed"), _s["pp"])
_k = _scene_mon(_s, False, "en", False)["known"]
assert [k["name"] for k in _k] == ["Sleep Talk", "Tackle"] and _k[1]["pp"] == _k[1]["max"], _k
assert _scene_mon(_s, True, "en", False)["known"] == []
# Legends Z-A / Mega Dimension stones: Meowstic's one stone gives each gender its Mega; Mega Heatran has Water Compaction
from pokebot.engine.core import mega_info as _mi
from pokebot.gamedata import MEGA_STONES as _MS
from pokebot.loot import RARITY as _RAR
assert _mi({"species": "meowstic", "held_item": "meowsticite", "gender": "F", "moves": []})["form"] == "meowstic-female-mega"
assert _mi({"species": "meowstic", "held_item": "meowsticite", "gender": "M", "moves": []})["label"] == "Mega Meowstic"
assert _mi({"species": "absol", "held_item": "absolite-z", "moves": []})["label"] == "Mega Absol Z"
assert ABILITY_FIXES["heatran-mega"] == ("Water Compaction",)
assert all(s in _RAR for s in _MS), [s for s in _MS if s not in _RAR]          # every stone drops somewhere
assert _RAR["baxcalibrite"] == _RAR["lucarionite-z"] == "legendary" and _RAR["golisopite"] == "epic"
assert not {"darkranite", "magearnite", "zeraorite", "tatsugirinite", "zygardite"} & set(_MS)   # waiting for M-D
# the Activity's invitations: only the app's own launch messages count (the newest one per channel is kept)
from pokebot.gateway import is_invite
class _O:
    def __init__(self, **kw): self.__dict__.update(kw)
_inv = _O(author=_O(id=1), content="", embeds=[], attachments=[], components=[], interaction=_O(name="Launch"), interaction_metadata=None)
assert is_invite(_inv, 1) and not is_invite(_inv, 2)
assert not is_invite(_O(**{**_inv.__dict__, "content": "hi"}), 1) and not is_invite(_O(**{**_inv.__dict__, "interaction": _O(name="raid")}), 1)
# the newest invitation stays while someone is inside that channel's Activity (it pings with the channel id)
import time as _time
from pokebot.gateway import still_open
from pokebot import activity_api as _AA
_inv2 = _O(**{**_inv.__dict__, "channel": _O(id=55)})
_AA.OPEN_CHANNELS[55] = _time.time(); assert still_open(_inv2, True) and not still_open(_inv2, False)
_AA.OPEN_CHANNELS[55] = _time.time() - 600; assert not still_open(_inv2, True)
# items on box Pokemon: the Activity's use / hold send "box N", and party_target finds that box slot
from pokebot.activity_actions import ACTIONS as _ACT
assert _ACT["use"][2]({"item": "adamant-mint", "box_slot": 3})[1] == {"options": "box 3"}
assert _ACT["use"][2]({"item": "silver-bottle-cap", "box_slot": 3, "stat": "speed"})[1] == {"options": "speed box 3"}
assert _ACT["hold"][2]({"item": "leftovers", "slot": 2})[1] == {"slot": "2"}
from pokebot.ownership import party_target as _pt
from pokebot.database import db as _db
class _Ctx:
    def __init__(self): self.author = type("A", (), {"id": 601})(); self.sent = []
    async def send(self, text=None, **kw): self.sent.append(text)
with _db() as c:
    c.execute("DELETE FROM pokedex WHERE user_id = 601")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, box_slot, ivs, evs, moves) "
              "VALUES (601, 1, 25, 'pikachu', 5, 4, '{}', '{}', '[]')")
_c = _Ctx()
assert run(_pt(_c, "box 4"))["pokemon_name"] == "pikachu" and run(_pt(_c, "box 9")) is None and "Box Slot #9" in _c.sent[-1]
# move hints (the Activity's move buttons): type, effectiveness, and an immunity from a REVEALED ability only
from pokebot.engine.hints import move_hint
_g = asyncio.new_event_loop().run_until_complete(build_pokemon("gengar", level=50))
_h = asyncio.new_event_loop().run_until_complete(build_pokemon("hariyama", level=50))
_quake = make_move(slug="earthquake", name="Earthquake", power=100, type="Ground", **{"class": "physical"})
_punch = make_move(slug="close-combat", name="Close Combat", power=120, type="Fighting", **{"class": "physical"})
_g["ability"], _g["ability_revealed"] = "Levitate", False
assert move_hint(_h, _g, _quake, {})["mult"] == 2 and move_hint(_h, _g, _quake, {})["immune"] is None   # not known yet
_g["ability_revealed"] = True
_x = move_hint(_h, _g, _quake, {}); assert _x["immune"] == "Levitate" and _x["mult"] == 0, _x
_x = move_hint(_h, _g, _punch, {}); assert _x["immune"] == "type" and _x["mult"] == 0, _x
_h["ability"] = "Scrappy"; assert move_hint(_h, _g, _punch, {})["mult"] == 0.5
# the move buttons show the real power: Tough Claws x1.3 on contact moves, Technician on weak ones
from pokebot.builder import move_label as _ml
from pokebot.engine.damage import shown_power as _sp
_tk2 = make_move(slug="tackle", name="Tackle", power=40, type="Normal", **{"class": "physical"}, makes_contact=True)
_h["ability"] = "Tough Claws"; assert _sp(_h, _g, _tk2, {}) == 52 and "(52 PWR*)" in _ml(_tk2, _h, _g, {})
_h["ability"] = "Technician"; assert _sp(_h, _g, _tk2, {}) == 60
_h["ability"] = "Guts"; assert "(40 PWR)" in _ml(_tk2, _h, _g, {})
# Battle Bond (Gen 7): Greninja's second ability; Ash-Greninja after a KO
from pokebot.api import ABILITY_FIXES as _AF
from pokebot.gamedata import BATTLE_FORMS as _BF
assert _AF["greninja"] == ("Torrent", "Battle Bond") and _BF["greninja"] == {"ash": "greninja-ash"}
# Battle Bond is the event Greninja's: never rolled, always male and not shiny, no Capsule / Patch into or out of it
from pokebot import quintetos as _QT
_base = {"std_abilities": ["Torrent", "Battle Bond"], "hidden_abilities": ["Protean"]}
_row = {"ivs": "{}", "nature": "Hardy", "ability": "Battle Bond", "is_hidden_ability": 0, "gender": "M"}
for _to in ("Torrent", "Protean"):                                  # (Quintetos: never out of Battle Bond...)
    try: _QT.plan(_row, _base, 0, {"ability": _to}); raise AssertionError(_to)
    except _QT.EditError: pass
try: _QT.plan({**_row, "ability": "Torrent"}, _base, 0, {"ability": "Battle Bond"}); raise AssertionError("into")
except _QT.EditError: pass                                           # ...nor into it
# Battle Bond Greninja never Mega Evolves (a Greninjite does nothing on it)
from pokebot.engine.core import mega_info as _mi2
assert _mi2({"species": "greninja", "held_item": "greninjite", "ability": "Battle Bond", "moves": []}) is None
assert _mi2({"species": "greninja", "held_item": "greninjite", "ability": "Protean", "moves": []})["form"] == "greninja-mega"
# Light Ball: Pikachu's Attack and Sp. Atk doubled (nobody else's)
from pokebot.engine.damage import calc_damage as _cd
_pk = asyncio.new_event_loop().run_until_complete(build_pokemon("pikachu", level=50))
_tgt = asyncio.new_event_loop().run_until_complete(build_pokemon("hariyama", level=50)); _tgt["side"] = "opp"
random.seed(4); _plain = _cd(_pk, _tgt, _tk2, False, {})[0]
_pk["held_item"] = "light-ball"; random.seed(4); assert _cd(_pk, _tgt, _tk2, False, {})[0] > 1.8 * _plain, _plain
_h["held_item"] = "light-ball"; _h["ability"] = "Guts"; random.seed(4); _x1 = _cd(_h, _tgt, _tk2, False, {})[0]
_h["held_item"] = None; random.seed(4); assert _cd(_h, _tgt, _tk2, False, {})[0] == _x1
# Born to Rule (custom): always crits (x2.25), blocks priority and status moves, the Royal Aura neutralises Water weaknesses;
# Twin Magnum: 2 hits, each critical hit lowers Sp. Def by 2
from pokebot.engine.core import apply_on_entry_abilities as _entry, avoids_move as _avoid
from pokebot.engine.execution import use_attack as _ua, priority_blocked as _pb2
from pokebot.engine.restrictions import crit_chance_for as _ccf
import pokebot.app as _app
_app.load_features()
_q = asyncio.new_event_loop().run_until_complete(build_pokemon("pikachu", level=100)); _q["ability"], _q["types"] = "Born to Rule", ["Water"]
_w = asyncio.new_event_loop().run_until_complete(build_pokemon("hariyama", level=100)); _w["side"] = "opp"
_w["max_hp"] = _w["current_hp"] = 99999
_fr = new_field([_q], _w); _lg = []
_entry(_q, _w, _lg, _fr); assert _fr["primal"] == "royal", _lg
assert _lg[0].startswith("All kneel!") and not any("breaks the mold" in l for l in _lg), _lg
from pokebot.i18n import tr as _tr
assert _tr(_lg[0], "es").startswith("¡Todos de rodillas! Pikachu asciende al trono"), _tr(_lg[0], "es")
_twin = make_move(slug="twin-magnum", name="Twin Magnum", power=100, type="Water", **{"class": "special"}, min_hits=2, max_hits=2,
                  crit_drop=[{"stat": "spd", "change": -2}])
assert _ccf(_q, _w, _twin, _fr) == 1.0
_lg = []; _ua(_q, _w, _twin, _lg, _fr); assert _w["stat_stages"]["spd"] == -4, _lg
_bolt = make_move(slug="thunderbolt", name="Thunderbolt", power=90, type="Electric", **{"class": "special"})
assert move_hint(_w, _q, _bolt, _fr)["mult"] == 1.0                  # Electric on Water: neutral in the Royal Aura
_qa = make_move(slug="quick-attack", name="Quick Attack", power=40, type="Normal", **{"class": "physical"}, priority=1)
_tw = make_move(slug="thunder-wave", name="Thunder Wave", type="Electric", **{"class": "status"}, effect="ailment", arg="par")
assert _pb2(_w, _q, _qa, _fr) == "Born to Rule" and _avoid(_w, _q, _tw, _fr)
# Showdown's Gen 5 sprites: PokeAPI names -> Showdown sprite ids
from pokebot.activity_api import showdown_id as _sid, SPRITE_PARTS as _SP
assert [_sid(a, b) for a, b in (("mr-mime", "mr-mime"), ("charizard", "charizard-mega-x"), ("necrozma", "necrozma-dusk"),
        ("landorus", "landorus-incarnate"), ("meowstic", "meowstic-female"), ("pikachu", "pikachu-kalos-cap"),
        ("ogerpon", "ogerpon-wellspring-mask"), ("greninja", "greninja-ash"))] == \
    ["mrmime", "charizard-megax", "necrozma-duskmane", "landorus", "meowstic-f", "pikachu-kalos", "ogerpon-wellspring", "greninja-ash"]
assert [_sid(a, b) for a, b in (("darmanitan", "darmanitan-galar-standard"), ("darmanitan", "darmanitan-galar-zen"),
        ("tauros", "tauros-paldea-aqua-breed"), ("growlithe", "growlithe-hisui"))] == \
    ["darmanitan-galar", "darmanitan-galarzen", "tauros-paldeaaqua", "growlithe-hisui"]
# "ice" is only Eiscue's default (Ice Face); Calyrex's Ice Rider has its own picture (it showed as plain Calyrex)
assert [_sid(a, b) for a, b in (("calyrex", "calyrex-ice"), ("calyrex", "calyrex-shadow"), ("eiscue", "eiscue-ice"),
        ("eiscue", "eiscue-noice"))] == ["calyrex-ice", "calyrex-shadow", "eiscue", "eiscue-noice"]


# a regional form with no animated picture shows its own still one, never the base species' animation
async def _regional_sprite():
    import pokebot.activity_api as _AA
    asked = []

    class _C:
        def __init__(self, body): self.body = body
        async def iter_chunked(self, n):
            yield self.body

    class _R:
        def __init__(self, path):
            self.status = 200 if path.endswith("gen5/growlithe-hisui.png") or path.endswith("gen5ani/growlithe.gif") else 404
            self.content = _C(path.rsplit("/", 2)[-2].encode() + b"/" + path.rsplit("/", 1)[-1].encode())
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False

    class _S:
        def get(self, url, **kw):
            asked.append(url)
            return _R(url)

    async def _base(dex): return {"species": "growlithe", "name": "growlithe-hisui"}
    async def _sess(): return _S()
    old = _AA.get_pokemon_base, _AA.get_session
    _AA.get_pokemon_base, _AA.get_session = _base, _sess
    try:
        got = await _AA.gen5_sprite("https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/10229.png", True)
        assert got == b"gen5/growlithe-hisui.png", (got, asked)     # its own still one, not Kanto Growlithe's animation
    finally:
        _AA.get_pokemon_base, _AA.get_session = old
asyncio.run(_regional_sprite())
assert _SP.search("https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/showdown/back/shiny/25.gif").groups() == ("back/", "shiny/", "25")
# balls: a throw line carries that ball's picture; a caught Pokemon remembers its ball (its send-out animation)
from pokebot.activity_scene import THROW as _TH, ball_sprite as _bs
assert _TH.search("Ash threw a Great Ball!").group("ball") == "Great Ball"
assert _bs("Great Ball").endswith("/sprites/items/great-ball.png") and _bs("Poke Ball").endswith("/items/poke-ball.png")
from pokebot.ownership import add_pokemon as _addp
from pokebot.builder import pokemon_from_row as _pfr, OWNED_COLS as _OC
_bp = asyncio.new_event_loop().run_until_complete(build_pokemon("pikachu", level=5)); _bp["caught_ball"] = "quick-ball"
with _db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins, next_poke_id) VALUES (611, 'Brock', 0, 1)")
    c.execute("DELETE FROM pokedex WHERE user_id = 611")
    _nid, _, _ = _addp(c, 611, _bp)
    _row = c.execute(f"SELECT {_OC} FROM pokedex WHERE user_id = 611 AND id = ?", (_nid,)).fetchone()
assert _row["ball"] == "quick-ball" and asyncio.new_event_loop().run_until_complete(_pfr(_row))["ball"] == "quick-ball"
# battle music (Showdown's tracks): gyms, Elite Four, Champion, bosses, PvP, wild by generation
from pokebot import music as _MU
class _GymBattleView: pass
class _BossBattleView: pass
_GymBattleView.__name__, _BossBattleView.__name__ = "GymBattleView", "BossBattleView"
_gv = _GymBattleView(); _gv.boss_key = "brock"; assert _MU.track_for(_gv, 1) == "bw2-kanto-gym-leader"
_gv.boss_key = "lorelei"; assert _MU.track_for(_gv, 1) == "spl-elite4"
_gv.boss_key = "blue"; assert _MU.track_for(_gv, 1) == "bw2-rival"
_bv = _BossBattleView(); _bv.boss_key = "ash"; assert _MU.track_for(_bv, 1) == "xy-rival"
class _Wild: pass
_wv = _Wild(); _wv.opp = {"id": 393}; assert _MU.track_for(_wv, 999123) == "dpp-trainer"          # Piplup: gen 4
_wv.opp = {"id": 25}; assert _MU.music_url(_wv, 999123) == "/api/music/hgss-kanto-trainer.mp3"
# cries (Showdown's): the form's own, and the species' as a fallback
from pokebot.activity_scene import _cries
assert _cries({"species": "charizard", "form": "mega", "forms": {"mega": {"name": "charizard-mega-x"}}}) == \
    {"cry": "/api/cry/charizard-megax.mp3", "cry_base": "/api/cry/charizard.mp3"}
assert _cries({"species": "mr-mime", "forms": {"base": {"name": "mr-mime"}}})["cry"] == "/api/cry/mrmime.mp3"
# Crowned Zacian / Zamazenta: Iron Head is Behemoth Blade / Bash (learnset and moves), and back without the item
from pokebot.builder import form_moves
_crown = {"name": "zacian-crowned", "species": "zacian", "levelup": {"iron-head": 1, "slash": 7}, "other": ["close-combat"]}
_b, _m = form_moves(_crown, ["iron-head", {"slug": "close-combat"}])
assert _m == ["behemoth-blade", {"slug": "close-combat"}] and _b["levelup"] == {"behemoth-blade": 1, "slash": 7} and "iron-head" not in _b["other"]
_b, _m = form_moves({**_crown, "levelup": {}}, [])
assert "behemoth-blade" in _b["other"]                                 # even when PokeAPI's list lacks Iron Head
_b, _m = form_moves({"name": "zacian", "species": "zacian", "levelup": {}, "other": []}, ["behemoth-blade", "crunch"])
assert _m == ["iron-head", "crunch"]
_b, _m = form_moves({"name": "zamazenta-crowned", "species": "zamazenta", "levelup": {}, "other": ["iron-head"]}, ["iron-head"])
assert _m == ["behemoth-bash"] and _b["other"] == ["behemoth-bash"]
assert form_moves({"name": "pikachu", "species": "pikachu"}, ["iron-head"])[1] == ["iron-head"]
print("SESSION BUG TESTS PASSED")
