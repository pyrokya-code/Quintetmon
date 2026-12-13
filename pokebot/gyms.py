"""Gym leaders, one region a battle-pass season (REGION_ORDER: Kanto, then Johto): badges, daily rematches, and what
badges do for wild encounters (only this season's region counts).

    first fight   six of the leader's own Pokemon from the games, at the leader's level (BADGE_LEVELS: Brock 30 up to
                  Giovanni 72); the challenger's Pokemon fight at that level at most. Unlimited tries, in any order.
                  Winning gives the badge and FIRST_WIN_COINS (no item: only rematches drop one, loot.py).
    rematch       once a badge is won: the leader's legendary team at level 100, one try per REMATCH_COOLDOWN (spent when
                  the battle starts). Winning gives REMATCH_COINS and an item drop.
    badges        each badge raises the highest level wild Pokemon can have (wild_ceiling: 60 -> 92 with all 8) and moves
                  encounter odds from common towards rare (rarity_weights).
    Elite Four    Kanto's Lorelei, Bruno, Agatha, Lance and the Champion, Blue (Johto's Will, Koga, Bruno, Karen, Lance): open with all 8 badges and are fought in one run, in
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
from pokebot.gym_teams_johto import TEAMS as JOHTO_TEAMS

GYM_LEVEL = 100                             # rematches
BADGE_LEVELS = {"brock": 30, "misty": 36, "lt-surge": 42, "erika": 48, "koga": 54, "sabrina": 60, "blaine": 66,
                "giovanni": 72, "lorelei": 76, "bruno": 80, "agatha": 84, "lance": 88, "blue": 92,
                "falkner": 30, "bugsy": 36, "whitney": 42, "morty": 48, "chuck": 54, "jasmine": 60, "pryce": 66,
                "clair": 72, "will": 76, "johto-koga": 80, "johto-bruno": 84, "karen": 88, "johto-lance": 92}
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
for _g in GYMS.values():
    _g["region"] = "kanto"
# Johto: the Elite Four's Koga, Bruno and the Champion Lance were Kanto leaders / members too, so their keys carry the
# region (a won badge is kept forever under its key: Kanto's stay as history).
_JOHTO = {
    "falkner": {"name": "Falkner", "city": "Violet City", "type": "Flying", "badge": "Zephyr Badge"},
    "bugsy": {"name": "Bugsy", "city": "Azalea Town", "type": "Bug", "badge": "Hive Badge"},
    "whitney": {"name": "Whitney", "city": "Goldenrod City", "type": "Normal", "badge": "Plain Badge"},
    "morty": {"name": "Morty", "city": "Ecruteak City", "type": "Ghost", "badge": "Fog Badge"},
    "chuck": {"name": "Chuck", "city": "Cianwood City", "type": "Fighting", "badge": "Storm Badge"},
    "jasmine": {"name": "Jasmine", "city": "Olivine City", "type": "Steel", "badge": "Mineral Badge"},
    "pryce": {"name": "Pryce", "city": "Mahogany Town", "type": "Ice", "badge": "Glacier Badge"},
    "clair": {"name": "Clair", "city": "Blackthorn City", "type": "Dragon", "badge": "Rising Badge"},
    "will": {"name": "Will", "city": "Indigo Plateau", "type": "Psychic", "badge": "Elite Four Will", "title": "Elite Four",
             "elite": True},
    "johto-koga": {"name": "Koga", "city": "Indigo Plateau", "type": "Poison", "badge": "Elite Four Koga",
                   "title": "Elite Four", "elite": True},
    "johto-bruno": {"name": "Bruno", "city": "Indigo Plateau", "type": "Fighting", "badge": "Elite Four Bruno",
                    "title": "Elite Four", "elite": True},
    "karen": {"name": "Karen", "city": "Indigo Plateau", "type": "Dark", "badge": "Elite Four Karen", "title": "Elite Four",
              "elite": True},
    "johto-lance": {"name": "Lance", "city": "Indigo Plateau", "type": "Dragon", "badge": "Champion Lance",
                    "title": "Champion", "elite": True},
}
for _key, _g in _JOHTO.items():
    GYMS[_key] = {**_g, "region": "johto", "team": "", "rematch_team": ""}
del _g, _key
for _teams_of in (TEAMS, JOHTO_TEAMS):              # the pasted teams (gym_teams.py, gym_teams_johto.py)
    for _key, _teams in _teams_of.items():
        GYMS[_key]["team"], GYMS[_key]["rematch_team"] = _teams["team"], _teams["rematch"]
del _key, _teams, _teams_of

# Each region's gyms and Elite Four take only that region's Pokemon, on both sides: its Pokedex numbers (their regional
# forms and Mega Evolutions count, being the same species; evolutions and pre-evolutions added later don't). Johto:
# only its own Pokemon (#152-251), and no regional forms (Hisuian Typhlosion...): "regional": False.
REGIONS = {"kanto": {"name": "Kanto", "dex": (1, 151)}, "johto": {"name": "Johto", "dex": (152, 251), "regional": False}}
REGIONAL_FORMS = ("-alola", "-galar", "-hisui", "-paldea")
# One region a battle-pass season, in the games' order: the gyms and the Elite Four open are those of the region of the
# latest season that has started (battlepass.SEASONS, by "start": Argentina = Kanto, Holidays = Johto...). With no
# region left for a new season, the last one stays. A new region resets what badges do (wild levels, rarer finds:
# progress), since it only counts that region's badges; the badges won stay (badges_of), shown as history.
REGION_ORDER = ("kanto", "johto")

def current_region(now=None):
    """This season's region (REGION_ORDER): the one of the latest battle-pass season that has started."""
    from pokebot.battlepass import SEASONS
    now = time.time() if now is None else now
    started = [i for i, season in enumerate(sorted(SEASONS, key=lambda x: x["start"])) if season["start"] <= now]
    return REGION_ORDER[min(started[-1] if started else 0, len(REGION_ORDER) - 1)]


