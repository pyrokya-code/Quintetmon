"""Kanto gym leaders: badges, daily rematches with legendary teams, and what badges do for wild encounters.

    first fight   six of the leader's own Pokemon from the games, at the leader's level (BADGE_LEVELS: Brock 30 up to
                  Giovanni 72); the challenger's Pokemon fight at that level at most. Unlimited tries, in any order.
                  Winning gives the badge and FIRST_WIN_COINS (no item: only rematches drop one, loot.py).
    rematch       once a badge is won: the leader's legendary team at level 100, one try per REMATCH_COOLDOWN (spent when
                  the battle starts). Winning gives REMATCH_COINS and an item drop.
    badges        each badge raises the highest level wild Pokemon can have (wild_ceiling: 60 -> 92 with all 8; the
                  Elite Four will take it to 100) and moves encounter odds from common towards rare (rarity_weights).

Teams are pasted in Showdown's format (pokepast.es), like bosses.py. A leader whose team is still empty shows as
"coming soon" and can't be fought.
"""

from __future__ import annotations

import time

from pokebot.api import normalize_name
from pokebot.bosses import build_showdown_team
from pokebot.config import RARITY_WEIGHTS, WILD_MAX_LEVEL
from pokebot.database import db
from pokebot.gym_teams import TEAMS

GYM_LEVEL = 100                             # rematches
BADGE_LEVELS = {"brock": 30, "misty": 36, "lt-surge": 42, "erika": 48, "koga": 54, "sabrina": 60, "blaine": 66,
                "giovanni": 72}
FIRST_WIN_COINS = 10_000
REMATCH_COINS = 20_000
REMATCH_COOLDOWN = 24 * 3600
CEILING_PER_BADGE = 4                       # 60 + 8 x 4 = 92; the Elite Four will add the rest up to 100

# per badge, encounter weight moved from common Pokemon to rarer ones (sums to 0)
RARITY_SHIFT = {"common": -2.0, "uncommon": 0.2, "rare": 1.0, "very_rare": 0.75, "legendary": 0.05}

GYMS = {
    "brock": {"name": "Brock", "city": "Pewter City", "type": "Rock", "badge": "Boulder Badge", "team": "", "rematch_team": ""},
    "misty": {"name": "Misty", "city": "Cerulean City", "type": "Water", "badge": "Cascade Badge", "team": "",
              "rematch_team": ""},
    "lt-surge": {"name": "Lt. Surge", "city": "Vermilion City", "type": "Electric", "badge": "Thunder Badge", "team": "",
                 "rematch_team": ""},
    "erika": {"name": "Erika", "city": "Celadon City", "type": "Grass", "badge": "Rainbow Badge", "team": "",
              "rematch_team": ""},
    "koga": {"name": "Koga", "city": "Fuchsia City", "type": "Poison", "badge": "Soul Badge", "team": "", "rematch_team": ""},
    "sabrina": {"name": "Sabrina", "city": "Saffron City", "type": "Psychic", "badge": "Marsh Badge", "team": "",
                "rematch_team": ""},
    "blaine": {"name": "Blaine", "city": "Cinnabar Island", "type": "Fire", "badge": "Volcano Badge", "team": "",
               "rematch_team": ""},
    "giovanni": {"name": "Giovanni", "city": "Viridian City", "type": "Ground", "badge": "Earth Badge", "team": "",
                 "rematch_team": ""},
}
for _key, _teams in TEAMS.items():                  # the pasted teams (gym_teams.py)
    GYMS[_key]["team"], GYMS[_key]["rematch_team"] = _teams["team"], _teams["rematch"]
del _key, _teams

ALIASES = {"surge": "lt-surge", "ltsurge": "lt-surge", "lt-surge": "lt-surge", "teniente-surge": "lt-surge"}


def find_gym(text):
    """A gym key from what the player typed: the leader's name, the city, the type or the badge (English or Spanish
    type names are both fine: "roca", "rock")."""
    key = normalize_name(text or "")
    if not key:
        return None
    key = ALIASES.get(key, key)
    if key in GYMS:
        return key
    for k, g in GYMS.items():
        names = {normalize_name(g["name"]), normalize_name(g["city"]), normalize_name(g["type"]), normalize_name(g["badge"]),
                 normalize_name(g["badge"].replace(" Badge", "")), normalize_name(SPANISH_TYPES.get(g["type"], ""))}
        if key in names:
            return k
    return None


