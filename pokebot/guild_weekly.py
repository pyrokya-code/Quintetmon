"""The guilds' week (Monday 00:00 Argentina to Monday, from guilds.WEEKLY_START): weekly missions and the weekly boss.

missions   MISSIONS_PER_WEEK per guild and week, drawn from POOL (the same draw for a guild all week). Every member's
           progress counts (mission_event, from battlepass.event, breeding, donations and the boss); the goal is the
           kind's amount per member x the guild's members when the week's missions were drawn (at least MIN_MEMBERS).
           A finished one gives the guild MISSION_XP and every member who helped MISSION_REWARD.
boss       a final-stage legendary (BOSSES, one a week), level 100, never Terastallizes (the trainers' Tera Orb
           works as in a raid: once per attempt), two moves a turn, fought on the raid engine
           (raids.create_guild_boss: alone with bots or with up to 3 guild mates) for BOSS_TURNS turns, once a day
           per trainer (Argentina's day). Its HP is a row of bars, each bigger than the one before (bar_size); the
           guild's damage of the week decides where it stands (bars_at), and every bar broken makes it stronger
           (power_for: a hidden multiplier on the damage it deals and takes, never its Speed; its stats never change). A hit can break several bars. Each attempt's damage adds to the guild's weekly total.
payout     settle(): the first look after a week ends pays it once - the 3 guilds that dealt the most get RANK_REWARDS,
           every other guild that dealt damage OTHER_REWARD - to every member who fought the boss that week.
"""

from __future__ import annotations

import json
import random

from pokebot.database import db
from pokebot.guilds import GuildError, add_xp, day, log, tables as guild_tables, week_of

MISSIONS_PER_WEEK = 3
MIN_MEMBERS = 5
MISSION_XP = 2_000
MISSION_REWARD = {"coins": 3_000, "quintetos": 2}
# kind: (amount per member, English text with {0} = the goal)
POOL = {
    "catch": (15, "Catch {0} Pokemon between all of you"),
    "wild_win": (20, "Win {0} wild battles"),
    "trainer_win": (2, "Beat {0} gym or Elite Four trainers"),
    "raid_fought": (2, "Take part in {0} raids"),
    "hatch": (2, "Hatch {0} eggs"),
    "boss_damage": (6_000, "Deal {0} damage to the guild boss"),
    "donate": (3_000, "Donate {0} coins to the guild"),
}

BOSSES = (150, 249, 250, 382, 383, 384, 483, 484, 487, 643, 644, 646, 716, 717, 718, 791, 792, 800, 888, 889, 890,
          898, 1007, 1008, 1024)
BOSS_LEVEL = 100
BOSS_TURNS = 5                      # an attempt: 5 turns, always (a fainted teammate doesn't shorten it)
BAR_BASE = 341                      # the first bar's HP when the species isn't known (a base-100 HP at level 100)
BAR_GROWTH = 0.25                   # every bar is 25% of the first one bigger than the one before
POWER_PER_BAR = 0.02                # each bar broken: +2% damage dealt, and the damage it takes divided by the same
POWER_BARS_MAX = 50                 # ...up to 50 bars (x2 dealt, x0.5 taken); Speed never changes (power_for)
POOL_BARS = 80                      # an attempt's HP pool: the bars ahead of where the guild stands (never all broken)
RANK_REWARDS = {1: {"coins": 60_000, "quintetos": 25, "xp": 5_000},
                2: {"coins": 40_000, "quintetos": 15, "xp": 3_500},
                3: {"coins": 25_000, "quintetos": 10, "xp": 2_500}}
OTHER_REWARD = {"coins": 10_000, "quintetos": 4, "xp": 1_000}


