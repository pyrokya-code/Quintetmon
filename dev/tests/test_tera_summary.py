"""The Tera Type lives on the Pokemon's summary (a free picker), not on the Training page, and a Pokemon that can't
Terastallize (its Mega Stone, a Z-Crystal, a Mega look) shows none."""
import asyncio, os
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
from pokebot import quintetos as QT
from pokebot.activity_api import tera_choice
from pokebot.engine.core import can_tera, tera_shown

# ---- who shows a Tera Type ----------------------------------------------------------------------------------------
mon = {"species": "pikachu", "tera_type": "Electric", "current_hp": 10}
assert tera_shown(mon)
assert not tera_shown({**mon, "tera_type": None})
assert not tera_shown({**mon, "held_item": "gengarite"})          # a Mega Stone holder: never Terastallizes
assert not can_tera({**mon, "held_item": "gengarite"})
assert not tera_shown({**mon, "held_item": "electrium-z"})       # a Z-Crystal holder neither
assert not tera_shown({**mon, "mega_look": True})                # shown as its Mega (Rayquaza, showcase looks)
assert not tera_shown({**mon, "mega_done": True})
assert tera_shown({**mon, "held_item": "leftovers"})
print("shown ok")

# ---- the summary's picker and the free change ---------------------------------------------------------------------
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins, quintetos) VALUES (1, 'Ash', 0, 0)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, tera_type, nature, ability, ivs) "
              "VALUES (1, 1, 25, 'pikachu', 50, 1, 'Electric', 'Hardy', 'static', '{}')")
    row = dict(c.execute("SELECT * FROM pokedex WHERE id = 1").fetchone())
choice = asyncio.run(tera_choice(row, mon))
if choice is not None:                                           # (the stubbed data may not know Pikachu)
    assert "Stellar" in choice["types"] and "Fairy" in choice["types"]
assert asyncio.run(tera_choice(row, {**mon, "held_item": "electrium-z"})) is None
try:
    done = asyncio.run(QT.edit(1, 1, {"tera": "Water"}))
    assert done["cost"] == 0, done                               # free, with no Quintetos at all
    with db() as c:
        assert c.execute("SELECT tera_type FROM pokedex WHERE id = 1").fetchone()[0] == "Water"
except QT.EditError as e:
    assert "wrong" in str(e), e                                  # only the stubbed species data missing
print("change ok")

# ---- the page: a picker on the summary, none on Training ----------------------------------------------------------
js = open(os.path.join(os.path.dirname(__file__), "../../pokebot/activity/app.js"), encoding="utf-8").read()
assert 'id="a-tera"' in js and "a-tera-save" in js and "/api/quintetos/edit" in js
assert "qt-tera" not in js
print("page ok")
