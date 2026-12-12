"""Guilds (guilds.py): founding, joining (request / open), roles, kicks, leaving, donations, levels, the guild chat."""
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
from pokebot import guilds as G, chat as C

with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 100000), (2, 'Misty', 5000), "
              "(3, 'Brock', 5000), (4, 'Gary', 100), (5, 'Oak', 50000)")


def coins(uid):
    with db() as c:
        return c.execute("SELECT coins FROM trainers WHERE user_id = ?", (uid,)).fetchone()["coins"]


def refused(fn, *a, **k):
    try:
        fn(*a, **k)
    except G.GuildError as e:
        return str(e)
    raise AssertionError(f"{fn.__name__} wasn't refused")


T0 = 1_800_000_000
# ---- founding ------------------------------------------------------------------------------------------------------
assert "costs 30,000" in refused(G.found, 4, "Poor Club", "PC", "🔥", now=T0)
assert "3 to 24" in refused(G.found, 1, "x", "QT", "🔥", now=T0)
assert "2 to 4" in refused(G.found, 1, "Quintet", "Q!", "🔥", now=T0)
gid = G.found(1, "Quintet", "qtm", "🔥", now=T0)
assert coins(1) == 70000 and G.membership(1) == {"guild_id": gid, "role": "leader"} and G.tag_of(1) == "QTM"
assert "already in a guild" in refused(G.found, 1, "Other", "OTH", "🔥", now=T0)
assert "that name" in refused(G.found, 5, "quintet", "ZZ", "🔥", now=T0)
assert "that tag" in refused(G.found, 5, "Another", "QTM", "🔥", now=T0)
# ---- the emblem: a picture the leader uploads, stored as a small PNG ----------------------------------------------------
import io
from PIL import Image
assert G.page(1, now=T0)["guild"]["logo"] == 0
big = io.BytesIO(); Image.new("RGB", (400, 200), (200, 30, 30)).save(big, "PNG")
assert G.set_logo(1, big.getvalue(), now=T0) == 1
png = Image.open(io.BytesIO(G.logo_of(gid)))
assert png.format == "PNG" and max(png.size) == G.LOGO_SIZE and png.size == (128, 64)
assert G.page(1, now=T0)["guild"]["logo"] == 1 and G.browse("qtm")[0]["logo"] == 1
assert "isn't a picture" in refused(G.set_logo, 1, b"<script>alert(1)</script>", now=T0)
assert "too big" in refused(G.set_logo, 1, b"x" * (G.LOGO_MAX_BYTES + 1), now=T0)
assert G.logo_of(9999) is None
# renaming: the leader only, both still unique, logged
assert G.rename(1, "Quintet", "QTM", now=T0) is False                        # nothing changed
assert "2 to 4" in refused(G.rename, 1, "Quintet", "Q!", now=T0)
assert G.rename(1, "Quintet Reload", "qr", now=T0) is True
with db() as c:
    row = c.execute("SELECT name, tag FROM guilds WHERE id = ?", (gid,)).fetchone()
    assert (row["name"], row["tag"]) == ("Quintet Reload", "QR")
    assert c.execute("SELECT 1 FROM guild_log WHERE guild_id = ? AND kind = 'rename'", (gid,)).fetchone()
refused(G.rename, 4, "Mine", "MN", now=T0)                                 # not a leader
assert G.rename(1, "Quintet", "QTM", now=T0) is True                        # back (its own old name is free)
print("found ok")

# ---- joining: a request an officer answers; open guilds take you straight in ------------------------------------------
assert G.request(2, gid, now=T0) == "requested" and G.membership(2) is None
assert G.page(1, now=T0)["requests"][0]["name"] == "Misty"
assert "not in a guild" in refused(G.answer, 3, 2, True)                   # not even a member
G.answer(1, 2, True, now=T0 + 1)
assert G.membership(2)["role"] == "member"
assert "leader and the officers" in refused(G.answer, 2, 3, True)          # a member can't accept
G.settings(1, open_=True)
assert G.request(3, gid, now=T0 + 2) == "joined"
assert "Only the leader" in refused(G.settings, 2, open_=False)
print("join ok")

# ---- roles and kicks ---------------------------------------------------------------------------------------------------
G.set_role(1, 2, "officer", now=T0 + 3)
assert G.membership(2)["role"] == "officer"
assert "Only the leader can remove an officer" in refused(G.kick, 2, 1)
G.kick(2, 3, now=T0 + 4)                                                    # an officer kicks a member
assert G.membership(3) is None
assert "join another in 24 h" in refused(G.request, 3, gid, now=T0 + 5)     # the wait after leaving
assert G.request(3, gid, now=T0 + 4 + G.LEAVE_WAIT + 1) == "joined"
assert "Hand the guild over" in refused(G.leave, 1)
G.set_role(1, 2, "leader", now=T0 + 6)                                      # handing it over
assert G.membership(2)["role"] == "leader" and G.membership(1)["role"] == "officer"
print("roles ok")

# ---- donations: up to 1,000 a day (Argentina's day), coins gone, XP to the guild -----------------------------------------
assert G.donate(1, 600, now=T0) == 60
assert "400 left today" in refused(G.donate, 1, 500, now=T0)
assert G.donate(1, 400, now=T0) == 40
assert G.donated_today(1, now=T0) == 1000 and coins(1) == 69000
assert G.donate(1, 1000, now=T0 + 86400) == 100                             # a new day
assert "not in a guild" in refused(G.donate, 4, 10, now=T0)
page = G.page(1, now=T0 + 86400)
assert page["guild"]["level"]["xp"] == 200 and page["donated"] == 1000
assert [l["kind"] for l in page["log"]][:2] == ["donate", "donate"]
assert G.level_of(0)["level"] == 1 and G.level_of(5000)["level"] == 2 and G.level_of(10**9)["level"] == len(G.LEVELS)
assert G.level_of(4999)["members"] == 10 and G.level_of(150000)["members"] == 30
print("donations ok")

