"""Guilds: groups of trainers with their own page (bottom-bar section "guild"), chat room and level.

    found      FOUND_COST coins: a name and a tag ([QTM], shown next to the members' names); the emblem is a picture
               the leader uploads (set_logo, served by /api/guild/logo/<id>), the tag on a badge until then
    roles      leader (one; everything, hands the guild over), officer (accepts / declines requests, kicks members),
               member
    joining    a request an officer accepts, or straight in when the leader opened the guild; one guild at a time, and
               after leaving or being kicked LEAVE_WAIT before joining another (no hopping for the weekly boss)
    growing    guild XP: donations (each member up to DONATE_MAX coins a day, Argentina's day; the coins are gone, a
               sink) and the weekly missions (guild_weekly.py). LEVELS: members, storage slots (items / Pokemon) per level.
    storage    items (one slot per kind, any amount) and Pokemon, up to the level's slots (LEVELS). Any member puts in
               and takes out; everything goes in the log. Only what the market takes moves: sellable items; no custom,
               battle pass, favorite or fused Pokemon, nor the last one in the party. Withdrawing follows the market's
               new-account rule (security.transfer_block). A guild can't close with something stored.
    weekly     the weekly missions and boss start on WEEKLY_START (Monday 00:00 Argentina) and run Monday to Monday
    log        what happened (joins, leaves, donations, roles, the storage), newest LOG_KEEP kept, for everyone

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
WEEKLY_START = 1_797_217_200       # Monday Dec 14, 2026, 00:00 Argentina: the guilds' weekly missions and boss begin
WEEK = 7 * 86400
# level: (total XP needed, members, item kinds in storage, Pokemon in storage)
LEVELS = ((0, 10, 10, 5), (5_000, 12, 15, 10), (12_000, 14, 20, 15), (22_000, 16, 25, 20), (35_000, 18, 30, 25),
          (52_000, 20, 35, 30), (73_000, 22, 40, 38), (98_000, 24, 46, 45), (125_000, 27, 53, 52), (150_000, 30, 60, 60))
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
    conn.execute("CREATE TABLE IF NOT EXISTS guild_items (guild_id INTEGER NOT NULL, slug TEXT NOT NULL, "
                 "qty INTEGER NOT NULL, PRIMARY KEY (guild_id, slug))")
    conn.execute("CREATE TABLE IF NOT EXISTS guild_mons (id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, "
                 "data TEXT NOT NULL, snap TEXT, pokemon_id INTEGER, pokemon_name TEXT, level INTEGER, shiny INTEGER, "
                 "by_user INTEGER, at REAL NOT NULL)")
    if "logo" not in {r[1] for r in conn.execute("PRAGMA table_info(guilds)").fetchall()}:
        conn.execute("ALTER TABLE guilds ADD COLUMN logo INTEGER NOT NULL DEFAULT 0")     # the logo's version, 0 = none
    conn.execute("CREATE TABLE IF NOT EXISTS guild_logos (guild_id INTEGER PRIMARY KEY, data BLOB NOT NULL)")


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


def found(user_id, name, tag, emblem=None, now=None):
    """A new guild with the trainer as its leader, for FOUND_COST coins. Returns its id. Its emblem is an image the
    leader uploads (set_logo); `emblem` is left from the old emoji emblems and ignored."""
    now = time.time() if now is None else now
    name, tag = clean_name(name), clean_tag(tag)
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
        gid = conn.execute("INSERT INTO guilds (name, tag, emblem, created) VALUES (?, ?, '', ?)",
                           (name, tag, now)).lastrowid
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
            if conn.execute("SELECT 1 FROM guild_items WHERE guild_id = ? UNION SELECT 1 FROM guild_mons WHERE guild_id = ?",
                            (gid, gid)).fetchone():
                raise GuildError("Take everything out of the storage before closing the guild.")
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


def rename(leader_id, name, tag, now=None):
    """The leader changes the guild's name and / or tag (free; both stay unique). Returns True when something changed."""
    now = time.time() if now is None else now
    name, tag = clean_name(name), clean_tag(tag)
    with db() as conn:
        tables(conn)
        gid = _leader(conn, leader_id)
        old = conn.execute("SELECT name, tag FROM guilds WHERE id = ?", (gid,)).fetchone()
        if (old["name"], old["tag"]) == (name, tag):
            return False
        if conn.execute("SELECT 1 FROM guilds WHERE name = ? COLLATE NOCASE AND id != ?", (name, gid)).fetchone():
            raise GuildError("There's already a guild with that name.")
        if conn.execute("SELECT 1 FROM guilds WHERE tag = ? AND id != ?", (tag, gid)).fetchone():
            raise GuildError("There's already a guild with that tag.")
        conn.execute("UPDATE guilds SET name = ?, tag = ? WHERE id = ?", (name, tag, gid))
        log(conn, gid, "rename", leader_id, now, name=name, tag=tag, old=old["name"], old_tag=old["tag"])
    return True


