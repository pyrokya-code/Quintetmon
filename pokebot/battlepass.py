"""The battle pass: one free track for everyone, filled by the pass's own missions.

A season runs between two dates (SEASONS). Each trainer gets PASS_DAILY missions a day and PASS_WEEKLY a week (days and
weeks are Argentina's, like missions.py), picked from DAILY_POOL / WEEKLY_POOL. A finished daily mission gives DAILY_XP,
a weekly one WEEKLY_XP; every LEVEL_XP of XP is a level (LEVELS of them). Each level has a reward (SEASON_REWARDS) the trainer
claims in the Activity's Pass tab. When the season ends whatever was not claimed is lost (the claims are per season).

Progress comes from the game itself: battlepass.event(user_id, kind, ...) is called where things happen (a catch, a
wild win, a raid, the world boss or a gym / Elite Four battle fought to the end, won or lost (COUNTS_AS), the daily
reward claimed).
"""

from __future__ import annotations

import json
import random
import time

from pokebot.config import LOGGER
from pokebot.database import db

ARG = -3 * 3600                    # Argentina: UTC-3 all year

# key, name, start and end (unix time; each starts and ends at 00:00 Argentina time). "open": playable earlier than
# its start (a preview): Argentina opens on 2026-12-01, and point zero (its start) wipes everything earned in it -
# XP, missions, claims, auras, titles but Beta Tester - so it starts over on 2026-12-07.
SEASONS = (
    {"key": "argentina", "name": "Argentina", "open": 1796094000, "start": 1796612400, "end": 1797822000},
    {"key": "holidays", "name": "Holidays", "start": 1797822000, "end": 1799031600},    # 12-21 .. 2027-01-04
)                                                                                      # 12-01 / 12-07 .. 12-21


def _opens(s):
    return s.get("open", s["start"])

LEVELS = 30
LEVEL_XP = 200                     # 6,000 XP for level 30: ~3/4 of a season's missions (8,200), so a player who
                                   # skips some days, or a hard mission, still finishes the pass
DAILY_XP, WEEKLY_XP = 100, 400
PASS_DAILY, PASS_WEEKLY = 3, 5

TYPES = ("Normal", "Fire", "Water", "Electric", "Grass", "Ice", "Fighting", "Poison", "Ground", "Flying", "Psychic",
         "Bug", "Rock", "Ghost", "Dragon", "Dark", "Steel", "Fairy")

# kind -> goal. catch_type also picks a type.
DAILY_POOL = {"catch": 8, "catch_type": 3, "wild_win": 10, "raid": 1, "boss": 1, "daily": 1}
WEEKLY_POOL = {"catch": 40, "catch_type": 15, "wild_win": 60, "raid": 5, "boss": 3, "trainer_win": 2}

MISSION_TEXT = {
    "catch": "Catch {goal} Pokemon",
    "catch_type": "Catch {goal} {arg}-type Pokemon",
    "wild_win": "Defeat {goal} wild Pokemon",
    "raid": "Take part in {goal} raid(s)",
    "boss": "Fight the world boss {goal} time(s)",
    "daily": "Claim the daily reward",
    "trainer_win": "Battle Gym Leaders or the Elite Four {goal} time(s)",
}
# Missions anyone can finish: a raid, the world boss or a gym battle counts when it's fought to the end, won or lost
# (giving up doesn't count). The game sends the "...fought" events on a loss.
COUNTS_AS = {"raid_fought": "raid", "boss_fought": "boss", "trainer_fought": "trainer_win"}

