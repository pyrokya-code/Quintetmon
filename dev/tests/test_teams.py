"""Saved teams (teams.py) and ♥ favorites (no release, sale or gift)."""
import json
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
from pokebot import teams as T
from pokebot import friends as F
from pokebot.boxfilter import matches, parse_box_args

U = 701
with db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins, next_poke_id) VALUES (?, 'Cynthia', 0, 9)", (U,))
    c.execute("DELETE FROM pokedex WHERE user_id = ?", (U,))
    c.execute("DELETE FROM saved_teams WHERE user_id = ?", (U,))
    for pid, slot, box in ((1, 1, None), (2, 2, None), (3, None, 1), (4, None, 2), (5, 3, None)):
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, box_slot, ivs, evs, moves) "
                  "VALUES (?, ?, 25, 'pikachu', 50, ?, ?, '{}', '{}', '[]')", (U, pid, slot, box))

def party():
    with db() as c:
        return [r["id"] for r in c.execute("SELECT id FROM pokedex WHERE user_id = ? AND slot IS NOT NULL ORDER BY slot", (U,))]

assert T.save(U, "  raid  team ") == "raid team" and party() == [1, 2, 5]
with db() as c:                                   # a different party: 4, 3 (from the box), 1
    c.execute("UPDATE pokedex SET slot = NULL, box_slot = 10 WHERE user_id = ? AND id = 2", (U,))
    c.execute("UPDATE pokedex SET slot = NULL, box_slot = 11 WHERE user_id = ? AND id = 5", (U,))
    c.execute("UPDATE pokedex SET box_slot = NULL, slot = 2 WHERE user_id = ? AND id = 4", (U,))
    c.execute("UPDATE pokedex SET box_slot = NULL, slot = 3 WHERE user_id = ? AND id = 3", (U,))
assert party() == [1, 4, 3]
T.save(U, "other")
assert T.load(U, "raid team") == (3, 0, []) and party() == [1, 2, 5]
with db() as c:
    boxed = {r["id"]: r["box_slot"] for r in c.execute("SELECT id, box_slot FROM pokedex WHERE user_id = ? AND slot IS NULL", (U,))}
assert set(boxed) == {3, 4} and all(boxed.values())
with db() as c:
    c.execute("DELETE FROM pokedex WHERE user_id = ? AND id = 4", (U,))           # one of "other" is gone
assert T.load(U, "other") == (2, 1, []) and party() == [1, 3]
assert [t["name"] for t in T.teams(U)] == ["other", "raid team"] and T.teams(U)[0]["members"][1]["here"] is False
T.delete(U, "other"); assert [t["name"] for t in T.teams(U)] == ["raid team"]
for bad in (lambda: T.save(U, "   "), lambda: T.load(U, "nope")):
    try:
        bad(); raise AssertionError("should be refused")
    except T.TeamError:
        pass
# held items: saved with the team, given back on load (bag first, then another Pokemon outside the team)
from pokebot.items import add_item, get_inventory
def held(pid):
    with db() as c:
        return c.execute("SELECT held_item FROM pokedex WHERE user_id = ? AND id = ?", (U, pid)).fetchone()[0]
with db() as c:
    c.execute("DELETE FROM items WHERE user_id = ?", (U,))
    c.execute("UPDATE pokedex SET held_item = 'leftovers' WHERE user_id = ? AND id = 1", (U,))
    c.execute("UPDATE pokedex SET held_item = 'choice-scarf' WHERE user_id = ? AND id = 3", (U,))
T.save(U, "items")                                         # party 1 (leftovers), 3 (scarf)
with db() as c:                                            # items moved around, 1 swaps with a boxed one
    c.execute("UPDATE pokedex SET held_item = 'choice-scarf' WHERE user_id = ? AND id = 1", (U,))
    c.execute("UPDATE pokedex SET held_item = NULL WHERE user_id = ? AND id = 3", (U,))
    c.execute("UPDATE pokedex SET held_item = 'leftovers' WHERE user_id = ? AND id = 2", (U,))     # 2: outside the team
    add_item(c, U, "life-orb", 1)
came, gone, missing = T.load(U, "items")
assert (came, gone, missing) == (2, 0, []), missing
assert held(1) == "leftovers" and held(3) == "choice-scarf" and held(2) is None        # 2's Leftovers was taken
assert get_inventory(U).get("life-orb") == 1 and not get_inventory(U).get("leftovers")
with db() as c:                                            # nothing left anywhere: it's reported missing
    c.execute("UPDATE pokedex SET held_item = NULL WHERE user_id = ? AND id = 3", (U,))
