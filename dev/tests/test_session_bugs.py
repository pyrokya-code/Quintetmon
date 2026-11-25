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
print("SESSION BUG TESTS PASSED")
