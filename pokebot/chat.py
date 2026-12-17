"""Chat in the Activity: with friends, and with the other players of a battle or a raid.

Rooms (what the Activity asks for; the server works out who is in each, the player never names a battle or a group):
    global    everyone's chat (registered trainers), split in two language rooms, English and Spanish (CHAT_LANGS, like
              the official Discord's two channels; each line keeps its `lang`, so a bridge can pair one channel per room).
              A player reads and writes only in their room (user_settings "chat_lang", by default their game language;
              `set_chat_lang`). Kept in the database (the last KEEP_GLOBAL lines per room); read marks chat_reads peer
              GLOBAL_PEERS[lang]. Its unread lines show apart (`summary` "global"), not in the button's count.
    guild     the player's guild (guilds.py). Kept in the database (chat_guild, the last KEEP_GUILD lines per guild);
              its read mark is chat_reads peer -guild id. Pokemon can be shown there too.
    f:<id>    a private chat with a friend. Kept in the database (the last KEEP_DM lines per pair), read marks too.

A line in the global or a friend chat can carry one of the sender's Pokemon (`mon`: a snapshot of its summary, taken
when it is shared, so everyone sees it as it was): the others open it like a market listing.
    battle    the battle on the player's screen against another player (PvP or ranked).
    raid      the player's raid group (free text).
Battle and raid rooms live in memory and are forgotten ROOM_TTL after their last line.

Quick chat: a fixed set of phrases (QUICK) sent as keys, so each player reads them in their own language; free text
everywhere too. Raid bots read the raid chat and take orders (with the assistant's model, or plain keyword orders).

Senders are shown by name and an opaque key (`sid`, for muting someone on the client); real user ids aren't sent.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import random
import re
import time

from pokebot.database import db

MAX_LEN = 200
KEEP_DM = 200                     # lines kept per pair of friends
KEEP_GLOBAL = 300                 # lines kept per room of the global chat
KEEP_GUILD = 300                  # lines kept per guild
ROOM_KEEP = 100                   # lines kept per battle / raid room
ROOM_TTL = 3600                   # a battle / raid room with no new line for this long is forgotten
FETCH_MAX = 50
RATE_COUNT, RATE_WINDOW = 5, 10   # at most this many lines per this many seconds, per player
QUICK = ("hi", "gl", "gg", "wp", "nice", "wow", "oops", "thanks", "sorry", "go")

ROOMS = {}                        # room key -> Room (battles and raids)
_RATE = {}                        # user id -> [times of their recent lines]
_ids = [0]


class ChatError(Exception):
    """A refused chat action; the message is shown to the player."""


def sid(user_id):
    """An opaque, stable key for a sender (the client mutes by it); bots get one just the same."""
    return hashlib.sha1(f"qm-chat:{user_id}".encode()).hexdigest()[:12]


MAX_MONS = 3                     # Pokemon shown in one line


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


def _payload(text, quick, mon=None):
    """(text, quick) to store, or ChatError. A shared Pokemon needs no text."""
    if quick:
        if quick not in QUICK:
            raise ChatError("Pick one of the quick messages.")
        return None, quick
    text = clean(text)
    if not text and not mon:
        raise ChatError("Write something first.")
    return text or None, None


def _msg(mid, sender, name, at, text, quick, bot=False, viewer=None, lang=None, mon=None):
    """A line as the client gets it. A bot's typed lines are English templates, shown in the reader's language."""
    if bot and text:
        from pokebot.i18n import tr
        text = tr(text, lang or "es")
    out = {"id": mid, "sid": sid(sender), "name": name, "me": sender == viewer, "at": int(at), "text": text, "quick": quick}
    if mon:
        try:
            mons = json.loads(mon) if isinstance(mon, str) else mon
        except ValueError:
            mons = None
        if mons:
            mons = mons if isinstance(mons, list) else [mons]       # (a line from before: one Pokemon, not a list)
            out["mons"], out["mon"] = mons, mons[0]
    return out


def _lang(user_id):
    from pokebot.i18n import get_pref
    return get_pref(user_id)[0] or "es"


# ---------------------------------------------------------------------------------------------- battle / raid rooms
class Room:
    def __init__(self, key, kind, members):
        self.key, self.kind = key, kind
        self.members = set(members)                 # user ids who may read and write (humans only)
        self.msgs = []                              # [(id, sender, name, at, text, quick, bot)]
        self.pending = []                           # bots' lines still being "typed": [(due, n, sender, name, text, quick)]
        self.read = {}                              # user id -> last id read
        self.touched = time.time()
        self.titles = {}                            # user id -> what their chat header says (the rival's name)
        self.thinking = False                       # a model is reading the chat for this room's bots
        self.again = None                           # a line that came in meanwhile: (user id, name) to read next

    def add(self, sender, name, text, quick, now, bot=False):
        _ids[0] += 1
        self.msgs.append((_ids[0], sender, name, now, text, quick, bot))
        del self.msgs[:-ROOM_KEEP]
        self.touched = now
        return _ids[0]

    def later(self, due, sender, name, text=None, quick=None, translate=True):
        """A bot's line, shown at `due` (as if it took that long to type it). `translate`: `text` is one of the game's
        English lines (shown in each reader's language); a model's line is shown as written."""
        self.pending.append((due, len(self.pending), sender, name, text, quick, translate))
        self.touched = max(self.touched, time.time())

    def due(self, now):
        """Moves bots' lines that are due into the room (they get their id now, so polling never skips one)."""
        ready = [p for p in self.pending if p[0] <= now]
        if ready:
            self.pending = [p for p in self.pending if p[0] > now]
            for _, _n, sender, name, text, quick, translate in sorted(ready, key=lambda p: (p[0], p[1])):
                self.add(sender, name, text, quick, now, bot=translate)


def cleanup(now=None):
    now = now or time.time()
    for key in [k for k, r in ROOMS.items() if now - r.touched > ROOM_TTL and not r.pending]:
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


# ---------------------------------------------------------------------------------------------- raid bots take orders
# In the raid chat, "<bot> <order>": "Ace earthquake", "bot rex cheer heal", "Nova heal pulse Red", "bots free",
# "Ace moves". A move order stands (each turn) until changed or the floor ends; a cheer is used once, next turn. The
# orders live on the group (raids.Group.orders) and raid_combat.RaidCombat.bot_order plays them.
ORDER_FREE = ("free", "auto", "libre", "solo", "decide", "decidi", "decidí", "whatever", "stop")
ORDER_MOVES = ("moves", "movimientos", "movs", "help", "ayuda", "?")
CHEER_WORDS = {"attack": ("attack", "atk", "ataque", "atacar", "offense", "ofensa", "all-out", ""),
               "defense": ("defense", "def", "defensa", "defend", "defender", "tough"),
               "heal": ("heal", "cura", "curar", "curate", "curarse", "vida", "hp")}
CHEER_SAID = {"attack": "Next turn I'll cheer: Go all-out!", "defense": "Next turn I'll cheer: Hang tough!",
              "heal": "Next turn I'll cheer: Heal up!"}


def _norm(s):
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"[-_]", " ", (s or "").lower())).strip()


