"""Public profiles (profiles.py): the 6-Pokemon showcase and what /api/profile shows."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
from pokebot import profiles as P, feed
from pokebot.builder import build_pokemon
from pokebot.ownership import add_pokemon
from pokebot import api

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

# ---- looks: a Mega / item form shown with the item only in the bag (or held by another Pokemon); Mega Rayquaza free
from pokebot.items import add_item
from pokebot.activity_api import SPRITE_PREFIX
def form(id_, name, base, types, sprite):
    api.POKEMON_CACHE[name] = {**api.POKEMON_CACHE[base], "id": id_, "name": name, "species": base, "types": types,
                               "front": sprite, "std_abilities": ["Trace"]}
form(10037, "alakazam-mega", "alakazam", ["Psychic"], SPRITE_PREFIX + "x/10037.png")
species(384, "rayquaza", ["Dragon", "Flying"], [105, 150, 90, 150, 90, 95])
form(10079, "rayquaza-mega", "rayquaza", ["Dragon", "Flying"], SPRITE_PREFIX + "x/10079.png")
species(888, "zacian", ["Fairy"], [92, 120, 115, 80, 115, 138])
form(10188, "zacian-crowned", "zacian", ["Fairy", "Steel"], SPRITE_PREFIX + "x/10188.png")
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (13, 'Brock', 100)")
    zam, ray, zac = (add_pokemon(c, 13, run(build_pokemon(n, level=50)))[0] for n in ("alakazam", "rayquaza", "zacian"))
P.set_showcase(13, [zam, ray, zac])
assert [m["lookable"] for m in run(P.showcase(13))] == [True, True, True]
assert [o["key"] for o in run(P.look_options(13, zam))] == []                   # no Alakazite: nothing to pick
assert [o["key"] for o in run(P.look_options(13, ray))] == ["dragon-ascent"]   # Mega Rayquaza needs no item
def look_refused(*a):
    try:
        run(P.set_look(*a))
    except P.ProfileError as e:
        return str(e)
    raise AssertionError("not refused")
assert "need the item" in look_refused(13, zam, "alakazite")
assert "isn't in your showcase" in look_refused(13, 999, "alakazite")
with db() as c:
    add_item(c, 13, "alakazite", 1)
    add_item(c, 13, "rusted-sword", 1)
opts = run(P.look_options(13, zam))
assert [o["key"] for o in opts] == ["alakazite"] and opts[0]["name"] == {"en": "Mega Alakazam", "es": "Mega-Alakazam"}, opts
run(P.set_look(13, zam, "alakazite")); run(P.set_look(13, ray, "dragon-ascent")); run(P.set_look(13, zac, "rusted-sword"))
shown = run(P.showcase(13))
assert [m["look"] for m in shown] == ["alakazite", "dragon-ascent", "rusted-sword"], shown
assert shown[0]["name"] == "Mega Alakazam" and shown[0]["ability"] == "Trace" and shown[0]["item"] is None, shown[0]
assert "10037" in shown[0]["sprite"] and "10079" in shown[1]["sprite"] and "10188" in shown[2]["sprite"]
assert shown[2]["types"] == ["Fairy", "Steel"]
with db() as c:                                         # the item sold: drawn as it is again (the pick is kept)
    c.execute("DELETE FROM items WHERE user_id = 13 AND item_slug = 'alakazite'")
assert run(P.showcase(13))[0]["look"] is None and run(P.showcase(13))[0]["name"] != "Mega Alakazam"
with db() as c:                                         # held by another of their Pokemon counts too
    other13 = add_pokemon(c, 13, run(build_pokemon("pikachu", level=5)))[0]
    c.execute("UPDATE pokedex SET held_item = 'alakazite' WHERE id = ?", (other13,))
assert run(P.showcase(13))[0]["look"] == "alakazite"
run(P.set_look(13, zam, ""))
assert run(P.showcase(13))[0]["look"] is None
P.set_showcase(13, [ray])                               # taken off the showcase: its look goes
assert set(P.looks_of(13)) == {ray}
print("PROFILE TESTS PASSED")
