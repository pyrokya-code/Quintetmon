"""The AI's brain: what the old ranked bots learned in thousands of battles, merged into one memory every trainer the
game plays uses (gym leaders, the Elite Four, world bosses, wild trainers).

    knowledge   Smogon's high ladder (data/bot_knowledge.json, dev/tools/build_bot_knowledge.py): which Pokemon beat
                which in real games ("counters") and how often each one leads
    memory      the ai_brain table: {key: (tries, average value)}, one row per lesson the bots learned, merged from every
                bot (an n-weighted average). Keys:
                  m:<mine>|<foe>|<move>[*][z]   a move in a matchup (* with Tera, z as a Z-Move); "#<hp bands><boosts>"
                                                 refines it by situation; m:<mine>|*|<move> is the general value
                  s:<mine>|<foe>|<to> / s:*|<foe>|<to>   a switch
                  r:<mon>|<foe> / r:<mon>|*      a replacement after a faint
                  L:<mine>|<theirs> / L:<mine>   a lead
The planner (engine/planner.py) adds these on top of its simulations: a learned value moves a decision by LEARN_WEIGHT
(relative to the other options), Smogon's matchup data breaks ties (PRIOR_WEIGHT). Nothing learns any more: the memory
is read-only, so no battle writes to the database.
"""

from __future__ import annotations

import json
import os

from pokebot.api import normalize_name

LEARN_WEIGHT = 0.6        # how much a learned value (relative to the other options) moves a decision
PRIOR_WEIGHT = 0.1        # how much Smogon's counter data moves a replacement / lead (a tie-breaker)
CONFIDENT = 8             # a learned value is fully trusted after this many tries
CONTEXT_MIN = 3           # the situation-specific value takes over from the matchup one after this many tries
KEEP_MIN = 2              # lessons tried fewer times than this (across every bot) are not kept when merging
_KNOW = {}
_MEM = {}


# ---- Smogon's knowledge -----------------------------------------------------------------------------------------------
def knowledge():
    if not _KNOW:
        try:
            with open(os.path.join(os.path.dirname(__file__), "data", "bot_knowledge.json"), encoding="utf-8") as f:
                _KNOW.update(json.load(f).get("species") or {})
        except (OSError, ValueError):
            pass
        _KNOW.setdefault("_loaded", {})
    return _KNOW


def sp(mon):
    """The Pokemon's name as the knowledge (and the lessons) know it: its current form (Mega, Primal...) if listed."""
    if mon is None:
        return "?"
    know = knowledge()
    for name in (mon.get("name"), mon.get("label"), mon.get("species")):
        if name:
            key = normalize_name(name)
            if key in know:
                return key
    return normalize_name(mon.get("species") or mon.get("name") or "?")


def beats(a, b):
    """How reliably `a` beats `b` in real games (0..1): Smogon's score of `a` as a check / counter to `b`."""
    return (knowledge().get(sp(b)) or {}).get("counters", {}).get(sp(a), 0.0)


def edge(a, b):
    """`a`'s matchup against `b` from real games: > 0 when it wins it, < 0 when it loses it (-1..1)."""
    return beats(a, b) - beats(b, a)


def lead_rate(mon):
    return (knowledge().get(sp(mon)) or {}).get("lead", 0.0)


# ---- the memory -------------------------------------------------------------------------------------------------------
def memory():
    """{key: (tries, value)}, loaded once from the ai_brain table (empty when there is none)."""
    if "_loaded" not in _MEM:
        from pokebot.database import db
        data = {}
        try:
            with db() as conn:
                if conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'ai_brain'").fetchone():
                    data = {r["key"]: (r["n"], r["value"]) for r in conn.execute("SELECT key, n, value FROM ai_brain")}
        except Exception:
            data = {}
        _MEM.clear()
        _MEM.update(data)
        _MEM["_loaded"] = (0, 0.0)
    return _MEM


def reload():
    _MEM.clear()


def _band(mon):
    f = mon["current_hp"] / max(1, mon["max_hp"])
    return 0 if f < 0.34 else 1 if f < 0.67 else 2


def situation(me, foe):
    boosted = sum(v for v in (me.get("stat_stages") or {}).values())
    return f"{_band(me)}{_band(foe)}{'+' if boosted > 0 else '-' if boosted < 0 else '0'}"


def move_slug(move):
    """The move a key names: a Z-Move by the move it was made from."""
    base = move.get("z_base")
    if isinstance(base, dict):
        return base.get("slug") or move["slug"]
    return base or move["slug"]


def action_keys(me, foe, action, party):
    """(matchup key, situation key, general key) of an option."""
    if action["kind"] == "switch":
        to = sp(party[action["idx"]])
        base, general = f"s:{sp(me)}|{sp(foe)}|{to}", f"s:*|{sp(foe)}|{to}"
    else:
        tail = f"{move_slug(action['move'])}{'*' if action.get('tera') else ''}{'z' if action.get('z') else ''}"
        base, general = f"m:{sp(me)}|{sp(foe)}|{tail}", f"m:{sp(me)}|*|{tail}"
    return base, f"{base}#{situation(me, foe)}", general