assert T.load(U, "items")[2] == ["choice-scarf"] and held(3) is None
with db() as c:                                            # an old team (no items saved) leaves items alone
    c.execute("UPDATE saved_teams SET items = NULL WHERE user_id = ? AND name = 'items'", (U,))
    c.execute("UPDATE pokedex SET held_item = 'life-orb' WHERE user_id = ? AND id = 1", (U,))
assert T.load(U, "items")[2] == [] and held(1) == "life-orb"
# a Pokemon going to the box leaves its held item in the bag (a built-in plate stays); loading a team that sends
# members to the box gives their items back to the bag too, and the team's own come back on load
from pokebot import ownership as O
from pokebot.items import ITEMS
with db() as c:
    c.execute("DELETE FROM items WHERE user_id = ?", (U,))
    c.execute("UPDATE pokedex SET held_item = 'leftovers' WHERE user_id = ? AND id = 1", (U,))
    O.send_to_box(c, U, 1)
assert held(1) is None and get_inventory(U).get("leftovers") == 1
plate = next(k for k, v in ITEMS.items() if v.get("built_in"))
with db() as c:
    c.execute("UPDATE pokedex SET held_item = ? WHERE user_id = ? AND id = 3", (plate, U))
    assert O.strip_item(c, U, 3) is None
assert held(3) == plate
with db() as c:
    c.execute("UPDATE pokedex SET held_item = NULL WHERE user_id = ? AND id = 3", (U,))
    c.execute("UPDATE pokedex SET box_slot = NULL, slot = 1 WHERE user_id = ? AND id = 1", (U,))
    c.execute("UPDATE pokedex SET held_item = 'leftovers' WHERE user_id = ? AND id = 1", (U,))
    c.execute("DELETE FROM items WHERE user_id = ?", (U,))
T.save(U, "boxing")                                        # 1 holds Leftovers in this team
with db() as c:
    c.execute("UPDATE pokedex SET held_item = 'life-orb' WHERE user_id = ? AND id = 2", (U,))
    r = c.execute("SELECT slot FROM pokedex WHERE user_id = ? AND id = 2", (U,)).fetchone()
    if r["slot"] is None:                                   # (2 in the party for this check)
        c.execute("UPDATE pokedex SET box_slot = NULL, slot = 6 WHERE user_id = ? AND id = 2", (U,))
    O.send_to_box(c, U, 1)                                  # 1 boxed: Leftovers to the bag
assert held(1) is None and get_inventory(U).get("leftovers") == 1
T.load(U, "boxing")                                         # 1 back with its Leftovers; 2 boxed, its Life Orb bagged
assert held(1) == "leftovers" and held(2) is None and get_inventory(U).get("life-orb") == 1
assert not get_inventory(U).get("leftovers")
# swapping a party one with a boxed one: the one going to the box drops its item
with db() as c:
    c.execute("UPDATE pokedex SET held_item = 'choice-scarf' WHERE user_id = ? AND id = 1", (U,))
    p_slot = c.execute("SELECT slot FROM pokedex WHERE user_id = ? AND id = 1", (U,)).fetchone()[0]
    b_slot = c.execute("SELECT box_slot FROM pokedex WHERE user_id = ? AND id = 2", (U,)).fetchone()[0]
    O.swap_party_box(c, U, 1, p_slot, 2, b_slot)
assert held(1) is None and get_inventory(U).get("choice-scarf") == 1
# once: Pokemon already boxed with an item give it back
with db() as c:
    c.execute("UPDATE pokedex SET held_item = 'life-orb' WHERE user_id = ? AND id = 1", (U,))
    c.execute("DELETE FROM market_meta WHERE key = 'boxed_items_stripped'")
assert O.strip_boxed_items_once() >= 1 and held(1) is None and O.strip_boxed_items_once() is None
print("teams ok")

# favorites: the box filter, and no gifts (the market and !release check it too)
with db() as c:
    c.execute("UPDATE pokedex SET favorite = 1 WHERE user_id = ? AND id = 3", (U,))
    rows = [dict(r) for r in c.execute("SELECT * FROM pokedex WHERE user_id = ?", (U,))]
assert [r["id"] for r in rows if matches(r, parse_box_args("fav"))] == [3]
with db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins, next_poke_id) VALUES (702, 'Cyrus', 0, 1)")
    c.execute("DELETE FROM friends WHERE user_id IN (701, 702) OR friend_id IN (701, 702)")
F.request(U, 702); F.accept(702, U)
try:
    F.gift(U, 702, 3); raise AssertionError("a favorite can't be given")
except F.FriendError as e:
    assert "♥" in str(e)
from pokebot import market as M
try:
    M.list_pokemon(U, 3, 100); raise AssertionError("a favorite can't be sold")
except AttributeError:
    pass
except M.MarketError as e:
    assert "♥" in str(e)
print("favorites ok")
print("TEAMS TESTS PASSED")
