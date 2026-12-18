"""Item drops: every item has a rarity, and battles roll for one. There is no shop: items come from playing (wild
battles and exploring, gyms, the world boss) and from other players (the market, market.py).

  common -> uncommon -> rare -> epic -> legendary

Poke and Great Balls drop as a pack of 5, Quick Balls 20, Ultra Balls 10 (a Master Ball alone).
Wild battles and exploring drop an item a third of the time (33%), slightly better the rarer the beaten Pokemon
(SPECIES_BOOST) (an epic one in 50 drops, a legendary one in 100). Each
source rolls a rarity from its own table, then an item of that rarity. Bad luck is capped: 15 rolls in a row without a
rare or better make the next one rare, 40 without an epic or better make it epic (counted per trainer, all sources).
A berry the trainer already has in the bag is less likely to drop (its weight / (1 + how many they have): pick_item).
An item a team only ever needs one of (SINGLE_COPY: Mega Stones, orbs, Z-Crystals, species items, weather rocks...)
that the trainer already has, in the bag or held, is much less likely: its weight x DUP_FACTOR per copy. Any other
item is damped the same way from its 6th copy (TEAM_SIZE: a party can't use more). Balls and Quintetos never are.
"""

from __future__ import annotations

import random

from pokebot.battle_items import TERRAIN_SEEDS, TYPE_BOOST_ITEMS, TYPE_RESIST_BERRIES
from pokebot.database import db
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
                 "banettite", "absolite", "glalitite", "abomasite", "audinite",
                 # Z-A / Mega Dimension, by Pokemon Champions singles (Smogon, Oct 2026): Ubers legendary, OU epic,
                 # UU (4.52%+ there) rare, below uncommon
                 "victreebelite", "meganiumite", "skarmorite", "emboarite", "scolipite", "scraftinite", "eelektrossite",
                 "chandelurite", "chesnaughtite", "pyroarite", "floettite", "malamarite", "hawluchanite", "drampanite",
                 "falinksite", "chimechite", "golurkite", "crabominite", "scovillainite", "meowsticite", "raichunite-x")
MEGA_RARE = ("venusaurite", "beedrillite", "pidgeotite", "steelixite", "pinsirite", "aerodactylite", "heracronite",
             "gardevoirite", "galladite", "aggronite", "manectite", "sharpedonite", "altarianite", "latiosite",
             "feraligite", "delphoxite", "greninjite", "dragalgite", "staraptite")
MEGA_EPIC = ("charizardite-x", "charizardite-y", "alakazite", "scizorite", "gyaradosite", "tyranitarite", "swampertite",
             "sablenite", "mawilite", "medichamite", "latiasite", "lopunnite", "garchompite", "diancite",
             "clefablite", "dragoninite", "froslassite", "excadrite", "barbaracite", "golisopite", "glimmoranite",
             "raichunite-y", "absolite-z", "garchompite-z", "heatranite")
MEGA_LEGENDARY = ("gengarite", "kangaskhanite", "mewtwonite-x", "mewtwonite-y", "blazikenite", "salamencite",
                  "metagrossite", "lucarionite",
                  "starminite", "baxcalibrite", "lucarionite-z")

MINTS = ("quintetos-1",) * 21       # Quintetos where the 21 Mints were (quintetos.py); each Quintetos pack sits one
                                    # tier above where it started (Dec 13): 1 rare, 3 epic, 5 legendary; 12 / 15 no longer drop
EXCLUSIVE_Z = tuple(s for s, m in ITEMS.items() if m["category"] == "z" and s not in TYPE_Z.values())
MORE_COMMON = ('figy-berry', 'wiki-berry', 'mago-berry', 'aguav-berry', 'iapapa-berry', 'cheri-berry', 'chesto-berry', 'pecha-berry', 'rawst-berry', 'aspear-berry', 'persim-berry', 'leppa-berry')
MORE_UNCOMMON = ('quick-claw', 'bright-powder', 'lax-incense', 'shed-shell', 'iron-ball', 'lagging-tail', 'ring-target', 'sticky-barb', 'grip-claw', 'binding-band', 'big-root', 'shell-bell', 'lucky-punch', 'metal-powder', 'quick-powder', 'liechi-berry', 'ganlon-berry', 'salac-berry', 'petaya-berry', 'apicot-berry', 'micle-berry', 'lansat-berry', 'kee-berry', 'maranga-berry', 'jaboca-berry', 'rowap-berry')
MORE_RARE = ('wide-lens', 'zoom-lens', 'scope-lens', 'razor-claw', 'punching-glove', 'throat-spray', 'blunder-policy', 'mirror-herb', 'room-service', 'eject-pack', 'adrenaline-orb', 'protective-pads', 'utility-umbrella', 'ability-shield', 'flame-orb', 'toxic-orb', 'muscle-band', 'wise-glasses', 'focus-band', 'light-ball', 'thick-club', 'leek', 'soul-dew', 'custap-berry', 'starf-berry')
MORE_EPIC = ('loaded-dice', 'covert-cloak', 'clear-amulet')
TOP_COMPETITIVE = ("leftovers", "life-orb", "choice-band", "choice-specs", "choice-scarf", "heavy-duty-boots",
                   "focus-sash", "assault-vest", "rocky-helmet")

