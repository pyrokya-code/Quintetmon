"""Evolution rules (evolution.detail_requirements / evolution_options_from_node) and !evolve's argument parsing: an
evolution at a level needs that level, any other way (stones, items, friendship, trades, moves, places, time) needs
nothing, gender still counts, every possible branch is offered, and regional lines stay apart."""
from fakes import *  # noqa: F401,F403
from pokebot.evolution import detail_requirements, evolution_options_from_node
from pokebot.cmds.evolution import split_evolve_args
from pokebot.gamedata import GENDER_FEMALE, GENDER_MALE

def lvl(n=None, **kw): return {"trigger": {"name": "level-up"}, "min_level": n, **kw}
def item(slug, **kw): return {"trigger": {"name": "use-item"}, "item": {"name": slug}, **kw}
def info(**kw): return {"level": 50, "gender": GENDER_MALE, "form": None, **kw}
def node(*branches): return {"evolves_to": [{"species": {"name": n}, "evolution_details": d} for n, d in branches]}
def targets(n, i): return sorted(evolution_options_from_node(n, i))

# a level: only the level counts (time of day, Tyrogue's stats, the party... don't)
cosmoem = node(("solgaleo", [lvl(53, time_of_day="day")]), ("lunala", [lvl(53, time_of_day="night")]))
assert targets(cosmoem, info(level=53)) == ["lunala", "solgaleo"] and targets(cosmoem, info(level=52)) == []
tyrogue = node(("hitmonlee", [lvl(20, relative_physical_stats=1)]), ("hitmonchan", [lvl(20, relative_physical_stats=-1)]),
               ("hitmontop", [lvl(20, relative_physical_stats=0)]))
assert targets(tyrogue, info(level=20)) == ["hitmonchan", "hitmonlee", "hitmontop"] and targets(tyrogue, info(level=19)) == []
assert detail_requirements(lvl(32, party_type={"name": "dark"}), info(level=32))
assert not detail_requirements(lvl(32, party_type={"name": "dark"}), info(level=31))
# any other way: nothing needed, at any level
eevee = node(("vaporeon", [item("water-stone")]), ("espeon", [lvl(None, min_happiness=160, time_of_day="day")]),
             ("sylveon", [lvl(None, min_affection=2, known_move_type={"name": "fairy"})]),
             ("leafeon", [lvl(None, location={"name": "eterna-forest"}), item("leaf-stone")]))
assert targets(eevee, info(level=2)) == ["espeon", "leafeon", "sylveon", "vaporeon"]
assert detail_requirements({"trigger": {"name": "trade"}, "held_item": {"name": "metal-coat"}}, info(level=1))
assert detail_requirements({"trigger": {"name": "tower-of-darkness"}}, info(level=1))
assert detail_requirements(lvl(None, known_move={"name": "ancient-power"}), info(level=1))
assert not detail_requirements({"trigger": {"name": "shed"}}, info())                   # no free Shedinja
# gender still counts
gallade = node(("gallade", [item("dawn-stone", gender=2)]), ("gardevoir", [lvl(30)]))
assert targets(gallade, info(level=30)) == ["gallade", "gardevoir"]
assert targets(gallade, info(level=30, gender=GENDER_FEMALE)) == ["gardevoir"]
assert not detail_requirements(lvl(20, gender=1), info(gender=GENDER_MALE))
# regional variants: Sneasler only for Hisuian Sneasel; Burmy's "burmy-plant" form name still matches Burmy
sneasel = node(("weavile", [lvl(None, held_item={"name": "razor-claw"}, required_pokemon_form={"name": "sneasel"})]),
               ("sneasler", [lvl(None, held_item={"name": "razor-claw"}, required_pokemon_form={"name": "sneasel-hisui"})]))
assert targets(sneasel, info(form="sneasel")) == ["weavile"]
assert targets(sneasel, info(form="sneasel-hisui")) == ["sneasler"]
assert detail_requirements(lvl(20, gender=1, required_pokemon_form={"name": "burmy-plant"}), info(form="burmy", gender=GENDER_FEMALE))

assert split_evolve_args(None) == (None, None)
assert split_evolve_args("2") == (None, "2")
assert split_evolve_args("lunala") == ("lunala", None)
assert split_evolve_args("lunala 3") == ("lunala", "3")
assert split_evolve_args("mr mime 4") == ("mr mime", "4")
assert split_evolve_args("box 14") == (None, "box 14")                 # a boxed Pokemon
assert split_evolve_args("gallade caja 3") == ("gallade", "box 3")
from pokebot.activity_actions import ACTIONS
_cmd, _, _args = ACTIONS["evolve"]
assert _args({"box_slot": 14})[1]["args"] == "box 14" and _args({"slot": 2, "target": "gallade"})[1]["args"] == "gallade 2"

