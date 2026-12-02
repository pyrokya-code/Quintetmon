"""Chat in the Activity: with friends, and with the other players of a battle or a raid.

Rooms (what the Activity asks for; the server works out who is in each, the player never names a battle or a group):
    f:<id>    a private chat with a friend. Kept in the database (the last KEEP_DM lines per pair), read marks too.
    battle    the battle on the player's screen: a trainer battle, a ranked battle or a ranked battle against a bot (the
              bot answers now and then, like a person would).
    raid      the player's raid group (free text).
Battle and raid rooms live in memory and are forgotten ROOM_TTL after their last line.

Quick chat: a fixed set of phrases (QUICK) sent as keys, so each player reads them in their own language; free text
everywhere too. A ranked bot (product rule: it never reveals it's a bot) only ever "says" quick phrases, so it can't
write in the wrong language: it answers a quick phrase, or a typed line it recognises as one (BOT_HEARS: "hola",
"gg", "bien jugado"...), now and then and with human timing, and ignores the rest, as plenty of players do.

Senders are shown by name and an opaque key (`sid`, for muting someone on the client); real user ids aren't sent.
"""

from __future__ import annotations

import hashlib
import random
import re
import time

from pokebot.database import db

MAX_LEN = 200
KEEP_DM = 200                     # lines kept per pair of friends
ROOM_KEEP = 100                   # lines kept per battle / raid room
ROOM_TTL = 3600                   # a battle / raid room with no new line for this long is forgotten
FETCH_MAX = 50
RATE_COUNT, RATE_WINDOW = 5, 10   # at most this many lines per this many seconds, per player
QUICK = ("hi", "gl", "gg", "wp", "nice", "wow", "oops", "thanks", "sorry", "go")

# a ranked bot's answers: quick phrase received -> (chance to answer, phrases it may answer with)
BOT_REPLIES = {"hi": (0.6, ("hi", "gl")), "gl": (0.6, ("gl", "thanks")), "gg": (0.75, ("gg", "wp")),
               "wp": (0.6, ("thanks", "gg")), "nice": (0.35, ("thanks",)), "wow": (0.2, ("oops", "nice")),
               "oops": (0.2, ("nice",)), "thanks": (0.1, ("nice",)), "sorry": (0.3, ("gg", "nice")), "go": (0.15, ("go",))}
# a typed line -> the quick phrase it means, for a ranked bot (first match wins; Spanish and English)
BOT_HEARS = (("gg", r"\bg+ ?g+\b|good game|buena partida|buen juego"), ("wp", r"\bwp\b|well played|bien jugado"),
             ("gl", r"\bgl\b|good luck|suerte|\bglhf\b"), ("thanks", r"thank|\bty\b|\bthx\b|gracias"),
             ("sorry", r"sorry|\bsry\b|perd[oó]n|disculpa"), ("nice", r"\bnice\b|\bbuena\b|genial|crack|\bgod\b"),
             ("wow", r"\bwow+\b|\bguau\b|\bomg\b|no puede ser"), ("oops", r"\boops\b|\bups\b|\bxd+\b|\blol\b|jaja"),
             ("hi", r"\bhi\b|\bhello\b|\bhey\b|\bhola\b|\bbuenas\b|\bholi\b"))
BOT_DELAY = (2.5, 7.0)            # seconds before a bot "types" its answer
BOT_GAP = 15                      # a bot says at most one thing per this many seconds
BOT_OPEN = 0.3                    # chance it greets at the start of the battle
BOT_CLOSE = 0.5                   # chance it says gg when the battle ends

ROOMS = {}                        # room key -> Room (battles and raids)
_RATE = {}                        # user id -> [times of their recent lines]
_ids = [0]


class ChatError(Exception):
    """A refused chat action; the message is shown to the player."""


def sid(user_id):
    """An opaque, stable key for a sender (the client mutes by it); bots get one just the same."""
    return hashlib.sha1(f"qm-chat:{user_id}".encode()).hexdigest()[:12]