POOLS = {
    "common": ("poke-ball", "great-ball", "oran-berry", "sitrus-berry", "lum-berry", *TYPE_RESIST_BERRIES, *TERRAIN_SEEDS,
               "mental-herb", "power-herb", "white-herb", "eject-button", "red-card", "air-balloon", *MORE_COMMON),
    "uncommon": ("ultra-ball", "quick-ball", *TYPE_BOOST_ITEMS, *MEGA_UNCOMMON, *MORE_UNCOMMON),
    "rare": ("damp-rock", "heat-rock", "icy-rock", "smooth-rock", "light-clay", "terrain-extender",
             "black-sludge", "eviolite", "safety-goggles", "expert-belt", "weakness-policy", "booster-energy",
             *TYPE_Z.values(), *EXCLUSIVE_Z, *MINTS, *MEGA_RARE, *MORE_RARE),
    "epic": (*TOP_COMPETITIVE, *MEGA_EPIC, *MORE_EPIC, "wellspring-mask", "hearthflame-mask", "cornerstone-mask", "rusted-shield",
             "quintetos-3", "adamant-orb", "lustrous-orb", "griseous-orb"),
    "legendary": ("master-ball", "quintetos-5", "red-orb", "blue-orb",
                  "rusted-sword", "adamant-crystal", "lustrous-globe", "griseous-core",
                  *MEGA_LEGENDARY),
}
RARITY = {slug: tier for tier, slugs in POOLS.items() for slug in slugs}
# prizes that never drop (the battle pass, the world boss) but still show a rarity color: item_json only
PRIZE_RARITY = {"quintetos-10": "legendary", "quintetos-12": "legendary", "quintetos-15": "legendary"}


def rarity_of(slug):
    return RARITY.get(slug)


# where items drop: (chance of a roll, {rarity: weight in %})
SOURCES = {
    "wild": (0.25, {"common": 75, "uncommon": 22, "rare": 2.3, "epic": 0.6, "legendary": 0.1}),
    "gym": (1.0, {"rare": 60, "epic": 39, "legendary": 1}),                          # rematches only: a rare at least
    "boss": (1.0, {"rare": 50, "epic": 45, "legendary": 5}),
    "daily": (1.0, {"uncommon": 70, "rare": 30}),                                      # all daily missions done
    "weekly": (1.0, {"epic": 85, "legendary": 15}),                                    # the weekly mission: 2 rolls
    "streak_3": (1.0, {"uncommon": 30, "rare": 60, "epic": 10}),                       # daily streak, day 3 of 7
    "streak_5": (1.0, {"rare": 100}),                                                  # day 5: a rare for sure
    "streak_7": (1.0, {"epic": 85, "legendary": 15}),                                  # day 7: an epic (or better) for sure
    # raids: one item per cleared floor for every trainer, by the floor Pokemon's rarity
    "raid_common": (1.0, {"common": 100}),
    "raid_uncommon": (1.0, {"common": 60, "uncommon": 40}),
    "raid_rare": (1.0, {"uncommon": 50, "rare": 50}),
    "raid_very_rare": (1.0, {"rare": 70, "epic": 30}),
    "raid_legendary": (1.0, {"epic": 75, "legendary": 25}),
}
# items a source never drops though its tiers hold them (Dec 16): wild Pokemon give no Quintetos or Master Ball
SOURCE_EXCLUDES = {"wild": lambda slug: slug.startswith("quintetos-") or slug == "master-ball"}