# Level -> reward, per season. kinds: spin (the daily roulette), vote_spin (the vote's),
# item (slug), aura (particles), title (titles.TITLES key), pokemon (PASS_POKEMON key). Each pass: two auras.
SEASON_REWARDS = {
    "argentina": {
        1: ("spin", 1), 2: ("spin", 1), 3: ("spin", 1), 4: ("spin", 1), 5: ("aura", "yerba"),     # (Tera Shards were 2, 4, 7, 11, 14, 21)
        6: ("spin", 1), 7: ("spin", 1), 8: ("spin", 1), 9: ("spin", 1), 10: ("pokemon", "primarina"),
        11: ("spin", 1), 12: ("item", "quintetos-5"), 13: ("spin", 1), 14: ("spin", 1), 15: ("aura", "papeles"),
        16: ("spin", 1), 17: ("item", "quintetos-3"), 18: ("item", "quintetos-5"), 19: ("spin", 1),
        20: ("pokemon", "cinderace-messi"), 21: ("spin", 1), 22: ("item", "quintetos-15"), 23: ("spin", 1),
        24: ("item", "quintetos-5"), 25: ("title", "campeon"), 26: ("item", "quintetos-3"), 27: ("spin", 2),
        28: ("item", "quintetos-12"), 29: ("vote_spin", 1), 30: ("pokemon", "corviknight-gaucho"),
    },
    # Holidays (Dec 21 - Jan 4): the Christmas skins, aura and title come early (Christmas is day 4-5 of the pass:
    # level 8 is ~1,600 XP), the New Year ones later (New Year's Day is day 12)
    "holidays": {
        1: ("spin", 1), 2: ("spin", 1), 3: ("pokemon", "delibird-santa"), 4: ("spin", 1), 5: ("aura", "xmas"),
        6: ("spin", 1), 7: ("item", "quintetos-3"), 8: ("pokemon", "starmie-xmas"), 9: ("spin", 1),
        10: ("title", "merry-xmas"), 11: ("spin", 1), 12: ("item", "quintetos-5"), 13: ("spin", 1), 14: ("spin", 1),
        15: ("aura", "fireworks"), 16: ("spin", 1), 17: ("item", "quintetos-5"), 18: ("spin", 1), 19: ("spin", 1),
        20: ("pokemon", "chandelure-fireworks"), 21: ("spin", 1), 22: ("item", "quintetos-15"), 23: ("spin", 1),
        24: ("item", "quintetos-5"), 25: ("title", "happy-new-year"), 26: ("item", "quintetos-3"), 27: ("spin", 2),
        28: ("item", "quintetos-12"), 29: ("vote_spin", 1), 30: ("pokemon", "gholdengo-gallant"),
    },
}


def rewards(season_key):
    return SEASON_REWARDS[season_key]


from pokebot.titles import TITLES  # noqa: E402

AURAS = {"yerba": "Yerba mate aura", "papeles": "Sky-blue and white confetti aura",
         "xmas": "Christmas decoration aura", "fireworks": "New Year fireworks aura"}

# The season's Pokemon: real species with an extra move they keep for good (extra_moves) and/or a skin
PASS_POKEMON = {
    "primarina": dict(species="primarina", level=50, ability="Liquid Voice",
                      moves=["boomburst", "moonblast", "ice-beam", "calm-mind"], extra_moves=["boomburst"],
                      label="Primarina (Liquid Voice + Boomburst)"),
    "cinderace-messi": dict(species="cinderace", level=50, ability="Libero",
                            moves=["pyro-ball", "high-jump-kick", "u-turn", "sucker-punch"], skin="messi",
                            label="Cinderace Messi"),
    "corviknight-gaucho": dict(species="corviknight", level=50, ability="Pressure",
                               moves=["brave-bird", "body-press", "roost", "parting-shot"], extra_moves=["parting-shot"],
                               skin="gaucho", label="Corviknight Gaucho (Parting Shot)"),
    # Holidays: the four skins (a skin never Mega Evolves: engine.core.mega_info)
    "delibird-santa": dict(species="delibird", level=50, ability="Hustle",
                           moves=["present", "ice-shard", "brave-bird", "drill-run"], skin="delibird-santa",
                           label="Delibird Santa"),
    "starmie-xmas": dict(species="starmie", level=50, ability="Analytic",
                         moves=["hydro-pump", "psychic", "ice-beam", "thunderbolt"], skin="starmie-xmas",
                         label="Christmas Starmie"),
    "chandelure-fireworks": dict(species="chandelure", level=50, ability="Flash Fire",
                                 moves=["shadow-ball", "flamethrower", "energy-ball", "calm-mind"],
                                 skin="chandelure-fireworks", label="Fireworks Chandelure"),
    "gholdengo-gallant": dict(species="gholdengo", level=50, ability="Good as Gold",
                              moves=["make-it-rain", "shadow-ball", "nasty-plot", "recover"],
                              skin="gholdengo-gallant", label="Gallant Gholdengo"),
}