def _match_move(moves, words):
    """(move, the words left after its name) for the move named at the start of `words`, or (None, words)."""
    import difflib
    text = _norm(" ".join(words))
    best = None
    for m in moves:
        name = _norm(m.get("name") or m.get("slug"))
        if name and (text == name or text.startswith(name + " ")) and (best is None or len(name) > len(_norm(best["name"]))):
            best = m
    if best is not None:
        return best, text[len(_norm(best["name"])):].strip()
    names = {_norm(m.get("name") or m.get("slug")): m for m in moves}
    for n in range(min(4, len(words)), 0, -1):          # a typo: the closest name to the first 1-4 words
        guess = difflib.get_close_matches(_norm(" ".join(words[:n])), list(names), n=1, cutoff=0.75)
        if guess:
            return names[guess[0]], _norm(" ".join(words[n:]))
    return None, text


def raid_order(group, user_id, text):
    """Reads an order to the raid's bots in a chat line. Returns [(bot name, reply)] (English templates), or [] when the
    line isn't an order."""
    from pokebot import raids as R
    shorts = {n.split()[-1].lower(): n for n in R.BOT_NAMES}
    m = re.match(r"^\s*@?(?:bot\s+)?(" + "|".join(map(re.escape, shorts)) + r"|bots|all|todos)\b[\s,:!.]*(.*)$",
                 text or "", re.I)
    if not m:
        return []
    who, rest = m.group(1).lower(), m.group(2).strip()
    combat = group.combat if group.state == "floor" else None
    seated = [s for s in combat.seats if s.bot] if combat else []
    if who in shorts:
        seated = [s for s in seated if s.name == shorts[who]]
        speaker = shorts[who]
    else:
        speaker = seated[0].name if seated else R.BOT_NAMES[0]
    if combat is None:
        return [(speaker, "We're not fighting yet.")] if group.bots or who not in shorts else []
    if not seated:
        return []
    orders = group.__dict__.setdefault("orders", {})
    words = rest.split()
    low = _norm(rest)
    replies = []
    for seat in seated:
        moves = [mv for mv in seat.mon.get("moves", []) if isinstance(mv, dict)]
        listing = ", ".join(mv.get("name", "?") for mv in moves)
        if not low or low in ORDER_MOVES or rest.strip() == "?":
            replies.append((seat.name, f"My moves: {listing}"))
            continue
        if low in ORDER_FREE or (words and _norm(words[0]) in ORDER_FREE):
            orders.pop(seat.name, None)
            replies.append((seat.name, "Okay, I'll decide myself."))
            continue
        cheer = re.match(r"^(?:cheer|animo|anima|alenta|alentar)\s*(.*)$", low)
        if cheer:
            arg = (cheer.group(1).split() or [""])[0]
            kind = next((k for k, ws in CHEER_WORDS.items() if arg in ws), None)
            if kind is None:
                replies.append((seat.name, "Cheer what? attack, defense or heal."))
            elif group.cheers.get(seat.key, R.CHEERS) <= 0:
                replies.append((seat.name, "I have no cheers left!"))
            else:
                prev = orders.get(seat.name) or {}
                orders[seat.name] = {"cheer": kind, "then": prev.get("move") and prev}
                replies.append((seat.name, CHEER_SAID[kind]))
            continue
        move, left = _match_move(moves, words)
        if move is None:
            replies.append((seat.name, f"I don't know {rest[:40]}. My moves: {listing}"))
            continue
        target = None
        if combat.target_kind(move) in ("ally", "self_or_ally"):
            pick = None
            if left:
                pick = next((s for s in combat.seats if s is not seat and _norm(s.name).startswith(left)), None)
            pick = pick or combat.seat_of(user_id)
            if pick is None or pick is seat:
                pick = next((s for s in combat.seats if s is not seat and s.alive), None)
            target = pick.key if pick else None
        orders[seat.name] = {"move": move["slug"], "target": target}
        if target:
            replies.append((seat.name, f"On it! I'll use {move['name']} on {combat.seat(target).name}."))
        else:
            replies.append((seat.name, f"On it! I'll use {move['name']}."))
    return replies


