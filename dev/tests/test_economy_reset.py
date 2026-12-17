"""The one-time economy reset (economy_reset.py): coins to 0, every item gone (bag, held, a fused partner's, item
listings) except the custom Mega Stones, 10 Poke Balls each, listed Pokemon back in their owners' boxes, the lottery
pool to 0, a backup written first, and never twice. Wild battles pay no coins."""
import json, os
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
import custom_fixture  # noqa: F401  (test-only custom content: the game ships none)
from pokebot import economy_reset as E, market as M, backup as B
from pokebot.items import add_item, get_inventory

with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins, next_poke_id) VALUES (1, 'Shibatsu', 50000, 5), (2, 'Ash', 900, 5)")
    for uid in (1, 2):
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves, held_item) "
                  "VALUES (?, 1, 181, 'ampharos', 50, 1, '{}', '{}', '[]', ?)", (uid, "zuper-ampharosite" if uid == 1 else "leftovers"))
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, box_slot, ivs, evs, moves, fused_with) "
              "VALUES (2, 2, 646, 'kyurem', 70, 3, '{}', '{}', '[]', ?)", (json.dumps({"pokemon_name": "zekrom", "held_item": "life-orb"}),))
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, box_slot, ivs, evs, moves) "
              "VALUES (2, 3, 25, 'pikachu', 30, 4, '{}', '{}', '[]')")
    add_item(c, 1, "zuper-ampharosite", 1); add_item(c, 1, "master-ball", 2); add_item(c, 2, "choice-band", 1)
    add_item(c, 2, "poke-ball", 37)
    c.execute("INSERT INTO gym_badges (user_id, gym_key, earned_at) VALUES (1, 'brock', 0), (2, 'misty', 0)")
    c.execute("INSERT INTO gym_rematches (user_id, gym_key, last_at) VALUES (1, 'brock', 0)")
M.create_listing(2, "choice-band", 1, 5000)
M.list_pokemon(2, 3, 800)
with db() as c:
    c.execute("INSERT INTO market_meta (key, value) VALUES (?, 4242) ON CONFLICT(key) DO UPDATE SET value = 4242", (M.POOL_KEY,))

summary = E.reset_economy_once()
assert summary and summary["trainers"] == 2 and summary["pokemon_back"] == 1, summary
assert os.path.exists(os.path.join(B._db_dir(), E.BACKUP_NAME))
with db() as c:
    assert [r[0] for r in c.execute("SELECT coins FROM trainers ORDER BY user_id")] == [0, 0]
    held = {r["user_id"]: r["held_item"] for r in c.execute("SELECT user_id, held_item FROM pokedex WHERE id = 1")}
    assert held == {1: "zuper-ampharosite", 2: None}, held
    fused = json.loads(c.execute("SELECT fused_with FROM pokedex WHERE user_id = 2 AND id = 2").fetchone()[0])
    assert fused["held_item"] is None and fused["pokemon_name"] == "zekrom"
    assert c.execute("SELECT COUNT(*) FROM market_listings").fetchone()[0] == 0
    assert c.execute("SELECT box_slot FROM pokedex WHERE user_id = 2 AND pokemon_name = 'pikachu'").fetchone()[0]
assert get_inventory(1) == {"zuper-ampharosite": 1, "poke-ball": 10}, get_inventory(1)
assert get_inventory(2) == {"poke-ball": 10}, get_inventory(2)
assert M.pool() == 0 and not M.pokemon_listings()
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM gym_badges").fetchone()[0] == 0 and summary["badges"] == 2
    assert c.execute("SELECT COUNT(*) FROM gym_rematches").fetchone()[0] == 0
assert E.reset_economy_once() is None                              # once
with db() as c: c.execute("UPDATE trainers SET coins = 77 WHERE user_id = 2")
assert E.reset_economy_once() is None
with db() as c:
    assert c.execute("SELECT coins FROM trainers WHERE user_id = 2").fetchone()[0] == 77
print("ECONOMY RESET TESTS PASSED")
