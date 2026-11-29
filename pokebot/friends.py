"""Friends: requests, the list, and who of them is playing right now (in any Activity of this bot).

    request   a asks b; if b had already asked a, they're friends at once. b gets a DM.
    accept    b accepts a's request: (a, b) and (b, a) become "friends". decline drops it; cancel takes one's own back.
    remove    either side ends the friendship.
    overview  the friends (playing now first: in a raid, in a battle or trade, online; then by when they were last seen),
              the requests received and the ones sent.

Online = their Activity pinged the lobby in the last few seconds (activity_versus.LOBBY), whatever chat or call it runs in.
"""

from __future__ import annotations

import time

from pokebot.database import db

MAX_FRIENDS = 100


class FriendError(Exception):
    """A refused friends action; the message is shown to the player."""


def _name(user_id):
    with db() as conn:
        row = conn.execute("SELECT name FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    return row["name"] if row else None


def status(a, b):
    """a's side of the pair: "friends", "sent" (a asked b), "received" (b asked a) or None."""
    with db() as conn:
        mine = conn.execute("SELECT status FROM friends WHERE user_id = ? AND friend_id = ?", (a, b)).fetchone()
        theirs = conn.execute("SELECT status FROM friends WHERE user_id = ? AND friend_id = ?", (b, a)).fetchone()
    if mine and mine["status"] == "friends":
        return "friends"
    if mine:
        return "sent"
    if theirs and theirs["status"] == "pending":
        return "received"
    return None


def count(user_id):
    with db() as conn:
        return conn.execute("SELECT COUNT(*) FROM friends WHERE user_id = ? AND status = 'friends'", (user_id,)).fetchone()[0]


def request(a, b):
    """a asks b. Returns "sent", or "friends" when b had already asked a."""
    if a == b:
        raise FriendError("That's you!")
    if _name(b) is None:
        raise FriendError("That trainer hasn't started playing yet.")
    st = status(a, b)
    if st == "friends":
        raise FriendError("You're already friends.")
    if st == "sent":
        raise FriendError("You already sent them a request.")
    if count(a) >= MAX_FRIENDS:
        raise FriendError(f"You can have up to {MAX_FRIENDS} friends.")
    if st == "received":
        accept(a, b)
        return "friends"
    with db() as conn:
        conn.execute("INSERT INTO friends (user_id, friend_id, status, since) VALUES (?, ?, 'pending', ?)", (a, b, int(time.time())))
    return "sent"


def accept(b, a):
    """b accepts a's request."""
    if status(b, a) != "received":
        raise FriendError("That request is gone.")
    if count(b) >= MAX_FRIENDS:
        raise FriendError(f"You can have up to {MAX_FRIENDS} friends.")
    now = int(time.time())
    with db() as conn:
        conn.execute("UPDATE friends SET status = 'friends', since = ? WHERE user_id = ? AND friend_id = ?", (now, a, b))
        conn.execute("INSERT OR REPLACE INTO friends (user_id, friend_id, status, since) VALUES (?, ?, 'friends', ?)", (b, a, now))


def decline(b, a):
    with db() as conn:
        conn.execute("DELETE FROM friends WHERE user_id = ? AND friend_id = ? AND status = 'pending'", (a, b))


def cancel(a, b):
    with db() as conn:
        conn.execute("DELETE FROM friends WHERE user_id = ? AND friend_id = ? AND status = 'pending'", (a, b))


def remove(a, b):
    with db() as conn:
        conn.execute("DELETE FROM friends WHERE (user_id = ? AND friend_id = ?) OR (user_id = ? AND friend_id = ?)", (a, b, b, a))


def is_friend(a, b):
    return status(a, b) == "friends"


def doing(user_id, now=None):
    """What a trainer is up to: "raid", "busy" (a battle or trade), "online" or "offline"."""
    from pokebot import raids
    from pokebot.activity_versus import LOBBY, LOBBY_TTL, busy
    now = now or time.time()
    entry = LOBBY.get(user_id)
    online = entry is not None and now - entry["seen"] <= LOBBY_TTL
    if not online:
        return "offline"
    g = raids.group_of(user_id)
    if g is not None and g.state != "lobby":
        return "raid"
    if busy(user_id):
        return "busy"
    return "online"


ORDER = {"online": 0, "raid": 1, "busy": 2, "offline": 3}


def overview(user_id, now=None):
    from pokebot.activity_api import LAST_SEEN
    with db() as conn:
        rows = conn.execute(
            "SELECT f.friend_id AS id, f.status AS status, t.name AS name, "
            "(SELECT status FROM friends g WHERE g.user_id = f.friend_id AND g.friend_id = f.user_id) AS back "
            "FROM friends f JOIN trainers t ON t.user_id = f.friend_id WHERE f.user_id = ?", (user_id,)).fetchall()
        incoming = conn.execute(
            "SELECT f.user_id AS id, t.name AS name FROM friends f JOIN trainers t ON t.user_id = f.user_id "
            "WHERE f.friend_id = ? AND f.status = 'pending'", (user_id,)).fetchall()
    friends = []
    for r in rows:
        if r["status"] != "friends":
            continue
        d = doing(r["id"], now)
        friends.append({"id": str(r["id"]), "name": r["name"], "doing": d, "seen": LAST_SEEN.get(r["id"])})
    friends.sort(key=lambda f: (ORDER[f["doing"]], -(f["seen"] or 0), f["name"].lower()))
    return {"friends": friends,
            "incoming": [{"id": str(r["id"]), "name": r["name"]} for r in incoming],
            "outgoing": [{"id": str(r["id"]), "name": r["name"]} for r in rows if r["status"] == "pending"]}