# ---- a full guild takes nobody; the last one out closes it ---------------------------------------------------------------
gid2 = G.found(5, "Tiny", "TNY", "🌙", now=T0)
with db() as c:
    c.executemany("INSERT INTO trainers (user_id, name, coins) VALUES (?, ?, 0)", [(100 + i, f"T{i}", ) for i in range(12)])
    c.executemany("INSERT INTO guild_members (user_id, guild_id, role, joined) VALUES (?, ?, 'member', 0)",
                  [(100 + i, gid2) for i in range(9)])
assert "full" in refused(G.request, 111, gid2, now=T0)
assert G.browse("tny")[0]["members"] == 10
with db() as c:
    c.execute("DELETE FROM guild_members WHERE guild_id = ? AND user_id >= 100", (gid2,))
assert G.leave(5, now=T0) == "closed" and not G.browse("tny")
print("cap ok")

# ---- the guild chat: members only, with its own unread count ------------------------------------------------------------
line = C.send(2, "Misty", "guild", "hola guild", now=T0 + 10)
got = C.fetch(1, "guild", now=T0 + 11)
assert got["kind"] == "guild" and got["messages"][-1]["text"] == "hola guild" and "[QTM]" in got["title"]
room = next(r for r in C.summary(3, now=T0 + 12)["rooms"] if r["room"] == "guild")
assert room["unread"] == 1
try:
    C.fetch(4, "guild", now=T0)
    raise AssertionError("a non-member read the guild chat")
except C.ChatError:
    pass
print("chat ok")

# ---- the storage: one slot per item kind, Pokemon up to the level's slots, everything logged ---------------------------
from pokebot.items import add_item, get_inventory
import pokebot.security as SEC
SEC.transfer_block = lambda uid, now=None: None                  # (new-account rule: its own tests)
with db() as c:
    add_item(c, 2, "poke-ball", 30); add_item(c, 2, "leftovers", 1)
    for i in range(12):
        add_item(c, 2, f"cheri-berry" if i == 0 else "oran-berry", 1)
G.put_item(2, "poke-ball", 10, now=T0); G.put_item(2, "poke-ball", 5, now=T0)
st = G.storage(2)
assert [(i["slug"], i["qty"]) for i in st["items"]] == [("poke-ball", 15)] and st["caps"] == {"items": 10, "mons": 5}
assert "can't go into the storage" in refused(G.put_item, 2, "quintetos-5", 1)
assert "don't have" in refused(G.put_item, 2, "leftovers", 2)
with db() as c:                                                   # fill the item kinds to the cap
    c.executemany("INSERT INTO guild_items (guild_id, slug, qty) VALUES (?, ?, 1)", [(gid, f"x{i}") for i in range(9)])
assert "item storage is full" in refused(G.put_item, 2, "leftovers", 1)
G.put_item(2, "poke-ball", 1, now=T0)                             # a kind already stored still fits
with db() as c:
    c.execute("DELETE FROM guild_items WHERE slug LIKE 'x%'")
G.take_item(3, "poke-ball", 6, now=T0)                            # any member takes out
assert get_inventory(3).get("poke-ball") == 6 and G.storage(1)["items"][0]["qty"] == 10
assert "doesn't have that many" in refused(G.take_item, 3, "poke-ball", 11)
with db() as c:
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, held_item, ivs, evs, moves, nature) "
              "VALUES (2, 50, 25, 'pikachu', 30, 1, 'leftovers', '{}', '{}', '[]', 'jolly')")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, favorite, ivs, evs, moves, nature) "
              "VALUES (2, 51, 1, 'bulbasaur', 5, 2, 1, '{}', '{}', '[]', 'bold')")
assert "Favorites" in refused(G.put_mon, 2, 51)
sid = G.put_mon(2, 50, snap={"name": "Pikachu"}, now=T0)
assert get_inventory(2).get("leftovers") == 2                     # its held item went back to the bag
with db() as c:
    assert not c.execute("SELECT 1 FROM pokedex WHERE user_id = 2 AND id = 50").fetchone()
assert G.storage(1)["mons"][0]["name"] == "Pikachu"
new = G.take_mon(1, sid, now=T0)
with db() as c:
    r = c.execute("SELECT pokemon_name, box_slot FROM pokedex WHERE user_id = 1 AND id = ?", (new,)).fetchone()
assert r["pokemon_name"] == "pikachu" and r["box_slot"] is not None
assert "already took" in refused(G.take_mon, 3, sid)
kinds = [l["kind"] for l in G.page(1, now=T0)["log"]]
assert {"put_item", "take_item", "put_mon", "take_mon"} <= set(kinds)
assert next(l for l in G.page(1, now=T0)["log"] if l["kind"] == "take_item")["item_name"]
print("storage ok")

# ---- the weekly clock: a countdown to Monday Dec 14, then Monday to Monday ---------------------------------------------
assert G.week_of(G.WEEKLY_START - 10) == (-1, G.WEEKLY_START)
assert G.week_of(G.WEEKLY_START) == (0, G.WEEKLY_START + G.WEEK)
assert G.week_of(G.WEEKLY_START + G.WEEK + 5)[0] == 1
import time as _t
assert _t.gmtime(G.WEEKLY_START + G.ARG).tm_wday == 0 and _t.gmtime(G.WEEKLY_START + G.ARG).tm_hour == 0   # a Monday, 00:00 ART
assert G.page(1, now=G.WEEKLY_START - 60)["week"] == {"n": -1, "started": False, "until": G.WEEKLY_START}
print("week ok")
print("GUILD TESTS PASSED")