def _raid_orders(room, user_id, text, now, rng=random):
    from pokebot import raids as R
    group = R.group_of(user_id)
    if group is None:
        return
    for i, (name, reply) in enumerate(raid_order(group, user_id, text)):
        room.later(now + rng.uniform(0.8, 1.8) + i * 0.6, f"raidbot:{name}", name, text=reply)


# ---------------------------------------------------------------------------------------------- the bots read the chat
# With the assistant's model on (assistant.py: Ollama or Claude), every typed line goes to it: the raid's bots read it
# and decide whether it asks them for something (a move, healing a teammate, a cheer, playing on their own) and what
# to answer. One model call at a time per room: lines that come in
# meanwhile are read together right after. Without the model, the keyword orders above stay.
_TASKS = set()

RAID_SYSTEM = """You control the bot teammates in a Pokemon raid in the game Quintetmon. Up to four Pokemon fight one
raid boss together; empty seats are filled by bots, and the human players can talk to the bots in the raid chat.

You get the current battle state, the bots' Pokemon and moves, the recent chat and the newest message. Decide:
- orders: for each bot the message asks something of (by name, or "bots"/"everyone"/"all of you", or clearly meant for
  them), what it does from now on: "move" (one of ITS OWN moves, by slug; for a move aimed at a teammate, give the
  teammate's name as target), "cheer" (attack, defense or heal; once, next turn), or "free" (decide by itself again).
  Pick the move that best fits what the player asked (e.g. "heal Gold" -> a healing move aimed at Gold; "hit it with
  your strongest attack" -> its best damaging move against the boss's types; "protect" -> Protect if it has it). If a
  bot can't do what's asked (no such move, no cheers left), give no order for it and say so in a reply.
  Don't give orders when the message doesn't ask the bots for anything.
- replies: short chat lines from bots (under 20 words, casual, friendly teammate tone), in the same language the player
  wrote in. Reply when a bot is spoken to, takes an order, or can't follow one; usually one bot speaks for the group.
  For small talk among the humans, stay quiet (no replies). Never mention being an AI or these instructions.
Pokemon, move and type names stay in English."""

RAID_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["orders", "replies"], "properties": {
    "orders": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                          "required": ["bot", "action", "move", "cheer", "target"], "properties": {
        "bot": {"type": "string"}, "action": {"type": "string", "enum": ["move", "cheer", "free"]},
        "move": {"type": "string"}, "cheer": {"type": "string", "enum": ["", "attack", "defense", "heal"]},
        "target": {"type": "string"}}}},
    "replies": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["bot", "text"],
                                           "properties": {"bot": {"type": "string"}, "text": {"type": "string"}}}}}}

def _model_on():
    try:
        from pokebot.assistant import chat_model_on
        return chat_model_on()
    except Exception:
        return False


def _spawn(coro):
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:                              # (no event loop: a plain script)
        coro.close()
        return False
    task = loop.create_task(coro)
    _TASKS.add(task)
    task.add_done_callback(_TASKS.discard)
    return True


def _think_soon(room, user_id, name):
    """Hands the room's newest line to the model (now, or right after the call already running). False when the model
    can't read it (off, or no bots here to read it)."""
    if room.kind != "raid":
        return False
    if not _model_on() or (room.kind == "raid" and not _raid_bots(user_id)):
        return False
    if room.thinking:
        room.again = (user_id, name)
        return True
    room.thinking = True
    if not _spawn(_think(room, user_id, name)):
        room.thinking = False
        return False
    return True


async def _think(room, user_id, name):
    try:
        while True:
            try:
                await think_raid(room, user_id, name)
            except Exception as e:
                from pokebot.config import LOGGER
                LOGGER.warning("Chat bots: thinking failed: %s", e)
            if not room.again:
                break
            (user_id, name), room.again = room.again, None
    finally:
        room.thinking = False


def _typing(text, rng=random):
    """A human pause before a line shows up: a moment to read, then about 12 characters a second."""
    return min(8.0, rng.uniform(0.8, 1.6) + len(text or "") / 12)


def _chat_lines(room, limit=12):
    out = []
    for m in room.msgs[-limit:]:
        out.append(f"{m[2]}: {m[4] if m[4] else '[' + m[5] + ']'}")
    return "\n".join(out) or "(empty)"


def _raid_bots(user_id):
    from pokebot import raids as R
    g = R.group_of(user_id)
    c = getattr(g, "combat", None) if g is not None and g.state == "floor" else None
    return [s for s in c.seats if s.bot] if c else []


def _pct(mon):
    return round(100 * max(0, mon.get("current_hp", 0)) / max(1, mon.get("max_hp", 1)))


