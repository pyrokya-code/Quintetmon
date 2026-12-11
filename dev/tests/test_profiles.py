"""Public profiles (profiles.py): the 6-Pokemon showcase and what /api/profile shows."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
from pokebot import profiles as P, feed
from pokebot.builder import build_pokemon
from pokebot.ownership import add_pokemon

run = asyncio.get_event_loop().run_until_complete
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (11, 'Ash', 100), (12, 'Misty', 100)")
    ids = [add_pokemon(c, 11, run(build_pokemon("pikachu", level=10 + i)))[0] for i in range(7)]
    other = add_pokemon(c, 12, run(build_pokemon("pikachu", level=5)))[0]


def refused(*a):
    try:
        P.set_showcase(*a)
    except P.ProfileError as e:
        return str(e)
    raise AssertionError("not refused")


assert "at most 6" in refused(11, ids)
assert "isn't yours" in refused(11, [ids[0], 999])        # (ids are per trainer: one they don't have)
assert P.set_showcase(11, [ids[2], ids[0], ids[2]]) == [ids[2], ids[0]]        # in order, no repeats
shown = run(P.showcase(11))
assert [m["id"] for m in shown] == [ids[2], ids[0]] and shown[0]["level"] == 12 and "ivs" in shown[0], shown
assert all(k in shown[0] for k in ("friendship", "met", "egg_groups", "item", "aura")), shown[0].keys()   # the full summary
with db() as c:                                                                  # released: it just drops out
    c.execute("DELETE FROM pokedex WHERE id = ?", (ids[2],))
assert [m["id"] for m in run(P.showcase(11))] == [ids[0]]

feed.post(11, "champion")
feed.post(12, "champion", rematch=True)
p = run(P.public(11, 12, "en"))
assert p["name"] == "Ash" and not p["me"] and len(p["showcase"]) == 1
assert [l["kind"] for l in p["feed"]] == ["champion"] and p["feed"][0]["who"] == "Ash"   # only theirs
assert p["numbers"]["species"] >= 0 and "rating" in p["numbers"]
assert run(P.public(999, 11)) is None
assert run(P.public(12, 12))["me"] and run(P.public(12, 12))["showcase"] == []
print("PROFILE TESTS PASSED")