def drops_from(source, slug):
    """Whether this source can drop this item (its tiers aside)."""
    skip = SOURCE_EXCLUDES.get(source)
    return not (skip and skip(slug))


# a wild Pokemon's own (hidden) rarity nudges the drop: its rare / epic / legendary weights x this, out of "common"
SPECIES_BOOST = {"common": 1.0, "uncommon": 1.15, "rare": 1.3, "very_rare": 1.5, "legendary": 2.0}
PITY_RARE, PITY_EPIC = 20, 60          # rolls in a row without a rare+ / an epic+ before one is guaranteed
BALL_PACKS = {"poke-ball": 5, "great-ball": 5, "ultra-ball": 10, "quick-ball": 20}   # balls drop as packs (the Master Ball alone)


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


BALL_WEIGHT = 10                        # inside the common items, the Poke Ball is 10x likelier than any other (~24%)


def _single_copy():
    from pokebot.item_fit import ONLY                   # (late: item_fit loads the species data helpers)
    return frozenset(ONLY) | frozenset(TYPE_Z.values()) | frozenset((
        "damp-rock", "heat-rock", "icy-rock", "smooth-rock", "light-clay", "terrain-extender"))


SINGLE_COPY = _single_copy()     # a team only uses one: Mega Stones, orbs, Z-Crystals, species items, weather rocks...
DUP_FACTOR = 0.15                # each copy the trainer already has multiplies such an item's weight by this


TEAM_SIZE = 6                    # any other held item: a party never uses more than 6, so from the 6th copy on it's damped too


def _consumable(slug):
    """Balls and Quintetos get used up: never damped."""
    return slug.endswith("-ball") or slug.startswith("quintetos-")


def _weight(slug, owned):
    n = owned.get(slug, 0)
    w = BALL_WEIGHT if slug == "poke-ball" else 1
    if not n or _consumable(slug):
        return w
    if slug in SINGLE_COPY:
        return w * DUP_FACTOR ** n
    if slug.endswith("-berry"):
        w = w / (1 + n)
    if n >= TEAM_SIZE:
        w = w * DUP_FACTOR ** (n - TEAM_SIZE + 1)
    return w


def pick_item(tier, rng=random, owned=None, source=None):
    """An item of this rarity. `owned`: {slug: how many the trainer has} (owned_items): a berry they already have is
    less likely (its weight / (1 + that many)), a SINGLE_COPY item much less (x DUP_FACTOR per copy), so repeats
    that do nothing for a team don't keep coming."""
    pool = [s for s in POOLS[tier] if drops_from(source, s)]
    owned = owned or {}
    return rng.choices(pool, weights=[_weight(s, owned) for s in pool])[0]


def owned_items(conn, user_id):
    """{slug: copies} for pick_item: every item in the bag or held by any of the trainer's Pokemon."""
    out = {}
    for r in conn.execute("SELECT item_slug, quantity FROM items WHERE user_id = ? AND quantity > 0", (user_id,)):
        out[r["item_slug"]] = out.get(r["item_slug"], 0) + r["quantity"]
    for r in conn.execute("SELECT held_item FROM pokedex WHERE user_id = ? AND held_item IS NOT NULL", (user_id,)):
        out[r["held_item"]] = out.get(r["held_item"], 0) + 1
    return out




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


PICKUP_CHANCE = 0.35          # a wild drop with one of these anywhere in the party (instead of SOURCES["wild"]'s 25%), once
PICKUP_ABILITIES = frozenset(("pickup", "compound-eyes", "super-luck"))


def roll(user_id, source, rng=random, species_tier=None, chance=None):
    """Maybe drops an item for this trainer from `source` ("wild", "gym", "boss"): adds it to the bag and returns
    (slug, rarity, quantity), or None when there was no roll. Balls come in packs (BALL_PACKS). `species_tier`: the
    beaten wild Pokemon's rarity (better items, slightly: SPECIES_BOOST). `chance`: replaces the source's chance."""
    base, weights = SOURCES[source]
    chance = base if chance is None else chance
    weights = boosted(weights, species_tier)
    if rng.random() >= chance:
        return None
    with db() as conn:
        since_rare, since_epic = _pity(conn, user_id)
        tier = pick_rarity(weights, since_rare, since_epic, rng)
        slug = pick_item(tier, rng, owned_items(conn, user_id), source)      # repeats (berries, one-per-team items): less likely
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
