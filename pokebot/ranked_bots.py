"""Ranked bots: a player who waits BOT_WAIT seconds in the ranked queue without a human opponent plays a bot instead.
The match looks like any ranked match (the bot's username and rating, the same messages): only the developers know.

Each bot is a named AI trainer with one Smogon sample team (data/ranked_bot_teams.json, dev/tools/build_ranked_bots.py:
National Dex Ubers, Anything Goes, Ubers, National Dex OU / UU, Champions OU) at level 100. Bots are ranked like
trainers (ranked rows with negative ids: bot_id) and are on the ladder:
  * a player meets the bot with the closest rating (any format: the teams sort themselves out by rating) and the
    result counts the usual Elo for both;
  * bots play each other all the time (league_tick): a free bot queues at once and meets a free bot of close
    rating (RESERVE bots always stay free for players). The battle is simulated at once but looks like a real one:
    both bots stay busy for as long as such a battle would take (its turns x TURN_SECONDS), and the result lands
    when it "ends"; then they queue again.
Each bot plays and learns with bot_brain.py (read it for the whole method): Smogon's high-ladder data (which Pokemon
beat which, who leads), a scouting report on every opponent (bot_scout: its leads, the moves it clicks and the switches
it makes in each matchup, players included), the planning AI simulating every option against what the rival will
probably do, and what it learned from every battle it played (bot_memory: each option's value in each matchup and
situation, credited with the battle's result, so moves that win games rise and moves that lose them sink; leads against
each rival lead; replacements). Bot-vs-bot battles are played in a separate process (bot_worker.py) so the bot never
stalls. The memory and the scouting survive point zero. No coins or items: the rating is the reward, like every ranked
battle.
"""
from __future__ import annotations

import asyncio
import json
import os
import random
import time

from pokebot.config import LOGGER
from pokebot.database import db

BOT_WAIT = 10                      # seconds in the queue without a human match before a bot takes it (short while
                                   # there are few players; raise it as the player base grows)
LEAGUE_TICK = 30                   # how often free bots get paired (bot_league)
MAX_NEW = 8                        # at most this many bot battles start per tick (spreads the CPU work)
RESERVE = 6                        # this many bots stay out of bot battles, free for players who queue
TURN_SECONDS = (18, 45)            # a bot battle "lasts" its turns x this many seconds each (it's simulated at once)
BATTLE_SPAN = (3 * 60, 25 * 60)    # ...but never shorter or longer than this
SIM_TURNS = 150                    # a bot-vs-bot battle still going after this many turns: the side with more HP left wins
MIN_RATE = 0.04                    # the least a new lesson moves a learned value (recent battles keep counting)
BRAIN_SAMPLES = 8                  # simulations per option in bot-vs-bot battles (each battle ~6-10 s of CPU, in the worker)
USE_WORKER = os.getenv("BOT_WORKER", "1") != "0"   # bot-vs-bot battles in their own process (bot_worker.py)
_TEAMS = []
BUSY = set()                       # bots in a battle now (against a player or another bot): not available
_SEEDED = []
PENDING = []                       # bot battles already simulated, "still being fought": {i, j, ends, ...}


def teams():
    if not _TEAMS:
        try:
            with open(os.path.join(os.path.dirname(__file__), "data", "ranked_bot_teams.json"), encoding="utf-8") as f:
                _TEAMS.extend(json.load(f)["teams"])
        except (OSError, ValueError, KeyError) as e:
            LOGGER.warning("ranked_bot_teams.json missing: no ranked bots (%s)", e)
    return _TEAMS


def bot_id(index):
    return -(index + 1)


def is_bot(user_id):
    return user_id is not None and user_id < 0


def bot_of(user_id):
    """The team entry of a bot id (or None)."""
    i = -user_id - 1
    return teams()[i] if is_bot(user_id) and 0 <= i < len(teams()) else None


def bot_name(entry):
    """The bot's username, shown like any trainer's (the screens don't say it's a bot)."""
    return entry["bot"]


def candidates(rating, rng=random, exclude=()):
    """Available bot indexes (not in a battle), the closest ratings first (a little shuffled, so it's not always the
    same bot)."""
    from pokebot.ranked import get_rating
    rated = [(abs(get_rating(bot_id(i))["rating"] - rating) + rng.random() * 60, i)
             for i in range(len(teams())) if i not in exclude and i not in BUSY]
    return [i for _, i in sorted(rated)]


async def build_team(index):
    from pokebot.bosses import build_showdown_team
    entry = teams()[index]
    try:
        team = await build_showdown_team(entry["team"], 100)
    except Exception as e:
        LOGGER.warning("Ranked bot %s's team failed: %s", entry.get("bot"), e)
        return None
    if not team or len(team) != 6:
        return None
    for p in team:
        p["label"] = p.get("label") or p["name"]
    return team