PERFECT_IVS = {k: 31 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")}
PASS_MON_MARK = "pass_pokemon_perfect_2026_12"


def fix_pass_pokemon_once():
    """Once: the pass Pokemon given before the rule (the only ones with a skin or an extra move) become 6x31, a
    favorite and unbreedable, like every one given from now on. Returns how many, or None when it already ran."""
    with db() as conn:
        if conn.execute("SELECT 1 FROM market_meta WHERE key = ?", (PASS_MON_MARK,)).fetchone():
            return None
        n = conn.execute("UPDATE pokedex SET ivs = ?, no_breed = 1, favorite = 1 "
                         "WHERE skin IS NOT NULL OR (extra_moves IS NOT NULL AND extra_moves NOT IN ('', '[]'))",
                         (json.dumps(PERFECT_IVS),)).rowcount
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, 1)", (PASS_MON_MARK,))
    if n:
        LOGGER.info("Battle pass Pokemon: %d made 6x31, favorite and unbreedable", n)
    return n


BOSS_GIFT_MARK = "boss_gift_perfect_2026_12"


PASS_ABILITY_MARK = "pass_pokemon_ability_2026_12_15"


def fix_pass_abilities_once():
    """Once: every skinned pass Pokemon already given gets its PASS_POKEMON ability (Corviknight Gaucho: Mirror Armor
    -> Pressure). Returns how many changed, or None when it already ran."""
    with db() as conn:
        if conn.execute("SELECT 1 FROM market_meta WHERE key = ?", (PASS_ABILITY_MARK,)).fetchone():
            return None
        n = 0
        for spec in PASS_POKEMON.values():
            if spec.get("skin"):
                n += conn.execute("UPDATE pokedex SET ability = ?, is_hidden_ability = 0 WHERE skin = ? AND "
                                  "(ability IS NULL OR ability != ?)",
                                  (spec["ability"], spec["skin"], spec["ability"])).rowcount
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, 1)", (PASS_ABILITY_MARK,))
    if n:
        LOGGER.info("Battle pass Pokemon: %d given their set ability", n)
    return n


def fix_boss_gifts_once():
    """Once: the first-win gifts already given (Ash's Battle Bond Greninja: no other Greninja gets Battle Bond) become
    6x31 and bound (🎁), like every one given from now on. Returns how many, or None when it already ran."""
    with db() as conn:
        if conn.execute("SELECT 1 FROM market_meta WHERE key = ?", (BOSS_GIFT_MARK,)).fetchone():
            return None
        n = conn.execute("UPDATE pokedex SET ivs = ?, no_breed = 1 WHERE pokemon_id = 658 "
                         "AND lower(replace(ability, ' ', '-')) = 'battle-bond'", (json.dumps(PERFECT_IVS),)).rowcount
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, 1)", (BOSS_GIFT_MARK,))
    if n:
        LOGGER.info("Boss first-win gifts: %d made 6x31, favorite and bound", n)
    return n


UNFAV_MARK = "rewards_unfavorited_2026_12"