def raid_context(group, combat):
    """The raid as the model reads it."""
    from pokebot import raids as R
    boss = combat.boss
    lines = [f"Boss: {boss.get('label') or boss.get('name')} (types {'/'.join(boss.get('types', []))}"
             f"{', Tera ' + boss['tera_type'] if boss.get('tera_type') else ''}), {round(100 * group.pool / max(1, group.pool_max))}% HP"
             f"{', Tera shield up' if group.shield else ''}. Turn {combat.turn}.", "Team:"]
    orders = group.__dict__.get("orders") or {}
    for s in combat.seats:
        mon = s.mon
        who = "bot" if s.bot else "player"
        line = f"- {s.name} ({who}): {mon.get('name')} ({'/'.join(mon.get('types', []))}), {_pct(mon)}% HP" \
               f"{'' if s.alive else ', fainted'}"
        if s.bot:
            moves = "; ".join(f"{m.get('slug')} = {m.get('name')} ({m.get('type')}, {m.get('class')}"
                              f"{', power ' + str(m['power']) if m.get('power') else ''}, {combat.target_kind(m)})"
                              for m in mon.get("moves", []) if isinstance(m, dict))
            order = orders.get(s.name)
            now = ("its order: " + (f"cheer {order['cheer']}" if "cheer" in order else f"use {order.get('move')}")) \
                if order else "no order (decides by itself)"
            line += f"; cheers left {group.cheers.get(s.key, R.CHEERS)}; {now}; moves: {moves}"
        lines.append(line)
    return "\n".join(lines)


def apply_raid_order(group, combat, order, orderer):
    """One order from the model: True when it was valid and taken."""
    from pokebot import raids as R
    seat = next((s for s in combat.seats if s.bot and s.name.lower() == str(order.get("bot", "")).lower()), None)
    if seat is None:
        return False
    orders = group.__dict__.setdefault("orders", {})
    action = order.get("action")
    if action == "free":
        orders.pop(seat.name, None)
        return True
    if action == "cheer":
        kind = order.get("cheer")
        if kind not in ("attack", "defense", "heal") or group.cheers.get(seat.key, R.CHEERS) <= 0:
            return False
        prev = orders.get(seat.name) or {}
        orders[seat.name] = {"cheer": kind, "then": prev.get("move") and prev}
        return True
    if action == "move":
        want = _norm(order.get("move"))
        move = next((m for m in seat.mon.get("moves", []) if isinstance(m, dict)
                     and want in (_norm(m.get("slug")), _norm(m.get("name")))), None)
        if move is None:
            return False
        target = None
        if combat.target_kind(move) in ("ally", "self_or_ally"):
            name = _norm(order.get("target"))
            pick = next((s for s in combat.seats if name and _norm(s.name) == name), None) \
                or next((s for s in combat.seats if name and _norm(s.name).startswith(name)), None) \
                or combat.seat_of(orderer)
            if pick is None or (pick is seat and combat.target_kind(move) == "ally"):
                pick = next((s for s in combat.seats if s is not seat and s.alive), None)
            target = pick.key if pick else None
        orders[seat.name] = {"move": move["slug"], "target": target}
        return True
    return False


async def think_raid(room, user_id, name, rng=random):
    from pokebot import raids as R
    from pokebot.assistant import complete_json
    group = R.group_of(user_id)
    combat = group.combat if group is not None and group.state == "floor" else None
    if combat is None or not any(s.bot for s in combat.seats):
        return
    newest = next((m for m in reversed(room.msgs) if m[1] == user_id and m[4]), None)
    prompt = (f"{raid_context(group, combat)}\n\nBots you control: {', '.join(s.name for s in combat.seats if s.bot)}\n\n"
              f"Recent chat:\n{_chat_lines(room)}\n\nNewest message, from {name}: {newest[4] if newest else ''}")
    answer = await complete_json(RAID_SYSTEM, prompt, RAID_SCHEMA)
    if not isinstance(answer, dict):
        return
    combat = group.combat if group.state == "floor" else None      # (the floor may have ended meanwhile)
    if combat is None:
        return
    for order in answer.get("orders") or []:
        if isinstance(order, dict):
            apply_raid_order(group, combat, order, user_id)
    bots = {s.name.lower(): s.name for s in combat.seats if s.bot}
    at = time.time()
    for reply in (answer.get("replies") or [])[:3]:
        bot = bots.get(str((reply or {}).get("bot", "")).lower())
        text = clean((reply or {}).get("text"))
        if bot and text:
            at += _typing(text, rng)
            room.later(at, f"raidbot:{bot}", bot, text=text, translate=False)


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
        rows = conn.execute("SELECT id, sender, at, text, quick, mon FROM chat_messages WHERE a = ? AND b = ? AND id > ? "
                            "ORDER BY id DESC LIMIT ?", (a, b, after, limit)).fetchall()
    return list(reversed(rows))


def _names(*ids):
    with db() as conn:
        return {r["user_id"]: r["name"] for r in conn.execute(
            f"SELECT user_id, name FROM trainers WHERE user_id IN ({','.join('?' * len(ids))})", ids).fetchall()}


