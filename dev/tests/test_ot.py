"""The original trainer (OT): set when a Pokemon is added (caught, hatched, a reward), kept through gifts and trades,
shown as the trainer's current name in the Pokemon's summary (activity_api.pokemon_json "ot")."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
from pokebot import friends as F
from pokebot import activity_api as A
from pokebot.builder import build_pokemon
from pokebot.ownership import add_pokemon

def run(c): return asyncio.new_event_loop().run_until_complete(c)
with db() as c:
    for uid, name in ((601, "Red"), (602, "Leaf")):
        c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins, next_poke_id) VALUES (?, ?, 0, 1)", (uid, name))
    poke = run(build_pokemon("pikachu", level=10))
    a, _, _ = add_pokemon(c, 601, poke)
    b, _, _ = add_pokemon(c, 601, run(build_pokemon("pikachu", level=10)))
    row = c.execute("SELECT ot_id, ot_name FROM pokedex WHERE user_id = 601 AND id = ?", (b,)).fetchone()
assert (row["ot_id"], row["ot_name"]) == (601, "Red"), dict(row)
F.request(601, 602); F.accept(602, 601)
F.gift(601, 602, b)
with db() as c:
    row = c.execute("SELECT * FROM pokedex WHERE user_id = 602").fetchone()
    assert row["ot_id"] == 601 and row["ot_name"] == "Red"
    assert A.ot_name(row) == "Red"
with db() as c:
    c.execute("UPDATE trainers SET name = 'Red2' WHERE user_id = 601")          # a renamed trainer: their name now
assert A.ot_name(row) == "Red2"
with db() as c:
    c.execute("DELETE FROM trainers WHERE user_id = 601")                      # gone (point zero): the stored name
assert A.ot_name(row) == "Red"
assert A.ot_name({"id": 1}) is None
print("OT TESTS PASSED")