# ---- regional forms: a Pokemon with no form of a region -> also its evolution's form of it (a choice); regional -> its own
import asyncio as _aio
import pokebot.evolution as EV
from pokebot.evolution import evolution_label, with_regional_forms
FORMS_THERE = {"goodra-hisui", "sliggoo-hisui", "raichu-alola", "ninetales-alola", "vulpix-alola"}
async def _base(name): return {"name": name} if name in FORMS_THERE else None
EV.get_pokemon_base = _base
def _run(c): return _aio.new_event_loop().run_until_complete(c)
assert _run(with_regional_forms("goomy", "goomy", ["sliggoo"])) == ["sliggoo", "sliggoo-hisui"]       # a choice
assert _run(with_regional_forms("sliggoo", "sliggoo-hisui", ["goodra"])) == ["goodra-hisui"]
assert _run(with_regional_forms("sliggoo", "sliggoo", ["goodra"])) == ["goodra"]
assert _run(with_regional_forms("pikachu", "pikachu", ["raichu"])) == ["raichu", "raichu-alola"]
assert _run(with_regional_forms("vulpix", "vulpix", ["ninetales"])) == ["ninetales"]     # Alolan Vulpix's, not its
assert _run(with_regional_forms("pikachu", "pikachu", [])) == []                    # not ready: no regional either
node = {"evolves_to": [{"species": {"name": "weavile"}, "evolution_details": [{"min_level": None}]},
                       {"species": {"name": "sneasler"}, "evolution_details": [{"required_pokemon_form": {"name": "sneasel-hisui"}}]}]}
assert _run(with_regional_forms("sneasel", "sneasel-hisui", ["weavile", "sneasler"], node)) == ["sneasler"]
assert _run(with_regional_forms("sneasel", "sneasel", ["weavile"], node)) == ["weavile"]
assert evolution_label("sliggoo-hisui") == "Hisuian Sliggoo" and evolution_label("raichu-alola") == "Alolan Raichu"
assert evolution_label("weavile") == "Weavile"
print("regional ok")
# moves learned on evolution (PokeAPI: level-up at level 0) can be learned at any level, and come with the evolution
from pokebot.builder import build_move_entries, evolution_moves, learnable_names
mon = {"level": 20, "levelup": {"spirit-shackle": 0, "leafage": 1, "razor-leaf": 9, "leaf-blade": 50},
       "other_moves": ["toxic"], "moves": [{"slug": "leafage"}]}
names = learnable_names(mon)
assert "spirit-shackle" in names and "razor-leaf" in names and "leaf-blade" not in names, names
assert evolution_moves(mon) == ["spirit-shackle"] and evolution_moves({**mon, "moves": ["spirit-shackle"]}) == []
mv = lambda slug, power=0: {"slug": slug, "name": slug, "power": power}
entries = build_move_entries(mon, [mv("spirit-shackle", 80), mv("razor-leaf", 55), mv("toxic")])
assert [e["slug"] for e in entries] == ["spirit-shackle", "razor-leaf", "toxic"], entries     # level-0 first, a TM last
print("evolution moves ok")
# the Pokemon page: what it can evolve into now, and what the others still need
async def _b2(key):
    return {"kirlia": {"name": "kirlia", "species": "kirlia"}, "charizard": {"name": "charizard", "species": "charizard"}}.get(key)
_nodes = {"kirlia": {"evolves_to": [{"species": {"name": "gardevoir"}, "evolution_details": [{"min_level": 30}]},
                                   {"species": {"name": "gallade"}, "evolution_details": [{"gender": 2, "item": {"name": "dawn-stone"}}]}]},
          "charizard": {"evolves_to": []}}
async def _node(name): return _nodes.get(name)
EV.get_pokemon_base, EV.evolution_node = _b2, _node
assert _run(EV.evolution_status("charizard", 50, "M")) is None
st = _run(EV.evolution_status("kirlia", 12, "F"))
assert st["ready"] == [] and st["later"] == [{"target": "Gardevoir", "level": 30, "gender": None},
                                             {"target": "Gallade", "level": None, "gender": "M"}], st
st = _run(EV.evolution_status("kirlia", 31, "M"))
assert st["ready"] == ["Gardevoir", "Gallade"] and st["later"] == [], st
print("evolution status ok")

print("EVOLUTION TESTS PASSED")
