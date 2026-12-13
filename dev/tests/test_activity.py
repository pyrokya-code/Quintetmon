"""The Discord Activity's API (activity_api.py): sessions (none without login, dev login off by default), the trainer's
profile, party (with !set battle levels), Storage Box filters and pages, one Pokemon (only your own), badges, and the
sprite pass-through limited to PokeAPI's sprites."""
import asyncio, json, os
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import activity_api as A
from pokebot.gyms import give_badge; import pokebot.gyms as _G; _G.current_region = lambda now=None: "kanto"   # (these tests are Kanto's season)

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)


class Req:
    def __init__(self, session=None, query=None, match=None, body=None):
        self.headers = {"Authorization": f"Bearer {session}"} if session else {}
        self.query, self.match_info, self._body = query or {}, match or {}, body
    async def json(self): return self._body


def call(handler, **kw):
    r = run(handler(Req(**kw)))
    return r.status, (json.loads(r.text) if r.text else None)


IVS = json.dumps({k: 31 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")})
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins, pvp_wins, pvp_losses) VALUES (80, 'Ari', 4321, 3, 1)")
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (81, 'Bo', 0)")
    rows = [(1, 25, "Pikachu", 50, 1, None, 0), (2, 297, "Hariyama", 100, 2, None, 0), (3, 94, "Gengar", 30, None, 1, 1),
            (4, 25, "Pikachu", 12, None, 2, 0), (5, 297, "Hariyama", 40, None, 3, 0)]
    for mid, pid, name, lvl, slot, box, shiny in rows:
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, box_slot, nature, ivs, evs, moves, "
                  "exp, shiny, ability, is_hidden_ability, gender) VALUES (80,?,?,?,?,?,?,'Hardy',?,'{}',?,0,?,'Static',0,'M')",
                  (mid, pid, name, lvl, slot, box, IVS, json.dumps(["tackle"]), shiny))
    c.execute("UPDATE pokedex SET battle_level = 60 WHERE user_id = 80 AND id = 2")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, nature, ivs, evs, moves, exp, shiny, "
              "ability, is_hidden_ability, gender) VALUES (81, 9, 25, 'Pikachu', 5, 1, 'Hardy', ?, '{}', ?, 0, 0, 'Static', 0, 'M')",
              (IVS, json.dumps(["tackle"])))
give_badge(80, "brock")

# ---- sessions: nothing without one; the dev login is off unless WEB_DEV_LOGIN=1 ----
assert call(A.me)[0] == 401 and call(A.party, session="nope")[0] == 401
os.environ.pop("WEB_DEV_LOGIN", None)
assert call(A.dev_login, query={"user": "80"})[0] == 404
os.environ["WEB_DEV_LOGIN"] = "1"
status, data = call(A.dev_login, query={"user": "80"}); assert status == 200
ses = data["session"]
os.environ["WEB_DEV_LOGIN"] = "0"
assert call(A.token, body={})[0] == 400                                                # no code: refused
print("sessions ok")

# ---- profile ----
status, me = call(A.me, session=ses)
assert status == 200 and me["registered"] and me["name"] == "Ari" and me["coins"] == 4321
assert me["counts"] == {"party": 2, "box": 3, "species": 3} and me["badges"] == 1 and me["wild_ceiling"] == 64
assert me["pvp"] == {"wins": 3, "losses": 1} and me["rank"]["rating"] == 1000
print("profile ok")

# ---- party: real levels, with the !set battle level alongside ----
_, party = call(A.party, session=ses)
names = [(p["name"], p["level"], p["battle_level"]) for p in party["party"]]
assert names == [("Pikachu", 50, None), ("Hariyama", 100, 60)], names
assert party["party"][1]["stats"]["max_hp"] > 0 and party["party"][0]["moves"][0]["name"] == "Tackle"
print("party ok")

