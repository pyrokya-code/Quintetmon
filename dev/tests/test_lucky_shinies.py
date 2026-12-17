"""Shiny titles count only lucky shinies (shiny_luck.py): new Pokemon, the Pokedex, trades, and the one-time recount."""
import json

from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import shiny_luck as L
from pokebot import titles as T
from pokebot.dex_registry import mark_caught
from pokebot.ownership import add_pokemon

# where a shiny was met says whether it was luck
assert L.lucky_met("route:fire") and L.lucky_met("wild") and L.lucky_met("legendary") and L.lucky_met("raid")
assert not any(L.lucky_met(m) for m in (None, "", "gift", "dev", "pass", "boss", "gym", "egg"))

A, B = 7101, 7102
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, 'Lucky', 0)", (A,))
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, 'Buyer', 0)", (B,))


def mon(dex, shiny=True, **extra):
    return {"id": dex, "name": f"mon{dex}", "level": 5, "exp": 0, "moves": [], "ivs": {}, "evs": {}, "nature": "Hardy",
            "shiny": shiny, "ability": "x", "is_hidden_ability": False, "gender": "M", **extra}


with db() as c:
    caught, _, _ = add_pokemon(c, A, mon(25), met="route:electric", to_box=True)     # caught exploring: lucky
    gift, _, _ = add_pokemon(c, A, mon(26), met="gift", to_box=True)                  # given by hand: not
    add_pokemon(c, A, mon(27, shiny=False), met="route:ground", to_box=True)          # not shiny: not
    kept, _, _ = add_pokemon(c, A, mon(172, lucky_shiny=False), met="egg", to_box=True)   # kept from a parent
    row = lambda i: c.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (A, i)).fetchone()
    assert row(caught)["lucky_shiny"] == 1 and row(gift)["lucky_shiny"] == 0 and row(kept)["lucky_shiny"] == 0
    assert L.row_is_lucky(row(caught), A) and not L.row_is_lucky(row(caught), B)
st = T.stats(A)
assert st["shinies"] == 1, st["shinies"]
assert st["shiny_species"] == 1, st["shiny_species"]             # Pikachu (sync_owned): not Raichu nor Pichu
print("new pokemon ok")

# a shiny from another trainer (trade / market / gift keep the OT): it doesn't count for its new owner
with db() as c:
    r = dict(c.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (A, caught)).fetchone())
    c.execute("DELETE FROM pokedex WHERE user_id = ? AND id = ?", (A, caught))
    r.update(user_id=B, id=1)
    c.execute(f"INSERT INTO pokedex ({', '.join(r)}) VALUES ({', '.join('?' * len(r))})", list(r.values()))
mark_caught(B, 25, True)                                          # (friends.gift: not lucky)
assert T.stats(B)["shinies"] == 0 and T.stats(B)["shiny_species"] == 0
assert T.stats(A)["shiny_species"] == 1                           # registered: kept after it left
mark_caught(B, 4, True, lucky=True)
assert T.stats(B)["shiny_species"] == 1
print("traded ok")

# the recount: Pokemon from before the rule, the hatch counter, titles taken back
C = 7103
with db() as c:
    c.execute("DELETE FROM market_meta WHERE key = ?", (L.MARKER,))
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, 'Old', 0)", (C,))
    ins = ("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, shiny, ot_id, met, lucky_shiny, moves, box_slot) "
           "VALUES (?, ?, ?, ?, 1, ?, ?, 0, '[]', ?2)")
    c.execute(ins, (C, 1, 133, "eevee", C, "route:normal"))      # caught: lucky
    c.execute(ins, (C, 2, 134, "vaporeon", C, None))              # from before `met`: counted
    c.execute(ins, (C, 3, 135, "jolteon", C, "egg"))              # hatched, posted on the feed: lucky
    c.execute(ins, (C, 4, 136, "flareon", C, "egg"))              # hatched, never posted: kept from a parent
    c.execute(ins, (C, 5, 150, "mewtwo", 1, "legendary"))         # bought: another OT
    c.execute(ins, (C, 6, 151, "mew", C, "gift"))                 # a gift
    for dex in (133, 134, 135, 136, 150, 151):
        c.execute("INSERT INTO dex_entries (user_id, pokemon_id, caught, shiny) VALUES (?, ?, 1, 1)", (C, dex))
    c.execute("INSERT INTO dex_entries (user_id, pokemon_id, caught, shiny) VALUES (?, 1, 1, 1)", (C,))   # released
    c.execute("CREATE TABLE IF NOT EXISTS feed (id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, "
              "user_id INTEGER NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL)")
    c.execute("INSERT INTO feed (at, user_id, kind, data) VALUES (0, ?, 'hatch', ?)", (C, json.dumps({"dex": 135})))
    c.execute("INSERT INTO feed (at, user_id, kind, data) VALUES (0, ?, 'title', ?)", (C, json.dumps({"key": "genesis"})))
    c.execute("INSERT INTO title_stats (user_id, key, n) VALUES (?, 'hatch_shiny', 12)", (C,))
    for k in ("shiny-hunter", "sparkle", "golden-hatch", "genesis"):
        T.give(c, C, k, show=False)
    c.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, 'title', 'genesis')", (C,))
taken = L.recount_once()
assert set(taken[C]) == {"sparkle", "genesis"}, taken             # 3 lucky shinies, 1 lucky hatch left
assert L.recount_once() is None                                    # once
with db() as c:
    lucky = {r["id"] for r in c.execute("SELECT id FROM pokedex WHERE user_id = ? AND lucky_shiny = 1", (C,))}
    assert lucky == {1, 2, 3}, lucky
    assert c.execute("SELECT n FROM title_stats WHERE user_id = ? AND key = 'hatch_shiny'", (C,)).fetchone()["n"] == 1
    dex = {r["pokemon_id"] for r in c.execute("SELECT pokemon_id FROM dex_entries WHERE user_id = ? AND lucky_shiny = 1", (C,))}
    assert dex == {1, 133, 134, 135}, dex                          # the released one can't be told: kept
    assert not c.execute("SELECT 1 FROM user_settings WHERE user_id = ? AND key = 'title'", (C,)).fetchone()
    assert not c.execute("SELECT 1 FROM feed WHERE user_id = ? AND kind = 'title'", (C,)).fetchone()
assert set(T.owned(C)) >= {"shiny-hunter", "golden-hatch"} and not {"sparkle", "genesis"} & set(T.owned(C))
assert "genesis" not in T.check(C) and "sparkle" not in T.check(C)  # not given back by the next check
print("recount ok")
print("LUCKY SHINY TESTS PASSED")
