"""Guilds: groups of trainers with their own page (bottom-bar section "guild"), chat room and level.

    found      FOUND_COST coins: a name, a tag ([QTM], shown next to the members' names) and an emblem (EMBLEMS)
    roles      leader (one; everything, hands the guild over), officer (accepts / declines requests, kicks members),
               member
    joining    a request an officer accepts, or straight in when the leader opened the guild; one guild at a time, and
               after leaving or being kicked LEAVE_WAIT before joining another (no hopping for the weekly boss)
    growing    guild XP: donations (each member up to DONATE_MAX coins a day, Argentina's day; the coins are gone, a
               sink) and, later, the weekly missions. LEVELS: members, storage slots (items / Pokemon) per level.
    log        what happened (joins, leaves, donations, roles; later the storage), newest LOG_KEEP kept, for everyone

Guilds are never wiped (seasons only change the battle pass). Player-facing errors are GuildError with an English
sentence (es_data has the Spanish).
"""

from __future__ import annotations

import json
import re
import time

from pokebot.database import db

FOUND_COST = 30_000
DONATE_MAX = 1_000                 # coins a member can donate a day
XP_PER_COIN = 0.1                  # 1,000 coins donated = 100 guild XP
LEAVE_WAIT = 24 * 3600
LOG_KEEP = 300
ARG = -3 * 3600                    # Argentina: UTC-3 all year
# level: (total XP needed, members, item kinds in storage, Pokemon in storage)
LEVELS = ((0, 10, 10, 5), (5_000, 12, 15, 10), (12_000, 14, 20, 15), (22_000, 16, 25, 20), (35_000, 18, 30, 25),
          (52_000, 20, 35, 30), (73_000, 22, 40, 38), (98_000, 24, 46, 45), (125_000, 27, 53, 52), (150_000, 30, 60, 60))
EMBLEMS = ("🐉", "🔥", "💧", "⚡", "🌿", "❄️", "🌙", "☀️", "⭐", "💎", "🛡️", "⚔️", "👑", "🦅", "🐺", "🦊", "🐍",
           "🌊", "🌋", "🌸", "🍀", "👻", "🧿", "🎯")
ROLES = ("leader", "officer", "member")
NAME_RE = re.compile(r"^[\w áéíóúñÁÉÍÓÚÑüÜ'.-]{3,24}$")
TAG_RE = re.compile(r"^[A-Z0-9]{2,4}$")


class GuildError(Exception):
    """A refused guild action; the message is shown to the player."""


def tables(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS guilds (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL "
                 "COLLATE NOCASE UNIQUE, tag TEXT NOT NULL COLLATE NOCASE UNIQUE, emblem TEXT NOT NULL, xp INTEGER NOT NULL "
                 "DEFAULT 0, open INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS guild_members (user_id INTEGER PRIMARY KEY, guild_id INTEGER NOT NULL, "
                 "role TEXT NOT NULL, joined REAL NOT NULL)")
    conn.execute("CREATE INDEX IF NOT EXISTS guild_members_g ON guild_members (guild_id)")
    conn.execute("CREATE TABLE IF NOT EXISTS guild_requests (guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL, "
                 "at REAL NOT NULL, PRIMARY KEY (guild_id, user_id))")
    conn.execute("CREATE TABLE IF NOT EXISTS guild_left (user_id INTEGER PRIMARY KEY, at REAL NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS guild_donations (user_id INTEGER NOT NULL, day TEXT NOT NULL, "
                 "amount INTEGER NOT NULL, PRIMARY KEY (user_id, day))")
    conn.execute("CREATE TABLE IF NOT EXISTS guild_log (id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, "
                 "at REAL NOT NULL, user_id INTEGER, kind TEXT NOT NULL, data TEXT NOT NULL DEFAULT '{}')")
    conn.execute("CREATE INDEX IF NOT EXISTS guild_log_g ON guild_log (guild_id, id)")


def day(now=None):
    """Argentina's date, "2026-12-11": donations reset at its midnight."""
    return time.strftime("%Y-%m-%d", time.gmtime((time.time() if now is None else now) + ARG))


def level_of(xp):
    """{"level", "xp", "at" (XP the level started at), "next" (XP of the next one, None at the top), "members", "items",
    "mons"}."""
    n = max(i for i, lv in enumerate(LEVELS) if xp >= lv[0])
    at, members, items, mons = LEVELS[n]
    return {"level": n + 1, "xp": xp, "at": at, "next": LEVELS[n + 1][0] if n + 1 < len(LEVELS) else None,
            "members": members, "items": items, "mons": mons}


def log(conn, guild_id, kind, user_id=None, now=None, **data):
    mid = conn.execute("INSERT INTO guild_log (guild_id, at, user_id, kind, data) VALUES (?, ?, ?, ?, ?)",
                       (guild_id, time.time() if now is None else now, user_id, kind, json.dumps(data))).lastrowid
    conn.execute("DELETE FROM guild_log WHERE guild_id = ? AND id <= ?", (guild_id, mid - LOG_KEEP))


def membership(user_id, conn=None):
    """{"guild_id", "role"} of the trainer's guild, or None."""
    def get(c):
        tables(c)
        r = c.execute("SELECT guild_id, role FROM guild_members WHERE user_id = ?", (user_id,)).fetchone()
        return {"guild_id": r["guild_id"], "role": r["role"]} if r else None
    if conn is not None:
        return get(conn)
    with db() as c:
        return get(c)


def guild_id_of(user_id):
    m = membership(user_id)
    return m["guild_id"] if m else None


def tag_of(user_id):
    """"QTM" for a member of [QTM], or None (shown next to the trainer's name)."""
    with db() as conn:
        tables(conn)
        r = conn.execute("SELECT g.tag FROM guild_members m JOIN guilds g ON g.id = m.guild_id WHERE m.user_id = ?",
                         (user_id,)).fetchone()
    return r["tag"] if r else None


def _registered(conn, user_id):
    if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (user_id,)).fetchone():
        raise GuildError("Register first.")