def _tags(*ids):
    """Guild tags ("QTM") of these trainers, shown next to their names in the global chat."""
    from pokebot.guilds import tables
    with db() as conn:
        tables(conn)
        return {r["user_id"]: r["tag"] for r in conn.execute(
            f"SELECT m.user_id, g.tag FROM guild_members m JOIN guilds g ON g.id = m.guild_id "
            f"WHERE m.user_id IN ({','.join('?' * len(ids))})", ids).fetchall()}


def _avatars(*ids):
    """Trainer pictures (the Profile's avatar) of these senders, for the chat's round pictures; None without one."""
    from pokebot.activity_api import avatar_of
    return {i: avatar_of(i) for i in ids}


_SIDS = {}                        # sid -> trainer id, filled on a miss (a few hundred trainers: cheap)


def user_of_sid(key):
    """The trainer behind a chat sender key, or None (raid bots, ranked bots, unknown keys)."""
    key = str(key or "")[:12]
    if key not in _SIDS:
        with db() as conn:
            for r in conn.execute("SELECT user_id FROM trainers").fetchall():
                _SIDS[sid(r["user_id"])] = r["user_id"]
    return _SIDS.get(key)


def who(viewer, key):
    """What tapping a name in the chat shows: the trainer (name, guild tag, avatar, title) and the viewer's friendship
    with them. The real id goes out only here, for the profile / friend buttons; a bot is just "not a trainer"."""
    uid = user_of_sid(key)
    if uid is None:
        return {"trainer": False}
    from pokebot import friends as F
    from pokebot.titles import badge
    names = _names(uid)
    if uid not in names:
        return {"trainer": False}
    return {"trainer": True, "id": str(uid), "name": names[uid], "tag": _tags(uid).get(uid), "av": _avatars(uid)[uid],
            "title": badge(uid), "me": uid == viewer, "friend": None if uid == viewer else F.status(viewer, uid)}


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
    if room_name == "global":
        _registered_check(user_id)
        lang = chat_lang(user_id)
        with db() as conn:
            rows = list(reversed(conn.execute("SELECT id, sender, at, text, quick, mon FROM chat_global WHERE lang = ? "
                                              "AND id > ? ORDER BY id DESC LIMIT ?", (lang, after, FETCH_MAX)).fetchall()))
        names = _names(*{r["sender"] for r in rows}) if rows else {}
        tags = _tags(*{r["sender"] for r in rows}) if rows else {}
        avs = _avatars(*{r["sender"] for r in rows})
        if rows:
            _mark_read(user_id, GLOBAL_PEERS[lang], rows[-1]["id"])
        from pokebot.chat_bridge import origins
        via = origins(r["id"] for r in rows)                   # lines written in the official Discord
        return {"room": "global", "kind": "global", "title": "", "dev": _is_dev(user_id), "lang": lang,
                "messages": [{**_msg(r["id"], r["sender"], names.get(r["sender"], "?"), r["at"], r["text"], r["quick"],
                                     viewer=user_id, mon=r["mon"]), "tag": tags.get(r["sender"]), "av": avs.get(r["sender"]),
                                **({"discord": True} if r["id"] in via else {})} for r in rows]}
    if room_name == "guild":
        gid, title = _guild_check(user_id)
        sweep_invites(now)
        with db() as conn:
            rows = list(reversed(conn.execute("SELECT id, sender, at, text, quick, mon FROM chat_guild WHERE guild_id = ? "
                                              "AND id > ? ORDER BY id DESC LIMIT ?", (gid, after, FETCH_MAX)).fetchall()))
        names = _names(*{r["sender"] for r in rows}) if rows else {}
        avs = _avatars(*{r["sender"] for r in rows})
        if rows:
            _mark_read(user_id, -gid, rows[-1]["id"])
        from pokebot.chat_bridge import origins
        via = origins((r["id"] for r in rows), "guild")
        inv = _invite_marks("guild", (r["id"] for r in rows if r["quick"] in INVITE_QUICK), user_id)
        return {"room": "guild", "kind": "guild", "title": title, "drop": [d[0] for d in DROPPED.get(f"g:{gid}", [])],
                "messages": [{**_msg(r["id"], r["sender"], names.get(r["sender"], "?"), r["at"], r["text"], r["quick"],
                                     viewer=user_id, mon=r["mon"]), "av": avs.get(r["sender"]),
                                 **({"discord": True} if r["id"] in via else {}),
                                 **({"invite": inv[r["id"]]} if r["id"] in inv else {})} for r in rows]}
    if room_name.startswith("f:"):
        friend = _friend_id(room_name)
        _friend_check(user_id, friend)
        sweep_invites(now)
        rows = _dm_rows(user_id, friend, after)
        names = _names(user_id, friend)
        avs = _avatars(user_id, friend)
        if rows:
            _mark_read(user_id, friend, rows[-1]["id"])
        inv = _invite_marks("dm", (r["id"] for r in rows if r["quick"] in INVITE_QUICK), user_id)
        a, b = _pair(user_id, friend)
        return {"room": room_name, "kind": "friend", "title": names.get(friend, "?"), "peer": sid(friend),
                "drop": [d[0] for d in DROPPED.get(f"f:{a}:{b}", [])],
                "messages": [{**_msg(r["id"], r["sender"], names.get(r["sender"], "?"), r["at"], r["text"], r["quick"],
                                     viewer=user_id, mon=r["mon"]), "av": avs.get(r["sender"]),
                              **({"invite": inv[r["id"]]} if r["id"] in inv else {})} for r in rows]}
    room = _room_for(user_id, room_name, now)
    if room is None or user_id not in room.members:
        return {"room": room_name, "kind": None, "gone": True, "messages": []}
    room.due(now)
    lang = _lang(user_id)
    msgs = [m for m in room.msgs if m[0] > after][-FETCH_MAX:]
    if room.msgs:
        room.read[user_id] = max(room.read.get(user_id, 0), room.msgs[-1][0])
    return {"room": room_name, "kind": room.kind, "title": room.titles.get(user_id, ""),
            "messages": [_msg(*m, viewer=user_id, lang=lang) for m in msgs]}