def region_of(key):
    return GYMS[key]["region"]


def gym_keys(region=None):
    """A region's 8 gyms (their badges), this season's by default."""
    region = region or current_region()
    return [k for k, g in GYMS.items() if g["region"] == region and not g.get("elite")]


def elite_keys(region=None):
    """A region's Elite Four and Champion, in the order they're fought (this season's by default)."""
    region = region or current_region()
    return [k for k, g in GYMS.items() if g["region"] == region and g.get("elite")]


def open_keys(region=None):
    """Every leader that can be challenged this season: the region's gyms, then its Elite Four."""
    return gym_keys(region) + elite_keys(region)


def is_open(key, now=None):
    return region_of(key) == current_region(now)


def past_regions(now=None):
    """The regions that were open before this season's, in order."""
    cur = REGION_ORDER.index(current_region(now))
    return list(REGION_ORDER[:cur])


ALIASES = {"surge": "lt-surge", "ltsurge": "lt-surge", "lt-surge": "lt-surge", "teniente-surge": "lt-surge"}


def find_gym(text):
    """A gym key from what the player typed: the leader's name, the city, the type or the badge (English or Spanish
    type names are both fine: "roca", "rock")."""
    key = normalize_name(text or "")
    if not key:
        return None
    key = ALIASES.get(key, key)
    region = current_region()
    if f"{region}-{key}" in GYMS:                              # "koga" in a Johto season: its Elite Four's Koga
        return f"{region}-{key}"
    if key in GYMS:
        return key
    for k, g in sorted(GYMS.items(), key=lambda kg: kg[1]["region"] != region):     # this season's first
        names = {normalize_name(g["name"]), normalize_name(g["city"]), normalize_name(g["type"]), normalize_name(g["badge"]),
                 normalize_name(g["badge"].replace(" Badge", "")), normalize_name(SPANISH_TYPES.get(g["type"], ""))}
        if key in names:
            return k
    return None


