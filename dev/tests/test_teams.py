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
assert T.load(U, "raid team") == (3, 0) and party() == [1, 2, 5]
with db() as c:
    boxed = {r["id"]: r["box_slot"] for r in c.execute("SELECT id, box_slot FROM pokedex WHERE user_id = ? AND slot IS NULL", (U,))}
assert set(boxed) == {3, 4} and all(boxed.values())
with db() as c:
    c.execute("DELETE FROM pokedex WHERE user_id = ? AND id = 4", (U,))           # one of "other" is gone
assert T.load(U, "other") == (2, 1) and party() == [1, 3]
assert [t["name"] for t in T.teams(U)] == ["other", "raid team"] and T.teams(U)[0]["members"][1]["here"] is False
T.delete(U, "other"); assert [t["name"] for t in T.teams(U)] == ["raid team"]
for bad in (lambda: T.save(U, "   "), lambda: T.load(U, "nope")):
    try:
        bad(); raise AssertionError("should be refused")
    except T.TeamError:
        pass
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