LOGO_MAX_BYTES = 48 * 1024        # what the page sends (it shrinks the picture first)
LOGO_SIZE = 128                   # the stored logo fits in LOGO_SIZE x LOGO_SIZE


def set_logo(leader_id, data, now=None):
    """The leader's picture as the guild's emblem: any image Pillow reads, stored as a PNG at most LOGO_SIZE a side.
    Returns the logo's new version (the page asks for /api/guild/logo/<id>?v=<version>)."""
    import io
    from PIL import Image
    if not isinstance(data, (bytes, bytearray)) or not data or len(data) > LOGO_MAX_BYTES:
        raise GuildError("That picture is too big: pick a smaller one.")
    try:
        img = Image.open(io.BytesIO(bytes(data)))
        if img.width * img.height > 4096 * 4096:
            raise ValueError
        img.load()
    except Exception:
        raise GuildError("That file isn't a picture.")
    img = img.convert("RGBA")
    img.thumbnail((LOGO_SIZE, LOGO_SIZE))
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    with db() as conn:
        tables(conn)
        gid = _leader(conn, leader_id)
        conn.execute("INSERT OR REPLACE INTO guild_logos (guild_id, data) VALUES (?, ?)", (gid, out.getvalue()))
        conn.execute("UPDATE guilds SET logo = logo + 1 WHERE id = ?", (gid,))
        log(conn, gid, "logo", leader_id, now)
        return conn.execute("SELECT logo FROM guilds WHERE id = ?", (gid,)).fetchone()["logo"]


def logo_of(guild_id):
    """The guild's logo PNG bytes, or None."""
    with db() as conn:
        tables(conn)
        r = conn.execute("SELECT data FROM guild_logos WHERE guild_id = ?", (guild_id,)).fetchone()
    return bytes(r["data"]) if r else None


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
    from pokebot.guild_weekly import mission_event
    mission_event(user_id, "donate", amount, now)
    return xp


def add_xp(guild_id, xp, why, now=None):
    """Guild XP from elsewhere (the weekly missions)."""
    with db() as conn:
        tables(conn)
        conn.execute("UPDATE guilds SET xp = xp + ? WHERE id = ?", (int(xp), guild_id))
        log(conn, guild_id, "xp", None, now, xp=int(xp), why=why)