SPANISH_TYPES = {"Rock": "roca", "Water": "agua", "Electric": "electrico", "Grass": "planta", "Poison": "veneno",
                 "Psychic": "psiquico", "Fire": "fuego", "Ground": "tierra", "Ice": "hielo", "Fighting": "lucha",
                 "Ghost": "fantasma", "Dragon": "dragon", "Flying": "volador", "Bug": "bicho", "Normal": "normal",
                 "Steel": "acero", "Dark": "siniestro"}


def title_of(key):
    """"Gym Leader", "Elite Four" or "Champion"."""
    return GYMS[key].get("title", "Gym Leader")


def is_rematch(key, won):
    """Whether challenging this leader now is its rematch: its badge won; for the Elite Four and the Champion, only once
    the Champion fell (each member pays as it falls, so a lost first run leaves some won: retrying them is the run)."""
    if key not in won:
        return False
    return elite_done(won, region_of(key)) if GYMS[key].get("elite") else True


def locked_reason(user_id, key, won=None):
    """Why this trainer can't challenge it yet (None = they can): another season's region is closed, the Elite Four
    needs the 8 badges, and each member the one before."""
    if not is_open(key):
        return f"{REGIONS[region_of(key)]['name']}'s gyms are closed this season."
    if not GYMS[key].get("elite"):
        return None
    won = badges_of(user_id) if won is None else won
    if is_rematch(key, won):                                   # the rematches are separate battles, any order
        return None
    region = region_of(key)
    if not set(gym_keys(region)) <= won:
        return f"The Elite Four needs all 8 {REGIONS[region]['name']} badges."
    from pokebot.elite import next_key
    nxt = next_key(user_id)
    if key != nxt:
        if nxt == elite_keys(region)[0]:
            return f"The Elite Four is fought in one go: start with {GYMS[nxt]['name']}."
        return f"Your Elite Four run goes on with {title_of(nxt)} {GYMS[nxt]['name']}."
    return None


def from_region(pokemon_id, region, name=None):
    lo, hi = REGIONS[region]["dex"]
    if name and not REGIONS[region].get("regional", True) and any(f in name.lower() for f in REGIONAL_FORMS):
        return False
    return lo <= int(pokemon_id or 0) <= hi


def region_block(user_id, key):
    """Why this trainer's party can't challenge this gym (Pokemon from another region in it), or None."""
    region = GYMS[key].get("region", "kanto")
    with db() as conn:
        rows = conn.execute("SELECT pokemon_id, pokemon_name, nickname FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6 "
                            "ORDER BY slot", (user_id,)).fetchall()
    outsiders = [r["nickname"] or r["pokemon_name"].replace("-", " ").title() for r in rows if not from_region(r["pokemon_id"], region, r["pokemon_name"])]
    if not outsiders:
        return None
    lo, hi = REGIONS[region]["dex"]
    return (f"Only {REGIONS[region]['name']} Pokemon (Pokedex #{lo}-{hi} and their forms) can fight here. "
            f"Not from {REGIONS[region]['name']}: {', '.join(outsiders)}.")


def elite_done(won, region=None):
    """A region's Champion beaten (and so its whole Elite Four); this season's region by default."""
    return set(elite_keys(region)) <= set(won)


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


def badge_count(user_id, region=None):
    """A region's 8 gym badges only, this season's by default (the Elite Four wins are counted by elite_done)."""
    return len(badges_of(user_id) & set(gym_keys(region)))


def history(user_id, won=None, now=None):
    """The badges kept from past seasons' regions: [{region, name, badges, total, champion}], those with any won."""
    won = badges_of(user_id) if won is None else won
    out = []
    for region in past_regions(now):
        n = len(won & set(gym_keys(region)))
        champion = elite_done(won, region)
        if n or champion:
            out.append({"region": region, "name": REGIONS[region]["name"], "badges": n, "total": len(gym_keys(region)),
                        "champion": champion})
    return out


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
    for key in open_keys():                                   # this season's region only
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
    """(badges, elite) for the wild encounters: this season's region's gym badges and whether its Champion is beaten
    (a new region starts them over)."""
    won = badges_of(user_id)
    return len(won & set(gym_keys())), elite_done(won)