def tables(conn):
    guild_tables(conn)
    conn.execute("CREATE TABLE IF NOT EXISTS guild_missions (week INTEGER NOT NULL, guild_id INTEGER NOT NULL, "
                 "slot INTEGER NOT NULL, kind TEXT NOT NULL, goal INTEGER NOT NULL, progress INTEGER NOT NULL DEFAULT 0, "
                 "done INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (week, guild_id, slot))")
    conn.execute("CREATE TABLE IF NOT EXISTS guild_mission_users (week INTEGER NOT NULL, guild_id INTEGER NOT NULL, "
                 "slot INTEGER NOT NULL, user_id INTEGER NOT NULL, amount INTEGER NOT NULL, "
                 "PRIMARY KEY (week, guild_id, slot, user_id))")
    conn.execute("CREATE TABLE IF NOT EXISTS guild_boss_damage (week INTEGER NOT NULL, guild_id INTEGER NOT NULL, "
                 "damage INTEGER NOT NULL, PRIMARY KEY (week, guild_id))")
    conn.execute("CREATE TABLE IF NOT EXISTS guild_boss_hits (week INTEGER NOT NULL, guild_id INTEGER NOT NULL, "
                 "user_id INTEGER NOT NULL, damage INTEGER NOT NULL, tries INTEGER NOT NULL, "
                 "PRIMARY KEY (week, guild_id, user_id))")
    conn.execute("CREATE TABLE IF NOT EXISTS guild_boss_tries (day TEXT NOT NULL, user_id INTEGER NOT NULL, "
                 "PRIMARY KEY (day, user_id))")
    conn.execute("CREATE TABLE IF NOT EXISTS guild_boss_paid (week INTEGER PRIMARY KEY, data TEXT NOT NULL)")


def _gid(conn, user_id):
    r = conn.execute("SELECT guild_id FROM guild_members WHERE user_id = ?", (user_id,)).fetchone()
    return r["guild_id"] if r else None


def _pay(conn, user_id, reward):
    from pokebot import quintetos
    if reward.get("coins"):
        conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (reward["coins"], user_id))
    if reward.get("quintetos"):
        quintetos.add(conn, user_id, reward["quintetos"])


# ---------------------------------------------------------------------------------------------- missions
def missions_of(conn, gid, week):
    """The guild's missions for that week (drawn on first look: the same three all week)."""
    rows = conn.execute("SELECT * FROM guild_missions WHERE week = ? AND guild_id = ? ORDER BY slot", (week, gid)).fetchall()
    if rows:
        return rows
    members = conn.execute("SELECT COUNT(*) FROM guild_members WHERE guild_id = ?", (gid,)).fetchone()[0]
    kinds = random.Random(f"guild{gid}week{week}").sample(sorted(POOL), MISSIONS_PER_WEEK)
    for slot, kind in enumerate(kinds):
        conn.execute("INSERT OR IGNORE INTO guild_missions (week, guild_id, slot, kind, goal) VALUES (?, ?, ?, ?, ?)",
                     (week, gid, slot, kind, POOL[kind][0] * max(MIN_MEMBERS, members)))
    return conn.execute("SELECT * FROM guild_missions WHERE week = ? AND guild_id = ? ORDER BY slot", (week, gid)).fetchall()


def mission_text(kind, goal, lang="en"):
    amount = f"{goal:,}"
    return POOL[kind][1].format(amount.replace(",", ".") if lang == "es" else amount)


def mission_event(user_id, kind, amount=1, now=None):
    """Something a member did: moves their guild's matching weekly mission on. Never raises."""
    if kind not in POOL or amount <= 0:
        return
    try:
        _mission_event(user_id, kind, int(amount), now)
    except Exception as e:                                        # noqa: BLE001 (a guild problem never breaks a battle)
        import logging
        logging.getLogger(__name__).warning("guild mission %s for %s: %s", kind, user_id, e)