async def build_bot_team(rating, rng=random):
    """(bot index, battle-ready level-100 team) for a player of this rating; a team that doesn't build is skipped."""
    for index in candidates(rating, rng)[:6]:
        team = await build_team(index)
        if team:
            return index, team
    return None, None


def record_bot_result(user_id, index, won):
    """A player against a bot: the usual Elo for both (the bot earns or loses its points like anyone). Returns the
    player's (old, new)."""
    from pokebot.ranked import record_result
    return record_result(user_id, bot_id(index), user_id if won else bot_id(index))[user_id]


# ---- what each bot learns ---------------------------------------------------------------------------------------------
def _memory_table(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS bot_memory (bot INTEGER NOT NULL, key TEXT NOT NULL, n INTEGER NOT NULL, "
                 "value REAL NOT NULL, PRIMARY KEY (bot, key))")


def memory(index):
    """{key: (times, average)} of one bot (the keys: bot_brain.action_keys, "r:" replacements, "L:" leads)."""
    with db() as conn:
        _memory_table(conn)
        return {r["key"]: (r["n"], r["value"]) for r in conn.execute("SELECT key, n, value FROM bot_memory WHERE bot = ?",
                                                                      (index,))}


def learn(index, outcomes):
    """Folds (key, reward) pairs into the bot's running averages. Recent battles weigh at least MIN_RATE, so a bot keeps
    adapting as its rivals get better."""
    if not outcomes:
        return
    with db() as conn:
        _memory_table(conn)
        for key, reward in outcomes:
            row = conn.execute("SELECT n, value FROM bot_memory WHERE bot = ? AND key = ?", (index, key)).fetchone()
            n, value = (row["n"], row["value"]) if row else (0, 0.0)
            rate = max(1 / (n + 1), MIN_RATE)
            conn.execute("INSERT INTO bot_memory (bot, key, n, value) VALUES (?, ?, ?, ?) ON CONFLICT(bot, key) DO UPDATE "
                         "SET n = excluded.n, value = excluded.value", (index, key, n + 1, value + (reward - value) * rate))


def apply_seed(path=None):
    """Loads data/bot_seed.json (dev/tools/pretrain_bots.py: thousands of pre-season bot-vs-bot battles) into the
    bots' memory and scouting reports, once per seed version. What a bot already learned live is never overwritten.
    Returns how many lessons were added."""
    path = path or os.path.join(os.path.dirname(__file__), "data", "bot_seed.json")
    try:
        with open(path, encoding="utf-8") as f:
            seed = json.load(f)
    except (OSError, ValueError):
        return 0
    index = {t["bot"]: i for i, t in enumerate(teams())}
    added = 0
    with db() as conn:
        _memory_table(conn)
        _scout_table(conn)
        conn.execute("CREATE TABLE IF NOT EXISTS bot_meta (key TEXT PRIMARY KEY, value TEXT)")
        row = conn.execute("SELECT value FROM bot_meta WHERE key = 'seed'").fetchone()
        if row and int(row["value"]) >= int(seed.get("version", 0)):
            return 0
        for name, mem in (seed.get("memory") or {}).items():
            if name not in index:
                continue
            for key, (n, value) in mem.items():
                added += conn.execute("INSERT OR IGNORE INTO bot_memory (bot, key, n, value) VALUES (?, ?, ?, ?)",
                                      (index[name], key, int(n), float(value))).rowcount
        for name, rep in (seed.get("scout") or {}).items():
            if name in index:
                conn.executemany("INSERT OR IGNORE INTO bot_scout (opp, key, n) VALUES (?, ?, ?)",
                                 [(bot_id(index[name]), key, int(n)) for key, n in rep.items()])
        conn.execute("INSERT OR REPLACE INTO bot_meta (key, value) VALUES ('seed', ?)", (str(int(seed.get("version", 0))),))
    LOGGER.info("Ranked bots: %s pre-season lessons loaded", added)
    return added


# ---- scouting reports: what each opponent (player or bot) does, shared by every bot --------------------------------------
def _scout_table(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS bot_scout (opp INTEGER NOT NULL, key TEXT NOT NULL, n INTEGER NOT NULL, "
                 "PRIMARY KEY (opp, key))")


def observe(opp, keys):
    """Notes what an opponent (a user id, or bot_id(i)) was seen doing: "lead:<it>", "mv:<its>|<ours>|<move>",
    "sw:<its>|<ours>|<to>"."""
    if not keys:
        return
    with db() as conn:
        _scout_table(conn)
        for key in keys:
            conn.execute("INSERT INTO bot_scout (opp, key, n) VALUES (?, ?, 1) ON CONFLICT(opp, key) DO UPDATE "
                         "SET n = n + 1", (opp, key))


def report(opp):
    """{key: times seen} of one opponent."""
    with db() as conn:
        _scout_table(conn)
        return {r["key"]: r["n"] for r in conn.execute("SELECT key, n FROM bot_scout WHERE opp = ?", (opp,))}


# ---- results, kept for good (win rates and matchups: !botstats) ------------------------------------------------------
def _results_table(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS bot_results (id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, "
                 "bot INTEGER NOT NULL, opp_bot INTEGER, opp_player INTEGER, won INTEGER NOT NULL, turns INTEGER, "
                 "lead TEXT, opp_lead TEXT)")


def log_result(bot, won, opp_bot=None, opp_player=None, turns=None, lead=None, opp_lead=None, now=None):
    """One battle from one bot's side (a bot-vs-bot battle is logged from both sides)."""
    with db() as conn:
        _results_table(conn)
        conn.execute("INSERT INTO bot_results (at, bot, opp_bot, opp_player, won, turns, lead, opp_lead) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     (int(now or time.time()), bot, opp_bot, opp_player, int(bool(won)), turns, lead, opp_lead))


def results():
    with db() as conn:
        _results_table(conn)
        return [dict(r) for r in conn.execute("SELECT * FROM bot_results")]


def _rate(w, n):
    return f"{100 * w / n:.0f}% ({w}-{n - w})" if n else "-"


def stats_overview(min_games=5):
    """Lines for !botstats: the best and worst bots, formats against formats, Pokemon win rates."""
    rows, T = results(), teams()
    if not rows:
        return ["No bot results yet."]
    per = {}
    for r in rows:
        w, n = per.get(r["bot"], (0, 0))
        per[r["bot"]] = (w + r["won"], n + 1)
    ranked = sorted(((w / n, n, b) for b, (w, n) in per.items() if n >= min_games and b < len(T)), reverse=True)
    out = [f"**Bot results**: {len(rows)} logged ({sum(1 for r in rows if r['opp_player'])} against players)"]
    if ranked:
        out.append("**Best**: " + ", ".join(f"{T[b]['bot']} {_rate(per[b][0], n)}" for _, n, b in ranked[:5]))
        out.append("**Worst**: " + ", ".join(f"{T[b]['bot']} {_rate(per[b][0], n)}" for _, n, b in ranked[-5:][::-1]))
    fmt = {}
    for r in rows:
        if r["opp_bot"] is None or r["bot"] >= len(T) or r["opp_bot"] >= len(T):
            continue
        key = (T[r["bot"]]["format"], T[r["opp_bot"]]["format"])
        w, n = fmt.get(key, (0, 0))
        fmt[key] = (w + r["won"], n + 1)
    if fmt:
        out.append("**Formats** (row vs column, win rate of the first):")
        out += [f"- {a} vs {b}: {_rate(w, n)}" for (a, b), (w, n) in sorted(fmt.items()) if a != b and n >= min_games]
    mons = {}
    for r in rows:
        if r["bot"] >= len(T):
            continue
        for line in T[r["bot"]]["team"].split("\n\n"):
            sp = line.split("\n")[0].split(" @ ")[0].strip()
            w, n = mons.get(sp, (0, 0))
            mons[sp] = (w + r["won"], n + 1)
    good = sorted(((w / n, n, sp) for sp, (w, n) in mons.items() if n >= min_games * 2), reverse=True)
    if good:
        out.append("**Pokemon** (win rate of the teams they're on): best " +
                   ", ".join(f"{sp} {_rate(mons[sp][0], n)}" for _, n, sp in good[:6]) + "; worst " +
                   ", ".join(f"{sp} {_rate(mons[sp][0], n)}" for _, n, sp in good[-6:][::-1]))
    return out


def stats_for(name, min_games=2):
    """Lines for !botstats <bot>: its record (bots / players), leads, best and worst matchups."""
    T = teams()
    index = next((i for i, t in enumerate(T) if t["bot"].lower() == name.lower()), None)
    if index is None:
        return [f"No bot called {name}."]
    rows = [r for r in results() if r["bot"] == index]
    t = T[index]
    out = [f"**{t['bot']}** ({t['format']}: {t['name']})"]
    vb = [r for r in rows if r["opp_bot"] is not None]
    vp = [r for r in rows if r["opp_player"] is not None]
    out.append(f"Against bots: {_rate(sum(r['won'] for r in vb), len(vb))}; against players: "
               f"{_rate(sum(r['won'] for r in vp), len(vp))}")
    turns = [r["turns"] for r in rows if r["turns"]]
    if turns:
        out.append(f"Average length: {sum(turns) / len(turns):.0f} turns")
    leads = {}
    for r in rows:
        if r["lead"]:
            w, n = leads.get(r["lead"], (0, 0))
            leads[r["lead"]] = (w + r["won"], n + 1)
    if leads:
        out.append("Leads: " + ", ".join(f"{k} {_rate(w, n)}" for k, (w, n) in sorted(leads.items(), key=lambda x: -x[1][1])))
    vs = {}
    for r in vb:
        w, n = vs.get(r["opp_bot"], (0, 0))
        vs[r["opp_bot"]] = (w + r["won"], n + 1)
    mu = sorted(((w / n, n, o) for o, (w, n) in vs.items() if n >= min_games and o < len(T)), reverse=True)
    if mu:
        out.append("Best matchups: " + ", ".join(f"{T[o]['bot']} {_rate(vs[o][0], n)}" for _, n, o in mu[:5]))
        out.append("Worst matchups: " + ", ".join(f"{T[o]['bot']} {_rate(vs[o][0], n)}" for _, n, o in mu[-5:][::-1]))
    out += learned_lines(index)
    return out


def learned_lines(index, top=5, min_tries=4):
    """What a bot has learned (its memory): how much, its best leads, its best and worst plays."""
    mem = memory(index)
    if not mem:
        return ["Learned: nothing yet."]
    lessons = sum(n for k, (n, _v) in mem.items() if k.startswith(("m:", "s:", "r:")) and "#" not in k)
    out = [f"Learned: {lessons} decisions in {len(mem)} situations"]
    leads = sorted(((v, n, k[2:]) for k, (n, v) in mem.items() if k.startswith("L:") and "|" not in k and n >= 2),
                   reverse=True)
    if leads:
        out.append("Best leads: " + ", ".join(f"{k} ({v:+.2f}, {n})" for v, n, k in leads[:3]))
    plays = [(v, n, k[2:].replace("|", " vs ", 1).replace("|", ": ")) for k, (n, v) in mem.items()
             if k.startswith(("m:", "s:")) and "#" not in k and n >= min_tries]
    plays.sort(reverse=True)
    if plays:
        out.append("Best plays: " + "; ".join(f"{k} ({v:+.2f})" for v, n, k in plays[:top]))
        out.append("Worst plays: " + "; ".join(f"{k} ({v:+.2f})" for v, n, k in plays[-top:][::-1]))
    return out


def scout_lines(opp, top=6):
    """A scouting report as text (dev): an opponent's leads and most common plays."""
    rep = report(opp)
    if not rep:
        return ["No scouting report."]
    leads = sorted(((n, k[5:]) for k, n in rep.items() if k.startswith("lead:")), reverse=True)
    plays = sorted(((n, k) for k, n in rep.items() if not k.startswith("lead:")), reverse=True)
    out = [f"Seen {sum(rep.values())} times"]
    if leads:
        out.append("Leads: " + ", ".join(f"{k} x{n}" for n, k in leads[:top]))
    if plays:
        out.append("Habits: " + "; ".join(
            f"{k[3:].replace('|', ' vs ', 1).replace('|', ' -> ' if k.startswith('sw:') else ': ')} x{n}"
            for n, k in plays[:top]))
    return out


# ---- bots against each other -----------------------------------------------------------------------------------------
async def bot_vs_bot(rng=random):
    """An available bot starts a battle against one of the closest-rated available bots. It is
    simulated at once but "lasts" a while (its turns x TURN_SECONDS): both stay busy and the result (the usual Elo,
    the lessons) only counts when settle_bot_battles finds its time is up. Returns the pending battle or None."""
    from pokebot.ranked import get_rating
    if len(teams()) < 2:
        return None
    now = time.time()
    free = [k for k in range(len(teams())) if k not in BUSY]
    if len(free) < 2:
        return None
    i = rng.choice(free)                                # a free bot, against one of the closest-rated free ones
    near = candidates(get_rating(bot_id(i))["rating"], rng, exclude=(i,))[:6]
    if not near:
        return None
    j = rng.choice(near)
    BUSY.update((i, j))
    try:
        match = await _play_bots(i, j, rng)
    except Exception:
        match = None
    if match is None:
        BUSY.difference_update((i, j))
        return None
    turns = max(1, match.get("turns") or 30)            # simulated at once, "fought" for a believable while
    match["ends"] = now + min(BATTLE_SPAN[1], max(BATTLE_SPAN[0], turns * rng.uniform(*TURN_SECONDS)))
    PENDING.append(match)
    return match


def _take_finished(now):
    done = [m for m in PENDING if m["ends"] <= now]
    for m in done:
        PENDING.remove(m)
    return done


def _record_finished(done, now):
    """The database side of finished bot battles (ratings, lessons, scouting, results). league_tick runs it in a thread:
    it is many small writes, and on the event loop they could hold up Discord's heartbeat."""
    from pokebot.ranked import record_result
    for m in done:
        i, j, result = m["i"], m["j"], m["result"]
        try:
            learn(i, [tuple(x) for x in m["lessons_a"]])
            learn(j, [tuple(x) for x in m["lessons_b"]])
            observe(bot_id(i), m.get("seen_a"))             # what each one was seen doing, for everyone's reports
            observe(bot_id(j), m.get("seen_b"))
            record_result(bot_id(i), bot_id(j), bot_id(i) if result == "a" else bot_id(j))
            turns = m.get("turns")
            log_result(i, result == "a", opp_bot=j, turns=turns, lead=m["lead_a"], opp_lead=m["lead_b"], now=now)
            log_result(j, result == "b", opp_bot=i, turns=turns, lead=m["lead_b"], opp_lead=m["lead_a"], now=now)
        except Exception as e:
            LOGGER.warning("Settling a bot battle failed: %s", e)


def _free(done):
    for m in done:
        BUSY.difference_update((m["i"], m["j"]))        # free again: back in the queue at once


def settle_bot_battles(now=None, rng=random):
    """Bot battles whose time is up: the ratings and the lessons count now, both bots rest a random while and are
    free again. Returns the finished ones."""
    now = time.time() if now is None else now
    done = _take_finished(now)
    try:
        _record_finished(done, now)
    finally:
        _free(done)
    return done


async def settle_bot_battles_async(now=None):
    """settle_bot_battles with the database work in a thread (the event loop stays free)."""
    now = time.time() if now is None else now
    done = _take_finished(now)
    if not done:
        return done
    try:
        await asyncio.to_thread(_record_finished, done, now)
    finally:
        _free(done)
    return done


async def league_tick(rng=random, now=None):
    """Settles the bot battles whose time is up, then every free bot (but RESERVE, kept for players) queues at once:
    free bots are paired with close-rated free bots, up to MAX_NEW new battles this tick. Returns how many started."""
    if not _SEEDED:                                     # the pre-season training, once (apply_seed)
        _SEEDED.append(True)
        try:
            apply_seed()
        except Exception as e:
            LOGGER.warning("Loading the bots' pre-season training failed: %s", e)
    await settle_bot_battles_async(now)
    started = 0
    while started < MAX_NEW and len([k for k in range(len(teams())) if k not in BUSY]) >= RESERVE + 2:
        if await bot_vs_bot(rng) is None:
            break
        started += 1
    return started


async def _play_bots(i, j, rng):
    """Plays a battle between bots i and j with the brain (in bot_worker's process when it runs, else in a thread).
    Returns {i, j, result, lessons_a/b, seen_a/b, lead_a/b, turns} or None."""
    seed = rng.randrange(1 << 30)
    out = None
    if USE_WORKER:
        from pokebot import bot_worker
        out = await bot_worker.run({"i": i, "j": j, "seed": seed})
    if out is None:
        out = await play_job(i, j, seed)
    if not out or out.get("error"):
        if out and out.get("error"):
            LOGGER.warning("Bot-vs-bot battle failed: %s", out["error"])
        return None
    return {"i": i, "j": j, "result": out["result"], "lessons_a": out["lessons"]["a"], "lessons_b": out["lessons"]["b"],
            "seen_a": out["seen"]["a"], "seen_b": out["seen"]["b"], "lead_a": out["lead_a"], "lead_b": out["lead_b"],
            "turns": out["turns"]}


async def play_job(i, j, seed):
    """One bot-vs-bot battle, start to end (what bot_worker runs): each bot with its memory and its report on the
    other."""
    import asyncio
    from pokebot import bot_brain
    team_a, team_b = await build_team(i), await build_team(j)
    if not team_a or not team_b:
        return None
    mem_a, mem_b = memory(i), memory(j)
    rep_a, rep_b = report(bot_id(j)), report(bot_id(i))
    rng = random.Random(seed)
    return await asyncio.to_thread(bot_brain.play, team_a, team_b, mem_a, mem_b, rep_a, rep_b, rng, SIM_TURNS,
                                   BRAIN_SAMPLES, True)
