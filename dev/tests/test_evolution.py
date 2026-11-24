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
print("EVOLUTION TESTS PASSED")