def send(user_id, name, room_name, text=None, quick=None, now=None, rng=random, mon=None):
    """Posts a line (`mon`: shared Pokemon snapshots, a list of up to MAX_MONS (or one dict), global and friend chats
    only; the text places them with {m0}, {m1}... - the screen draws each as its name, tapped for its summary, and
    the ones not placed at the end). Returns the line as fetch() shows it."""
    if isinstance(mon, list):
        mon = mon[:MAX_MONS] or None
    now = now or time.time()
    stored = json.dumps(mon, separators=(",", ":")) if mon else None
    if room_name == "global":
        _registered_check(user_id)
        text, quick = _payload(text, quick, mon)
        _rate_check(user_id, now)
        lang = chat_lang(user_id)
        mid = store_global(user_id, lang, text, quick, stored, now)
        from pokebot.chat_bridge import to_discord
        to_discord(mid, user_id, name, lang, text, quick, mon)        # the official Discord's channel for this room
        return _msg(mid, user_id, name, now, text, quick, viewer=user_id, mon=mon)
    if room_name == "guild":
        gid, _title = _guild_check(user_id)
        text, quick = _payload(text, quick, mon)
        _rate_check(user_id, now)
        mid = store_guild(user_id, gid, text, quick, stored, now)
        from pokebot.chat_bridge import to_discord_guild
        to_discord_guild(mid, user_id, name, gid, text, quick, mon)   # the guild's own channel on the official Discord
        return _msg(mid, user_id, name, now, text, quick, viewer=user_id, mon=mon)
    if room_name.startswith("f:"):
        friend = _friend_id(room_name)
        _friend_check(user_id, friend)
        text, quick = _payload(text, quick, mon)
        _rate_check(user_id, now)
        a, b = _pair(user_id, friend)
        with db() as conn:
            cur = conn.execute("INSERT INTO chat_messages (a, b, sender, at, text, quick, mon) VALUES (?, ?, ?, ?, ?, ?, ?)",
                               (a, b, user_id, int(now), text, quick, stored))
            mid = cur.lastrowid
            conn.execute("DELETE FROM chat_messages WHERE a = ? AND b = ? AND id <= ?", (a, b, mid - KEEP_DM))
        _mark_read(user_id, friend, mid)
        _dm_alert(friend, name, user_id, now)
        return _msg(mid, user_id, name, now, text, quick, viewer=user_id, mon=mon)
    if mon:
        raise ChatError("Pokemon can be shown in the global chat and to friends.")
    room = _room_for(user_id, room_name, now)
    if room is None or user_id not in room.members:
        raise ChatError("That chat is closed.")
    text, quick = _payload(text, quick)
    _rate_check(user_id, now)
    room.due(now)
    mid = room.add(user_id, name, text, quick, now)
    room.read[user_id] = mid
    if room.kind == "raid" and text and not _think_soon(room, user_id, name):
        _raid_orders(room, user_id, text, now, rng)              # no model: the plain orders ("Ace earthquake")
    return _msg(mid, user_id, name, now, text, quick, viewer=user_id)


CHAT_LANGS = ("en", "es")          # the global chat's rooms (the official Discord's two language channels)
GLOBAL_PEERS = {"es": 0, "en": -10 ** 12}   # chat_reads' peer per room (0 was the whole global chat's; guilds are -id)
CHAT_LANG_KEY = "chat_lang"        # user_settings: the room the player picked


def store_global(user_id, lang, text, quick, stored_mon, now):
    """Writes a line in a global room (from the game or from the official Discord, chat_bridge.py), keeps the room at
    KEEP_GLOBAL lines and marks it read for the sender. Returns its id."""
    with db() as conn:
        mid = conn.execute("INSERT INTO chat_global (sender, at, text, quick, mon, lang) VALUES (?, ?, ?, ?, ?, ?)",
                           (user_id, int(now), text, quick, stored_mon, lang)).lastrowid
        old = conn.execute("SELECT id FROM chat_global WHERE lang = ? ORDER BY id DESC LIMIT 1 OFFSET ?",
                           (lang, KEEP_GLOBAL)).fetchone()
        if old:
            conn.execute("DELETE FROM chat_global WHERE lang = ? AND id <= ?", (lang, old["id"]))
    _mark_read(user_id, GLOBAL_PEERS[lang], mid)
    return mid


