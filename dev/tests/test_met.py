"""Met location (met.py): stored when a Pokemon arrives, kept through trades, shown in its summary in both languages."""
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
from pokebot import met as M
from pokebot.ownership import add_pokemon, FUSION_KEEP
from pokebot.market import KEPT
from pokebot.wild import find_route
from pokebot import activity_api as A

# ---- the keys --------------------------------------------------------------------------------------------------------
assert M.of_route(find_route("fire")) == "route:fire" and M.of_route(find_route("kanto")) == "route:region-kanto"
assert M.of_route(find_route(None)) == "route:wild-area" and M.of_route({"name": "Legendary Encounter"}) == "legendary"
assert M.of_route({"name": "Dev Battle"}) == "dev"
egg = find_route("egg-field")
assert M.of_route(egg) == "route:egg-field"
# ---- the labels ------------------------------------------------------------------------------------------------------
assert M.label("route:fire") == "Fire route" and M.label("route:fire", "es") == "Ruta de tipo Fuego"
assert M.label("route:region-kanto") == "Kanto region" and M.label("route:region-kanto", "es") == "Región Kanto"
assert M.label("route:egg-field") == "Field Egg Group" and M.label("route:egg-field", "es") == "Grupo Huevo Campo", M.label("route:egg-field", "es")
assert M.label("legendary") == "Legendary encounter" and M.label("legendary", "es") == "Encuentro legendario"
assert M.label("egg", "es") == "Nació de un huevo" and M.label("route:wild-area").startswith("Exploring")
assert M.label(None) is None and M.label("???") is None
print("labels ok")

# ---- stored and kept ---------------------------------------------------------------------------------------------------
assert "met" in KEPT and "met" in FUSION_KEEP
poke = {"id": 6, "name": "charizard", "level": 30, "exp": 0, "moves": [], "ivs": {}, "evs": {}, "nature": "Hardy",
        "shiny": False, "ability": "Blaze", "is_hidden_ability": False, "gender": "M", "met": "route:fire"}
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 0)")
    a, _, _ = add_pokemon(c, 1, poke)                                   # from the wild Pokemon's own key
    b, _, _ = add_pokemon(c, 1, {**poke, "met": None}, met="egg")       # given by the caller
    got = {r["id"]: r["met"] for r in c.execute("SELECT id, met FROM pokedex WHERE user_id = 1")}
assert got == {a: "route:fire", b: "egg"}, got
assert A.met_labels("route:fire") == {"en": "Fire route", "es": "Ruta de tipo Fuego"} and A.met_labels(None) is None
print("MET TESTS PASSED")