def learned(mem, keys):
    """(value, tries) of an option: the general value, refined by the matchup's and then the situation's as they get
    tried enough (keys: matchup[, situation[, general]])."""
    n_mu, v_mu = mem.get(keys[0], (0, 0.0))
    n_sit, v_sit = mem.get(keys[1], (0, 0.0)) if len(keys) > 1 and keys[1] else (0, 0.0)
    n_gen, v_gen = mem.get(keys[2], (0, 0.0)) if len(keys) > 2 else (0, 0.0)
    value = v_gen if n_gen else 0.0
    if n_mu:
        w = min(1.0, n_mu / CONFIDENT)
        value = w * v_mu + (1 - w) * value if n_gen else v_mu
    if n_sit >= CONTEXT_MIN:
        w = min(1.0, n_sit / CONFIDENT)
        value = w * v_sit + (1 - w) * value
    return value, n_mu + n_gen


def _weight(n):
    return LEARN_WEIGHT * min(1.0, n / CONFIDENT)


# ---- what the planner asks --------------------------------------------------------------------------------------------
def action_bonuses(field, actions):
    """The learned bonus of each of the AI's ("opp") options this turn, relative to the options' mean: [bonus]."""
    mem = memory()
    if len(mem) <= 1 or not actions:
        return [0.0] * len(actions)
    me, foe = field["active"]["opp"], field["active"]["player"]
    party = field["parties"]["opp"]
    values = []
    for action in actions:
        try:
            values.append(learned(mem, action_keys(me, foe, action, party)))
        except (KeyError, IndexError, TypeError):
            values.append((0.0, 0))
    tried = [v for v, n in values if n]
    if not tried:
        return [0.0] * len(actions)
    mean = sum(tried) / len(tried)
    return [_weight(n) * (v - mean) if n else 0.0 for v, n in values]


def replacement_bonus(mon, foe):
    """A replacement's bonus after a faint: Smogon's matchup data plus what was learned sending it in."""
    v, n = learned(memory(), (f"r:{sp(mon)}|{sp(foe)}", None, f"r:{sp(mon)}|*"))
    return PRIOR_WEIGHT * edge(mon, foe) + (_weight(n) * v if n else 0.0)


def lead_bonus(mon, rival_team):
    """A lead's bonus against a rival team: each rival weighted by how often it leads on Smogon's ladder."""
    mem = memory()
    weights = [lead_rate(t) + 0.02 for t in rival_team]
    total = sum(weights) or 1.0
    score = 0.0
    for w, theirs in zip(weights, rival_team):
        v, n = learned(mem, (f"L:{sp(mon)}|{sp(theirs)}",))
        score += w / total * (PRIOR_WEIGHT * edge(mon, theirs) + (_weight(n) * v if n else 0.0))
    v, n = learned(mem, (f"L:{sp(mon)}",))
    score += 0.3 * min(1.0, n / CONFIDENT) * v if n else 0.0
    return score


# ---- once: the ranked bots' memory becomes the brain ------------------------------------------------------------------
BOT_TABLES = ("bot_memory", "bot_scout", "bot_results", "bot_meta")


def merge_bots_once():
    """Folds every ranked bot's memory (bot_memory) into ai_brain (an n-weighted average per key), then drops the bots'
    tables and their ranked rows / matches, and compacts the database. Does nothing once the bot tables are gone.
    Returns how many lessons the brain kept (None when there was nothing to merge)."""
    from pokebot.database import db
    with db() as conn:
        tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if not tables & set(BOT_TABLES):
            return None
        conn.execute("CREATE TABLE IF NOT EXISTS ai_brain (key TEXT PRIMARY KEY, n INTEGER NOT NULL, value REAL NOT NULL)")
        kept = 0
        if "bot_memory" in tables:
            conn.execute("INSERT OR REPLACE INTO ai_brain (key, n, value) "
                         "SELECT key, SUM(n), SUM(n * value) / SUM(n) FROM bot_memory GROUP BY key HAVING SUM(n) >= ?",
                         (KEEP_MIN,))
            kept = conn.execute("SELECT COUNT(*) AS c FROM ai_brain").fetchone()["c"]
        for table in BOT_TABLES:
            conn.execute(f"DROP TABLE IF EXISTS {table}")
        for table in ("ranked", "ranked_history"):
            if table in tables:
                conn.execute(f"DELETE FROM {table} WHERE user_id < 0")
        if "ranked_matches" in tables:
            conn.execute("DELETE FROM ranked_matches WHERE user_a < 0 OR user_b < 0")
    compact()
    reload()
    return kept


def compact():
    """VACUUM: gives the space of deleted rows back to the disk (outside any transaction)."""
    import sqlite3
    from pokebot.config import DB_NAME
    try:
        conn = sqlite3.connect(DB_NAME, isolation_level=None, timeout=30)
        try:
            conn.execute("VACUUM")
        finally:
            conn.close()
    except sqlite3.Error:
        pass
