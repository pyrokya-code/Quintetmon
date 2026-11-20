"""Evolution rules (evolution.detail_requirements / evolution_options_from_node) and !evolve's argument parsing:
every branch whose requirements are met is offered, the time of day never blocks one, conditions the bot can't model
are skipped, and the ones it can (Tyrogue's stats, moves, party, items) are checked."""
from fakes import *  # noqa: F401,F403
from pokebot.evolution import detail_requirements, evolution_options_from_node
from pokebot.cmds.evolution import split_evolve_args
from pokebot.gamedata import GENDER_FEMALE, GENDER_MALE

def lvl(n=None, **kw): return {"trigger": {"name": "level-up"}, "min_level": n, **kw}
def info(**kw):
    base = {"level": 50, "friendship": 70, "gender": GENDER_MALE, "attack": 100, "defense": 100, "moves": set(),
            "move_types": set(), "party_species": set(), "party_types": set(), "items": set()}
    return {**base, **kw}
def node(*branches): return {"evolves_to": [{"species": {"name": n}, "evolution_details": d} for n, d in branches]}
def targets(n, i): return sorted(o["target"] for o in evolution_options_from_node(n, i))

# Cosmoem: Solgaleo by day, Lunala by night -> both offered, at any hour
cosmoem = node(("solgaleo", [lvl(53, time_of_day="day")]), ("lunala", [lvl(53, time_of_day="night")]))
assert targets(cosmoem, info(level=53)) == ["lunala", "solgaleo"]
assert targets(cosmoem, info(level=52)) == []
# Wurmple: both at level 7 (random in the games)
assert targets(node(("silcoon", [lvl(7)]), ("cascoon", [lvl(7)])), info(level=7)) == ["cascoon", "silcoon"]
# Tyrogue: Attack vs Defense
tyrogue = node(("hitmonlee", [lvl(20, relative_physical_stats=1)]), ("hitmonchan", [lvl(20, relative_physical_stats=-1)]),
               ("hitmontop", [lvl(20, relative_physical_stats=0)]))
assert targets(tyrogue, info(level=20, attack=60, defense=40)) == ["hitmonlee"]
assert targets(tyrogue, info(level=20, attack=40, defense=60)) == ["hitmonchan"]
assert targets(tyrogue, info(level=20, attack=50, defense=50)) == ["hitmontop"]
# a known move, a move type, the party
assert not detail_requirements(lvl(None, known_move={"name": "ancient-power"}), info())[0]
assert detail_requirements(lvl(None, known_move={"name": "ancient-power"}), info(moves={"ancient-power"}))[0]
assert detail_requirements(lvl(None, min_affection=2, known_move_type={"name": "fairy"}), info(friendship=160, move_types={"fairy"}))[0]
assert not detail_requirements(lvl(None, min_affection=2, known_move_type={"name": "fairy"}), info(friendship=100, move_types={"fairy"}))[0]
assert detail_requirements(lvl(None, party_species={"name": "remoraid"}), info(party_species={"remoraid"}))[0]
assert not detail_requirements(lvl(32, party_type={"name": "dark"}), info(party_types={"fire"}))[0]
# things the bot can't model never block: upside down, places, rain, beauty, trades
assert detail_requirements(lvl(30, turn_upside_down=True), info(level=30))[0]
assert detail_requirements(lvl(None, location={"name": "mt-coronet"}), info())[0]
assert detail_requirements(lvl(50, needs_overworld_rain=True), info())[0]
assert detail_requirements({"trigger": {"name": "trade"}}, info())[0]
assert detail_requirements({"trigger": {"name": "trade"}, "trade_species": {"name": "shelmet"}}, info())[0]
assert not detail_requirements({"trigger": {"name": "shed"}}, info())[0]
# gender still counts; items must be owned and are reported to be used up
assert not detail_requirements(lvl(20, gender=1), info(gender=GENDER_MALE))[0]
assert detail_requirements(lvl(20, gender=1), info(gender=GENDER_FEMALE, level=20))[0]
use = {"trigger": {"name": "use-item"}, "item": {"name": "dawn-stone"}, "gender": 2}
assert detail_requirements(use, info()) == (False, None)
assert detail_requirements(use, info(items={"dawn-stone"})) == (True, "dawn-stone")
held = lvl(None, held_item={"name": "razor-claw"}, time_of_day="night")
assert detail_requirements(held, info(items={"razor-claw"})) == (True, "razor-claw")
# a target reachable without the item doesn't spend it
both = node(("x", [{"trigger": {"name": "use-item"}, "item": {"name": "fire-stone"}}, lvl(30)]))
assert evolution_options_from_node(both, info(level=30, items={"fire-stone"})) == [{"target": "x", "item": None}]

# regional variants: Sneasler only for Hisuian Sneasel; Burmy's "burmy-plant" form name still matches Burmy
sneasel = node(("weavile", [lvl(None, held_item={"name": "razor-claw"}, required_pokemon_form={"name": "sneasel"})]),
               ("sneasler", [lvl(None, held_item={"name": "razor-claw"}, required_pokemon_form={"name": "sneasel-hisui"})]))
assert targets(sneasel, info(form="sneasel", items={"razor-claw"})) == ["weavile"]
assert targets(sneasel, info(form="sneasel-hisui", items={"razor-claw"})) == ["sneasler"]
assert detail_requirements(lvl(20, gender=1, required_pokemon_form={"name": "burmy-plant"}), info(form="burmy", gender=GENDER_FEMALE))[0]
# a way the bot can't model (a place, a region) only counts when there is no other way
marowak = node(("marowak", [lvl(28, region={"name": "alola"}, time_of_day="night"), lvl(28)]))
assert evolution_options_from_node(marowak, info(level=28)) == [{"target": "marowak", "item": None}]
leafeon = node(("leafeon", [lvl(None, location={"name": "eterna-forest"}), {"trigger": {"name": "use-item"}, "item": {"name": "leaf-stone"}}]))
assert targets(leafeon, info()) == [] and targets(leafeon, info(items={"leaf-stone"})) == ["leafeon"]
kubfu = node(("urshifu", [{"trigger": {"name": "tower-of-darkness"}}]))
assert targets(kubfu, info(level=5)) == ["urshifu"]

assert split_evolve_args(None) == (None, None)
assert split_evolve_args("2") == (None, "2")
assert split_evolve_args("lunala") == ("lunala", None)
assert split_evolve_args("lunala 3") == ("lunala", "3")
assert split_evolve_args("mr mime 4") == ("mr mime", "4")
print("EVOLUTION TESTS PASSED")