def _mission_event(user_id, kind, amount, now):
    week, _ = week_of(now)
    if week < 0:
        return
    finished = None
    with db() as conn:
        tables(conn)
        gid = _gid(conn, user_id)
        if gid is None:
            return
        for row in missions_of(conn, gid, week):
            if row["kind"] != kind or row["done"]:
                continue
            new = min(row["goal"], row["progress"] + amount)
            conn.execute("INSERT INTO guild_mission_users (week, guild_id, slot, user_id, amount) VALUES (?, ?, ?, ?, ?) "
                         "ON CONFLICT (week, guild_id, slot, user_id) DO UPDATE SET amount = amount + excluded.amount",
                         (week, gid, row["slot"], user_id, amount))
            done = int(new >= row["goal"])
            if conn.execute("UPDATE guild_missions SET progress = ?, done = ? WHERE week = ? AND guild_id = ? AND slot = ? "
                            "AND done = 0", (new, done, week, gid, row["slot"])).rowcount and done:
                helpers = [r["user_id"] for r in conn.execute(
                    "SELECT u.user_id FROM guild_mission_users u JOIN guild_members m ON m.user_id = u.user_id "
                    "AND m.guild_id = u.guild_id WHERE u.week = ? AND u.guild_id = ? AND u.slot = ?",
                    (week, gid, row["slot"])).fetchall()]
                for uid in helpers:
                    _pay(conn, uid, MISSION_REWARD)
                log(conn, gid, "mission", None, now, mission=kind, goal=row["goal"], helpers=len(helpers),
                    coins=MISSION_REWARD["coins"], quintetos=MISSION_REWARD["quintetos"])
                finished = row
    if finished is not None:
        add_xp(gid, MISSION_XP, "mission", now)


# ---------------------------------------------------------------------------------------------- the boss
def boss_dex(week):
    """This week's boss (the same order for everyone, a new one every week)."""
    order = list(BOSSES)
    random.Random("guild-bosses").shuffle(order)
    return order[max(0, week) % len(order)]


def base_hp(base_stat):
    """The boss's own HP at level 100 (31 IVs, no EVs): the first bar."""
    return 2 * int(base_stat) + 31 + BOSS_LEVEL + 10 if base_stat else BAR_BASE


async def week_base(week):
    """This week's boss's first bar (its real HP), from its species' base HP."""
    from pokebot.api import get_pokemon_base
    base = await get_pokemon_base(boss_dex(week)) or {}
    return base_hp((base.get("stats") or {}).get("hp"))


def bar_size(i, base=BAR_BASE):
    """Bar i: the first is the Pokemon's own HP, each one after it BAR_GROWTH of it bigger."""
    return int(base * (1 + BAR_GROWTH * i))


def bars_at(total, base=BAR_BASE):
    """Where the boss stands after `total` damage: (bars broken, HP left in the current bar, that bar's size)."""
    i, left = 0, max(0, int(total))
    while left >= bar_size(i, base):
        left -= bar_size(i, base)
        i += 1
    return i, bar_size(i, base) - left, bar_size(i, base)


def pool_from(total, base=BAR_BASE):
    """An attempt's HP: what's left of the current bar plus POOL_BARS more."""
    i, left, _ = bars_at(total, base)
    return left + sum(bar_size(i + k, base) for k in range(1, POOL_BARS + 1))


def power_for(bars):
    """How much stronger the boss is after that many bars: a hidden multiplier on the damage it deals, and the
    divisor of the damage it takes (damage.calc_damage, the boss's "guild_power"). Never its Speed or stat stages."""
    return round(1 + POWER_PER_BAR * min(max(0, bars), POWER_BARS_MAX), 4)


# the guild boss never uses these: its HP is the guild's whole week (healing is pointless, it is heal-blocked) and its
# stat stages never change (core.change_stages), so a boosting move would be a lost action
def wasted_move(move, types=()):
    from pokebot.builder import heals_itself
    if heals_itself(move) or move.get("effect") in ("belly-drum", "rest"):
        return True
    if move.get("slug") == "curse":                                     # (a Ghost's Curse is an attack on the foe)
        return "Ghost" not in (types or ())
    return move.get("class") == "status" and move.get("stat_target") == "user" \
        and any(sc.get("change", 0) > 0 for sc in move.get("stat_changes") or [])


