"""Kanto gym leaders: badges, daily rematches with legendary teams, and what badges do for wild encounters.

    first fight   six of the leader's own Pokemon from the games, at the leader's level (BADGE_LEVELS: Brock 30 up to
                  Giovanni 72); the challenger's Pokemon fight at that level at most. Unlimited tries, in any order.
                  Winning gives the badge and FIRST_WIN_COINS (no item: only rematches drop one, loot.py).
    rematch       once a badge is won: the leader's legendary team at level 100, one try per REMATCH_COOLDOWN (spent when
                  the battle starts). Winning gives REMATCH_COINS and an item drop.
    badges        each badge raises the highest level wild Pokemon can have (wild_ceiling: 60 -> 92 with all 8) and moves
                  encounter odds from common towards rare (rarity_weights).
    Elite Four    Lorelei, Bruno, Agatha, Lance and the Champion, Blue: open with all 8 badges and are fought in one run, in
                  that order, with a short rest in between (elite.py: status, PP, half the HP). Beating the Champion takes the wild level cap to 100
                  and moves the encounter odds ELITE_RARITY_STEPS badges further; after that each member and the Champion is a daily
                  rematch of its own (fresh, in any order).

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
                "giovanni": 72, "lorelei": 76, "bruno": 80, "agatha": 84, "lance": 88, "blue": 92}
FIRST_WIN_COINS = 10_000
REMATCH_COINS = 10_000
REMATCH_COOLDOWN = 24 * 3600
CEILING_PER_BADGE = 4                       # 60 + 8 x 4 = 92; beating the Elite Four takes it to 100
ELITE_RARITY_STEPS = 3                      # the Champion beaten: rarer encounters, like 3 more badges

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
    # the Elite Four and the Champion: "badge" is what the win is shown as
    "lorelei": {"name": "Lorelei", "city": "Indigo Plateau", "type": "Ice", "badge": "Elite Four Lorelei", "title": "Elite Four",
                "elite": True, "team": "", "rematch_team": ""},
    "bruno": {"name": "Bruno", "city": "Indigo Plateau", "type": "Fighting", "badge": "Elite Four Bruno", "title": "Elite Four",
              "elite": True, "team": "", "rematch_team": ""},
    "agatha": {"name": "Agatha", "city": "Indigo Plateau", "type": "Ghost", "badge": "Elite Four Agatha", "title": "Elite Four",
               "elite": True, "team": "", "rematch_team": ""},
    "lance": {"name": "Lance", "city": "Indigo Plateau", "type": "Dragon", "badge": "Elite Four Lance", "title": "Elite Four",
              "elite": True, "team": "", "rematch_team": ""},
    "blue": {"name": "Blue", "city": "Indigo Plateau", "type": "Mixed", "badge": "Champion Blue", "title": "Champion",
             "elite": True, "team": "", "rematch_team": ""},
}
# Each region's gyms and Elite Four take only that region's Pokemon, on both sides: its Pokedex numbers (their regional
# forms and Mega Evolutions count, being the same species; evolutions and pre-evolutions added later don't).
REGIONS = {"kanto": {"name": "Kanto", "dex": (1, 151)}}
for _g in GYMS.values():
    _g.setdefault("region", "kanto")
del _g
GYM_KEYS = [k for k, g in GYMS.items() if not g.get("elite")]          # the 8 gyms (their badges)
ELITE_KEYS = [k for k, g in GYMS.items() if g.get("elite")]            # in the order they're fought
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
                 "Psychic": "psiquico", "Fire": "fuego", "Ground": "tierra", "Ice": "hielo", "Fighting": "lucha",
                 "Ghost": "fantasma", "Dragon": "dragon"}


def title_of(key):
    """"Gym Leader", "Elite Four" or "Champion"."""
    return GYMS[key].get("title", "Gym Leader")


def is_rematch(key, won):
    """Whether challenging this leader now is its rematch: its badge won; for the Elite Four and the Champion, only once
    the Champion fell (each member pays as it falls, so a lost first run leaves some won: retrying them is the run)."""
    if key not in won:
        return False
    return elite_done(won) if GYMS[key].get("elite") else True


def locked_reason(user_id, key, won=None):
    """Why this trainer can't challenge it yet (None = they can): the Elite Four needs the 8 badges, and each member the
    one before."""
    if not GYMS[key].get("elite"):
        return None
    won = badges_of(user_id) if won is None else won
    if is_rematch(key, won):                                   # the rematches are separate battles, any order
        return None
    if not set(GYM_KEYS) <= won:
        return "The Elite Four needs all 8 Kanto badges."
    from pokebot.elite import next_key
    nxt = next_key(user_id)
    if key != nxt:
        if nxt == ELITE_KEYS[0]:
            return "The Elite Four is fought in one go: start with Lorelei."
        return f"Your Elite Four run goes on with {title_of(nxt)} {GYMS[nxt]['name']}."
    return None


def from_region(pokemon_id, region):
    lo, hi = REGIONS[region]["dex"]
    return lo <= int(pokemon_id or 0) <= hi


def region_block(user_id, key):
    """Why this trainer's party can't challenge this gym (Pokemon from another region in it), or None."""
    region = GYMS[key].get("region", "kanto")
    with db() as conn:
        rows = conn.execute("SELECT pokemon_id, pokemon_name, nickname FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6 "
                            "ORDER BY slot", (user_id,)).fetchall()
    outsiders = [r["nickname"] or r["pokemon_name"].replace("-", " ").title() for r in rows if not from_region(r["pokemon_id"], region)]
    if not outsiders:
        return None
    lo, hi = REGIONS[region]["dex"]
    return (f"Only {REGIONS[region]['name']} Pokemon (Pokedex #{lo}-{hi} and their forms) can fight here. "
            f"Not from {REGIONS[region]['name']}: {', '.join(outsiders)}.")


def elite_done(won):
    """The Champion beaten (and so the whole Elite Four)."""
    return set(ELITE_KEYS) <= set(won)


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
    """The 8 gym badges only (the Elite Four wins are counted by elite_done)."""
    return len(badges_of(user_id) & set(GYM_KEYS))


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
    """{gym key: when its rematch is ready again (0 = now)} for every badge this trainer won whose rematch exists."""
    now = int(now if now is not None else time.time())
    won = badges_of(user_id)
    with db() as conn:
        last = {r["gym_key"]: r["last_at"] for r in
                conn.execute("SELECT gym_key, last_at FROM gym_rematches WHERE user_id = ?", (user_id,))}
    out = {}
    for key in GYMS:
        if not is_rematch(key, won):                          # the Elite Four's rematches: once the Champion fell
            continue
        if ready(key, rematch=True):          # (a rematch team still to be pasted: no rematch yet)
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
def wild_ceiling(badges, elite=False):
    """The highest level a common wild Pokemon can have for a trainer with this many badges (100 once the Champion is
    beaten)."""
    return 100 if elite else min(100, WILD_MAX_LEVEL + CEILING_PER_BADGE * badges)


def rarity_weights(badges, elite=False):
    steps = badges + (ELITE_RARITY_STEPS if elite else 0)
    return {tier: max(0.0, w + RARITY_SHIFT.get(tier, 0) * steps) for tier, w in RARITY_WEIGHTS.items()}


def progress(user_id):
    """(badges, elite) for the wild encounters: the gym badges and whether the Champion is beaten."""
    won = badges_of(user_id)
    return len(won & set(GYM_KEYS)), elite_done(won)
