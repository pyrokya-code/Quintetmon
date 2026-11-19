"""repairs.repair_form_abilities: Pokemon in another form with an ability that form doesn't have get the same slot's
ability of their form; everything else is left alone, and it runs once."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.api as api
import pokebot.repairs as repairs

BASES = {645: {"std_abilities": ["Sand Force"], "hidden_abilities": ["Sheer Force"]},
         "landorus-therian": {"std_abilities": ["Intimidate"], "hidden_abilities": []},
         479: {"std_abilities": ["Levitate"], "hidden_abilities": []},
         "rotom-wash": {"std_abilities": ["Levitate"], "hidden_abilities": []}}
async def fake_base(key): return BASES.get(key)
api.get_pokemon_base = fake_base

with db() as c:
    for i, (pid, form, ab, hid) in enumerate([(645, "therian", "Sand Force", 0), (645, "therian", "Intimidate", 0),
                                              (479, "wash", "Levitate", 0), (645, None, "Sand Force", 0)], 1):
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, form, ability, is_hidden_ability, box_slot) "
                  "VALUES (1, ?, ?, 'X', 50, ?, ?, ?, ?)", (i, pid, form, ab, hid, i))
loop = asyncio.new_event_loop()
assert loop.run_until_complete(repairs.repair_form_abilities()) == 1
assert loop.run_until_complete(repairs.repair_form_abilities()) is None              # remembered: runs once
with db() as c:
    got = [r["ability"] for r in c.execute("SELECT ability FROM pokedex ORDER BY id")]
assert got == ["Intimidate", "Intimidate", "Levitate", "Sand Force"], got
print("REPAIR TESTS PASSED")
