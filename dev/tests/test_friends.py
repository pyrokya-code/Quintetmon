"""Friends (friends.py): requests both ways, accepting, declining, cancelling, removing, and who's playing now."""
import time
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
from pokebot import friends as F
from pokebot.activity_versus import LOBBY

with db() as c:
    for uid, name in ((501, "Red"), (502, "Leaf"), (503, "Gold")):
        c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins, next_poke_id) VALUES (?, ?, 0, 1)", (uid, name))
        c.execute("DELETE FROM friends WHERE user_id = ? OR friend_id = ?", (uid, uid))

for bad in (lambda: F.request(501, 501), lambda: F.request(501, 999999), lambda: F.accept(502, 501)):
    try:
        bad(); raise AssertionError("should be refused")
    except F.FriendError:
        pass
assert F.request(501, 502) == "sent" and F.status(501, 502) == "sent" and F.status(502, 501) == "received"
try:
    F.request(501, 502); raise AssertionError("twice")
except F.FriendError:
    pass
ov = F.overview(502)
assert [x["name"] for x in ov["incoming"]] == ["Red"] and not ov["friends"]
assert [x["name"] for x in F.overview(501)["outgoing"]] == ["Leaf"]
F.accept(502, 501)
assert F.is_friend(501, 502) and F.is_friend(502, 501) and not F.overview(502)["incoming"]
# asking someone who already asked you: friends at once
F.request(503, 501)
assert F.request(501, 503) == "friends" and F.is_friend(503, 501)
# declining and cancelling
F.remove(501, 503); assert not F.is_friend(503, 501) and F.status(501, 503) is None
F.request(503, 502); F.decline(502, 503); assert F.status(503, 502) is None
F.request(503, 502); F.cancel(503, 502); assert F.status(502, 503) is None
# who's playing: online friends first
LOBBY.clear()
LOBBY[502] = {"name": "Leaf", "instance": "x", "seen": time.time()}
F.request(503, 501); F.accept(501, 503)
fr = F.overview(501)["friends"]
assert [(x["name"], x["doing"]) for x in fr] == [("Leaf", "online"), ("Gold", "offline")], fr
LOBBY.clear()
print("FRIENDS TESTS PASSED")