# ---- the box: filters, sort and pages ----
_, box = call(A.box, session=ses)
assert box["total"] == 3 and [i["name"] for i in box["items"]] == ["Gengar", "Pikachu", "Hariyama"]
_, shiny = call(A.box, session=ses, query={"q": "shiny"})
assert [i["name"] for i in shiny["items"]] == ["Gengar"] and shiny["items"][0]["sprite"].startswith("/api/sprite?u=")
_, by_level = call(A.box, session=ses, query={"q": "sort:level"})
assert [i["level"] for i in by_level["items"]] == [40, 30, 12]
_, page9 = call(A.box, session=ses, query={"page": "9"}); assert page9["page"] == 1 == page9["pages"]
print("box ok")

# ---- one Pokemon: only your own ----
status, mon = call(A.pokemon, session=ses, match={"id": "3"})
assert status == 200 and mon["name"] == "Gengar" and mon["box_slot"] == 1 and mon["shiny"]
assert call(A.pokemon, session=ses, match={"id": "9"})[0] == 404                       # Bo's Pikachu
# the summary's egg groups, in both languages (no data: none shown)
import pokebot.views.wild_battle as _wb
_real_eg = _wb.species_egg_groups
async def _eg(poke): return ["monster", "dragon"]
_wb.species_egg_groups = _eg
assert call(A.pokemon, session=ses, match={"id": "3"})[1]["egg_groups"] == {"en": "Monster · Dragon", "es": "Monstruo · Dragón"}
async def _none(poke): return []
_wb.species_egg_groups = _none
assert call(A.pokemon, session=ses, match={"id": "3"})[1]["egg_groups"] is None
_fit = call(A.pokemon, session=ses, match={"id": "3"})[1]["fit"]          # what the equip picker filters by (item_fit)
assert _fit["names"] and isinstance(_fit["evolves"], bool), _fit
_wb.species_egg_groups = _real_eg
assert call(A.pokemon, session=ses, match={"id": "abc"})[0] == 404
print("pokemon ok")

_, b = call(A.badges, session=ses)
assert [x["key"] for x in b["badges"] if x["won"]] == ["brock"] and len(b["badges"]) == 13
assert next(x for x in b["badges"] if x["key"] == "lorelei")["locked"] and not b["champion"]
assert run(A.sprite(Req(query={"u": "https://evil.example/x.png"}))).status == 404
assert run(A.sprite(Req(query={"u": A.SPRITE_PREFIX + "../../x"}))).status == 404
for sneaky in ("%2e%2e/%2e%2e/x.png", "..%2fx.png", "a\\..\\x.png", "x.png?u=https://evil", "x.png#frag"):
    assert run(A.sprite(Req(query={"u": A.SPRITE_PREFIX + sneaky}))).status == 404, sneaky
print("phase 1 ok")

# ---- phase 2: actions run the commands themselves, with their rules and messages ----
from pokebot.checks import ACTIVE_BATTLES
from pokebot.i18n import set_pref
from pokebot.items import get_inventory

set_pref(80, "en", True)                                     # replies in English (Spanish players get them translated)


def do(**body):
    status, data = call(A.action, session=ses, body=body)
    return status, data["messages"]


def coins(uid=80):
    with db() as c:
        return c.execute("SELECT coins FROM trainers WHERE user_id = ?", (uid,)).fetchone()["coins"]


def party_of(uid=80):
    with db() as c:
        return [(r["slot"], r["pokemon_name"], r["held_item"], r["nickname"]) for r in
                c.execute("SELECT slot, pokemon_name, held_item, nickname FROM pokedex WHERE user_id = ? AND slot IS NOT NULL "
                          "ORDER BY slot", (uid,))]


from pokebot.items import add_item
with db() as c: add_item(c, 80, "leftovers", 3)                           # no shop: items drop in battles
assert do(action="buy", item="leftovers", qty=2)[0] == 400                 # there is no buying from the bot any more
_, bag_page = call(A.bag, session=ses)
assert [(i["slug"], i["owned"], i["holdable"], i["rarity"], i["sellable"]) for i in bag_page["items"]] == \
    [("leftovers", 3, True, "epic", True)]