SPANISH_TYPES = {"Rock": "roca", "Water": "agua", "Electric": "electrico", "Grass": "planta", "Poison": "veneno",
                 "Psychic": "psiquico", "Fire": "fuego", "Ground": "tierra"}


def ready(key, rematch=False):
    return bool(GYMS[key]["rematch_team" if rematch else "team"].strip())


def gym_level(key, rematch=False):
    """The level of the battle: the leader's team is at it, and the challenger's Pokemon at most at it."""
    return GYM_LEVEL if rematch else BADGE_LEVELS[key]


def cap_party(party, level):
    """The challenger's Pokemon above `level` fight at `level` (stats recomputed, healed; nothing is saved, and the real
    level is kept in true_level like !set does)."""
    from pokebot.engine.stats import apply_stats
    for poke in party:
        if poke and poke["level"] > level:
            poke.setdefault("true_level", poke["level"])
            poke["level"] = level
            apply_stats(poke, heal_to_full=True)
    return party


async def build_gym_team(key, rematch=False):
    return await build_showdown_team(GYMS[key]["rematch_team" if rematch else "team"], gym_level(key, rematch))


# ---------------------------------------------------------------------------------------------- badges
def badges_of(user_id):
    with db() as conn:
        return {r["gym_key"] for r in conn.execute("SELECT gym_key FROM gym_badges WHERE user_id = ?", (user_id,))}


def badge_count(user_id):
    return len(badges_of(user_id) & set(GYMS))


def give_badge(user_id, key):
    """True when the badge is new."""
    with db() as conn:
        cur = conn.execute("INSERT OR IGNORE INTO gym_badges (user_id, gym_key, earned_at) VALUES (?, ?, ?)",
                           (user_id, key, int(time.time())))
    return cur.rowcount == 1


# ---------------------------------------------------------------------------------------------- daily rematches
def rematch_ready_at(user_id, key):
    """When this rematch can be fought again (0 = now)."""
    with db() as conn:
        row = conn.execute("SELECT last_at FROM gym_rematches WHERE user_id = ? AND gym_key = ?", (user_id, key)).fetchone()
    return (row["last_at"] + REMATCH_COOLDOWN) if row else 0


def rematches_of(user_id, now=None):
    """{gym key: when its rematch is ready again (0 = now)} for every badge this trainer won."""
    now = int(now if now is not None else time.time())
    won = badges_of(user_id)
    with db() as conn:
        last = {r["gym_key"]: r["last_at"] for r in
                conn.execute("SELECT gym_key, last_at FROM gym_rematches WHERE user_id = ?", (user_id,))}
    out = {}
    for key in GYMS:
        if key in won:
            at = last[key] + REMATCH_COOLDOWN if key in last else 0
            out[key] = at if at > now else 0
    return out


def claim_rematch(user_id, key, now=None):
    """Spends today's rematch. Returns the previous timestamp (to give it back) or False when it isn't available."""
    now = int(now if now is not None else time.time())
    with db() as conn:
        row = conn.execute("SELECT last_at FROM gym_rematches WHERE user_id = ? AND gym_key = ?", (user_id, key)).fetchone()
        if row and row["last_at"] + REMATCH_COOLDOWN > now:
            return False
        conn.execute("INSERT OR REPLACE INTO gym_rematches (user_id, gym_key, last_at) VALUES (?, ?, ?)", (user_id, key, now))
    return row["last_at"] if row else 0


def give_rematch_back(user_id, key, previous):
    with db() as conn:
        if previous:                     # (alerted: they already know it's ready, they just tried it)
            conn.execute("UPDATE gym_rematches SET last_at = ?, alerted = 1 WHERE user_id = ? AND gym_key = ?",
                         (previous, user_id, key))
        else:
            conn.execute("DELETE FROM gym_rematches WHERE user_id = ? AND gym_key = ?", (user_id, key))


def rematch_rewards(key):
    """The coins for beating a leader's rematch (the item is a drop, loot.py)."""
    return REMATCH_COINS


# ---------------------------------------------------------------------------------------------- what badges do
def wild_ceiling(badges):
    """The highest level a common wild Pokemon can have for a trainer with this many badges."""
    return min(100, WILD_MAX_LEVEL + CEILING_PER_BADGE * badges)


def rarity_weights(badges):
    return {tier: max(0.0, w + RARITY_SHIFT.get(tier, 0) * badges) for tier, w in RARITY_WEIGHTS.items()}
