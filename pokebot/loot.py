"""Item drops: every item has a rarity, and battles roll for one. There is no shop: items come from playing (wild
battles and exploring, gyms, the world boss) and from other players (the market, market.py).

  common -> uncommon -> rare -> epic -> legendary

Poke, Great, Ultra and Quick Balls drop as a pack of 5-10 (a Master Ball alone).
Wild battles and exploring drop an item a third of the time (33%), slightly better the rarer the beaten Pokemon
(SPECIES_BOOST) (an epic one in 50 drops, a legendary one in 100). Each
source rolls a rarity from its own table, then an item of that rarity. Exploring a type's trail and a gym leader favour items of their type (half the time, when that rarity has any). Bad luck is capped: 15 rolls in a row without a
rare or better make the next one rare, 40 without an epic or better make it epic (counted per trainer, all sources).
"""

from __future__ import annotations

import random

from pokebot.battle_items import TERRAIN_SEEDS, TYPE_BOOST_ITEMS, TYPE_RESIST_BERRIES
from pokebot.database import db
from pokebot.gamedata import PLATES
from pokebot.items import ITEMS, add_item, item_name

RARITIES = ("common", "uncommon", "rare", "epic", "legendary")
RARITY_NAMES = {"common": "Common", "uncommon": "Uncommon", "rare": "Rare", "epic": "Epic", "legendary": "Legendary"}
RARITY_COLORS = {"common": "#b8bec9", "uncommon": "#4fc46a", "rare": "#4f8ff0", "epic": "#a35ce6", "legendary": "#f0b429"}

TYPES = ("Normal", "Fire", "Water", "Electric", "Grass", "Ice", "Fighting", "Poison", "Ground", "Flying", "Psychic", "Bug",
         "Rock", "Ghost", "Dragon", "Dark", "Steel", "Fairy")
TYPE_Z = {t: f"{z}-z" for t, z in zip(TYPES, (
    "normalium", "firium", "waterium", "electrium", "grassium", "icium", "fightinium", "poisonium", "groundium",
    "flyinium", "psychium", "buginium", "rockium", "ghostium", "dragonium", "darkinium", "steelium", "fairium"))}

# Mega Stones by the Smogon tier (Gen 7) of the Mega Evolution: Ubers legendary, OU epic, UU / UUBL rare, below uncommon
MEGA_UNCOMMON = ("blastoisinite", "slowbronite", "ampharosite", "sceptilite", "houndoominite", "cameruptite",
                 "banettite", "absolite", "glalitite", "abomasite", "audinite")
MEGA_RARE = ("venusaurite", "beedrillite", "pidgeotite", "steelixite", "pinsirite", "aerodactylite", "heracronite",
             "gardevoirite", "galladite", "aggronite", "manectite", "sharpedonite", "altarianite", "latiosite")
MEGA_EPIC = ("charizardite-x", "charizardite-y", "alakazite", "scizorite", "gyaradosite", "tyranitarite", "swampertite",
             "sablenite", "mawilite", "medichamite", "latiasite", "lopunnite", "garchompite", "diancite")
MEGA_LEGENDARY = ("gengarite", "kangaskhanite", "mewtwonite-x", "mewtwonite-y", "blazikenite", "salamencite",
                  "metagrossite", "lucarionite")

MINTS = tuple(s for s, m in ITEMS.items() if s.endswith("-mint") and m["category"] == "training")
TERA_SHARDS = tuple(s for s, m in ITEMS.items() if s.endswith("-tera-shard"))
EXCLUSIVE_Z = tuple(s for s, m in ITEMS.items() if m["category"] == "z" and s not in TYPE_Z.values())
TOP_COMPETITIVE = ("leftovers", "life-orb", "choice-band", "choice-specs", "choice-scarf", "heavy-duty-boots",
                   "focus-sash", "assault-vest", "rocky-helmet")

POOLS = {
    "common": ("poke-ball", "great-ball", "oran-berry", "sitrus-berry", "lum-berry", *TYPE_RESIST_BERRIES, *TERRAIN_SEEDS,
               "mental-herb", "power-herb", "white-herb", "eject-button", "red-card", "air-balloon"),
    "uncommon": ("ultra-ball", "quick-ball", *TERA_SHARDS, *MINTS, *TYPE_BOOST_ITEMS, *MEGA_UNCOMMON),
    "rare": ("damp-rock", "heat-rock", "icy-rock", "smooth-rock", "light-clay", "terrain-extender",
             "black-sludge", "eviolite", "safety-goggles", "expert-belt", "weakness-policy", "booster-energy",
             *TYPE_Z.values(), *EXCLUSIVE_Z, *PLATES, "silver-bottle-cap", *MEGA_RARE),
    "epic": (*TOP_COMPETITIVE, *MEGA_EPIC, "wellspring-mask", "hearthflame-mask", "cornerstone-mask", "rusted-shield",
             "ability-capsule"),
    "legendary": ("master-ball", "ability-patch", "gold-bottle-cap", "red-orb", "blue-orb", "adamant-orb",
                  "lustrous-orb", "griseous-orb", "rusted-sword", *MEGA_LEGENDARY),
}
RARITY = {slug: tier for tier, slugs in POOLS.items() for slug in slugs}


def rarity_of(slug):
    return RARITY.get(slug)


def item_types():
    """slug -> the type it belongs to (type boosters, resist berries, Tera Shards, type Z-Crystals, plates)."""
    out = {**TYPE_BOOST_ITEMS, **TYPE_RESIST_BERRIES, **PLATES}
    out.update({f"{t.lower()}-tera-shard": t for t in TYPES})
    out.update({z: t for t, z in TYPE_Z.items()})
    return out


ITEM_TYPES = item_types()