# the market: list one, see it among my listings, take it down
status, out = call(A.market_act, session=ses, match={"what": "sell"}, body={"item": "leftovers", "qty": 1, "price": 5000})
assert status == 200 and get_inventory(80)["leftovers"] == 2, out
_, page = call(A.market_view, session=ses)
assert page["coins"] == 4321 and page["listings"] == [] and [(l["slug"], l["price"]) for l in page["mine"]] == [("leftovers", 5000)]
status, out = call(A.market_act, session=ses, match={"what": "sell"}, body={"item": "leftovers", "qty": 9, "price": 5})
assert status == 400 and "don't have 9" in out["messages"][0], out
status, out = call(A.market_act, session=ses, match={"what": "cancel"}, body={"listing": page["mine"][0]["id"]})
assert status == 200 and get_inventory(80)["leftovers"] == 3, out
assert call(A.market_act, session=ses, match={"what": "nope"}, body={})[0] == 404
with db() as c: c.execute("UPDATE items SET quantity = 2 WHERE user_id = 80 AND item_slug = 'leftovers'")
print("market and bag ok")

status, msgs = do(action="hold", item="leftovers", slot=2)
assert party_of()[1][2] == "leftovers" and get_inventory(80)["leftovers"] == 1, msgs
status, msgs = do(action="unhold", slot=2)
assert party_of()[1][2] is None and get_inventory(80)["leftovers"] == 2, msgs
with db() as c:
    c.execute("UPDATE trainers SET coins = 100000 WHERE user_id = 80")
status, msgs = do(action="use", item="fire-tera-shard", slot=1)          # the Tera Shards are gone (Training: free)
assert "can't be used here" in " ".join(msgs), msgs
print("items ok")

status, msgs = do(action="reorder", a=1, b=2)
assert [p[1] for p in party_of()] == ["Hariyama", "Pikachu"], msgs
status, msgs = do(action="withdraw", box_slot=1)
assert [p[1] for p in party_of()] == ["Hariyama", "Pikachu", "Gengar"], msgs
status, msgs = do(action="deposit", party_slot=3)
assert [p[1] for p in party_of()] == ["Hariyama", "Pikachu"], msgs
status, msgs = do(action="swap", party_slot=2, box_slot=2)
assert [p[1] for p in party_of()] == ["Hariyama", "Pikachu"] and msgs[0].startswith("Swapped"), msgs
status, msgs = do(action="set_level", slot=1, level=55)
with db() as c:
    assert c.execute("SELECT battle_level FROM pokedex WHERE user_id = 80 AND slot = 1").fetchone()[0] == 55, msgs
do(action="set_level", slot=1, level="off")
status, msgs = do(action="nickname", slot=1, name="Sumo")
assert party_of()[0][3] == "Sumo" and msgs == ["Your **Hariyama** is now called **Sumo**!"], msgs
print("pokemon actions ok")

ACTIVE_BATTLES.add(80)
status, msgs = do(action="deposit", party_slot=2)
assert status == 409 and [p[1] for p in party_of()] == ["Hariyama", "Pikachu"]
# a battle only holds the party: a boxed Pokemon can still change; a party one can't
with db() as c:
    _bs = c.execute("SELECT box_slot FROM pokedex WHERE user_id = 80 AND box_slot IS NOT NULL").fetchone()[0]
assert do(action="nickname", slot=1, name="Nope")[0] == 409
status, msgs = do(action="nickname", box_slot=_bs, name="Boxy")
assert status == 200, msgs
with db() as c:
    assert c.execute("SELECT nickname FROM pokedex WHERE user_id = 80 AND box_slot = ?", (_bs,)).fetchone()[0] == "Boxy"
assert do(action="swap", party_slot=2, box_slot=_bs)[0] == 409          # (a swap changes the party)
ACTIVE_BATTLES.discard(80)
assert do(action="nope")[0] == 400 and do(action="reorder", a=1, b=9)[0] == 400
print("rules ok")

