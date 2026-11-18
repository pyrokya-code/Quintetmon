"""Environment, logging and the plain constants of the game world (levels, legendary ids, starters, routes)."""

from __future__ import annotations

import logging
import os

try:                                    # read a local .env file (DISCORD_TOKEN, POKEMON_DB ...) before anything below
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:                     # python-dotenv is optional: plain environment variables work too
    pass

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


LOGGER = logging.getLogger("pokebot")


TOKEN = os.getenv("DISCORD_TOKEN")


# `!commands` need Discord's privileged Message Content intent (Developer Portal -> Bot). Past 100 servers Discord has to
# approve it; if it doesn't, set MESSAGE_CONTENT_INTENT=0: slash commands and `@Bot command` keep working.
MESSAGE_CONTENT_INTENT = os.getenv("MESSAGE_CONTENT_INTENT", "1") != "0"
SLASH_SYNC = os.getenv("SLASH_SYNC", "0") == "1"      # 1 = re-send the slash commands to Discord at every start


# The bot's developers: the only Discord users who can use the dev commands (!give, !backup) and who get the daily
# database backup by DM. Fixed here on purpose: no environment variable can add anyone.
DEV_IDS = frozenset({348211542979903499})


DB_NAME = os.getenv("POKEMON_DB", "pokemon_bot.db")


# top.gg token (top.gg -> your bot -> Edit -> Webhooks -> Token) for !vote. Keep it in .env, never in the code.
TOPGG_TOKEN = os.getenv("TOPGG_TOKEN", "").strip()

# The bot's web server (web.py) and Cloudflare Tunnel (tunnel.py), for the coming Discord Activity. The tunnel token comes
# from the Cloudflare dashboard (Zero Trust -> Networks -> Tunnels): keep it in .env, never in the code or in chat.
WEB_HOST = os.getenv("WEB_HOST", "127.0.0.1")
WEB_PORT = int(os.getenv("WEB_PORT", "8080"))
CLOUDFLARE_TUNNEL_TOKEN = os.getenv("CLOUDFLARE_TUNNEL_TOKEN", "").strip()


# Daily database backup sent by DM to the developers (see backup.py): hour in UTC
BACKUP_HOUR_UTC = int(os.getenv("BACKUP_HOUR_UTC", "6"))


API = "https://pokeapi.co/api/v2"


MAX_LEVEL = 100


WILD_MIN_LEVEL = 2


NON_LEVEL_MIN_SPAWN = WILD_MIN_LEVEL   # lowest level a stone / trade / friendship / "other" evolution can spawn at (raise to e.g. 15
                                       # if you do not want a level 2 Raichu or Gholdengo)


SPRITE_CACHE_SIZE = int(os.getenv("SPRITE_CACHE_SIZE", "256"))    # downloaded sprites kept in memory (least used go first)
FRAME_CACHE_SIZE = int(os.getenv("FRAME_CACHE_SIZE", "64"))        # resized sprite frame sets kept for battle images


WILD_MAX_LEVEL = 60          # normal wild Pokemon never exceed this level


WILD_LEVEL_MARGIN = 10        # common wild Pokemon are never more than this many levels above the party's average level


LEGENDARY_LEVEL = 70         # legendary / mythical Pokemon are always this level


MAX_POKEDEX_ID = 1025


SHINY_ODDS = 4096            # 1 in 4096, like the main games


ALL_LEGENDARY_MYTHICAL_IDS = [ # Legendary Pokémon
    144, 145, 146, 150,
    243, 244, 245, 249, 250,
    377, 378, 379, 380, 381, 382, 383, 384,
    480, 481, 482, 483, 484, 485, 486, 487, 488,
    638, 639, 640, 641, 642, 643, 644, 645, 646,
    716, 717, 718,
    772, 773, 785, 786, 787, 788, 789, 790, 791, 792, 800,
    888, 889, 890, 891, 892, 894, 895, 896, 897, 898, 905,
    1001, 1002, 1003, 1004, 1007, 1008,
    1014, 1015, 1016, 1017, 1024,

    # Mythical Pokémon
    151, 251, 385, 386,
    489, 490, 491, 492, 493,
    494, 647, 648, 649,
    719, 720, 721,
    801, 802, 807, 808, 809,
    893, 1025,

    # Paradox Pokémon
    984, 985, 986, 987, 988, 989,
    990, 991, 992, 993, 994, 995,
    1005, 1006, 1009, 1010,
    1020, 1021, 1022, 1023,

    # Ultra Beasts
    793, 794, 795, 796, 797, 798, 799,
    803, 804, 805, 806
]


ALL_LEGENDARY_MYTHICAL_SET = set(ALL_LEGENDARY_MYTHICAL_IDS)