def store_guild(user_id, guild_id, text, quick, stored_mon, now):
    """Writes a line in a guild's chat (from the game or from its Discord channel, chat_bridge.py). Returns its id."""
    with db() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS chat_guild (id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, "
                     "sender INTEGER NOT NULL, at INTEGER NOT NULL, text TEXT, quick TEXT, mon TEXT)")
        mid = conn.execute("INSERT INTO chat_guild (guild_id, sender, at, text, quick, mon) VALUES (?, ?, ?, ?, ?, ?)",
                           (guild_id, user_id, int(now), text, quick, stored_mon)).lastrowid
        conn.execute("DELETE FROM chat_guild WHERE guild_id = ? AND id <= ?", (guild_id, mid - KEEP_GUILD))
    _mark_read(user_id, -guild_id, mid)
    return mid


def chat_lang(user_id):
    """The global chat room this player reads and writes in: the one they picked, else their game language."""
    with db() as conn:
        row = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = ?", (user_id, CHAT_LANG_KEY)).fetchone()
    if row and row["value"] in CHAT_LANGS:
        return row["value"]
    return "en" if _lang(user_id) == "en" else "es"


def set_chat_lang(user_id, lang):
    """The player picks the global chat's room (the chat's EN / ES switch). Returns it."""
    if lang not in CHAT_LANGS:
        raise ChatError("That chat is closed.")
    _registered_check(user_id)
    with db() as conn:
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (user_id, CHAT_LANG_KEY, lang))
    return lang


def _is_dev(user_id):
    from pokebot.config import DEV_IDS
    return user_id in DEV_IDS


def _registered_check(user_id):
    with db() as conn:
        if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (user_id,)).fetchone():
            raise ChatError("Register first to use the global chat.")


def delete_global(user_id, msg_id):
    """A developer removes a global line (moderation). Returns True when it was there."""
    if not _is_dev(user_id):
        raise ChatError("Only developers can do that.")
    from pokebot.chat_bridge import deleted_in_game
    deleted_in_game(msg_id)                                  # its message in the official Discord goes too
    with db() as conn:
        return conn.execute("DELETE FROM chat_global WHERE id = ?", (int(msg_id),)).rowcount > 0


def _guild_check(user_id):
    """(guild id, "[TAG] Name") of the player's guild, or ChatError."""
    from pokebot import guilds
    with db() as conn:
        guilds.tables(conn)
        conn.execute("CREATE TABLE IF NOT EXISTS chat_guild (id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, "
                     "sender INTEGER NOT NULL, at INTEGER NOT NULL, text TEXT, quick TEXT, mon TEXT)")
        conn.execute("CREATE INDEX IF NOT EXISTS chat_guild_g ON chat_guild (guild_id, id)")
        r = conn.execute("SELECT g.id, g.tag, g.name FROM guild_members m JOIN guilds g ON g.id = m.guild_id "
                         "WHERE m.user_id = ?", (user_id,)).fetchone()
    if not r:
        raise ChatError("You're not in a guild.")
    return r["id"], f"[{r['tag']}] {r['name']}"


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
    sweep_invites(now)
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
    try:                                             # the guild's room: always there for a member
        gid, title = _guild_check(user_id)
        with db() as conn:
            n = conn.execute("SELECT COUNT(*) FROM chat_guild WHERE guild_id = ? AND sender != ? AND id > COALESCE((SELECT "
                             "last_id FROM chat_reads WHERE user_id = ? AND peer_id = ?), 0)",
                             (gid, user_id, user_id, -gid)).fetchone()[0]
        rooms.append({"room": "guild", "kind": "guild", "title": title, "unread": min(n, 99)})
    except ChatError:
        pass
    lang = chat_lang(user_id)
    with db() as conn:                               # the player's global room: its own count (not in the button's number)
        glob = conn.execute("SELECT COUNT(*) FROM chat_global WHERE lang = ? AND sender != ? AND id > COALESCE((SELECT "
                            "last_id FROM chat_reads WHERE user_id = ? AND peer_id = ?), (SELECT last_id FROM chat_reads "
                            "WHERE user_id = ? AND peer_id = 0), 0)",
                            (lang, user_id, user_id, GLOBAL_PEERS[lang], user_id)).fetchone()[0]
    return {"rooms": rooms, "friends": friends, "global": min(glob, 99),
            "unread": sum(r["unread"] for r in rooms) + sum(friends.values())}


def forget_pair(a, b):
    """Friends no more: their chat goes too."""
    a, b = _pair(a, b)
    with db() as conn:
        conn.execute("DELETE FROM chat_messages WHERE a = ? AND b = ?", (a, b))
        conn.execute("DELETE FROM chat_reads WHERE (user_id = ? AND peer_id = ?) OR (user_id = ? AND peer_id = ?)", (a, b, b, a))


# ---- raid invitations as chat lines ---------------------------------------------------------------------------------
# An invitation to a raid group also lands in the chat: a line from the leader in their private chat with the invited
# friend (quick "raid_invite"), and for the guild's weekly boss a line in the guild's chat (quick "guild_invite", text =
# the invited mate's name; also posted in the guild's Discord channel). The line carries a Join button for the invited
# trainer (`fetch` adds "invite": the group) and is deleted when they join, when the group starts or closes, when the
# invitation is gone, or INVITE_TTL after it was sent (ignored); its Discord message goes too. An open chat drops the
# lines it still shows through `fetch`'s "drop" (DROPPED, kept DROP_KEEP).
INVITE_TTL = 300
INVITE_QUICK = ("raid_invite", "guild_invite")
DROP_KEEP = 900
DROPPED = {}                        # room key ("f:a:b" / "g:guild id") -> [(line id, when)]