# where items drop: (chance of a roll, {rarity: weight in %})
SOURCES = {
    "wild": (0.33, {"common": 72, "uncommon": 22, "rare": 3, "epic": 2, "legendary": 1}),
    "gym": (1.0, {"uncommon": 40, "rare": 35, "epic": 18, "legendary": 7}),           # rematches only
    "boss": (1.0, {"epic": 80, "legendary": 20}),
    "daily": (1.0, {"uncommon": 70, "rare": 30}),                                      # all daily missions done
    "weekly": (1.0, {"epic": 50, "legendary": 50}),                                    # the weekly mission: 3 rolls
    "streak_3": (1.0, {"uncommon": 30, "rare": 60, "epic": 10}),                       # daily streak, day 3 of 7
    "streak_5": (1.0, {"rare": 100}),                                                  # day 5: a rare for sure
    "streak_7": (1.0, {"epic": 100}),                                                  # day 7: an epic for sure
    # raids: one item per cleared floor for every trainer, by the floor Pokemon's rarity
    "raid_common": (1.0, {"common": 100}),
    "raid_uncommon": (1.0, {"common": 60, "uncommon": 40}),
    "raid_rare": (1.0, {"uncommon": 50, "rare": 50}),
    "raid_very_rare": (1.0, {"rare": 45, "epic": 55}),
    "raid_legendary": (1.0, {"epic": 40, "legendary": 60}),
}
# a wild Pokemon's own (hidden) rarity nudges the drop: its rare / epic / legendary weights x this, out of "common"
SPECIES_BOOST = {"common": 1.0, "uncommon": 1.15, "rare": 1.3, "very_rare": 1.5, "legendary": 2.0}
PITY_RARE, PITY_EPIC = 15, 40          # rolls in a row without a rare+ / an epic+ before one is guaranteed
THEMED_SHARE = 0.5                     # how often a themed roll (a type's trail, a gym) picks an item of that type
BALL_PACKS = {"poke-ball": 20, "great-ball": 20, "ultra-ball": 10, "quick-ball": 20}   # balls drop as packs (the Master Ball alone)


def _pity(conn, user_id):
    row = conn.execute("SELECT since_rare, since_epic FROM loot_pity WHERE user_id = ?", (user_id,)).fetchone()
    return (row["since_rare"], row["since_epic"]) if row else (0, 0)


def pick_rarity(weights, since_rare=0, since_epic=0, rng=random):
    """A rarity from the source's weights, raised by the bad-luck protection when it is due."""
    tiers = [t for t in RARITIES if weights.get(t)]
    tier = rng.choices(tiers, weights=[weights[t] for t in tiers])[0]
    rank = RARITIES.index(tier)
    if since_epic + 1 >= PITY_EPIC and rank < RARITIES.index("epic"):
        tier = "epic"
    elif since_rare + 1 >= PITY_RARE and rank < RARITIES.index("rare"):
        tier = "rare"
    return tier


def pick_item(tier, theme=None, rng=random):
    pool = list(POOLS[tier])
    themed = [s for s in pool if theme and ITEM_TYPES.get(s) == theme]
    if themed and rng.random() < THEMED_SHARE:
        return rng.choice(themed)
    return rng.choice(pool)


def boosted(weights, species_tier):
    """The weights with the beaten Pokemon's rarity bonus (SPECIES_BOOST): rare+ up, the difference out of common."""
    mult = SPECIES_BOOST.get(species_tier or "common", 1.0)
    if mult == 1.0:
        return weights
    out = dict(weights)
    extra = 0.0
    for tier in ("rare", "epic", "legendary"):
        if tier in out:
            extra += out[tier] * (mult - 1)
            out[tier] = out[tier] * mult
    if "common" in out:
        out["common"] = max(0.0, out["common"] - extra)
    return out


def roll(user_id, source, theme=None, rng=random, species_tier=None):
    """Maybe drops an item for this trainer from `source` ("wild", "gym", "boss"): adds it to the bag and returns
    (slug, rarity, quantity), or None when there was no roll. Balls come in packs (BALL_PACKS). `species_tier`: the
    beaten wild Pokemon's rarity (better items, slightly: SPECIES_BOOST)."""
    chance, weights = SOURCES[source]
    weights = boosted(weights, species_tier)
    if rng.random() >= chance:
        return None
    with db() as conn:
        since_rare, since_epic = _pity(conn, user_id)
        tier = pick_rarity(weights, since_rare, since_epic, rng)
        slug = pick_item(tier, theme, rng)
        rank = RARITIES.index(tier)
        since_rare = 0 if rank >= RARITIES.index("rare") else since_rare + 1
        since_epic = 0 if rank >= RARITIES.index("epic") else since_epic + 1
        conn.execute("INSERT INTO loot_pity (user_id, since_rare, since_epic) VALUES (?, ?, ?) ON CONFLICT(user_id) "
                     "DO UPDATE SET since_rare = excluded.since_rare, since_epic = excluded.since_epic",
                     (user_id, since_rare, since_epic))
        qty = BALL_PACKS.get(slug, 1)
        add_item(conn, user_id, slug, qty)
    return slug, tier, qty


def drop_line(drop):
    """The battle log's line for a drop."""
    slug, tier, qty = (tuple(drop) + (1,))[:3]
    if qty > 1:
        return f"Item found: **{item_name(slug)} x{qty}** ({RARITY_NAMES[tier]})!"
    return f"Item found: **{item_name(slug)}** ({RARITY_NAMES[tier]})!"


def trail_type(route_name):
    """"Fire Trail" -> "Fire" (exploring a type's trail favours its items); None elsewhere."""
    if route_name and route_name.endswith(" Trail"):
        name = route_name[:-len(" Trail")]
        return name if name in TYPES else None
    return None