def guild_total(gid, week):
    with db() as conn:
        tables(conn)
        r = conn.execute("SELECT damage FROM guild_boss_damage WHERE week = ? AND guild_id = ?", (week, gid)).fetchone()
    return r["damage"] if r else 0


def tried_today(conn, user_id, now=None):
    return conn.execute("SELECT 1 FROM guild_boss_tries WHERE day = ? AND user_id = ?",
                        (day(now), user_id)).fetchone() is not None


def boss_check(user_id, gid=None, now=None):
    """Raises GuildError unless the trainer can fight the boss now (in guild `gid`, when given). Returns (guild, week)."""
    week, _ = week_of(now)
    if week < 0:
        raise GuildError("The guild boss arrives on Monday.")
    with db() as conn:
        tables(conn)
        mine = _gid(conn, user_id)
        if mine is None:
            raise GuildError("You're not in a guild.")
        if gid is not None and mine != gid:
            raise GuildError("Only members of the same guild can fight its boss together.")
        if tried_today(conn, user_id, now):
            raise GuildError("You already fought the guild boss today. Come back tomorrow!")
    return mine, week


def spend_tries(user_ids, now=None):
    with db() as conn:
        tables(conn)
        for uid in user_ids:
            conn.execute("INSERT OR IGNORE INTO guild_boss_tries (day, user_id) VALUES (?, ?)", (day(now), uid))


def record(gid, week, damage, by_user, now=None):
    """An attempt ended: its damage goes to the guild's week; `by_user` {user id: damage} (everyone who fought, 0 too)."""
    damage = max(0, int(damage))
    with db() as conn:
        tables(conn)
        conn.execute("INSERT INTO guild_boss_damage (week, guild_id, damage) VALUES (?, ?, ?) ON CONFLICT (week, guild_id) "
                     "DO UPDATE SET damage = damage + excluded.damage", (week, gid, damage))
        for uid, d in by_user.items():
            conn.execute("INSERT INTO guild_boss_hits (week, guild_id, user_id, damage, tries) VALUES (?, ?, ?, ?, 1) "
                         "ON CONFLICT (week, guild_id, user_id) DO UPDATE SET damage = damage + excluded.damage, "
                         "tries = tries + 1", (week, gid, uid, max(0, int(d))))
        log(conn, gid, "boss", None, now, damage=damage, fighters=len(by_user))
    for uid, d in by_user.items():
        mission_event(uid, "boss_damage", int(d), now)


def ranking(week, limit=10, base=BAR_BASE):
    with db() as conn:
        tables(conn)
        rows = conn.execute("SELECT d.guild_id, d.damage, g.name, g.tag, g.logo FROM guild_boss_damage d "
                            "JOIN guilds g ON g.id = d.guild_id WHERE d.week = ? AND d.damage > 0 "
                            "ORDER BY d.damage DESC, d.guild_id LIMIT ?", (week, limit)).fetchall()
    return [{"rank": i + 1, "id": r["guild_id"], "name": r["name"], "tag": r["tag"], "logo": r["logo"],
             "damage": r["damage"], "bars": bars_at(r["damage"], base)[0]} for i, r in enumerate(rows)]


def settle(now=None):
    """Pays every ended week not paid yet (once). Returns the weeks paid."""
    week, _ = week_of(now)
    paid = []
    for w in range(0, week):
        with db() as conn:
            tables(conn)
            if conn.execute("SELECT 1 FROM guild_boss_paid WHERE week = ?", (w,)).fetchone():
                continue
            rows = conn.execute("SELECT guild_id, damage FROM guild_boss_damage WHERE week = ? AND damage > 0 "
                                "ORDER BY damage DESC, guild_id", (w,)).fetchall()
            result = []
            for i, r in enumerate(rows):
                rank = i + 1
                reward = RANK_REWARDS.get(rank, OTHER_REWARD)
                fighters = [h["user_id"] for h in conn.execute(
                    "SELECT h.user_id FROM guild_boss_hits h JOIN guild_members m ON m.user_id = h.user_id "
                    "AND m.guild_id = h.guild_id WHERE h.week = ? AND h.guild_id = ?", (w, r["guild_id"])).fetchall()]
                for uid in fighters:
                    _pay(conn, uid, reward)
                log(conn, r["guild_id"], "boss_reward", None, now, rank=rank, damage=r["damage"],
                    coins=reward["coins"], quintetos=reward["quintetos"], xp=reward["xp"], fighters=len(fighters))
                result.append((r["guild_id"], rank, reward["xp"]))
            conn.execute("INSERT INTO guild_boss_paid (week, data) VALUES (?, ?)", (w, json.dumps(result)))
        for gid, rank, xp in result:
            add_xp(gid, xp, "boss", now)
        paid.append(w)
    return paid


