"""Kanto's gyms and Elite Four: their teams are Kanto Pokemon only (#1-151 and forms; Kanto legendaries), and so must be
the challenger's party."""
import json, os
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import gyms as G; import pokebot.gyms as _G; _G.current_region = lambda now=None: "kanto"   # (these tests are Kanto's season)
from pokebot.bosses import parse_showdown

data = json.load(open(os.path.join(os.path.dirname(G.__file__), "data", "learners.json")))
NUM = {n.lower(): num for n, num in zip(data["species"], data["nums"])}
KANTO_LEGENDS = {144, 145, 146, 150, 151}
for key, g in G.GYMS.items():
    if g["region"] != "kanto":                                  # (Johto's: test_johto_gyms.py)
        continue
    for kind in ("team", "rematch_team"):
        specs = parse_showdown(g[kind])
        assert len(specs) == 6, (key, kind)
        nums = [NUM[s["species"].lower()] for s in specs]
        assert all(1 <= n <= 151 for n in nums), (key, kind, [s["species"] for s in specs])
        stones = [s["item"] for s in specs if s["item"] and s["item"].endswith(("ite", "ite X", "ite Y"))]
        assert len([s for s in stones if s not in ("Eviolite",)]) <= 1, (key, kind, stones)      # one Mega at most
        if kind == "team":
            assert not set(nums) & KANTO_LEGENDS, (key, "no legendaries in the badge battle")
        else:
            assert len(set(nums) & KANTO_LEGENDS) <= 1, (key, "at most one legendary")
print("teams ok")

# ---- the challenger: only Kanto Pokemon ----
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (901, 'K', 0)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES (901, 1, 25, 'pikachu', 50, 1, '{}', '{}', '[]'), (901, 2, 103, 'exeggutor', 50, 2, '{}', '{}', '[]')")
assert G.region_block(901, "brock") is None and G.region_block(901, "blue") is None
with db() as c:
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves, nickname) VALUES (901, 3, 212, 'scizor', 50, 3, '{}', '{}', '[]', NULL), (901, 4, 172, 'pichu', 5, 4, '{}', '{}', '[]', 'Chispa')")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, box_slot, ivs, evs, moves) VALUES (901, 5, 445, 'garchomp', 50, 1, '{}', '{}', '[]')")   # in the box: fine
msg = G.region_block(901, "misty")
assert msg == "Only Kanto Pokemon (Pokedex #1-151 and their forms) can fight here. Not from Kanto: Scizor, Chispa.", msg
from pokebot.i18n import tr
assert tr(msg, "es").startswith("Aquí solo pueden pelear Pokémon de Kanto")
from pokebot.cmds.gyms import GymView
assert GymView(901, "brock", False).blocked() == msg and GymView(901, "lorelei", True, test=True).blocked() == msg
print("KANTO GYM TESTS PASSED")