def _free_to_join(conn, user_id, now):
    if conn.execute("SELECT 1 FROM guild_members WHERE user_id = ?", (user_id,)).fetchone():
        raise GuildError("You're already in a guild.")
    left = conn.execute("SELECT at FROM guild_left WHERE user_id = ?", (user_id,)).fetchone()
    if left and now - left["at"] < LEAVE_WAIT:
        hours = max(1, int((LEAVE_WAIT - (now - left["at"])) // 3600) + 1)
        raise GuildError(f"You left a guild recently: you can join another in {hours} h.")


def _role(conn, user_id):
    r = conn.execute("SELECT guild_id, role FROM guild_members WHERE user_id = ?", (user_id,)).fetchone()
    if not r:
        raise GuildError("You're not in a guild.")
    return r["guild_id"], r["role"]


def _staff(conn, user_id):
    gid, role = _role(conn, user_id)
    if role not in ("leader", "officer"):
        raise GuildError("Only the leader and the officers can do that.")
    return gid, role


def _leader(conn, user_id):
    gid, role = _role(conn, user_id)
    if role != "leader":
        raise GuildError("Only the leader can do that.")
    return gid


def _count(conn, gid):
    return conn.execute("SELECT COUNT(*) FROM guild_members WHERE guild_id = ?", (gid,)).fetchone()[0]


def _cap(conn, gid):
    xp = conn.execute("SELECT xp FROM guilds WHERE id = ?", (gid,)).fetchone()["xp"]
    return level_of(xp)["members"]


def _add_member(conn, gid, user_id, role, now):
    if _count(conn, gid) >= _cap(conn, gid):
        raise GuildError("That guild is full.")
    conn.execute("INSERT INTO guild_members (user_id, guild_id, role, joined) VALUES (?, ?, ?, ?)", (user_id, gid, role, now))
    conn.execute("DELETE FROM guild_requests WHERE user_id = ?", (user_id,))      # one guild: the other requests go
    log(conn, gid, "join", user_id, now)


def clean_name(name):
    name = re.sub(r"\s+", " ", str(name or "")).strip()
    if not NAME_RE.match(name):
        raise GuildError("The name needs 3 to 24 letters, numbers or spaces.")
    return name


def clean_tag(tag):
    tag = str(tag or "").strip().upper()
    if not TAG_RE.match(tag):
        raise GuildError("The tag needs 2 to 4 letters or numbers.")
    return tag


def found(user_id, name, tag, emblem, now=None):
    """A new guild with the trainer as its leader, for FOUND_COST coins. Returns its id."""
    now = time.time() if now is None else now
    name, tag = clean_name(name), clean_tag(tag)
    if emblem not in EMBLEMS:
        raise GuildError("Pick one of the emblems.")
    with db() as conn:
        tables(conn)
        _registered(conn, user_id)
        _free_to_join(conn, user_id, now)
        if conn.execute("SELECT 1 FROM guilds WHERE name = ?", (name,)).fetchone():
            raise GuildError("There's already a guild with that name.")
        if conn.execute("SELECT 1 FROM guilds WHERE tag = ?", (tag,)).fetchone():
            raise GuildError("There's already a guild with that tag.")
        if not conn.execute("UPDATE trainers SET coins = coins - ? WHERE user_id = ? AND coins >= ?",
                            (FOUND_COST, user_id, FOUND_COST)).rowcount:
            raise GuildError(f"Founding a guild costs {FOUND_COST:,} coins.")
        gid = conn.execute("INSERT INTO guilds (name, tag, emblem, created) VALUES (?, ?, ?, ?)",
                           (name, tag, emblem, now)).lastrowid
        _add_member(conn, gid, user_id, "leader", now)
        log(conn, gid, "found", user_id, now, name=name)
    return gid


def request(user_id, guild_id, now=None):
    """Asks to join (or joins straight away when the guild is open). Returns "joined" or "requested"."""
    now = time.time() if now is None else now
    with db() as conn:
        tables(conn)
        _registered(conn, user_id)
        _free_to_join(conn, user_id, now)
        g = conn.execute("SELECT id, open FROM guilds WHERE id = ?", (int(guild_id),)).fetchone()
        if not g:
            raise GuildError("That guild doesn't exist any more.")
        if g["open"]:
            _add_member(conn, g["id"], user_id, "member", now)
            return "joined"
        if _count(conn, g["id"]) >= _cap(conn, g["id"]):
            raise GuildError("That guild is full.")
        conn.execute("INSERT OR REPLACE INTO guild_requests (guild_id, user_id, at) VALUES (?, ?, ?)", (g["id"], user_id, now))
    return "requested"


def cancel_request(user_id, guild_id):
    with db() as conn:
        tables(conn)
        conn.execute("DELETE FROM guild_requests WHERE guild_id = ? AND user_id = ?", (int(guild_id), user_id))


def answer(staff_id, user_id, accept, now=None):
    """An officer or the leader accepts or declines a request."""
    now = time.time() if now is None else now
    with db() as conn:
        tables(conn)
        gid, _ = _staff(conn, staff_id)
        if not conn.execute("DELETE FROM guild_requests WHERE guild_id = ? AND user_id = ?", (gid, int(user_id))).rowcount:
            raise GuildError("That request isn't there any more.")
        if not accept:
            return
        if conn.execute("SELECT 1 FROM guild_members WHERE user_id = ?", (int(user_id),)).fetchone():
            raise GuildError("That trainer already joined another guild.")
        _add_member(conn, gid, int(user_id), "member", now)


def _gone(conn, gid, user_id, now, kind, by=None):
    conn.execute("DELETE FROM guild_members WHERE user_id = ?", (user_id,))
    conn.execute("INSERT OR REPLACE INTO guild_left (user_id, at) VALUES (?, ?)", (user_id, now))
    log(conn, gid, kind, user_id, now, **({"by": by} if by else {}))


def leave(user_id, now=None):
    """Leaves the guild. The leader can only leave alone (the guild closes) or after handing it over."""
    now = time.time() if now is None else now
    with db() as conn:
        tables(conn)
        gid, role = _role(conn, user_id)
        if role == "leader":
            if _count(conn, gid) > 1:
                raise GuildError("Hand the guild over to another member before leaving.")
            _gone(conn, gid, user_id, now, "leave")
            conn.execute("DELETE FROM guilds WHERE id = ?", (gid,))          # the last one out: the guild closes
            conn.execute("DELETE FROM guild_requests WHERE guild_id = ?", (gid,))
            return "closed"
        _gone(conn, gid, user_id, now, "leave")
    return "left"


def kick(staff_id, user_id, now=None):
    now = time.time() if now is None else now
    user_id = int(user_id)
    with db() as conn:
        tables(conn)
        gid, role = _staff(conn, staff_id)
        r = conn.execute("SELECT role FROM guild_members WHERE user_id = ? AND guild_id = ?", (user_id, gid)).fetchone()
        if not r or user_id == staff_id:
            raise GuildError("That trainer isn't in your guild.")
        if r["role"] == "leader" or (r["role"] == "officer" and role != "leader"):
            raise GuildError("Only the leader can remove an officer.")
        _gone(conn, gid, user_id, now, "kick", by=staff_id)


def set_role(leader_id, user_id, role, now=None):
    """The leader makes a member an officer, an officer a member, or hands the guild over ("leader")."""
    now = time.time() if now is None else now
    user_id = int(user_id)
    if role not in ROLES:
        raise GuildError("Bad request.")
    with db() as conn:
        tables(conn)
        gid = _leader(conn, leader_id)
        if user_id == leader_id or not conn.execute("SELECT 1 FROM guild_members WHERE user_id = ? AND guild_id = ?",
                                                    (user_id, gid)).fetchone():
            raise GuildError("That trainer isn't in your guild.")
        conn.execute("UPDATE guild_members SET role = ? WHERE user_id = ?", (role, user_id))
        if role == "leader":
            conn.execute("UPDATE guild_members SET role = 'officer' WHERE user_id = ?", (leader_id,))
        log(conn, gid, "role", user_id, now, role=role, by=leader_id)


def settings(leader_id, open_=None, emblem=None, now=None):
    now = time.time() if now is None else now
    with db() as conn:
        tables(conn)
        gid = _leader(conn, leader_id)
        if open_ is not None:
            conn.execute("UPDATE guilds SET open = ? WHERE id = ?", (1 if open_ else 0, gid))
        if emblem is not None:
            if emblem not in EMBLEMS:
                raise GuildError("Pick one of the emblems.")
            conn.execute("UPDATE guilds SET emblem = ? WHERE id = ?", (emblem, gid))


def donated_today(user_id, now=None):
    with db() as conn:
        tables(conn)
        r = conn.execute("SELECT amount FROM guild_donations WHERE user_id = ? AND day = ?", (user_id, day(now))).fetchone()
    return r["amount"] if r else 0


def donate(user_id, amount, now=None):
    """Up to DONATE_MAX coins a day to the guild's XP (the coins are gone). Returns the XP it gave."""
    now = time.time() if now is None else now
    try:
        amount = int(amount)
    except (TypeError, ValueError):
        raise GuildError("Bad amount.")
    if amount <= 0:
        raise GuildError("Bad amount.")
    today = day(now)
    with db() as conn:
        tables(conn)
        gid, _ = _role(conn, user_id)
        r = conn.execute("SELECT amount FROM guild_donations WHERE user_id = ? AND day = ?", (user_id, today)).fetchone()
        done = r["amount"] if r else 0
        if done + amount > DONATE_MAX:
            raise GuildError(f"You can donate up to {DONATE_MAX:,} coins a day ({DONATE_MAX - done:,} left today).")
        if not conn.execute("UPDATE trainers SET coins = coins - ? WHERE user_id = ? AND coins >= ?",
                            (amount, user_id, amount)).rowcount:
            raise GuildError("You don't have enough coins.")
        conn.execute("INSERT INTO guild_donations (user_id, day, amount) VALUES (?, ?, ?) ON CONFLICT (user_id, day) "
                     "DO UPDATE SET amount = amount + excluded.amount", (user_id, today, amount))
        xp = int(amount * XP_PER_COIN)
        conn.execute("UPDATE guilds SET xp = xp + ? WHERE id = ?", (xp, gid))
        log(conn, gid, "donate", user_id, now, coins=amount, xp=xp)
    return xp


def add_xp(guild_id, xp, why, now=None):
    """Guild XP from elsewhere (the weekly missions)."""
    with db() as conn:
        tables(conn)
        conn.execute("UPDATE guilds SET xp = xp + ? WHERE id = ?", (int(xp), guild_id))
        log(conn, guild_id, "xp", None, now, xp=int(xp), why=why)


# ---------------------------------------------------------------------------------------------- what the page shows
def _names(conn, ids):
    if not ids:
        return {}
    q = ",".join("?" * len(ids))
    return {r["user_id"]: r["name"] for r in conn.execute(f"SELECT user_id, name FROM trainers WHERE user_id IN ({q})",
                                                          list(ids)).fetchall()}


def _guild_card(conn, g):
    n = _count(conn, g["id"])
    lv = level_of(g["xp"])
    return {"id": g["id"], "name": g["name"], "tag": g["tag"], "emblem": g["emblem"], "open": bool(g["open"]),
            "members": n, "cap": lv["members"], "level": lv["level"]}


def browse(query="", limit=30):
    """Guilds to join, biggest level first; `query` matches the name or the tag."""
    query = str(query or "").strip()[:24]
    with db() as conn:
        tables(conn)
        rows = conn.execute("SELECT * FROM guilds WHERE name LIKE ? OR tag LIKE ? ORDER BY xp DESC, id LIMIT ?",
                            (f"%{query}%", f"%{query}%", limit)).fetchall()
        return [_guild_card(conn, g) for g in rows]


def page(user_id, now=None):
    """GET /api/guild: the trainer's guild (members, level, requests for staff, log, donations), or what they need to
    find one (their requests, the wait after leaving)."""
    now = time.time() if now is None else now
    from pokebot.activity_api import last_seen
    with db() as conn:
        tables(conn)
        m = conn.execute("SELECT guild_id, role FROM guild_members WHERE user_id = ?", (user_id,)).fetchone()
        coins = (conn.execute("SELECT coins FROM trainers WHERE user_id = ?", (user_id,)).fetchone() or {"coins": 0})["coins"]
        base = {"found_cost": FOUND_COST, "donate_max": DONATE_MAX, "xp_per_coin": XP_PER_COIN, "emblems": list(EMBLEMS),
                "coins": coins}
        if not m:
            reqs = conn.execute("SELECT g.* FROM guild_requests r JOIN guilds g ON g.id = r.guild_id WHERE r.user_id = ?",
                                (user_id,)).fetchall()
            left = conn.execute("SELECT at FROM guild_left WHERE user_id = ?", (user_id,)).fetchone()
            wait = max(0, int(LEAVE_WAIT - (now - left["at"]))) if left else 0
            return {**base, "guild": None, "requests": [_guild_card(conn, g) for g in reqs], "wait": wait}
        g = conn.execute("SELECT * FROM guilds WHERE id = ?", (m["guild_id"],)).fetchone()
        rows = conn.execute("SELECT user_id, role, joined FROM guild_members WHERE guild_id = ?", (g["id"],)).fetchall()
        today = day(now)
        given = {r["user_id"]: r["amount"] for r in conn.execute(
            "SELECT d.user_id, d.amount FROM guild_donations d JOIN guild_members m ON m.user_id = d.user_id "
            "WHERE m.guild_id = ? AND d.day = ?", (g["id"], today)).fetchall()}
        staff = m["role"] in ("leader", "officer")
        reqs = conn.execute("SELECT user_id, at FROM guild_requests WHERE guild_id = ? ORDER BY at",
                            (g["id"],)).fetchall() if staff else []
        logs = conn.execute("SELECT at, user_id, kind, data FROM guild_log WHERE guild_id = ? ORDER BY id DESC LIMIT 60",
                            (g["id"],)).fetchall()
        ids = {r["user_id"] for r in rows} | {r["user_id"] for r in reqs} | {r["user_id"] for r in logs if r["user_id"]}
        for r in logs:
            by = json.loads(r["data"]).get("by")
            if by:
                ids.add(by)
        names = _names(conn, ids)
    order = {k: i for i, k in enumerate(ROLES)}
    members = sorted(({"key": str(r["user_id"]), "name": names.get(r["user_id"], "?"), "role": r["role"],
                       "me": r["user_id"] == user_id, "donated": given.get(r["user_id"], 0),
                       "seen": last_seen(r["user_id"])} for r in rows),
                     key=lambda x: (order.get(x["role"], 9), -(x["seen"] or 0)))
    out_log = []
    for r in logs:
        d = json.loads(r["data"])
        line = {"at": r["at"], "kind": r["kind"], "who": names.get(r["user_id"], "?") if r["user_id"] else None, **d}
        if d.get("by"):
            line["by"] = names.get(d["by"], "?")
        out_log.append(line)
    return {**base, "guild": {**_guild_card_static(g, len(rows)), "level": level_of(g["xp"])},
            "role": m["role"], "members": members,
            "requests": [{"key": str(r["user_id"]), "name": names.get(r["user_id"], "?"), "at": r["at"]} for r in reqs],
            "log": out_log, "donated": given.get(user_id, 0)}


def _guild_card_static(g, n):
    return {"id": g["id"], "name": g["name"], "tag": g["tag"], "emblem": g["emblem"], "open": bool(g["open"]), "members": n}


def member_ids(guild_id):
    with db() as conn:
        tables(conn)
        return [r["user_id"] for r in conn.execute("SELECT user_id FROM guild_members WHERE guild_id = ?",
                                                   (guild_id,)).fetchall()]
