"""!box: sort:<order> (with filters), First / Last buttons, header in English and Spanish."""
import asyncio, json
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot.bot import bot
from pokebot.boxfilter import parse_box_args, sort_rows
from pokebot.i18n import install_hooks, set_pref, tr_embed, use_user


def run(coro): return asyncio.new_event_loop().run_until_complete(coro)


class Ctx:
    def __init__(self, uid=61): self.author = Obj(id=uid, name="boxer", display_name="boxer"); self.guild = None; self.sent = []
    async def send(self, content=None, **kw): self.sent.append((content, kw))


IV = lambda n: json.dumps({k: n for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")})
# box slot, dex, name, level, nature, ability, shiny, ivs
MONS = [(1, 25, "Pikachu", 30, "Timid", "Static", 0, IV(10)),
        (2, 1, "Bulbasaur", 5, "Adamant", "Overgrow", 1, IV(31)),
        (3, 150, "Mewtwo", 70, "Modest", "Pressure", 0, IV(20)),
        (4, 25, "Pikachu", 12, "Bold", "Lightning Rod", 0, IV(0))]
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (61, 'boxer', 0)")
    for i, (box, dex, name, lvl, nature, ability, shiny, ivs) in enumerate(MONS, start=1):
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, exp, moves, ivs, evs, nature, friendship, "
                  "box_slot, shiny, ability, gender) VALUES (61, ?, ?, ?, ?, 0, '[]', ?, '{}', ?, 70, ?, ?, ?, '-')",
                  (i, dex, name, lvl, ivs, nature, box, shiny, ability))
    rows = c.execute("SELECT * FROM pokedex WHERE user_id = 61").fetchall()

slots = lambda text: [r["box_slot"] for r in sort_rows(rows, parse_box_args(text))]

# ---- every order, its default direction, flipping it, and the Spanish words ----
assert slots("") == [1, 2, 3, 4]
assert slots("sort:level") == [3, 1, 4, 2]                 # highest first
assert slots("sort:level:asc") == [2, 4, 1, 3]
assert slots("orden:nivel") == slots("sort:lvl") == slots("sort:level")
assert slots("sort:dex") == [2, 1, 4, 3]                   # ties (two #25) keep box slot order
assert slots("sort:dex:desc") == [3, 1, 4, 2]
assert slots("sort:name") == [2, 3, 1, 4]
assert slots("sort:nature") == [2, 4, 3, 1]                # Adamant, Bold, Modest, Timid
assert slots("orden:habilidad") == [4, 2, 3, 1]            # Lightning Rod, Overgrow, Pressure, Static
assert slots("sort:iv") == [2, 3, 1, 4]
assert slots("sort:shiny")[0] == 2
assert slots("sort:recent") == [4, 3, 2, 1]
flt = parse_box_args("pikachu sort:level 2")               # filters, order and page together
assert flt.include == ["pikachu"] and flt.sort == "level" and flt.page == 2
assert parse_box_args("sort:banana").bad_sort == "banana"
print("sorting ok")

# ---- the command: sorted lines keep their real Box Slot; unknown order is explained ----
ctx = Ctx(); run(bot.get_command("box").callback(ctx, args="sort:level"))
embed, view = ctx.sent[0][1]["embed"], ctx.sent[0][1]["view"]
lines = embed.fields[0].value.split("\n")
assert "Box Slot #3" in lines[0] and "Mewtwo" in lines[0] and "Box Slot #2" in lines[-1], lines
assert "Sorted by **level**, highest first." in embed.description, embed.description
ctx = Ctx(); run(bot.get_command("box").callback(ctx, args="sort:banana"))
assert "can't sort by **banana**" in ctx.sent[0][0] and "`level`" in ctx.sent[0][0], ctx.sent
print("command ok")

# ---- Spanish header (written in Spanish directly) and the rest of the description translated around it ----
install_hooks(); set_pref(61, "es", True); use_user(61)
ctx = Ctx(); run(bot.get_command("box").callback(ctx, args="orden:nivel"))
es = tr_embed(ctx.sent[0][1]["embed"], "es")
assert "Ordenado por **nivel**, de mayor a menor." in es.description and "Pokémon guardados" in es.description, es.description
set_pref(61, "en", True); use_user(61)
print("spanish ok")

# ---- First / Last buttons ----
from pokebot.views.collection import BoxView
many = [dict(rows[0], box_slot=i) for i in range(1, 50)]   # 49 Pokemon = 4 pages
view = BoxView(61, "boxer", many)
labels = [b.label for b in view.children]
assert labels == ["<< First", "< Prev", "Next >", "Last >>"], labels
assert view.first_btn.disabled and view.prev_btn.disabled and not view.last_btn.disabled


class Inter:
    def __init__(self, uid): self.user = Obj(id=uid); self.response = self; self.edited = []
    async def edit_message(self, **kw): self.edited.append(kw)
    async def send_message(self, *a, **kw): self.edited.append(("refused", a))


run(view.last_btn.callback(Inter(61)))
assert view.page == 3 and view.last_btn.disabled and view.next_btn.disabled and not view.first_btn.disabled
run(view.first_btn.callback(Inter(61)))
assert view.page == 0
other = Inter(99); run(view.last_btn.callback(other))
assert view.page == 0 and other.edited[0][0] == "refused"   # someone else's box: nothing moves
# ---- held items: filter (any / none / which one, English or Spanish words), sort, and the line in !box ----
from pokebot.boxfilter import matches
with db() as c:
    c.execute("UPDATE pokedex SET held_item = 'leftovers' WHERE user_id = 61 AND box_slot = 2")
    c.execute("UPDATE pokedex SET held_item = 'life-orb' WHERE user_id = 61 AND box_slot = 3")
    c.execute("UPDATE pokedex SET held_item = 'pikanium-z' WHERE user_id = 61 AND box_slot = 4")
    rows = c.execute("SELECT * FROM pokedex WHERE user_id = 61").fetchall()
found = lambda text: sorted(r["box_slot"] for r in rows if matches(r, parse_box_args(text)))
assert found("item") == [2, 3, 4] and found("objeto") == [2, 3, 4]
assert found("noitem") == [1] and found("sinobjeto") == [1]
assert found("item:leftovers") == [2] and found("objeto:orb") == [3] and found("item:life-orb") == [3]
assert found("item:pikanium") == [4] and found("item:nothing-like-this") == []
assert found("pikachu item") == [4] and parse_box_args("item:orb").describe() == "holding orb"
assert [r["box_slot"] for r in sort_rows(rows, parse_box_args("sort:item"))] == [2, 3, 4, 1]   # A-Z, nothing held last
assert parse_box_args("orden:objeto").sort == "item"
from pokebot.items import item_icon_url
assert item_icon_url("leftovers").endswith("/items/leftovers.png") and item_icon_url("pikanium-z").endswith("/pikanium-z--held.png")
lines = BoxView(61, "boxer", sort_rows(rows, parse_box_args(""))).make_embed().description or ""
lines += " ".join(f.value for f in BoxView(61, "boxer", sort_rows(rows, parse_box_args(""))).make_embed().fields)
assert "🎒 Leftovers" in lines and "🎒 Life Orb" in lines, lines
print("held items ok")
# ability, hidden ability, nature, gender, IVs (total, perfect, per stat) and level
import json as _json
from pokebot.boxfilter import parse_box_args as _pb, matches as _m
_iv = lambda **kw: _json.dumps({**{k: 31 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")}, **kw})
_rows = [
    {"pokemon_id": 92, "pokemon_name": "gastly", "shiny": 0, "ability": "Levitate", "is_hidden_ability": 0, "nature": "Timid",
     "gender": "M", "level": 30, "ivs": _iv(attack=0), "held_item": None},
    {"pokemon_id": 94, "pokemon_name": "gengar", "shiny": 0, "ability": "Cursed Body", "is_hidden_ability": 1, "nature": "Modest",
     "gender": "F", "level": 70, "ivs": _iv(), "held_item": None},
    {"pokemon_id": 25, "pokemon_name": "pikachu", "shiny": 0, "ability": "Static", "is_hidden_ability": 0, "nature": "Jolly",
     "gender": "M", "level": 10, "ivs": _iv(hp=0, attack=5, speed=10), "held_item": None}]
_f = lambda q: [r["pokemon_name"] for r in _rows if _m(r, _pb(q))]
assert _f("ability:levitate") == ["gastly"] and _f("habilidad:cursed-body") == ["gengar"] and _f("ha") == ["gengar"]
assert _f("nature:timid") == ["gastly"] and _f("hembra") == ["gengar"] and _f("male") == ["gastly", "pikachu"]
assert _f("6iv") == ["gengar"] and _f("5iv") == ["gastly", "gengar"] and _f("iv>=180") == ["gengar"]
assert _f("atk:0") == ["gastly"] and _f("spe<=10") == ["pikachu"] and _f("lv>=30") == ["gastly", "gengar"] and _f("nv<20") == ["pikachu"]
assert _f("ha 6iv lv>=50 gengar") == ["gengar"] and _pb("atk:0").active
_none = {**_rows[2], "pokemon_name": "pichu", "ivs": _json.dumps({k: 30 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")})}
assert [r["pokemon_name"] for r in _rows + [_none] if _m(r, _pb("0iv"))] == ["pichu"]          # 0iv: none at 31
assert len([r for r in _rows + [_none] if _m(r, _pb("!0iv"))]) == 3 and _pb("0iv").active and _pb("0iv").describe() == "no perfect IVs"
print("box filters ok")
# "!word": the opposite of any filter word
from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET as _LEG
_leg = next(iter(_LEG))
_R = [{"pokemon_id": 25, "pokemon_name": "pikachu", "shiny": 1, "is_hidden_ability": 0, "gender": "F", "favorite": 1,
       "held_item": "leftovers", "nature": "Jolly", "ivs": json.dumps({"attack": 0, "speed": 31}), "level": 5},
      {"pokemon_id": _leg, "pokemon_name": "legend", "shiny": 0, "is_hidden_ability": 1, "gender": "M", "favorite": 0,
       "held_item": None, "nature": "Timid", "ivs": json.dumps({"attack": 31, "speed": 12}), "level": 70}]
_M = lambda q: [r["pokemon_name"] for r in _R if matches(r, parse_box_args(q))]
assert _M("!legendary") == ["pikachu"] and _M("!legendario") == ["pikachu"] and _M("!shiny") == ["legend"]
assert _M("!ha") == ["pikachu"] and _M("!fav") == ["legend"] and _M("!item") == ["legend"] and _M("!female") == ["legend"]
assert _M("!nature:jolly") == ["legend"] and _M("!pikachu") == ["legend"] and _M("!atk:0") == ["legend"]
assert _M("shiny !legendary") == ["pikachu"] and _M("!shiny !legendary") == [] and _M("!5") == ["pikachu", "legend"]
f = parse_box_args("!egg:field !legendary sort:level")
assert f.needs_eggs and len(f.nots) == 2 and f.sort == "level" and "not legendary" in f.describe()
assert parse_box_args("!egg:wat").bad_egg == "wat"
print("not filters ok")
# move:<name>: species that can learn it (level-up at any level, TM, tutor, egg), partial and hyphen-free names work
import asyncio as _aio
import pokebot.api as _api
from pokebot.boxfilter import attach_needed as _attach
_LEARN = {25: {"levelup": {"thunderbolt": 26, "quick-attack": 1}, "other": ["swords-dance"]},
          94: {"levelup": {"shadow-ball": 40}, "other": ["thunderbolt", "dazzling-gleam"]}}
_old_base = _api.get_pokemon_base
async def _fake_base(dex, *a, **k):
    return _LEARN.get(dex)
_api.get_pokemon_base = _fake_base
_MR = [{"pokemon_id": 25, "pokemon_name": "pikachu", "shiny": 0}, {"pokemon_id": 94, "pokemon_name": "gengar", "shiny": 0},
       {"pokemon_id": 1, "pokemon_name": "bulbasaur", "shiny": 0}]
def _MV(q):
    f = parse_box_args(q)
    rows = _aio.run(_attach(_MR, f))
    return [r["pokemon_name"] for r in rows if matches(r, f)]
assert parse_box_args("move:earthquake").move == "earthquake" and parse_box_args("aprende:earthquake").needs_moves
assert _MV("move:thunderbolt") == ["pikachu", "gengar"] and _MV("aprende:swords-dance") == ["pikachu"]
assert _MV("move:swordsdance") == ["pikachu"] and _MV("move:gleam") == ["gengar"] and _MV("!move:thunderbolt") == ["bulbasaur"]
assert _MV("move:thunderbolt gengar") == ["gengar"] and "learns thunderbolt" in parse_box_args("move:thunderbolt").describe()
assert "learnset" not in _aio.run(_attach(_MR, parse_box_args("shiny")))[0]
_api.get_pokemon_base = _old_base
print("move filter ok")
# moves only a pre-evolution learns pass to its evolutions (Spore: Shroomish -> Breloom)
_old_species, _old_base2 = _api.get_species, _api.get_pokemon_base
_SP = {"shroomish": None, "breloom": "shroomish"}
async def _fake_species(name):
    return {"evolves_from": _SP.get(name)} if name in _SP else None
async def _fake_base2(key):
    return {"name": "shroomish", "species": "shroomish", "levelup": {"spore": 40, "tackle": 1}, "other": ["toxic"]}
_api.get_species, _api.get_pokemon_base = _fake_species, _fake_base2
_bre = _aio.run(_api.inherit_prevo_moves({"name": "breloom", "species": "breloom", "levelup": {"mach-punch": 1, "tackle": 1}, "other": []}))
assert "spore" in _bre["other"] and "toxic" in _bre["other"] and "tackle" not in _bre["other"] and _bre["levelup"] == {"mach-punch": 1, "tackle": 1}
_shr = {"name": "shroomish", "species": "shroomish", "levelup": {}, "other": []}
assert _aio.run(_api.inherit_prevo_moves(_shr)) is _shr
_api.get_species, _api.get_pokemon_base = _old_species, _old_base2
print("prevo moves ok")

# region: by the species' National Dex number (a form counts where its species is from); gen:N; unknown matches nothing
from pokebot.boxfilter import matches as _m
import pokebot.dex_registry as _dr
_old_sn = _dr.species_number
_dr.species_number = lambda pid: {10100: 26}.get(pid, pid if 1 <= pid <= 1025 else None)
_rows = {pid: {"pokemon_id": pid, "pokemon_name": n, "shiny": 0} for pid, n in
         ((25, "pikachu"), (152, "chikorita"), (10100, "raichu-alola"), (1025, "pecharunt"), (722, "rowlet"))}
_hits = lambda q: sorted(pid for pid, r in _rows.items() if _m(r, parse_box_args(q)))
assert _hits("region:kanto") == [25, 10100] and _hits("gen:1") == [25, 10100] and _hits("región:Johto") == [152]
assert _hits("region:paldea") == [1025] and _hits("gen:7") == [722] and _hits("!region:kanto") == [152, 722, 1025]
assert parse_box_args("region:narnia").bad_region == "narnia" and _hits("region:narnia") == [] and _hits("gen:10") == []
assert "from Kanto" in parse_box_args("region:kanto").describe()
_dr.species_number = _old_sn
print("region ok")
print("BOX TESTS PASSED")

# gift 🎁 (rewards: no_breed) and baby filters; a form counts as its species
from pokebot.boxfilter import parse_box_args as _P, matches as _MM
_rows = [{"pokemon_id": 172, "pokemon_name": "pichu", "shiny": 0, "no_breed": 0},
         {"pokemon_id": 240, "pokemon_name": "magby", "shiny": 0, "no_breed": 0},
         {"pokemon_id": 658, "pokemon_name": "greninja", "shiny": 0, "no_breed": 1},
         {"pokemon_id": 25, "pokemon_name": "pikachu", "shiny": 0, "no_breed": 0}]
_names = lambda q: [r["pokemon_name"] for r in _rows if _MM(r, _P(q))]
assert _names("baby") == ["pichu", "magby"] and _names("bebé") == ["pichu", "magby"]
assert _names("gift") == ["greninja"] and _names("regalo") == ["greninja"] and _names("🎁") == ["greninja"]
assert _names("!gift !baby") == ["pikachu"]
print("gift / baby filters ok")

# a plain name also matches nicknames (no prefix); "-name" / "!name" leave them out too
_rows = [{"pokemon_id": 25, "pokemon_name": "pikachu", "shiny": 0, "nickname": "Sparky"},
         {"pokemon_id": 133, "pokemon_name": "eevee", "shiny": 0, "nickname": "Señor Pika"},
         {"pokemon_id": 1, "pokemon_name": "bulbasaur", "shiny": 0, "nickname": None},
         {"pokemon_id": 4, "pokemon_name": "charmander", "shiny": 0}]
assert _names("sparky") == ["pikachu"] and _names("spark") == ["pikachu"] and _names("SPARKY") == ["pikachu"]
assert _names("pika") == ["pikachu", "eevee"] and _names("senor pika") == ["eevee"] and _names("señor") == ["eevee"]
assert _names("bulba") == ["bulbasaur"] and _names("sparky, charm") == ["pikachu", "charmander"]
assert _names("-sparky") == ["eevee", "bulbasaur", "charmander"] and _names("!sparky") == ["eevee", "bulbasaur", "charmander"]
print("nickname search ok")