def raid_card(user_id, now=None, base=BAR_BASE):
    """The Raids page's guild boss card (the guild page has the full week): None outside a guild or before the first
    week; else this week's boss, where the guild's bars stand and whether the trainer already fought today."""
    week, until = week_of(now)
    if week < 0:
        return None
    with db() as conn:
        tables(conn)
        gid = _gid(conn, user_id)
        if gid is None:
            return None
        tried = tried_today(conn, user_id, now)
    bars, left, size = bars_at(guild_total(gid, week), base)
    return {"dex": boss_dex(week), "level": BOSS_LEVEL, "turns": BOSS_TURNS, "bars": bars, "bar_left": left,
            "bar_size": size, "tried": tried, "until": until}


def week_json(user_id, lang="en", now=None, base=BAR_BASE):
    """The guild page's weekly part: missions, the boss (this week's species, where it stands, the ranking, whether
    the trainer can still fight today), last week's result."""
    from pokebot.i18n import tr
    settle(now)
    week, until = week_of(now)
    if week < 0:
        return None
    with db() as conn:
        tables(conn)
        gid = _gid(conn, user_id)
        if gid is None:
            return None
        ms = missions_of(conn, gid, week)
        mine = {r["slot"]: r["amount"] for r in conn.execute(
            "SELECT slot, amount FROM guild_mission_users WHERE week = ? AND guild_id = ? AND user_id = ?",
            (week, gid, user_id)).fetchall()}
        hits = conn.execute("SELECT user_id, damage, tries FROM guild_boss_hits WHERE week = ? AND guild_id = ? "
                            "ORDER BY damage DESC", (week, gid)).fetchall()
        names = {r["user_id"]: r["name"] for r in conn.execute(
            f"SELECT user_id, name FROM trainers WHERE user_id IN ({','.join('?' * len(hits)) or 'NULL'})",
            [h["user_id"] for h in hits]).fetchall()}
        tried = tried_today(conn, user_id, now)
        last = conn.execute("SELECT data FROM guild_log WHERE guild_id = ? AND kind = 'boss_reward' ORDER BY id DESC "
                            "LIMIT 1", (gid,)).fetchone()
    total = guild_total(gid, week)
    bars, left, size = bars_at(total, base)
    rank = ranking(week, 1000, base)
    me = next((r for r in rank if r["id"] == gid), None)
    return {"week": week, "until": until,
            "missions": [{"kind": r["kind"], "text": tr(mission_text(r["kind"], r["goal"], lang), lang), "goal": r["goal"],
                          "progress": r["progress"], "done": bool(r["done"]), "mine": mine.get(r["slot"], 0)} for r in ms],
            "mission_reward": {**MISSION_REWARD, "xp": MISSION_XP},
            "boss": {"dex": boss_dex(week), "level": BOSS_LEVEL, "turns": BOSS_TURNS, "damage": total, "bars": bars,
                     "bar_left": left, "bar_size": size, "tried": tried,
                     "rank": me["rank"] if me else None, "ranking": rank[:10],
                     "fighters": [{"name": names.get(h["user_id"], "?"), "damage": h["damage"], "tries": h["tries"]}
                                  for h in hits],
                     "rewards": {"ranks": RANK_REWARDS, "other": OTHER_REWARD}},
            "last_reward": json.loads(last["data"]) if last else None}
