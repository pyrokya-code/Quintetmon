"""Johto's gyms and Elite Four, and the region rotation: one region a battle-pass season (gyms.REGION_ORDER), Johto from
the Holidays pass. Johto's teams are Johto's own Pokemon only (#152-251, no regional forms), every move / ability learnable (Showdown's
learnsets, data/learners.json); a new region starts badges' effects over, the old badges and titles stay."""
import json, os, re
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import elite as E, gyms as G, titles as T
from pokebot.battlepass import SEASONS
from pokebot.bosses import parse_showdown
from pokebot.i18n import tr

# ---- the region follows the battle pass's seasons ----
REAL = G.current_region
holidays = next(s for s in SEASONS if s["key"] == "holidays")
assert REAL(holidays["start"] - 1) == "kanto" and REAL(holidays["start"]) == "johto"
assert REAL(holidays["end"] + 30 * 86400) == "johto"                   # no next region yet: Johto stays
assert REAL(0) == "kanto"
print("rotation ok")

# ---- Johto's teams ----
data = json.load(open(os.path.join(os.path.dirname(G.__file__), "data", "learners.json")))
IDX = {n.lower(): i for i, n in enumerate(data["species"])}
NUM = dict(zip([n.lower() for n in data["species"]], data["nums"]))
LEGENDS = {243, 244, 245, 249, 250, 251}
tid = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
assert G.gym_keys("johto") == ["falkner", "bugsy", "whitney", "morty", "chuck", "jasmine", "pryce", "clair"]
assert G.elite_keys("johto") == ["will", "johto-koga", "johto-bruno", "karen", "johto-lance"]
for key in G.open_keys("johto"):
    g = G.GYMS[key]
    assert g["region"] == "johto" and G.ready(key) and G.ready(key, rematch=True), key
    for kind in ("team", "rematch_team"):
        specs = parse_showdown(g[kind])
        assert len(specs) == 6, (key, kind)
        nums = [NUM[s["species"].lower()] for s in specs]
        assert all(152 <= n <= 251 for n in nums), (key, kind)
        assert not any(f in s["species"].lower() for s in specs for f in ("-alola", "-galar", "-hisui", "-paldea")), key
        megas = [s["item"] for s in specs if s["item"].endswith("ite") and s["item"] != "Eviolite"]
        assert len(megas) <= 1, (key, kind, megas)
        legends = set(nums) & LEGENDS
        assert not legends if kind == "team" else len(legends) <= 1, (key, kind, legends)
        for s in specs:
            i = IDX[s["species"].lower()]
            assert any(a[0] == i for a in data["abilities"][tid(s["ability"])]), (key, s["species"], s["ability"])
            for m in s["moves"]:
                assert i in data["moves"][tid(m)], (key, s["species"], m)
assert [G.BADGE_LEVELS[k] for k in G.open_keys("johto")] == [30, 36, 42, 48, 54, 60, 66, 72, 76, 80, 84, 88, 92]
print("johto teams ok")

# ---- Kanto's season: Johto closed (a dev's test battle still works) ----
REGION = ["kanto"]
G.current_region = lambda now=None: REGION[0]
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (70, 'Gold', 0)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) "
              "VALUES (70, 1, 212, 'scizor', 50, 1, '{}', '{}', '[]')")
assert G.locked_reason(70, "falkner") == "Johto's gyms are closed this season."
assert tr("Johto's gyms are closed this season.", "es") == "Los gimnasios de Johto están cerrados esta temporada."
assert G.find_gym("koga") == "koga" and G.find_gym("lance") == "lance" and G.find_gym("falkner") == "falkner"
from pokebot.cmds.gyms import GymView
assert GymView(70, "falkner", False).blocked() == "Johto's gyms are closed this season."
assert GymView(70, "falkner", False, test=True).blocked() is None           # Scizor is from Johto's Pokedex
assert G.region_block(70, "brock").startswith("Only Kanto Pokemon")
with db() as c:
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) "
              "VALUES (70, 2, 157, 'typhlosion-hisui', 50, 2, '{}', '{}', '[]'), (70, 3, 25, 'pikachu', 50, 3, '{}', '{}', '[]')")
assert G.region_block(70, "falkner").endswith("Not from Johto: Typhlosion Hisui, Pikachu."), G.region_block(70, "falkner")
with db() as c:
    c.execute("DELETE FROM pokedex WHERE user_id = 70 AND id IN (2, 3)")
for k in G.open_keys("kanto"):                                               # a Kanto Champion
    G.give_badge(70, k)
assert G.progress(70) == (8, True) and set(G.rematches_of(70)) == set(G.open_keys("kanto"))
E.start(70, False, [])                                                       # a Kanto run left open
assert E.current(70) is not None and T.stats(70)["badges:kanto"] == 8
new = T.check(70)
assert "kanto-ace" in new and "indigo-champion" in new, new
print("kanto season ok")

# ---- the Holidays pass: Johto. Badges' effects start over; the Kanto badges and titles stay ----
REGION[0] = "johto"
assert G.progress(70) == (0, False) and G.wild_ceiling(*G.progress(70)) == G.wild_ceiling(0)
assert G.badges_of(70) >= set(G.open_keys("kanto")) and G.badge_count(70) == 0 and G.badge_count(70, "kanto") == 8
assert G.history(70) == [{"region": "kanto", "name": "Kanto", "badges": 8, "total": 8, "champion": True}]
assert G.rematches_of(70) == {}                                             # Kanto's rematches: closed
assert G.locked_reason(70, "brock") == "Kanto's gyms are closed this season." and G.locked_reason(70, "falkner") is None
assert GymView(70, "brock", True).blocked() == "Kanto's gyms are closed this season."
assert E.current(70) is None                                                # the Kanto run is over
assert G.find_gym("koga") == "johto-koga" and G.find_gym("lance") == "johto-lance" and G.find_gym("bruno") == "johto-bruno"
assert G.find_gym("brock") == "brock" and G.find_gym("volador") == "falkner"
assert G.locked_reason(70, "will") == "The Elite Four needs all 8 Johto badges."
assert tr("The Elite Four needs all 8 Johto badges.", "es") == "El Alto Mando pide las 8 medallas de Johto."
assert "kanto-ace" not in T.check(70) and T.stats(70)["badges:kanto"] == 8       # (already had it)
for k in G.gym_keys():
    G.give_badge(70, k)
assert G.progress(70) == (8, False) and G.locked_reason(70, "will") is None and E.next_key(70) == "will"
assert G.locked_reason(70, "karen") == "The Elite Four is fought in one go: start with Will."
assert GymView(70, "will", False).blocked() is None and "back to Will" in GymView(70, "will", False).preview_text()
assert "johto-ace" in T.check(70)
E.start(70, False, [])
for k in G.elite_keys()[:-1]:
    assert E.next_key(70) == k and E.won_member(70, k, []) == G.elite_keys()[G.elite_keys().index(k) + 1]
    G.give_badge(70, k)
assert E.is_champion("johto-lance") and not E.is_champion("karen") and E.is_champion("blue")
assert E.won_member(70, "johto-lance", []) is None
G.give_badge(70, "johto-lance")
assert G.progress(70) == (8, True) and "johto-champion" in T.check(70)
assert set(G.rematches_of(70)) == set(G.open_keys("johto"))
assert G.history(70)[0]["champion"] and T.stats(70)["badges"] == 16
print("JOHTO GYM TESTS PASSED")