def clean(text):
    """One line of plain text: control characters out, spaces squeezed, at most MAX_LEN."""
    text = re.sub(r"[\x00-\x1f\x7f​-‏‪-‮⁦-⁩]", " ", str(text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:MAX_LEN]


def _rate_ok(user_id, now):
    recent = [t for t in _RATE.get(user_id, []) if now - t < RATE_WINDOW]
    if len(recent) >= RATE_COUNT:
        _RATE[user_id] = recent
        return False
    recent.append(now)
    _RATE[user_id] = recent
    return True


def _rate_check(user_id, now):
    if not _rate_ok(user_id, now):
        raise ChatError("Slow down a little!")


def _payload(text, quick):
    """(text, quick) to store, or ChatError."""
    if quick:
        if quick not in QUICK:
            raise ChatError("Pick one of the quick messages.")
        return None, quick
    text = clean(text)
    if not text:
        raise ChatError("Write something first.")
    return text, None


def _msg(mid, sender, name, at, text, quick, viewer):
    return {"id": mid, "sid": sid(sender), "name": name, "me": sender == viewer, "at": int(at), "text": text, "quick": quick}


# ---------------------------------------------------------------------------------------------- battle / raid rooms
class Room:
    def __init__(self, key, kind, members, bot=None):
        self.key, self.kind = key, kind
        self.members = set(members)                 # user ids who may read and write (humans only)
        self.msgs = []                              # [(id, sender, name, at, text, quick)]
        self.pending = []                           # a bot's lines still being "typed": [(due, name, quick)]
        self.read = {}                              # user id -> last id read
        self.touched = time.time()
        self.bot = bot                              # {"name", "id", "opened", "closed", "last"} for a ranked bot
        self.titles = {}                            # user id -> what their chat header says (the rival's name)

    def add(self, sender, name, text, quick, now):
        _ids[0] += 1
        self.msgs.append((_ids[0], sender, name, now, text, quick))
        del self.msgs[:-ROOM_KEEP]
        self.touched = now
        return _ids[0]

    def due(self, now):
        """Moves a bot's lines that are due into the room (they get their id now, so polling never skips one)."""
        ready = [p for p in self.pending if p[0] <= now]
        if ready:
            self.pending = [p for p in self.pending if p[0] > now]
            for _, name, quick in sorted(ready):
                self.add(self.bot["id"], name, None, quick, now)


def cleanup(now=None):
    now = now or time.time()
    for key in [k for k, r in ROOMS.items() if now - r.touched > ROOM_TTL]:
        ROOMS.pop(key, None)
    for uid in [u for u, ts in _RATE.items() if not ts or now - ts[-1] > RATE_WINDOW]:
        _RATE.pop(uid, None)


def _battle_of(user_id):
    """The battle on the player's Activity screen (finished ones too: there's time for a "gg"), or None."""
    from pokebot.activity_play import SCREENS
    screen = SCREENS.get(user_id)
    main = getattr(screen, "main", None) if screen else None
    if main is None or main.deleted:
        return None
    return main.battle


def battle_room(user_id, now=None):
    """The chat room of the player's battle, or None when they aren't in a battle with someone to talk to."""
    now = now or time.time()
    view = _battle_of(user_id)
    if view is None:
        return None
    kind = type(view).__name__
    if kind in ("PvPBattleView", "RankedBattleView"):
        users = view.users
        ids = [users["player"].id, users["opp"].id]
        if user_id not in ids:
            return None
        key = f"{'ranked' if kind == 'RankedBattleView' else 'pvp'}:{ids[0]}:{ids[1]}:{id(view)}"
        room = ROOMS.get(key)
        if room is None:
            room = ROOMS[key] = Room(key, "ranked" if kind == "RankedBattleView" else "pvp", ids)
        rival = users["opp"] if users["player"].id == user_id else users["player"]
        room.titles[user_id] = rival.display_name
        return room
    if kind == "RankedBotBattleView" and getattr(view, "owner", None) is not None and view.owner.id == user_id:
        key = f"rankedbot:{user_id}:{id(view)}"
        room = ROOMS.get(key)
        if room is None:
            from pokebot.ranked_bots import bot_id
            room = ROOMS[key] = Room(key, "ranked", [user_id],
                                     bot={"name": view.boss["name"], "id": bot_id(view.bot), "opened": False,
                                          "closed": False, "last": 0})
        room.titles = {user_id: room.bot["name"]}
        _bot_moods(room, view, now)
        return room
    return None


def raid_room(user_id, now=None):
    from pokebot import raids
    g = raids.group_of(user_id)
    if g is None:
        return None
    key = f"raid:{g.id}"
    room = ROOMS.get(key)
    if room is None:
        room = ROOMS[key] = Room(key, "raid", g.members)
    room.members = set(g.members)                   # who's in the group now (joins and leaves)
    room.titles = {}
    return room


def _room_for(user_id, name, now):
    if name == "battle":
        return battle_room(user_id, now)
    if name == "raid":
        return raid_room(user_id, now)
    return None


# ---------------------------------------------------------------------------------------------- a ranked bot's lines
def _bot_say(room, quick, now, rng=random):
    bot = room.bot
    if now - bot["last"] < BOT_GAP or room.pending:
        return False
    bot["last"] = now
    room.pending.append((now + rng.uniform(*BOT_DELAY), bot["name"], quick))
    return True


def _bot_moods(room, view, now, rng=random):
    """A greeting now and then at the start, a "gg" now and then at the end (each decided once)."""
    bot = room.bot
    if not bot["opened"]:
        bot["opened"] = True
        if rng.random() < BOT_OPEN:
            bot["last"] = 0
            room.pending.append((now + rng.uniform(4, 12), bot["name"], rng.choice(("hi", "gl"))))
    if getattr(view, "over", False) and not bot["closed"]:
        bot["closed"] = True
        if rng.random() < BOT_CLOSE:
            bot["last"] = 0
            room.pending = []
            room.pending.append((now + rng.uniform(3, 9), bot["name"], rng.choice(("gg", "gg", "wp"))))
    room.due(now)


def heard(text):
    """The quick phrase a typed line means (for a ranked bot), or None."""
    low = (text or "").lower()
    return next((key for key, pattern in BOT_HEARS if re.search(pattern, low)), None)


def _bot_answer(room, quick, now, rng=random):
    chance, answers = BOT_REPLIES.get(quick, (0, ()))
    if answers and rng.random() < chance:
        _bot_say(room, rng.choice(answers), now, rng)


# ---------------------------------------------------------------------------------------------- friends (database)
def _pair(a, b):
    return (a, b) if a < b else (b, a)


def _friend_check(user_id, friend_id):
    from pokebot.friends import is_friend
    if not is_friend(user_id, friend_id):
        raise ChatError("You can only chat with your friends.")


def _dm_rows(user_id, friend_id, after=0, limit=FETCH_MAX):
    a, b = _pair(user_id, friend_id)
    with db() as conn:
        rows = conn.execute("SELECT id, sender, at, text, quick FROM chat_messages WHERE a = ? AND b = ? AND id > ? "
                            "ORDER BY id DESC LIMIT ?", (a, b, after, limit)).fetchall()
    return list(reversed(rows))


def _names(*ids):
    with db() as conn:
        return {r["user_id"]: r["name"] for r in conn.execute(
            f"SELECT user_id, name FROM trainers WHERE user_id IN ({','.join('?' * len(ids))})", ids).fetchall()}


def _mark_read(user_id, peer, last):
    with db() as conn:
        conn.execute("INSERT INTO chat_reads (user_id, peer_id, last_id) VALUES (?, ?, ?) ON CONFLICT(user_id, peer_id) "
                     "DO UPDATE SET last_id = MAX(last_id, excluded.last_id)", (user_id, peer, last))


DM_ALERT_GAP = 600               # a friend who isn't playing gets at most one "new message" alert per this long, per sender
_DM_ALERTED = {}


def _dm_alert(to, sender_name, sender, now):
    """A DM / push for a friend who isn't in the Activity (if they switched the friends alert on)."""
    from pokebot.activity_versus import LOBBY, LOBBY_TTL
    here = LOBBY.get(to)
    if here and now - here["seen"] <= LOBBY_TTL:
        return
    if now - _DM_ALERTED.get((to, sender), 0) < DM_ALERT_GAP:
        return
    with db() as conn:
        row = conn.execute("SELECT friends FROM alerts WHERE user_id = ?", (to,)).fetchone()
    if not row or not row["friends"]:
        return
    _DM_ALERTED[(to, sender)] = now
    try:
        from pokebot.alerts import _spawn, send_alert
        _spawn(send_alert(to, f"{sender_name} sent you a message!", "Open Quintetmon (Friends tab) to answer."))
    except Exception:
        pass


# ---------------------------------------------------------------------------------------------- the API's side
def fetch(user_id, room_name, after=0, now=None):
    """Lines after `after` (the latest FETCH_MAX) and the room's info. Marks them read."""
    now = now or time.time()
    after = max(0, int(after or 0))
    if room_name.startswith("f:"):
        friend = _friend_id(room_name)
        _friend_check(user_id, friend)
        rows = _dm_rows(user_id, friend, after)
        names = _names(user_id, friend)
        if rows:
            _mark_read(user_id, friend, rows[-1]["id"])
        return {"room": room_name, "kind": "friend", "title": names.get(friend, "?"),
                "messages": [_msg(r["id"], r["sender"], names.get(r["sender"], "?"), r["at"], r["text"], r["quick"], user_id)
                             for r in rows]}
    room = _room_for(user_id, room_name, now)
    if room is None or user_id not in room.members:
        return {"room": room_name, "kind": None, "gone": True, "messages": []}
    room.due(now)
    msgs = [m for m in room.msgs if m[0] > after][-FETCH_MAX:]
    if room.msgs:
        room.read[user_id] = max(room.read.get(user_id, 0), room.msgs[-1][0])
    return {"room": room_name, "kind": room.kind, "title": room.titles.get(user_id, ""),
            "messages": [_msg(*m, viewer=user_id) for m in msgs]}


def send(user_id, name, room_name, text=None, quick=None, now=None, rng=random):
    """Posts a line. Returns the line as fetch() shows it."""
    now = now or time.time()
    if room_name.startswith("f:"):
        friend = _friend_id(room_name)
        _friend_check(user_id, friend)
        text, quick = _payload(text, quick)
        _rate_check(user_id, now)
        a, b = _pair(user_id, friend)
        with db() as conn:
            cur = conn.execute("INSERT INTO chat_messages (a, b, sender, at, text, quick) VALUES (?, ?, ?, ?, ?, ?)",
                               (a, b, user_id, int(now), text, quick))
            mid = cur.lastrowid
            conn.execute("DELETE FROM chat_messages WHERE a = ? AND b = ? AND id <= ?", (a, b, mid - KEEP_DM))
        _mark_read(user_id, friend, mid)
        _dm_alert(friend, name, user_id, now)
        return _msg(mid, user_id, name, now, text, quick, user_id)
    room = _room_for(user_id, room_name, now)
    if room is None or user_id not in room.members:
        raise ChatError("That chat is closed.")
    text, quick = _payload(text, quick)
    _rate_check(user_id, now)
    room.due(now)
    mid = room.add(user_id, name, text, quick, now)
    room.read[user_id] = mid
    if room.bot is not None:
        meant = quick or heard(text)
        if meant:
            _bot_answer(room, meant, now, rng)
    return _msg(mid, user_id, name, now, text, quick, user_id)


def _friend_id(room_name):
    try:
        return int(room_name[2:])
    except ValueError:
        raise ChatError("That chat is closed.")


def summary(user_id, now=None):
    """What the chat button needs: the battle / raid rooms open for this player, and unread lines per friend.
    {"rooms": [{"room", "kind", "title", "unread"}], "friends": {friend id: unread}, "unread": total}"""
    now = now or time.time()
    cleanup(now)
    rooms = []
    for name in ("battle", "raid"):
        room = _room_for(user_id, name, now)
        if room is None or user_id not in room.members:
            continue
        room.due(now)
        last = room.read.get(user_id, 0)
        unread = sum(1 for m in room.msgs if m[0] > last and m[1] != user_id)
        rooms.append({"room": name, "kind": room.kind, "title": room.titles.get(user_id, ""), "unread": unread})
    with db() as conn:
        rows = conn.execute(
            "SELECT CASE WHEN m.a = ? THEN m.b ELSE m.a END AS peer, COUNT(*) AS n FROM chat_messages m "
            "JOIN friends f ON f.user_id = ? AND f.friend_id = m.sender AND f.status = 'friends' "
            "LEFT JOIN chat_reads r ON r.user_id = ? AND r.peer_id = m.sender "
            "WHERE (m.a = ? OR m.b = ?) AND m.sender != ? AND m.id > COALESCE(r.last_id, 0) GROUP BY peer",
            (user_id, user_id, user_id, user_id, user_id, user_id)).fetchall()
    friends = {str(r["peer"]): r["n"] for r in rows}
    return {"rooms": rooms, "friends": friends, "unread": sum(r["unread"] for r in rooms) + sum(friends.values())}


def forget_pair(a, b):
    """Friends no more: their chat goes too."""
    a, b = _pair(a, b)
    with db() as conn:
        conn.execute("DELETE FROM chat_messages WHERE a = ? AND b = ?", (a, b))
        conn.execute("DELETE FROM chat_reads WHERE (user_id = ? AND peer_id = ?) OR (user_id = ? AND peer_id = ?)", (a, b, b, a))
