"""Wild level bands: non-level evolutions spawn from the lowest level the species can really be obtained at."""
import os, sys
_here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_here, "..", "stubs")); sys.path.insert(0, os.path.join(_here, "..", ".."))
os.environ["POKEMON_DB"] = os.path.join(__import__("tempfile").gettempdir(), "test_wild_levels.db")

from pokebot.wild import wild_level_range


def node(name, details=None, kids=()):
    return {"species": {"name": name}, "evolution_details": details or [], "evolves_to": list(kids)}

def lvl(n):   return [{"trigger": {"name": "level-up"}, "min_level": n}]
def stone(s, **extra): return [{"trigger": {"name": "use-item"}, "item": {"name": s}, "min_level": None, **extra}]
FRIEND = [{"trigger": {"name": "level-up"}, "min_level": None, "min_happiness": 220}]
OTHER = [{"trigger": {"name": "other"}, "min_level": None}]
MOVE = [{"trigger": {"name": "level-up"}, "min_level": None, "known_move": {"name": "rage-fist"}}]

RALTS = node("ralts", kids=[node("kirlia", lvl(20), [node("gardevoir", lvl(30)),
                                                     node("gallade", stone("dawn-stone", gender=2))])])
GIMMI = node("gimmighoul", kids=[node("gholdengo", OTHER)])
PICHU = node("pichu", kids=[node("pikachu", FRIEND, [node("raichu", stone("thunder-stone"))])])
EEVEE = node("eevee", kids=[node("vaporeon", stone("water-stone")), node("jolteon", stone("thunder-stone"))])
MANKEY = node("mankey", kids=[node("primeape", lvl(28), [node("annihilape", MOVE)])])
HAUNTER = node("gastly", kids=[node("haunter", lvl(25), [node("gengar", [{"trigger": {"name": "trade"}, "min_level": None}])])])

def check(chain, name, want):
    got = wild_level_range(chain, name, 500)
    print(f"{name:11s} {got}  {'OK' if got == want else 'EXPECTED ' + str(want)}")
    assert got == want, (name, got, want)

check(RALTS, "kirlia", (20, 29))
check(RALTS, "gallade", (20, 44))        # the example from the request: Kirlia is 20 at the earliest
check(RALTS, "gardevoir", (30, 54))      # level-up evolutions are unchanged
check(GIMMI, "gholdengo", (2, 26))       # nothing but the pre-evolution gates it
check(PICHU, "pikachu", (2, 29))
check(PICHU, "raichu", (2, 26))
check(EEVEE, "vaporeon", (2, 26))
check(MANKEY, "annihilape", (28, 52))    # Primeape is 28 at the earliest
check(HAUNTER, "gengar", (25, 49))       # trade evolution inherits Haunter's 25
check(HAUNTER, "haunter", (25, 29))
print("all good")
