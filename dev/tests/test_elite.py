"""The Elite Four run (elite.py): in one go and in order, the party carrying over with a rest in between (status cured, PP
back, half the HP back, fainted ones revived), losing or changing the party ends it, the first clear gives all five wins and their coins with the
Champion, a rematch run pays each member, and the Hall of Fame picture."""
import asyncio, json
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot.builder import build_pokemon
from pokebot import elite as E, gyms as G
from pokebot.views.gym_battle import GymBattleView


def run(c): return asyncio.new_event_loop().run_until_complete(c)
def mon(name, db_id):
    p = run(build_pokemon(name, level=80)); p["db_id"] = db_id; return p


UID = 70
with db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins) VALUES (?, 'Ace', 0)", (UID,))
for k in G.GYM_KEYS:
    G.give_badge(UID, k)

# ---- in order, one run ----
assert E.next_key(UID) == "lorelei" and G.locked_reason(UID, "lorelei") is None
assert G.locked_reason(UID, "lance") == "The Elite Four is fought in one go: start with Lorelei."
party = [mon("pikachu", 1), mon("hariyama", 2), mon("gengar", 3)]
E.start(UID, False, party)
assert E.current(UID)["party"] == [1, 2, 3]

# ---- a rest between members: status cured, PP back, half the HP back (fainted ones revived with half); items come back ----
party[0]["current_hp"] = 0
party[1]["current_hp"] = party[1]["max_hp"] // 4
party[1]["status"], party[1]["held_item"] = "brn", None
party[2]["held_item"] = "leftovers"
slug = party[2]["moves"][0]["slug"]; party[2]["pp"][slug] = 3
assert E.won_member(UID, "lorelei", party) == "bruno"
assert G.locked_reason(UID, "bruno") is None and "goes on with Elite Four Bruno" in G.locked_reason(UID, "lorelei")
fresh = [mon("pikachu", 1), mon("hariyama", 2), mon("gengar", 3)]
fresh[1]["held_item"] = "sitrus-berry"                       # eaten in the last battle: held again in the next one
E.apply(fresh, E.current(UID))
by_id = {p["db_id"]: p for p in fresh}
assert abs(by_id[1]["current_hp"] / by_id[1]["max_hp"] - 0.5) < 0.02                         # revived with half
assert by_id[2]["status"] is None and abs(by_id[2]["current_hp"] / by_id[2]["max_hp"] - 0.75) < 0.02 and by_id[2]["held_item"] == "sitrus-berry"
assert slug not in by_id[3]["pp"]                                                              # PP full again
fresh[1]["held_item"] = None
print("run carries over ok")

# ---- the first clear: nothing along the way, all five wins and their coins with the Champion ----
def battle(key, rematch=False, party=None):
    v = GymBattleView.__new__(GymBattleView)
    v.owner = type("U", (), {"id": UID, "name": "Ace", "display_name": "Ace"})()
    v.party, v.boss_key, v.rematch, v.test, v.won, v.over = party or fresh, key, rematch, False, False, False
    return v
for key in ("bruno", "agatha", "lance"):
    for p in fresh:
        p["current_hp"] = p["max_hp"] // 3
    log = []; battle(key).pay_victory(log)
    assert key in G.badges_of(UID) and any("10,000 coins" in l for l in log), log            # each member pays as it falls
    assert any(l.startswith(("Next:", "You beat the Elite Four!")) for l in log), log
    assert "lorelei" not in G.rematches_of(UID)                     # no Elite Four rematch before the Champion
    if key == "lance":                                       # the Champion is fought fresh: nothing carried over
        assert E.current(UID)["state"] == {} and any("fully healed" in l for l in log), log
    else:
        assert E.current(UID)["state"] and any("items back" in l for l in log), log
lost = battle("blue"); lost.end_elite_run()                 # the Champion isn't part of the run: losing keeps it open
assert E.current(UID) is not None and E.next_key(UID) == "blue" and G.locked_reason(UID, "blue") is None
log = []; battle("blue").pay_victory(log)                    # Lorelei (won outside pay_victory above) is made up here
assert set(G.ELITE_KEYS) <= G.badges_of(UID) and E.current(UID) is None, log
assert any("for beating Lorelei" in l for l in log), log
with db() as c:
    assert c.execute("SELECT coins FROM trainers WHERE user_id = ?", (UID,)).fetchone()[0] == 5 * G.FIRST_WIN_COINS
assert G.progress(UID) == (8, True) and any("new Champion" in l for l in log)
print("first clear ok")

# ---- a rematch run pays each member; losing ends it; a changed party ends it ----
E.start(UID, True, fresh)
log = []; battle("lorelei", rematch=True).pay_victory(log)
assert any("coins" in l for l in log) and E.next_key(UID) == "bruno"
lost = battle("bruno", rematch=True); lost.end_elite_run()
assert E.current(UID) is None and E.next_key(UID) == "lorelei"
print("rematch and losing ok")

# ---- the Hall of Fame picture ----
from pokebot.rendering import render_hall_of_fame
buf = render_hall_of_fame(fresh, [None] * 3, "Ace", "2026-11-25")
assert buf.getvalue()[:4] == b"\x89PNG"
print("hall of fame ok")

print("ELITE TESTS PASSED")
