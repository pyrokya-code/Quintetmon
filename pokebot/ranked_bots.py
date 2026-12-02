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
Each bot learns its team (bot_memory): after every battle - against bots or players - it remembers how each move of
each of its Pokemon worked against each foe (damage dealt minus damage taken, a knockout counts extra) and how each
lead did. It picks moves by the engine's score plus what it learned (now and then trying something else, EXPLORE),
and leads with the Pokemon that won it the most. Against players the planning AI (views/boss_battle.py) decides,
and the bot swaps its move for the one it learned is clearly better there (LEARNED_EDGE). The memory survives point
zero. No coins or items: the rating is the reward, like every ranked battle.
"""
from __future__ import annotations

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
LEARNED_EDGE = 0.15                # against a player: a learned move this much better than the AI's pick replaces it
LEARNED_MIN = 3                    # ...when the bot tried both at least this many times there
SIM_TURNS = 150                    # a bot-vs-bot battle still going after this many turns: the side with more HP left wins
EXPLORE = 0.12                     # how often a bot tries a move other than its best one (to learn)
LEARN_WEIGHT = 60.0                # how much a learned move value (about -1..1.5) weighs against the engine's score
_TEAMS = []
BUSY = set()                       # bots in a battle now (against a player or another bot): not available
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


def learned_choice(index, me, foe, moves, chosen):
    """Against a player: the move the bot learned is clearly better here (by LEARNED_EDGE, both tried LEARNED_MIN
    times), or `chosen` (the planning AI's pick)."""
    mem = memory(index)
    def known(m):
        n, v = mem.get(move_key(me, foe, m), (0, 0.0))
        return v if n >= LEARNED_MIN else None
    mine = known(chosen)
    best = max((m for m in moves if known(m) is not None), key=known, default=None)
    if best is None or best is chosen or mine is None or known(best) < mine + LEARNED_EDGE:
        return chosen
    return best


# ---- what each bot learns ---------------------------------------------------------------------------------------------
def _memory_table(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS bot_memory (bot INTEGER NOT NULL, key TEXT NOT NULL, n INTEGER NOT NULL, "
                 "value REAL NOT NULL, PRIMARY KEY (bot, key))")


def memory(index):
    """{key: (times, average)} of one bot ("move:<mine>|<foe>|<move>", "lead:<mine>")."""
    with db() as conn:
        _memory_table(conn)
        return {r["key"]: (r["n"], r["value"]) for r in conn.execute("SELECT key, n, value FROM bot_memory WHERE bot = ?",
                                                                      (index,))}


def learn(index, outcomes):
    """Folds (key, reward) pairs into the bot's running averages."""
    if not outcomes:
        return
    with db() as conn:
        _memory_table(conn)
        for key, reward in outcomes:
            row = conn.execute("SELECT n, value FROM bot_memory WHERE bot = ? AND key = ?", (index, key)).fetchone()
            n, value = (row["n"], row["value"]) if row else (0, 0.0)
            conn.execute("INSERT INTO bot_memory (bot, key, n, value) VALUES (?, ?, ?, ?) ON CONFLICT(bot, key) DO UPDATE "
                         "SET n = excluded.n, value = excluded.value", (index, key, n + 1, value + (reward - value) / (n + 1)))


def _species(p):
    return (p.get("species") or p.get("name") or "?").lower()


def move_key(me, foe, move):
    return f"move:{_species(me)}|{_species(foe)}|{move['slug']}"


def best_lead(index, team):
    """The bot's lead against a player: the Pokemon whose leads won it the most (tried ones first), else the first."""
    mem = memory(index)
    def value(p):
        n, v = mem.get(f"lead:{_species(p)}", (0, 0.5))
        return v + 0.05 * min(n, 10) / 10          # (a little trust for well-tested leads)
    tried = [p for p in team if f"lead:{_species(p)}" in mem]
    return max(tried, key=value) if tried else team[0]


def lead_first(index, team):
    lead = best_lead(index, team)
    return [lead] + [p for p in team if p is not lead]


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
    return out


# ---- bots against each other -----------------------------------------------------------------------------------------
def _pick(me, foe, field, mem=None, rng=random):
    """The engine's best-scoring attack, shifted by what the bot learned about each move here; sometimes a try."""
    from pokebot.engine.ai import ai_score
    from pokebot.engine.planner import best_attack
    from pokebot.engine.restrictions import usable_moves
    if mem is None:
        return best_attack(me, foe, field)
    moves = usable_moves(me)
    if not moves:
        return None
    if rng.random() < EXPLORE:
        return rng.choice(moves)
    def score(m):
        try:
            base = ai_score(me, foe, m, field)
        except Exception:
            base = 0
        n, v = mem.get(move_key(me, foe, m), (0, 0.0))
        return base + LEARN_WEIGHT * v * min(n, 5) / 5
    return max(moves, key=score)


def _replacement(party, foe, field):
    from pokebot.engine.ai import ai_score
    alive = [p for p in party if p["current_hp"] > 0]
    if not alive:
        return None
    def score(p):
        try:
            return max(ai_score(p, foe, m, field) for m in p["moves"]) if p["moves"] else 0
        except Exception:
            return 0
    return max(alive, key=score)


def simulate(team_a, team_b, turns=SIM_TURNS, mem_a=None, mem_b=None, rng=random, lessons=None):
    """A quick headless battle (each side its best-scoring attack every turn, shifted by what it learned; the best
    matchup after a faint). `lessons` gets {"a": [(key, reward)], "b": [...]}. Returns "a", "b" or None (it broke)."""
    from pokebot.engine.ai import new_field
    from pokebot.engine.planner import switch_in
    from pokebot.engine.turn import play_turn
    for p in team_a:
        p["side"] = "player"
    for p in team_b:
        p["side"] = "opp"
    field = new_field(team_a, team_b[0])
    field["parties"]["opp"] = list(team_b)
    field["trainer"] = True
    log = []
    try:
        for _ in range(turns):
            a, b = field["active"]["player"], field["active"]["opp"]
            ma, mb = _pick(a, b, field, mem_a, rng), _pick(b, a, field, mem_b, rng)
            if ma is None or mb is None:
                break
            hp_a, hp_b = a["current_hp"] / max(1, a["max_hp"]), b["current_hp"] / max(1, b["max_hp"])
            play_turn(a, b, ma, mb, log, field)
            if lessons is not None:            # this turn's lesson for each side: what it dealt minus what it took
                dealt_a, dealt_b = hp_b - b["current_hp"] / max(1, b["max_hp"]), hp_a - a["current_hp"] / max(1, a["max_hp"])
                ko_a, ko_b = 0.5 if b["current_hp"] <= 0 else 0.0, 0.5 if a["current_hp"] <= 0 else 0.0
                lessons.setdefault("a", []).append((move_key(a, b, ma), dealt_a - dealt_b + ko_a))
                lessons.setdefault("b", []).append((move_key(b, a, mb), dealt_b - dealt_a + ko_b))
            field["events"].clear()
            field["turn_open"] = False
            del log[:]
            for side, party in (("player", team_a), ("opp", team_b)):
                if field["active"][side]["current_hp"] <= 0:
                    foe = field["active"]["opp" if side == "player" else "player"]
                    nxt = _replacement(party, foe, field)
                    if nxt is None:
                        return "b" if side == "player" else "a"
                    switch_in(field, side, nxt, log)
    except Exception as e:
        LOGGER.warning("Bot-vs-bot battle broke: %s", e)
        return None
    share = lambda party: sum(p["current_hp"] / max(1, p["max_hp"]) for p in party)
    return "a" if share(team_a) >= share(team_b) else "b"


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


def settle_bot_battles(now=None, rng=random):
    """Bot battles whose time is up: the ratings and the lessons count now, both bots rest a random while and are
    free again. Returns the finished ones."""
    from pokebot.ranked import record_result
    now = time.time() if now is None else now
    done = [m for m in PENDING if m["ends"] <= now]
    for m in done:
        PENDING.remove(m)
        i, j, result = m["i"], m["j"], m["result"]
        try:
            learn(i, [tuple(x) for x in m["lessons_a"]] + [(f"lead:{m['lead_a']}", 1.0 if result == "a" else 0.0)])
            learn(j, [tuple(x) for x in m["lessons_b"]] + [(f"lead:{m['lead_b']}", 1.0 if result == "b" else 0.0)])
            record_result(bot_id(i), bot_id(j), bot_id(i) if result == "a" else bot_id(j))
            turns = m.get("turns")
            log_result(i, result == "a", opp_bot=j, turns=turns, lead=m["lead_a"], opp_lead=m["lead_b"], now=now)
            log_result(j, result == "b", opp_bot=i, turns=turns, lead=m["lead_b"], opp_lead=m["lead_a"], now=now)
        except Exception as e:
            LOGGER.warning("Settling a bot battle failed: %s", e)
        BUSY.difference_update((i, j))                  # free again: back in the queue at once
    return done


async def league_tick(rng=random, now=None):
    """Settles the bot battles whose time is up, then every free bot (but RESERVE, kept for players) queues at once:
    free bots are paired with close-rated free bots, up to MAX_NEW new battles this tick. Returns how many started."""
    settle_bot_battles(now, rng)
    started = 0
    while started < MAX_NEW and len([k for k in range(len(teams())) if k not in BUSY]) >= RESERVE + 2:
        if await bot_vs_bot(rng) is None:
            break
        started += 1
    return started


async def _play_bots(i, j, rng):
    """Simulates a battle between bots i and j. Returns {i, j, result, lessons_a/b, lead_a/b, turns} or None."""
    import asyncio
    team_a, team_b = await build_team(i), await build_team(j)
    if not team_a or not team_b:
        return None
    mem_a, mem_b = memory(i), memory(j)
    # each bot tries its learned lead most of the time, another one now and then
    team_a = lead_first(i, team_a) if rng.random() > EXPLORE * 2 else rng.sample(team_a, 6)
    team_b = lead_first(j, team_b) if rng.random() > EXPLORE * 2 else rng.sample(team_b, 6)
    lead_a, lead_b = _species(team_a[0]), _species(team_b[0])
    lessons = {}
    result = await asyncio.to_thread(simulate, team_a, team_b, SIM_TURNS, mem_a, mem_b, rng, lessons)
    if result is None:
        return None
    return {"i": i, "j": j, "result": result, "lessons_a": lessons.get("a", []), "lessons_b": lessons.get("b", []),
            "lead_a": lead_a, "lead_b": lead_b, "turns": len(lessons.get("a", []))}
