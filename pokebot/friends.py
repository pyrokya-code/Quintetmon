"""Friends: requests, the list, and who of them is playing right now (in any Activity of this bot).

    request   a asks b; if b had already asked a, they're friends at once. b gets a DM.
    accept    b accepts a's request: (a, b) and (b, a) become "friends". decline drops it; cancel takes one's own back.
    remove    either side ends the friendship.
    suggest   trainers who opened the Activity in a server you opened it in too, that aren't friends or asked yet.
overview  the friends (playing now first: in a raid, in a battle or trade, online; then by when they were last seen),
              the requests received and the ones sent.

gift      a Pokemon to a friend, right away: it goes to their party (or box), its held item back to the giver's bag.
          Not the giver's last party Pokemon, not a fused one, not while either is in a battle or trade.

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
    from pokebot.chat import forget_pair
    forget_pair(a, b)                                   # their private chat goes with the friendship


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
    from pokebot.activity_api import last_seen
    with db() as conn:
        rows = conn.execute(
            "SELECT f.friend_id AS id, f.status AS status, t.name AS name, t.last_seen AS last_seen, "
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
        from pokebot.activity_api import avatar_of
        from pokebot.titles import badge
        friends.append({"id": str(r["id"]), "name": r["name"], "doing": d, "seen": last_seen(r["id"], r["last_seen"]),
                        "avatar": avatar_of(r["id"]), "title": badge(r["id"])})
    friends.sort(key=lambda f: (ORDER[f["doing"]], -(f["seen"] or 0), f["name"].lower()))
    return {"friends": friends,
            "incoming": [{"id": str(r["id"]), "name": r["name"]} for r in incoming],
            "outgoing": [{"id": str(r["id"]), "name": r["name"]} for r in rows if r["status"] == "pending"],
            "suggested": suggest(user_id)}


GUILD_SAVE_EVERY = 600                 # seconds between saves of the same (player, server)
_GUILD_SAVED = {}


def saw_in_guild(user_id, guild_id, now=None):
    now = int(now or time.time())
    if now - _GUILD_SAVED.get((user_id, guild_id), 0) < GUILD_SAVE_EVERY:
        return
    _GUILD_SAVED[(user_id, guild_id)] = now
    with db() as conn:
        conn.execute("INSERT INTO player_guilds (user_id, guild_id, seen) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id, guild_id) DO UPDATE SET seen = excluded.seen", (user_id, guild_id, now))


def suggest(user_id, limit=10):
    """People who play in a server you play in too (most recently seen first), not yet friends or asked either way."""
    with db() as conn:
        rows = conn.execute(
            "SELECT o.user_id AS id, t.name AS name, MAX(o.seen) AS seen FROM player_guilds m "
            "JOIN player_guilds o ON o.guild_id = m.guild_id AND o.user_id != m.user_id "
            "JOIN trainers t ON t.user_id = o.user_id "
            "WHERE m.user_id = ? AND o.user_id NOT IN "
            "(SELECT friend_id FROM friends WHERE user_id = ? UNION SELECT user_id FROM friends WHERE friend_id = ?) "
            "GROUP BY o.user_id ORDER BY seen DESC LIMIT ?", (user_id, user_id, user_id, limit)).fetchall()
    return [{"id": str(r["id"]), "name": r["name"]} for r in rows]


def gift(giver, friend, poke_id):
    """Gives Pokemon `poke_id` of `giver` to `friend`. Returns (name, "party" | "box")."""
    from pokebot.activity_versus import busy
    from pokebot.dex_registry import mark_caught
    from pokebot.items import add_item, is_built_in
    from pokebot.ownership import allocate_id, close_party_gaps, first_free_box_slot, first_free_slot
    if not is_friend(giver, friend):
        raise FriendError("You can only give Pokemon to your friends.")
    if busy(giver) or busy(friend):
        raise FriendError("Not during a battle or trade.")
    from pokebot.security import transfer_block
    blocked = transfer_block(giver)
    if blocked:
        raise FriendError(blocked)
    with db() as conn:
        row = conn.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (giver, poke_id)).fetchone()
        if not row:
            raise FriendError("That Pokemon isn't yours.")
        if row["fused_with"]:
            raise FriendError("Unfuse it first.")
        if row["no_breed"]:
            raise FriendError("Reward Pokemon (battle pass, first-win prizes) stay with their trainer: they can't be traded, given away or sold.")
        if row["favorite"]:
            raise FriendError("Favorites can't be given away (unmark the ♥ first).")
        if row["slot"] is not None:
            party = conn.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = ? AND slot IS NOT NULL", (giver,)).fetchone()[0]
            if party <= 1:
                raise FriendError("You can't give away your last party Pokemon.")
        cols = dict(row)
        cols["favorite"] = 0                            # their own favorites are theirs to pick
        if cols.get("held_item") and not is_built_in(cols["held_item"]):   # the held item stays with its trainer
                                                        # (a plate / memory is the Pokemon's type: it goes along)
            add_item(conn, giver, cols["held_item"], 1)
            cols["held_item"] = None
        conn.execute("DELETE FROM pokedex WHERE user_id = ? AND id = ?", (giver, poke_id))
        slot = first_free_slot(conn, friend)
        cols.update(user_id=friend, id=allocate_id(conn, friend), slot=slot,
                    box_slot=None if slot else first_free_box_slot(conn, friend))
        conn.execute(f"INSERT INTO pokedex ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", list(cols.values()))
        if row["slot"] is not None:
            close_party_gaps(conn, giver)
    mark_caught(friend, row["pokemon_id"], bool(row["shiny"]))
    from pokebot.security import check_gift
    check_gift(giver, friend, row["pokemon_name"])
    from pokebot.titles import track
    track(giver, "gift")
    return (row["nickname"] or row["pokemon_name"]), ("party" if slot else "box")