# ---------------------------------------------------------------------------------------------- the weekly clock
def week_of(now=None):
    """The guild week's number (0 = the one starting WEEKLY_START) and when it ends; (-1, WEEKLY_START) before then."""
    now = time.time() if now is None else now
    if now < WEEKLY_START:
        return -1, WEEKLY_START
    n = int((now - WEEKLY_START) // WEEK)
    return n, WEEKLY_START + (n + 1) * WEEK


# ---------------------------------------------------------------------------------------------- the storage
def _caps(conn, gid):
    return level_of(conn.execute("SELECT xp FROM guilds WHERE id = ?", (gid,)).fetchone()["xp"])


def _move_check(user_id, boxed=False):
    from pokebot.activity_actions import busy_for
    if busy_for(user_id, boxed):
        raise GuildError("Finish your battle or trade first.")


def put_item(user_id, slug, qty, now=None):
    """Items from the bag into the storage: one slot per kind, any amount."""
    from pokebot.items import ITEMS, item_name, remove_item
    from pokebot.market import tradable
    try:
        qty = int(qty)
    except (TypeError, ValueError):
        raise GuildError("Bad amount.")
    if qty <= 0:
        raise GuildError("Bad amount.")
    if slug not in ITEMS or not tradable(slug):
        raise GuildError("That item can't go into the storage.")
    with db() as conn:
        tables(conn)
        gid, _ = _role(conn, user_id)
        stored = conn.execute("SELECT 1 FROM guild_items WHERE guild_id = ? AND slug = ?", (gid, slug)).fetchone()
        kinds = conn.execute("SELECT COUNT(*) FROM guild_items WHERE guild_id = ?", (gid,)).fetchone()[0]
        if not stored and kinds >= _caps(conn, gid)["items"]:
            raise GuildError("The item storage is full: level the guild up for more slots.")
        if not remove_item(conn, user_id, slug, qty):
            raise GuildError(f"You don't have {qty} {item_name(slug)} in your bag.")
        conn.execute("INSERT INTO guild_items (guild_id, slug, qty) VALUES (?, ?, ?) ON CONFLICT (guild_id, slug) "
                     "DO UPDATE SET qty = qty + excluded.qty", (gid, slug, qty))
        log(conn, gid, "put_item", user_id, now, item=slug, qty=qty)


def take_item(user_id, slug, qty, now=None):
    from pokebot.items import add_item
    from pokebot.security import transfer_block
    try:
        qty = int(qty)
    except (TypeError, ValueError):
        raise GuildError("Bad amount.")
    if qty <= 0:
        raise GuildError("Bad amount.")
    blocked = transfer_block(user_id, now)
    if blocked:
        raise GuildError(blocked)
    with db() as conn:
        tables(conn)
        gid, _ = _role(conn, user_id)
        if not conn.execute("UPDATE guild_items SET qty = qty - ? WHERE guild_id = ? AND slug = ? AND qty >= ?",
                            (qty, gid, slug, qty)).rowcount:
            raise GuildError("The storage doesn't have that many.")
        conn.execute("DELETE FROM guild_items WHERE guild_id = ? AND qty <= 0", (gid,))
        add_item(conn, user_id, slug, qty)
        log(conn, gid, "take_item", user_id, now, item=slug, qty=qty)


def put_mon(user_id, mon_id, snap=None, now=None):
    """One of the trainer's Pokemon into the storage (its held item stays in their bag). `snap`: its summary
    (activity_api.chat_mon), shown to the others."""
    from pokebot.items import add_item, is_built_in
    from pokebot.market import KEPT, _is_custom
    from pokebot.ownership import close_party_gaps
    now = time.time() if now is None else now
    _move_check(user_id, boxed=True)                     # (a trade blocks it; a battle only if it's in the party, below)
    with db() as conn:
        tables(conn)
        gid, _ = _role(conn, user_id)
        row = conn.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (user_id, int(mon_id))).fetchone()
        if row is None:
            raise GuildError("That Pokemon isn't yours.")
        if row["slot"] is not None:
            _move_check(user_id)                         # a party one: not mid-battle
        if _is_custom(row):
            raise GuildError("Custom Pokemon can't go into the storage.")
        if row["no_breed"]:
            raise GuildError("Reward Pokemon (battle pass, first-win prizes) stay with their trainer: they can't be traded, given away or sold.")
        if row["favorite"]:
            raise GuildError("Favorites can't go into the storage (unmark the ♥ first).")
        if row["fused_with"]:
            raise GuildError("Fused Pokemon can't go into the storage.")
        if row["slot"] is not None and conn.execute(
                "SELECT COUNT(*) FROM pokedex WHERE user_id = ? AND slot IS NOT NULL", (user_id,)).fetchone()[0] <= 1:
            raise GuildError("You can't give away the last Pokemon in your party.")
        if conn.execute("SELECT COUNT(*) FROM guild_mons WHERE guild_id = ?", (gid,)).fetchone()[0] >= _caps(conn, gid)["mons"]:
            raise GuildError("The Pokemon storage is full: level the guild up for more slots.")
        data = {k: row[k] for k in KEPT if k in row.keys()}
        if is_built_in(row["held_item"]):                       # a plate / memory is its type: it goes along
            data["held_item"] = row["held_item"]
        elif row["held_item"]:
            add_item(conn, user_id, row["held_item"], 1)
        conn.execute("DELETE FROM pokedex WHERE user_id = ? AND id = ?", (user_id, row["id"]))
        if row["slot"] is not None:
            close_party_gaps(conn, user_id)
        sid = conn.execute("INSERT INTO guild_mons (guild_id, data, snap, pokemon_id, pokemon_name, level, shiny, by_user, at) "
                           "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           (gid, json.dumps(data), json.dumps(snap) if snap else None, row["pokemon_id"],
                            row["pokemon_name"], row["level"], row["shiny"] or 0, user_id, now)).lastrowid
        log(conn, gid, "put_mon", user_id, now, mon=row["pokemon_name"], level=row["level"], shiny=bool(row["shiny"]))
    return sid