def unfavorite_rewards_once():
    """Once: reward Pokemon were made ♥ favorites to keep them from being released; they carry the 🎁 tag now (release
    refuses them on its own), so the ♥ goes. Returns how many, or None when it already ran."""
    with db() as conn:
        if conn.execute("SELECT 1 FROM market_meta WHERE key = ?", (UNFAV_MARK,)).fetchone():
            return None
        n = conn.execute("UPDATE pokedex SET favorite = 0 WHERE no_breed = 1 AND favorite = 1").rowcount
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, 1)", (UNFAV_MARK,))
    return n


# ---- the season -------------------------------------------------------------------------------------------------------
def season_at(now=None):
    """The season running now, or None."""
    now = time.time() if now is None else now
    return next((s for s in SEASONS if _opens(s) <= now < s["end"]), None)


def next_season(now=None):
    now = time.time() if now is None else now
    return min((s for s in SEASONS if _opens(s) > now), key=_opens, default=None)


def level_of(xp):
    return min(LEVELS, xp // LEVEL_XP)


def progress(user_id, season_key):
    with db() as conn:
        row = conn.execute("SELECT xp, claimed FROM pass_progress WHERE user_id = ? AND season = ?",
                           (user_id, season_key)).fetchone()
    return (row["xp"], set(json.loads(row["claimed"] or "[]"))) if row else (0, set())


def add_xp(user_id, season_key, xp):
    with db() as conn:
        conn.execute("INSERT INTO pass_progress (user_id, season, xp) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id, season) DO UPDATE SET xp = xp + excluded.xp", (user_id, season_key, xp))


# ---- missions -------------------------------------------------------------------------------------------------------
def _periods(now):
    from pokebot.missions import day_key, week_key
    return f"pd:{day_key(now)}", f"pw:{week_key(now)}"


def _pick(user_id, period, pool, count, rng):
    kinds = rng.sample(sorted(pool), count)
    with db() as conn:
        for slot, kind in enumerate(kinds):
            arg = rng.choice(TYPES) if kind == "catch_type" else None
            conn.execute("INSERT OR IGNORE INTO pass_missions (user_id, period, slot, kind, arg, goal) VALUES (?, ?, ?, ?, ?, ?)",
                         (user_id, period, slot, kind, arg, pool[kind]))


def missions(user_id, now=None, rng=random):
    """(daily rows, weekly rows) of the trainer's pass missions, picked the first time they are asked for. Empty while
    no season is running."""
    now = time.time() if now is None else now
    if not season_at(now):
        return [], []
    day, week = _periods(now)
    out = []
    for period, pool, count in ((day, DAILY_POOL, PASS_DAILY), (week, WEEKLY_POOL, PASS_WEEKLY)):
        with db() as conn:
            rows = conn.execute("SELECT * FROM pass_missions WHERE user_id = ? AND period = ? ORDER BY slot",
                                (user_id, period)).fetchall()
        if not rows:
            _pick(user_id, period, pool, count, rng)
            with db() as conn:
                rows = conn.execute("SELECT * FROM pass_missions WHERE user_id = ? AND period = ? ORDER BY slot",
                                    (user_id, period)).fetchall()
        out.append([dict(r) for r in rows])
    return out[0], out[1]


def mission_text(row):
    return MISSION_TEXT[row["kind"]].format(goal=row["goal"], arg=row["arg"] or "")


def event(user_id, kind, amount=1, types=(), now=None):
    """Something happened in the game: moves the matching pass missions on. Returns the lines to show (a finished
    mission and the XP it gave). Never raises: a pass problem must not break a battle."""
    if kind in ("wild_win", "catch", "trainer_win", "boss", "raid"):    # a battle won (a catch counts): eggs get closer
        from pokebot.breeding import battle_tick
        battle_tick(user_id)
    from pokebot.titles import track
    track(user_id, kind, amount)                                   # titles count battles, catches, daily rewards
    from pokebot.guild_weekly import mission_event
    mission_event(user_id, kind, amount, now)                      # the guild's weekly missions (never raises)
    try:
        return _event(user_id, kind, amount, tuple(types or ()), now)
    except Exception as e:
        LOGGER.warning("battle pass event %s for %s: %s", kind, user_id, e)
        return []


def _event(user_id, kind, amount, types, now):
    now = time.time() if now is None else now
    season = season_at(now)
    if not season:
        return []
    daily, weekly = missions(user_id, now)
    lines = []
    for row, xp in [(r, DAILY_XP) for r in daily] + [(r, WEEKLY_XP) for r in weekly]:
        if row["done"]:
            continue
        hit = row["kind"] == COUNTS_AS.get(kind, kind) or (row["kind"] == "catch_type" and kind == "catch" and row["arg"] in types)
        if not hit:
            continue
        new = min(row["goal"], row["progress"] + amount)
        done = int(new >= row["goal"])
        with db() as conn:
            changed = conn.execute("UPDATE pass_missions SET progress = ?, done = ? WHERE user_id = ? AND period = ? "
                                   "AND slot = ? AND done = 0", (new, done, user_id, row["period"], row["slot"])).rowcount
        if changed and done:
            add_xp(user_id, season["key"], xp)
            lines.append(f"Battle pass mission done: {mission_text(row)} (+{xp} XP)")
    return lines


# ---- rewards --------------------------------------------------------------------------------------------------------
def reward_text(level, season_key):
    kind, arg = rewards(season_key)[level]
    from pokebot.items import item_name
    return {"spin": lambda: f"{arg} spin(s) of the daily roulette", "vote_spin": lambda: f"{arg} spin(s) of the vote roulette",
            "item": lambda: item_name(arg),
            "aura": lambda: AURAS[arg], "pokemon": lambda: PASS_POKEMON[arg]["label"],
            "title": lambda: f"Title: {TITLES[arg]['name']}"}[kind]()


async def claim(user_id, level, now=None, rng=random):
    """Claims a reached level's reward. Returns (ok, lines, item slugs won - for the roulette)."""
    now = time.time() if now is None else now
    season = season_at(now)
    if not season:
        return False, ["No battle pass season is running."], []
    if level not in rewards(season["key"]):
        return False, ["That level doesn't exist."], []
    xp, claimed = progress(user_id, season["key"])
    if level_of(xp) < level:
        return False, ["You haven't reached that level yet."], []
    if level in claimed:
        return False, ["You already claimed that reward."], []
    with db() as conn:                       # mark it first: a double click can't claim it twice
        row = conn.execute("SELECT claimed FROM pass_progress WHERE user_id = ? AND season = ?", (user_id, season["key"])).fetchone()
        now_claimed = set(json.loads(row["claimed"] or "[]"))
        if level in now_claimed:
            return False, ["You already claimed that reward."], []
        conn.execute("UPDATE pass_progress SET claimed = ? WHERE user_id = ? AND season = ?",
                     (json.dumps(sorted(now_claimed | {level})), user_id, season["key"]))
    try:
        lines, won = await _give(user_id, level, rng, season["key"])
    except Exception:
        with db() as conn:                   # it failed: the level can be claimed again
            conn.execute("UPDATE pass_progress SET claimed = ? WHERE user_id = ? AND season = ?",
                         (json.dumps(sorted(now_claimed)), user_id, season["key"]))
        raise
    return True, lines, won


async def _give(user_id, level, rng, season_key):
    from pokebot.items import add_item, item_name
    kind, arg = rewards(season_key)[level]
    won = []
    if kind in ("spin", "vote_spin", "item"):
        if kind == "spin":
            from pokebot.cmds.daily import daily_spin
            won = [daily_spin(rng) for _ in range(arg)]
        elif kind == "vote_spin":
            from pokebot.cmds.vote import spin
            won = [spin(rng) for _ in range(arg)]
        else:
            won = [arg]
        with db() as conn:
            for slug in won:
                add_item(conn, user_id, slug, 1)
        # only a spin is a roulette: a fixed reward (Quintetos...) is just said, no wheel to spin
        return [f"Level {level}: " + ", ".join(f"**{item_name(s)}**" for s in won) + "!"], won if kind != "item" else []
    if kind == "aura":
        with db() as conn:
            conn.execute("INSERT OR IGNORE INTO cosmetics (user_id, key) VALUES (?, ?)", (user_id, f"aura:{arg}"))
        return [f"Level {level}: **{AURAS[arg]}**! Put it on a Pokemon from its page."], []
    if kind == "title":
        from pokebot.titles import give
        with db() as conn:
            give(conn, user_id, arg, show=False)
        return [f"Level {level}: the title **{TITLES[arg]['name']}**! Choose it in your Profile."], []
    spec = PASS_POKEMON[arg]
    from pokebot.custom.tools import give_pokemon
    poke, slot, box = await give_pokemon(user_id, spec["species"], level=spec["level"], moves=spec["moves"],
                                         ability=spec["ability"], ivs=dict(PERFECT_IVS), met="pass")
    with db() as conn:                       # perfect and bound: a 🎁 reward (never bred, traded, sold or released)
        conn.execute("UPDATE pokedex SET extra_moves = ?, skin = ?, no_breed = 1 WHERE user_id = ? AND id = ?",
                     (json.dumps(spec.get("extra_moves") or []) if spec.get("extra_moves") else None, spec.get("skin"),
                      user_id, poke["db_id"]))
        if spec.get("skin"):
            conn.execute("INSERT OR IGNORE INTO cosmetics (user_id, key) VALUES (?, ?)", (user_id, f"skin:{spec['skin']}"))
    where = "your party" if slot else "your box"
    return [f"Level {level}: **{spec['label']}** joined {where}!"], []


# ---- cosmetics ------------------------------------------------------------------------------------------------------
def owned_cosmetics(user_id):
    with db() as conn:
        return {r["key"] for r in conn.execute("SELECT key FROM cosmetics WHERE user_id = ?", (user_id,))}


def set_aura(user_id, pokemon_id, aura):
    """Puts an owned aura on one of the trainer's Pokemon (None takes it off). Returns an error text or None."""
    if aura is not None and f"aura:{aura}" not in owned_cosmetics(user_id):
        return "You don't have that aura."
    with db() as conn:
        n = conn.execute("UPDATE pokedex SET aura = ? WHERE user_id = ? AND id = ?", (aura, user_id, pokemon_id)).rowcount
    return None if n else "That Pokemon isn't yours."


# ---- what the Pass tab shows ----------------------------------------------------------------------------------------
def status(user_id, now=None):
    now = time.time() if now is None else now
    season = season_at(now)
    if not season:
        nxt = next_season(now)
        return {"active": False, "next": {"name": nxt["name"], "start": _opens(nxt)} if nxt else None}
    from pokebot.missions import next_day, next_draw
    xp, claimed = progress(user_id, season["key"])
    daily, weekly = missions(user_id, now)
    mission = lambda r, x: {"text": mission_text(r), "kind": r["kind"], "arg": r["arg"], "goal": r["goal"],
                            "progress": r["progress"], "done": bool(r["done"]), "xp": x}
    return {"active": True, "season": {"key": season["key"], "name": season["name"], "end": season["end"],
                                       "preview_until": season["start"] if now < season["start"] else None},
            "xp": xp, "level": level_of(xp), "level_xp": LEVEL_XP, "levels": LEVELS,
            "daily": [mission(r, DAILY_XP) for r in daily], "weekly": [mission(r, WEEKLY_XP) for r in weekly],
            "daily_ends": next_day(now), "weekly_ends": next_draw(now),
            "rewards": [{"level": lv, "kind": rewards(season["key"])[lv][0], "arg": rewards(season["key"])[lv][1],
                         "text": reward_text(lv, season["key"]),
                         "claimed": lv in claimed, "ready": level_of(xp) >= lv and lv not in claimed}
                        for lv in range(1, LEVELS + 1)]}
