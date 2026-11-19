"""Fusions (ownership.py + !release + trades): the partner leaves the party / box while fused and comes back to the box,
exactly as it was, when unfused; a fused Pokemon can't be released (its partner would be lost) and a trade carries the
partner inside."""
import asyncio, json
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot.bot import bot
from pokebot.ownership import absorb_partner, find_fusion_partner, release_partner
from pokebot.activity_actions import CapturedCtx

def run(coro): return asyncio.new_event_loop().run_until_complete(coro)

def add(uid, pid, name, slot=None, box=None, **extra):
    with db() as c:
        nid = (c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM pokedex WHERE user_id = ?", (uid,)).fetchone()[0])
        cols = {"user_id": uid, "id": nid, "pokemon_id": pid, "pokemon_name": name, "level": 70, "exp": 0, "moves": "[]",
                "ivs": json.dumps({"hp": 31}), "evs": "{}", "nature": "Timid", "friendship": 70, "slot": slot, "box_slot": box,
                "shiny": 0, "ability": "As One", "is_hidden_ability": 0, "gender": "-", **extra}
        c.execute(f"INSERT INTO pokedex ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", list(cols.values()))
        c.execute("UPDATE trainers SET next_poke_id = ? WHERE user_id = ?", (nid + 1, uid))    # as allocate_id would
        return nid

def rows(uid):
    with db() as c:
        return {r["pokemon_name"]: dict(r) for r in c.execute("SELECT * FROM pokedex WHERE user_id = ?", (uid,))}

with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (1, 'A', 0)")
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (2, 'B', 0)")
calyrex = add(1, 898, "Calyrex", slot=1)
add(1, 896, "Glastrier", slot=2, held_item="leftovers", nickname="Frosty")
add(1, 896, "Glastrier", box=4)                                    # a second one, in the box

# the box one is taken first; it leaves the box, kept with everything inside the fused Pokemon
with db() as c:
    partner = find_fusion_partner(c, 1, 896, calyrex)
    assert partner["box_slot"] == 4
    absorb_partner(c, 1, calyrex, partner)
r = rows(1)
assert [x["box_slot"] for x in r.values() if x["pokemon_name"] == "Glastrier"] == [None]           # only the party one left
kept = json.loads(r["Calyrex"]["fused_with"])
assert kept["pokemon_name"] == "Glastrier" and kept["ivs"] == json.dumps({"hp": 31}) and kept["level"] == 70

# a fused Pokemon can't be released; its partner would be lost
ctx = CapturedCtx(1, "A"); run(bot.get_command("release").callback(ctx, "party", slots="1"))
assert "Unfuse them first" in ctx.replies[0] and not ctx.views, ctx.replies

# unfusing: the partner comes back to the box, as it was
with db() as c:
    row = c.execute("SELECT * FROM pokedex WHERE user_id = 1 AND id = ?", (calyrex,)).fetchone()
    assert release_partner(c, 1, row) == "Glastrier"
r = rows(1)
assert r["Calyrex"]["fused_with"] is None
with db() as c:
    back = c.execute("SELECT * FROM pokedex WHERE user_id = 1 AND pokemon_id = 896 AND box_slot IS NOT NULL").fetchone()
assert back and back["box_slot"] == 1 and back["level"] == 70 and back["nature"] == "Timid"
with db() as c:                                                    # nothing kept: nothing comes back (old fusions)
    row = c.execute("SELECT * FROM pokedex WHERE user_id = 1 AND id = ?", (calyrex,)).fetchone()
    assert release_partner(c, 1, row) is None

# a party partner (with a nickname) is taken when the box has none; the party closes the gap
with db() as c:
    c.execute("DELETE FROM pokedex WHERE user_id = 1 AND pokemon_id = 896 AND box_slot IS NOT NULL")
    partner = find_fusion_partner(c, 1, 896, calyrex)
    assert partner["nickname"] == "Frosty" and partner["slot"] == 2
    absorb_partner(c, 1, calyrex, partner)
assert "Glastrier" not in rows(1)

# a trade moves the fused Pokemon with its partner inside
from pokebot.trading import TradeSession, TradeView, trade_snapshot
add(2, 25, "Pikachu", slot=1)
ua, ub = Obj(id=1, display_name="A", mention="<@1>"), Obj(id=2, display_name="B", mention="<@2>")
session = TradeSession(ua, ub); view = TradeView(session)
with db() as c:
    ra = c.execute("SELECT * FROM pokedex WHERE user_id = 1 AND id = ?", (calyrex,)).fetchone()
    rb = c.execute("SELECT * FROM pokedex WHERE user_id = 2").fetchone()
session.offers = {1: {"db_id": ra["id"], "name": "Calyrex"}, 2: {"db_id": rb["id"], "name": "Pikachu"}}
ok, _ = view.execute()
assert ok and json.loads(rows(2)["Calyrex"]["fused_with"])["nickname"] == "Frosty"
print("FUSION TESTS PASSED")