def take_mon(user_id, stored_id, now=None):
    """A stored Pokemon to the trainer's box. Returns its new id."""
    from pokebot.market import _to_box
    from pokebot.security import transfer_block
    _move_check(user_id, boxed=True)                     # (to the box: fine mid-battle)
    blocked = transfer_block(user_id, now)
    if blocked:
        raise GuildError(blocked)
    with db() as conn:
        tables(conn)
        gid, _ = _role(conn, user_id)
        row = conn.execute("SELECT * FROM guild_mons WHERE id = ? AND guild_id = ?", (int(stored_id), gid)).fetchone()
        if row is None:
            raise GuildError("Someone already took that Pokemon.")
        conn.execute("DELETE FROM guild_mons WHERE id = ?", (row["id"],))
        new_id = _to_box(conn, user_id, json.loads(row["data"]))
        log(conn, gid, "take_mon", user_id, now, mon=row["pokemon_name"], level=row["level"], shiny=bool(row["shiny"]))
    return new_id


def storage(user_id, lang="en"):
    """The guild's storage for the page: {"items": [item_json + qty], "mons": [summary snapshot + stored id, who put it],
    "caps": {"items", "mons"}}."""
    from pokebot.activity_api import dex_sprite, item_json
    from pokebot.api import species_label
    from pokebot.i18n import tr
    with db() as conn:
        tables(conn)
        gid, _ = _role(conn, user_id)
        caps = _caps(conn, gid)
        items = conn.execute("SELECT slug, qty FROM guild_items WHERE guild_id = ? ORDER BY slug", (gid,)).fetchall()
        mons = conn.execute("SELECT * FROM guild_mons WHERE guild_id = ? ORDER BY id DESC", (gid,)).fetchall()
        names = _names(conn, {m["by_user"] for m in mons if m["by_user"]})
    from pokebot.items import ITEMS
    out_items = []
    for r in items:
        if r["slug"] in ITEMS:
            out_items.append({**item_json(r["slug"], lang), "qty": r["qty"]})
    out_mons = []
    for m in mons:
        snap = json.loads(m["snap"]) if m["snap"] else {}
        data = json.loads(m["data"])
        out_mons.append({**snap, "stored": m["id"], "by": names.get(m["by_user"], "?"), "at": m["at"],
                         "name": snap.get("name") or data.get("nickname") or tr(species_label(m["pokemon_name"]), lang),
                         "level": m["level"], "shiny": bool(m["shiny"]),
                         "sprite": snap.get("sprite") or dex_sprite(m["pokemon_id"], bool(m["shiny"]))})
    return {"items": out_items, "mons": out_mons, "caps": {"items": caps["items"], "mons": caps["mons"]}}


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
    return {"id": g["id"], "name": g["name"], "tag": g["tag"], "logo": g["logo"], "open": bool(g["open"]),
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
        wk, until = week_of(now)
        base = {"found_cost": FOUND_COST, "donate_max": DONATE_MAX, "xp_per_coin": XP_PER_COIN,
                "week": {"n": wk, "started": wk >= 0, "until": until},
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
        if d.get("item"):
            from pokebot.items import item_name
            line["item_name"] = item_name(d["item"])
        if d.get("mon"):
            from pokebot.api import species_label
            from pokebot.i18n import get_pref, tr
            line["mon"] = tr(species_label(d["mon"]), get_pref(user_id)[0] or "es")
        if d.get("by"):
            line["by"] = names.get(d["by"], "?")
        out_log.append(line)
    return {**base, "guild": {**_guild_card_static(g, len(rows)), "level": level_of(g["xp"])},
            "role": m["role"], "members": members,
            "requests": [{"key": str(r["user_id"]), "name": names.get(r["user_id"], "?"), "at": r["at"]} for r in reqs],
            "log": out_log, "donated": given.get(user_id, 0)}


def _guild_card_static(g, n):
    return {"id": g["id"], "name": g["name"], "tag": g["tag"], "logo": g["logo"], "open": bool(g["open"]), "members": n}


def member_ids(guild_id):
    with db() as conn:
        tables(conn)
        return [r["user_id"] for r in conn.execute("SELECT user_id FROM guild_members WHERE guild_id = ?",
                                                   (guild_id,)).fetchall()]