before = coins()
status, msgs = do(action="daily")
assert coins() == before + 10_000 and msgs[0].startswith("Daily reward:") and msgs[1].startswith("Training roulette:"), msgs
status, msgs = do(action="daily")
assert msgs[0].startswith("You already claimed your daily reward") and coins() == before + 10_000
assert call(A.me, session=ses)[1]["daily_next"] > 0
status, msgs = do(action="vote")
assert msgs == ["Voting isn't set up on this bot yet."], msgs                          # no top.gg token in tests
print("rewards ok")

# lowering IVs and EVs (free; IVs only go down), for the Training tab
with db() as c:
    c.execute("UPDATE pokedex SET evs = ? WHERE user_id = 80 AND slot = 1", (json.dumps({"speed": 100, "attack": 40}),))
def column(name):
    with db() as c:
        return json.loads(c.execute(f"SELECT {name} FROM pokedex WHERE user_id = 80 AND slot = 1").fetchone()[0])
iv, ev = (lambda: column("ivs")), (lambda: column("evs"))
status, msgs = do(action="lower_iv", slot=1, stat="speed", value=10)
assert status == 200 and iv()["speed"] == 10 and "lowered from 31 to **10**" in msgs[0], msgs
status, msgs = do(action="lower_iv", slot=1, stat="speed", value=20)
assert iv()["speed"] == 10 and "only accepts a lower value" in msgs[0], msgs
assert do(action="lower_iv", slot=1, stat="luck", value=1)[0] == 400 and do(action="lower_iv", slot=1, stat="hp", value=40)[0] == 400
status, msgs = do(action="lower_evs", slot=1, stat="speed", amount=30)
assert ev().get("speed") == 70 and ev().get("attack") == 40, (msgs, ev())
status, msgs = do(action="lower_evs", slot=1, stat="speed")                 # no amount: all of that stat
assert not ev().get("speed") and ev().get("attack") == 40, (msgs, ev())
status, msgs = do(action="lower_evs", slot=1)                               # no stat: every EV
assert not any(ev().values()), (msgs, ev())
# EVs go up here too (battles give none): 252 a stat, 508 in all
status, msgs = do(action="set_evs", slot=1, stat="speed", value=252)
assert status == 200 and ev()["speed"] == 252 and "now has 252 Spe EVs (252/508" in msgs[0], msgs
do(action="set_evs", slot=1, stat="attack", value=252)
status, msgs = do(action="set_evs", slot=1, stat="hp", value=10)
assert ev()["hp"] == 0 and "can only have 4 HP EVs" in msgs[0], msgs
do(action="set_evs", slot=1, stat="hp", value=4); assert sum(ev().values()) == 508
do(action="set_evs", slot=1, stat="speed", value=0); assert ev()["speed"] == 0 and ev()["attack"] == 252
assert do(action="set_evs", slot=1, stat="speed", value=300)[0] == 400
do(action="lower_evs", slot=1)
# boxed Pokemon (a Ditto that stays in the box, say) get their EVs set and lowered too
def box_ev():
    with db() as c:
        return json.loads(c.execute("SELECT evs FROM pokedex WHERE user_id = 80 AND box_slot = 1").fetchone()[0] or "{}")
status, msgs = do(action="set_evs", box_slot=1, stat="hp", value=252)
assert status == 200 and box_ev().get("hp") == 252, (msgs, box_ev())
do(action="lower_evs", box_slot=1, stat="hp", amount=52); assert box_ev().get("hp") == 200
do(action="lower_evs", box_slot=1); assert not any(box_ev().values())

# ---- items from stored Pokemon: one box slot, several, or the whole box (the party isn't touched) ----
with db() as c:
    c.execute("UPDATE pokedex SET held_item = 'leftovers' WHERE user_id = 80 AND box_slot = 1")
    c.execute("UPDATE pokedex SET held_item = 'life-orb' WHERE user_id = 80 AND box_slot = 2")
    c.execute("UPDATE pokedex SET held_item = 'choice-band' WHERE user_id = 80 AND box_slot = 3")
    c.execute("UPDATE pokedex SET held_item = 'focus-sash' WHERE user_id = 80 AND slot = 1")
