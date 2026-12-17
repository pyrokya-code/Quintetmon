"""The Pokedex page's forms (dex_forms.py): which PokeAPI varieties show (no Gigantamax / Totem / caps / Megas the game
can't use), their names in English and Spanish, the item a Mega / Primal needs, and duplicates left out."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot import dex_forms as F

def run(c): return asyncio.new_event_loop().run_until_complete(c)

# which varieties show
assert F.shown("charizard-mega-x") and F.shown("raichu-alola") and F.shown("groudon-primal")
assert not F.shown("charizard-gmax") and not F.shown("raticate-totem-alola") and not F.shown("pikachu-hoenn-cap")
assert not F.shown("pikachu-libre") and not F.shown("zygarde-10-power-construct") and not F.shown("greninja-battle-bond")
assert not F.shown("zygarde-mega"), "a Mega no stone gives isn't listed"
assert F.shown("rayquaza-mega") and F.shown("meowstic-female-mega")

# names
assert F.labels("charizard-mega-x", "charizard") == ("Mega Charizard X", "Mega-Charizard X")
assert F.labels("raichu-alola", "raichu") == ("Alolan Raichu", "Raichu de Alola")
assert F.labels("groudon-primal", "groudon") == ("Primal Groudon", "Groudon Primigenio")
assert F.labels("tauros-paldea-aqua-breed", "tauros") == ("Paldean Tauros (Aqua Breed)", "Tauros de Paldea (Raza Acuática)")
assert F.labels("rotom-wash", "rotom") == ("Rotom (Wash)", "Rotom (Lavado)")
assert F.labels("necrozma-dusk", "necrozma") == ("Necrozma (Dusk Mane)", "Necrozma (Melena Crepuscular)")
assert F.labels("meowstic-female-mega", "meowstic") == ("Mega Meowstic ♀", "Mega-Meowstic ♀")
assert F.labels("giratina-origin", "giratina") == ("Origin Giratina", "Giratina Origen")
assert F.labels("necrozma-ultra", "necrozma")[0] == "Ultra Necrozma"

# the page's list: data from stubs (no network)
def mon(name, types, hp, front=None):
    return {"name": name, "species": name.split("-")[0], "types": types,
            "stats": {"hp": hp, "attack": 1, "defense": 1, "special-attack": 1, "special-defense": 1, "speed": 1},
            "std_abilities": ["Blaze"], "hidden_abilities": [], "front": front or f"https://raw.githubusercontent.com/PokeAPI/sprites/master/{name}.png"}
DATA = {"charizard-mega-x": mon("charizard-mega-x", ["Fire", "Dragon"], 78),
        "charizard-mega-y": mon("charizard-mega-y", ["Fire", "Flying"], 78),
        "charizard-twin": mon("charizard-twin", ["Fire", "Flying"], 78, "https://raw.githubusercontent.com/PokeAPI/sprites/master/charizard.png"),
        "rayquaza-mega": mon("rayquaza-mega", ["Dragon", "Flying"], 105)}
async def varieties(species):
    return {"charizard": ["charizard", "charizard-mega-x", "charizard-mega-y", "charizard-gmax", "charizard-twin"],
            "rayquaza": ["rayquaza", "rayquaza-mega"]}[species]
async def base_of(slug):
    return DATA.get(slug)
F.varieties, F.get_pokemon_base = varieties, base_of
char = mon("charizard", ["Fire", "Flying"], 78)
out = run(F.forms_json(char, "es"))
assert [f["key"] for f in out] == ["charizard-mega-x", "charizard-mega-y"], out   # no Gigantamax, no duplicate
assert out[0]["name"] == "Mega-Charizard X" and out[0]["types"] == ["Fire", "Dragon"] and out[0]["total"] == 83
assert out[0]["item"]["name"] == "Charizardite X" and "sprite_shiny" not in out[0]
assert out[0]["sprite"].startswith("/api/sprite?u=")
ray = run(F.forms_json(mon("rayquaza", ["Dragon", "Flying"], 100), "en", True))
assert ray[0]["name"] == "Mega Rayquaza" and ray[0]["move"] == "Dragon Ascent" and "item" not in ray[0]
async def none(species): return ["pikachu", "pikachu-gmax", "pikachu-original-cap"]
F.varieties = none
assert run(F.forms_json(mon("pikachu", ["Electric"], 35), "en")) == []
print("ok")
