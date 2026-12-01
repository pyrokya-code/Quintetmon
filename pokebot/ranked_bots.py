"""Ranked bots: a player who waits BOT_WAIT seconds in the ranked queue without a human opponent plays a bot instead.
The match looks like any ranked match (the bot's username and rating, the same messages): only the developers know.

Each bot is a named AI trainer with one Smogon sample team (data/ranked_bot_teams.json, dev/tools/build_ranked_bots.py:
National Dex Ubers, Anything Goes, Ubers, National Dex OU / UU / Monotype, Champions OU) at level 100, played by the
world boss's planning AI (views/boss_battle.py). Bots have their own ratings (ranked rows with negative ids:
bot_id), off the trainers' ladder:
  * against a player, the bot brings a team whose power fits the player's rating (BOT_POWER) and is the closest-rated
    of those bots; the result moves both ratings at half the usual Elo (BOT_ELO);
  * bots play each other in the background (bot_vs_bot, every BOT_MATCH_EVERY): a quick headless battle between two
    bots of the same power, full Elo between them - so their ratings mean something when a player meets them.
Each bot learns its team (bot_memory): after every battle it remembers how each move of each of its Pokemon worked
against each foe (damage dealt minus damage taken, a knockout counts extra) and how each lead did. In its battles
against other bots it picks moves by the engine's score plus what it learned (and now and then tries something else,
EXPLORE), and against players it leads with the Pokemon that won it the most. The memory survives point zero.
No coins or items: the rating is the reward, like every ranked battle.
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
BOT_ELO = 0.5                      # a player-vs-bot match counts this much of a normal match's Elo change
BOT_MATCH_EVERY = 10 * 60          # a bot-vs-bot match this often
SIM_TURNS = 150                    # a bot-vs-bot battle still going after this many turns: the side with more HP left wins
EXPLORE = 0.12                     # how often a bot tries a move other than its best one (to learn)
LEARN_WEIGHT = 60.0                # how much a learned move value (about -1..1.5) weighs against the engine's score
# rating -> the team power levels a bot may bring (1: UU / Monotype / Champions, 2: National Dex OU, 3: Ubers / AG)
BOT_POWER = ((1500, (3,)), (1300, (2, 3)), (1100, (1, 2)), (0, (1,)))
_TEAMS = []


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


def powers_for(rating):
    return next(p for floor, p in BOT_POWER if rating >= floor)


def candidates(rating, rng=random):
    """Bot indexes for a player of this rating: the fitting power levels, closest ratings first (a little shuffled)."""
    from pokebot.ranked import get_rating
    pool = [i for i, t in enumerate(teams()) if t.get("power", 2) in powers_for(rating)] or list(range(len(teams())))
    rated = [(abs(get_rating(bot_id(i))["rating"] - rating) + rng.random() * 60, i) for i in pool]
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


def record_bot_result(user_id, index, won, now=None):
    """A player against a bot: both ratings move at BOT_ELO of the usual Elo. Returns the player's (old, new)."""
    from pokebot.ranked import RATING_FLOOR, ensure_season, games_of, get_rating, rating_delta
    season = ensure_season()
    me, bot = get_rating(user_id), get_rating(bot_id(index))
    score = 1.0 if won else 0.0
    d_me = round(rating_delta(me["rating"], bot["rating"], score, games_of(me)) * BOT_ELO)
    d_bot = round(rating_delta(bot["rating"], me["rating"], 1 - score, games_of(bot)) * BOT_ELO)
    now = int(now or time.time())
    out = {}
    with db() as conn:
        for row, delta, sc in ((me, d_me, score), (bot, d_bot, 1 - score)):
            new = max(RATING_FLOOR, row["rating"] + delta)
            column = "wins" if sc == 1 else "losses"
            conn.execute(f"UPDATE ranked SET rating = ?, peak = MAX(peak, ?), {column} = {column} + 1, last_played = ? "
                         "WHERE user_id = ?", (new, new, now, row["user_id"]))
            out[row["user_id"]] = (row["rating"], new)
        conn.execute("INSERT INTO ranked_matches (season, user_a, user_b, winner, rating_a, rating_b, delta_a, delta_b, "
                     "ended_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                     (season, user_id, bot_id(index), user_id if won else bot_id(index), me["rating"], bot["rating"],
                      out[user_id][1] - me["rating"], out[bot_id(index)][1] - bot["rating"], now))
    return out[user_id]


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
    """Two bots of the same power play each other; full Elo between them. Returns (winner id, loser id) or None."""
    import asyncio
    from pokebot.ranked import record_result
    by_power = {}
    for i, t in enumerate(teams()):
        by_power.setdefault(t.get("power", 2), []).append(i)
    pools = [p for p in by_power.values() if len(p) >= 2]
    if not pools:
        return None
    i, j = rng.sample(rng.choice(pools), 2)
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
    learn(i, lessons.get("a", []) + [(f"lead:{lead_a}", 1.0 if result == "a" else 0.0)])
    learn(j, lessons.get("b", []) + [(f"lead:{lead_b}", 1.0 if result == "b" else 0.0)])
    winner, loser = (bot_id(i), bot_id(j)) if result == "a" else (bot_id(j), bot_id(i))
    record_result(bot_id(i), bot_id(j), winner)
    return winner, loser