bag = lambda slug: get_inventory(80).get(slug, 0)
def holding(where):
    with db() as c:
        return c.execute(f"SELECT held_item FROM pokedex WHERE user_id = 80 AND {where}").fetchone()[0]
before = {k: bag(k) for k in ("leftovers", "life-orb", "choice-band", "focus-sash")}
status, msgs = do(action="unhold", box_slot=1)
assert holding("box_slot = 1") is None and bag("leftovers") == before["leftovers"] + 1 and "Box Slot #1" in msgs[0], msgs
status, msgs = do(action="unhold", box_slot=1)
assert "None of those Pokemon is holding an item." in msgs[0], msgs
status, msgs = do(action="unhold", box_all=True)
assert holding("box_slot = 2") is None and holding("box_slot = 3") is None and "2 items" in msgs[0], msgs
assert bag("life-orb") == before["life-orb"] + 1 and bag("choice-band") == before["choice-band"] + 1
assert holding("slot = 1") == "focus-sash"                                   # the party keeps its items
status, msgs = do(action="unhold", box_all=True)
assert "No Pokemon in your Storage Box is holding an item." in msgs[0], msgs
with db() as c:
    c.execute("UPDATE pokedex SET held_item = NULL WHERE user_id = 80 AND slot = 1")

# ---- the order of a Pokemon's moves (its battle buttons) ----
with db() as c:
    c.execute("UPDATE pokedex SET moves = ? WHERE user_id = 80 AND slot = 1", (json.dumps(["tackle", "ember", "thunderbolt"]),))
def moves_of():
    with db() as c:
        return json.loads(c.execute("SELECT moves FROM pokedex WHERE user_id = 80 AND slot = 1").fetchone()[0])
status, msgs = do(action="swap_moves", slot=1, a=1, b=3)
assert moves_of() == ["thunderbolt", "ember", "tackle"] and "switched places" in msgs[0], msgs
status, msgs = do(action="swap_moves", slot=1, a=2, b=4)                       # only 3 moves
assert moves_of() == ["thunderbolt", "ember", "tackle"] and "between 1 and 3" in msgs[0], msgs
assert do(action="swap_moves", slot=1, a=1, b=9)[0] == 400
# a boxed Pokemon's moves change from the Box, even during a battle (only that Pokemon is touched)
with db() as c:
    c.execute("UPDATE pokedex SET moves = ? WHERE user_id = 80 AND box_slot = 1", (json.dumps(["tackle", "ember"]),))
def box_moves():
    with db() as c:
        return json.loads(c.execute("SELECT moves FROM pokedex WHERE user_id = 80 AND box_slot = 1").fetchone()[0])
ACTIVE_BATTLES.add(80)
status, msgs = do(action="swap_moves", box_slot=1, a=1, b=2)
assert status == 200 and box_moves() == ["ember", "tackle"] and "switched places" in msgs[0], (status, msgs)
assert do(action="swap_moves", slot=1, a=1, b=2)[0] == 409                    # the party still waits for the battle
ACTIVE_BATTLES.discard(80)

# ---- expired sessions are forgotten (they would pile up in memory otherwise) ----
fresh, stale = A.new_session(91, "x"), A.new_session(92, "y")
A.SESSIONS[stale] = (92, 0, "y")
assert A.purge_sessions() >= 1 and stale not in A.SESSIONS and fresh in A.SESSIONS and ses in A.SESSIONS
# a restart (!reload) doesn't sign anyone out: the session comes back from web_sessions (stored by its hash)
dict.clear(A.SESSIONS)
assert A.SESSIONS.get(fresh) == (91, A.SESSIONS.get(fresh)[1], "x") and A.SESSIONS.get(stale) is None
with db() as _c:
    assert _c.execute("SELECT COUNT(*) FROM web_sessions WHERE token_hash = ?", (fresh,)).fetchone()[0] == 0   # never the token