# The only Pokemon that can be chosen with !starter: the Grass / Fire / Water starters of every main-series generation.
STARTERS_BY_GEN = [
    ("Gen 1 (Kanto)", ["bulbasaur", "charmander", "squirtle"]),
    ("Gen 2 (Johto)", ["chikorita", "cyndaquil", "totodile"]),
    ("Gen 3 (Hoenn)", ["treecko", "torchic", "mudkip"]),
    ("Gen 4 (Sinnoh)", ["turtwig", "chimchar", "piplup"]),
    ("Gen 5 (Unova)", ["snivy", "tepig", "oshawott"]),
    ("Gen 6 (Kalos)", ["chespin", "fennekin", "froakie"]),
    ("Gen 7 (Alola)", ["rowlet", "litten", "popplio"]),
    ("Gen 8 (Galar)", ["grookey", "scorbunny", "sobble"]),
    ("Gen 9 (Paldea)", ["sprigatito", "fuecoco", "quaxly"]),
]


STARTER_SET = {name for _, names in STARTERS_BY_GEN for name in names}


# ---- Wild encounters ------------------------------------------------------------------------------------
# Every species belongs to a hidden rarity tier (never shown to players). An encounter first rolls a tier using
# RARITY_WEIGHTS, then picks a species of that tier from the route's pool. Weights are relative (they do not need
# to add up to 100). Legendary / mythical / Ultra Beast / Paradox Pokemon form their own tier.
RARITY_ORDER = ("common", "uncommon", "rare", "very_rare", "legendary")


# Capture-rate tiers are very uneven: about 39% of all species are "very_rare" (capture rate under 50: nearly every fully
# evolved Pokemon, pseudo-legendaries...), yet they used to get only 4.5% of the encounters. These weights keep the
# commons the most frequent while letting the strong, fully evolved species show up regularly.
RARITY_WEIGHTS = {"common": 40.0, "uncommon": 27.0, "rare": 20.0, "very_rare": 12.5, "legendary": 0.5}


# capture-rate thresholds for the non-legendary tiers (rate >= threshold -> tier), checked from the top
RARITY_CAPTURE_RATE = (("common", 190), ("uncommon", 100), ("rare", 50), ("very_rare", 0))


RARITY_BATCH, RARITY_ROUNDS = 16, 4      # species inspected per lookup round / max rounds before settling for the closest tier


# Wild level bands are derived from the species' place in its evolution line (a Mudkip is never above level 15
# because it evolves at 16; Swampert starts at 36). These spreads only apply where the line gives no upper bound.
BASE_STAGE_SPREAD = 10       # first stage: from (evolution level - 1 - spread) up to evolution level - 1


FINAL_STAGE_SPREAD = 24      # last stage: from the level it is reached at, up to this many levels higher


SINGLE_STAGE_SPREAD = 20     # species that never evolve: band scales with base stat total


# Routes: key -> display name, description and the types that can show up there (None = anywhere).
# Any plain type name (!explore fire) also works as an ad-hoc route.
DEFAULT_ROUTE = "wild-area"


ROUTES = {
    "wild-area":     {"name": "Wild Area", "desc": "Anything can show up out here.", "types": None},
    "meadow":        {"name": "Verdant Meadow", "desc": "Grass and Bug types.", "types": ["Grass", "Bug"]},
    "plains":        {"name": "Open Plains", "desc": "Normal and Flying types.", "types": ["Normal", "Flying"]},
    "lake":          {"name": "Crystal Lake", "desc": "Water types.", "types": ["Water"]},
    "volcano":       {"name": "Ember Volcano", "desc": "Fire types.", "types": ["Fire"]},
    "power-plant":   {"name": "Abandoned Power Plant", "desc": "Electric types.", "types": ["Electric"]},
    "cave":          {"name": "Deep Cavern", "desc": "Rock and Ground types.", "types": ["Rock", "Ground"]},
    "snowfield":     {"name": "Frozen Snowfield", "desc": "Ice types.", "types": ["Ice"]},
    "dojo":          {"name": "Mountain Dojo", "desc": "Fighting types.", "types": ["Fighting"]},
    "haunted-tower": {"name": "Haunted Tower", "desc": "Ghost and Dark types.", "types": ["Ghost", "Dark"]},
    "swamp":         {"name": "Toxic Swamp", "desc": "Poison types.", "types": ["Poison"]},
    "ruins":         {"name": "Mystic Ruins", "desc": "Psychic and Fairy types.", "types": ["Psychic", "Fairy"]},
    "foundry":       {"name": "Old Foundry", "desc": "Steel types.", "types": ["Steel"]},
    "dragon-den":    {"name": "Dragon's Den", "desc": "Dragon types.", "types": ["Dragon"]},
}


# Only words that name a route holding *exactly* that type (or a theme word) live here. Type names that belong to a route
# with two types ("fairy" / "psychic" -> Mystic Ruins, "ghost" -> Haunted Tower, "grass" -> Verdant Meadow ...) must not
# be aliased: a plain type name opens a single-type trail instead (see wild.find_route), so `!explore fairy` only ever
# holds Fairy types.
ROUTE_ALIASES = {"wild": "wild-area", "any": "wild-area", "random": "wild-area", "forest": "meadow",
                 "sea": "lake", "water": "lake", "fire": "volcano", "electric": "power-plant", "ice": "snowfield",
                 "fighting": "dojo", "poison": "swamp", "steel": "foundry", "dragon": "dragon-den"}
