"""item_fit: the equip picker only offers items that do something on that Pokemon."""
import sys
sys.path.insert(0, ".")
from fakes import *  # noqa
from pokebot import item_fit as F

assert not F.fits("charizardite-y", ["clefable"]) and F.fits("charizardite-y", ["charizard"])
assert F.fits("charizardite-x", ["charizard-mega-x"])                       # a form of its species
assert F.fits("light-ball", ["pikachu"]) and not F.fits("light-ball", ["raichu"])
assert F.fits("thick-club", ["marowak-alola"]) and F.fits("leek", ["farfetchd-galar"])
assert F.fits("pikanium-z", ["pikachu"]) and not F.fits("pikanium-z", ["eevee"])
assert F.fits("ultranecrozium-z", ["necrozma-dusk"])
assert F.fits("red-orb", ["groudon"]) and not F.fits("red-orb", ["kyogre"])
assert F.fits("leftovers", ["clefable"]) and F.fits("firium-z", ["clefable"])  # anyone
assert F.fits("eviolite", ["clefairy"], can_evolve=True) and not F.fits("eviolite", ["clefable"], can_evolve=False)
assert F.only("leftovers") is None and F.only("charizardite-y") == ["charizard"]
assert F.names_of({"species": "Charizard", "name": "Charizard"}, {"pokemon_name": "charizard"}) == ["charizard"]
from pokebot.activity_api import item_json
assert item_json("charizardite-y", "en")["only"] == ["charizard"] and "only" not in item_json("leftovers", "en")
assert item_json("eviolite", "en").get("evolving") is True
print("ITEM FIT TESTS PASSED")