A.SESSIONS.pop(fresh); dict.clear(A.SESSIONS)
assert A.SESSIONS.get(fresh) is None and A.SESSIONS.get(ses)[0] is not None
print("sessions survive a restart ok")

# ---- phase 4 ----
# a new player registers with the name the session was opened with (Discord's), then needs a starter
new = A.new_session(90, "Nova")
res_me = call(A.me, session=new)[1]; assert res_me["registered"] is False and res_me["lang"] == "es" and "suggested_name" in res_me
status, data = call(A.action, session=new, body={"action": "register"})
assert status == 200 and "Nova" in data["messages"][0], data
status, me90 = call(A.me, session=new)
assert me90["registered"] and me90["needs_starter"] and me90["exp_share"] is False
with db() as c:
    assert c.execute("SELECT name FROM trainers WHERE user_id = 90").fetchone()[0] == "Nova"
    assert c.execute("SELECT quantity FROM items WHERE user_id = 90 AND item_slug = 'poke-ball'").fetchone()[0] == 10
assert call(A.action, session=new, body={"action": "starter", "starter": "../x"})[0] == 400
# settings: Exp. Share and language (answered in the new language)
status, msgs = do(action="expshare", on=True)
assert "ON" in msgs[0] and call(A.me, session=ses)[1]["exp_share"] is True, msgs
do(action="expshare", on=False); assert call(A.me, session=ses)[1]["exp_share"] is False
status, msgs = do(action="language", lang="es")
assert msgs[0].startswith("Idioma cambiado a") and call(A.me, session=ses)[1]["lang_manual"], msgs
status, msgs = do(action="language", lang="en")
assert msgs[0].startswith("Language set to"), msgs
assert do(action="language", lang="klingon")[0] == 400
# releasing (confirmed in the Activity): a box Pokemon goes, its item back to the bag; the last party one can't
with db() as c:
    c.execute("UPDATE pokedex SET held_item = 'leftovers' WHERE user_id = 80 AND box_slot = 3")
    before = get_inventory(80).get("leftovers", 0)
status, msgs = do(action="release", box_slot=3)
with db() as c:
    assert not c.execute("SELECT 1 FROM pokedex WHERE user_id = 80 AND box_slot = 3").fetchone()
assert "released" in msgs[0] and get_inventory(80).get("leftovers", 0) == before + 1, msgs
status, msgs = do(action="release", box_slot=999)
assert "Nothing at box slot" in msgs[0], msgs
with db() as c:
    party_ids = [r[0] for r in c.execute("SELECT id FROM pokedex WHERE user_id = 80 AND slot IS NOT NULL ORDER BY slot")]
    c.execute(f"UPDATE pokedex SET slot = NULL, box_slot = 900 + id WHERE user_id = 80 AND id IN ({','.join(map(str, party_ids[1:]))})")
status, msgs = do(action="release", slot=1)
assert "keep at least one" in msgs[0], msgs
with db() as c:
    for i, pid in enumerate(party_ids[1:], start=2):
        c.execute("UPDATE pokedex SET slot = ?, box_slot = NULL WHERE id = ?", (i, pid))
# the Box's mass release: boxed ones by id, all or nothing (a favorite, a party one or a gone one cancels it)
with db() as c:
    boxed = [r[0] for r in c.execute("SELECT id FROM pokedex WHERE user_id = 80 AND box_slot IS NOT NULL AND box_slot < 900 ORDER BY box_slot")]
    party_one = c.execute("SELECT id FROM pokedex WHERE user_id = 80 AND slot = 1").fetchone()[0]
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, box_slot, ivs, evs, moves, held_item) "
              "VALUES (80, 700, 25, 'pikachu', 5, 700, '{}', '{}', '[]', 'leftovers'), (80, 701, 25, 'pikachu', 5, 701, '{}', '{}', '[]', NULL)")
    two = [r[0] for r in c.execute("SELECT id FROM pokedex WHERE user_id = 80 AND box_slot IN (700, 701) ORDER BY box_slot")]
    before = get_inventory(80).get("leftovers", 0)
    c.execute("UPDATE pokedex SET favorite = 1 WHERE id = ?", (two[1],))