def _invite_table(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS chat_invites (msg_id INTEGER NOT NULL, room TEXT NOT NULL, group_id INTEGER "
                 "NOT NULL, target INTEGER NOT NULL, at INTEGER NOT NULL, PRIMARY KEY (room, msg_id))")


def post_invite(group, target_id, now=None):
    """The leader invited `target_id` to `group` (raids.invite): the chat line(s). Never raises."""
    now = now or time.time()
    try:
        drop_invites(group.id, target_id)                      # invited again: one line, the newest
        leader = group.leader
        name = group.names.get(leader) or _names(leader).get(leader, "?")
        if getattr(group, "guild", None):
            target_name = _names(target_id).get(target_id, "?")
            mid = store_guild(leader, group.guild, target_name, "guild_invite", None, now)
            with db() as conn:
                _invite_table(conn)
                conn.execute("INSERT INTO chat_invites VALUES (?, 'guild', ?, ?, ?)", (mid, group.id, target_id, int(now)))
            from pokebot.chat_bridge import to_discord_guild
            to_discord_guild(mid, leader, name, group.guild, target_name, "guild_invite")
            return mid
        from pokebot.friends import is_friend
        if not is_friend(leader, target_id):                   # a private chat is only between friends
            return None
        a, b = _pair(leader, target_id)
        with db() as conn:
            _invite_table(conn)
            mid = conn.execute("INSERT INTO chat_messages (a, b, sender, at, text, quick) VALUES (?, ?, ?, ?, NULL, "
                               "'raid_invite')", (a, b, leader, int(now))).lastrowid
            conn.execute("INSERT INTO chat_invites VALUES (?, 'dm', ?, ?, ?)", (mid, group.id, target_id, int(now)))
        _mark_read(leader, target_id, mid)
        return mid
    except Exception as e:
        from pokebot.config import LOGGER
        LOGGER.warning("chat: raid invite line not posted: %s", e)
        return None


def _drop_rows(rows, now):
    if not rows:
        return 0
    with db() as conn:
        for r in rows:
            if r["room"] == "guild":
                line = conn.execute("SELECT guild_id FROM chat_guild WHERE id = ?", (r["msg_id"],)).fetchone()
                conn.execute("DELETE FROM chat_guild WHERE id = ?", (r["msg_id"],))
                key = f"g:{line['guild_id']}" if line else None
            else:
                line = conn.execute("SELECT a, b FROM chat_messages WHERE id = ?", (r["msg_id"],)).fetchone()
                conn.execute("DELETE FROM chat_messages WHERE id = ?", (r["msg_id"],))
                key = f"f:{line['a']}:{line['b']}" if line else None
            conn.execute("DELETE FROM chat_invites WHERE room = ? AND msg_id = ?", (r["room"], r["msg_id"]))
            if key:
                DROPPED.setdefault(key, []).append((r["msg_id"], now))
    for r in rows:
        if r["room"] == "guild":
            from pokebot.chat_bridge import deleted_in_game
            deleted_in_game(r["msg_id"], "guild")              # its message in the guild's Discord channel goes too
    return len(rows)


def drop_invites(group_id, target_id=None, now=None):
    """The invitation lines of a group (one trainer's, or all of them) go. Never raises; returns how many."""
    now = now or time.time()
    try:
        with db() as conn:
            _invite_table(conn)
            q = "SELECT msg_id, room FROM chat_invites WHERE group_id = ?" + (" AND target = ?" if target_id is not None else "")
            rows = conn.execute(q, (group_id,) + ((target_id,) if target_id is not None else ())).fetchall()
        return _drop_rows(rows, now)
    except Exception as e:
        from pokebot.config import LOGGER
        LOGGER.warning("chat: raid invite lines not dropped: %s", e)
        return 0


def _invite_live(group_id, target_id):
    from pokebot import raids
    g = raids.GROUPS.get(group_id)
    return bool(g and g.state == "lobby" and target_id in g.invited and target_id not in g.members)


def sweep_invites(now=None):
    """Invitation lines whose invitation is gone (joined, started, closed...) or older than INVITE_TTL go."""
    now = now or time.time()
    for key in list(DROPPED):
        DROPPED[key] = [d for d in DROPPED[key] if now - d[1] < DROP_KEEP]
        if not DROPPED[key]:
            DROPPED.pop(key, None)
    try:
        with db() as conn:
            _invite_table(conn)
            rows = conn.execute("SELECT msg_id, room, group_id, target, at FROM chat_invites").fetchall()
        return _drop_rows([r for r in rows if now - r["at"] >= INVITE_TTL or not _invite_live(r["group_id"], r["target"])],
                          now)
    except Exception as e:
        from pokebot.config import LOGGER
        LOGGER.warning("chat: raid invite sweep: %s", e)
        return 0


def _invite_marks(room, ids, viewer):
    """{line id: group id} of the invitation lines among `ids` addressed to `viewer` (they get the Join button)."""
    ids = [int(i) for i in ids]
    if not ids:
        return {}
    with db() as conn:
        _invite_table(conn)
        rows = conn.execute(f"SELECT msg_id, group_id FROM chat_invites WHERE room = ? AND target = ? AND msg_id IN "
                            f"({','.join('?' * len(ids))})", (room, viewer, *ids)).fetchall()
    return {r["msg_id"]: r["group_id"] for r in rows}
