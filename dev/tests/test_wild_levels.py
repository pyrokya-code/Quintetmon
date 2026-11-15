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

# more lines shaped like PokeAPI's data
TRADE = lambda item=None: [{"trigger": {"name": "trade"}, "min_level": None, "held_item": {"name": item} if item else None}]
SNORUNT = node("snorunt", kids=[node("glalie", lvl(42)), node("froslass", stone("dawn-stone", gender=1))])
TOGEPI = node("togepi", kids=[node("togetic", FRIEND, [node("togekiss", stone("shiny-stone"))])])
SWINUB = node("swinub", kids=[node("piloswine", lvl(33), [node("mamoswine", [{"trigger": {"name": "level-up"}, "min_level": None,
                                                                            "known_move": {"name": "ancient-power"}}])])])
PAWNIARD = node("pawniard", kids=[node("bisharp", lvl(52), [node("kingambit", OTHER)])])
PORYGON = node("porygon", kids=[node("porygon2", TRADE("up-grade"), [node("porygon-z", TRADE("dubious-disc"))])])
check(SNORUNT, "froslass", (2, 26))      # Dawn Stone on a female Snorunt: as low as Snorunt itself
check(TOGEPI, "togekiss", (2, 26))       # friendship + stone: nothing adds a level
check(SWINUB, "mamoswine", (33, 57))     # move-based evolution inherits Piloswine's 33
check(PAWNIARD, "kingambit", (52, 60))   # Bisharp is 52 at the earliest; capped at the wild maximum
check(PORYGON, "porygon-z", (2, 26))     # two trade evolutions in a row
print("all good")