status, msgs = do(action="release_many", ids=two)
assert status == 400 and "Favorites" in msgs[0], msgs
with db() as c:
    c.execute("UPDATE pokedex SET favorite = 0 WHERE id = ?", (two[1],))
assert do(action="release_many", ids=two + [party_one])[0] == 409          # a party Pokemon isn't in the box
with db() as c:                                                          # one in a saved team: nothing goes
    c.execute("INSERT INTO saved_teams (user_id, name, ids) VALUES (80, 'raid', ?)", (f"[{two[0]}]",))
status, msgs = do(action="release_many", ids=two)
assert status == 400 and "saved team" in msgs[0], msgs
team_box = call(A.box, session=ses, query={"select": "1"})[1]
assert [x["team"] for x in team_box["all"] if x["id"] == two[0]] == [True]
assert all(not x["team"] for x in team_box["all"] if x["id"] != two[0])
with db() as c:
    c.execute("DELETE FROM saved_teams WHERE user_id = 80")
assert do(action="release_many", ids=[])[0] == 400 and do(action="release_many", ids=["x"])[0] == 400
status, msgs = do(action="release_many", ids=two)
assert status == 200 and "released 2 Pokemon" in msgs[0], msgs
with db() as c:
    assert not c.execute("SELECT 1 FROM pokedex WHERE user_id = 80 AND box_slot IN (700, 701)").fetchone()
assert get_inventory(80).get("leftovers", 0) == before + 1
# the box's select mode lists every match (favorite / rare marks), only when asked
listed = call(A.box, session=ses, query={"select": "1"})[1]
assert "all" in listed and len(listed["all"]) == listed["matching"] and "all" not in call(A.box, session=ses)[1]
# forms: listed only for species that have them
assert A.forms_of(479)[0] == {"key": "normal", "label": "Normal"} and len(A.forms_of(479)) == 6 and A.forms_of(25) == []
# ranking: top 10 and the player's own place
with db() as c:
    c.execute("INSERT OR REPLACE INTO ranked (user_id, rating, wins, losses, draws, peak) VALUES (80, 1234, 5, 2, 0, 1250)")
    c.execute("INSERT OR REPLACE INTO ranked (user_id, rating, wins, losses, draws, peak) VALUES (81, 1300, 7, 1, 0, 1300)")
status, rk = call(A.ranking, session=ses)
assert [r["name"] for r in rk["top"]] == ["Bo", "Ari"] and rk["top"][1]["me"] and rk["me"]["position"] == 2, rk

set_pref(80, "es", True)
set_pref(80, "es", True)                                     # and in Spanish for a Spanish-speaking player
status, msgs = do(action="nickname", slot=1, name="Toro")
assert msgs == ["¡Tu **Hariyama** ahora se llama **Toro**!"], msgs
# !explore's types for the Activity's menu: one type each, names in the player's language
status, data = call(A.routes, session=ses)
assert status == 200 and len(data["types"]) == 18 and {"key": "fire", "name": "Fuego"} in data["types"], data
assert "routes" not in data
# Spanish messages point to the Spanish command names (both always work); English ones are untouched
from pokebot.i18n import tr, spanish_commands
assert spanish_commands("Use `!learn \"x\"` or !shop, not `!devmon` / `/learn`") == "Use `!aprender \"x\"` or !tienda, not `!devmon` / `/learn`"
assert tr("Pick a type. Types: x.", "es").startswith("Elige un tipo")
assert tr("Pick a type: `!explore <type> [party slot]`. Types: x.", "en").startswith("Pick a type: `!explore <type>")
print("ACTIVITY TESTS PASSED")
