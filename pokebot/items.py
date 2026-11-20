"""Item catalogue, bag helpers, medicine and item-evolution checks."""

from __future__ import annotations

from pokebot.api import normalize_name
from pokebot.database import db
from pokebot.gamedata import (
    ALL_TYPE_NAMES, LEGEND_ORB_PRICE, LEGEND_ORBS, MEGA_STONES, MEGA_STONE_PRICE, NATURES, PLATES, PRIMAL_ORBS, PRIMAL_ORB_PRICE, STAT_LABELS,
)


ITEM_CATEGORIES = {
    "ball": "Poke Balls", "held": "Held Items", "evolution": "Evolution Items", "training": "Training Items",
    "mega": "Mega Stones", "z": "Z-Crystals",
}


CATEGORY_ALIASES = {
    "ball": "ball", "balls": "ball", "pokeball": "ball", "pokeballs": "ball",
    "held": "held", "helditem": "held", "helditems": "held",
    "stone": "evolution", "stones": "evolution",          # evolution stones live in the Evolution Items menu
    "evolution": "evolution", "evo": "evolution", "evoitem": "evolution", "evoitems": "evolution",
    "mega": "mega", "megas": "mega", "megastone": "mega", "megastones": "mega", "orb": "mega", "orbs": "mega",
    "training": "training", "train": "training", "mint": "training", "mints": "training", "capsule": "training",
    "cap": "training", "caps": "training", "bottlecap": "training", "bottlecaps": "training", "iv": "training",
    "patch": "training", "abilitypatch": "training",
    # Spanish
    "bola": "ball", "bolas": "ball",
    "equipables": "held", "equipable": "held", "objeto": "held", "objetos": "held", "objetosequipables": "held",
    "piedra": "evolution", "piedras": "evolution", "evolucion": "evolution", "evoluciones": "evolution",
    "objetosevolutivos": "evolution",
    "entrenamiento": "training", "entrenar": "training", "menta": "training", "mentas": "training",
    "capsula": "training", "tapon": "training", "tapones": "training", "parche": "training",
    "megapiedra": "mega", "megapiedras": "mega", "orbe": "mega", "orbes": "mega",
    "z": "z", "zcrystal": "z", "zcrystals": "z", "crystal": "z", "crystals": "z", "zmove": "z", "zmoves": "z",
    "cristal": "z", "cristales": "z", "cristalz": "z", "cristalesz": "z", "movimientoz": "z",
}


# Balls: "bonus" multiplies the catch-rate formula the same way the games' ball bonus does. The Catch button lets the
# trainer pick the ball. The plain Poke Ball is infinite and free (never consumed, never sold), so it is NOT part of
# ITEMS / the shop; the others are bought in the shop and used up on every throw.
FREE_BALL = "poke-ball"
FREE_BALL_INFO = {"name": "Poke Ball", "bonus": 1.0, "desc": "A basic ball. x1 catch rate. Infinite."}
BALL_ITEMS = {
    "great-ball":  {"name": "Great Ball",  "price": 600,   "bonus": 1.5, "desc": "A good ball. x1.5 catch rate."},
    "ultra-ball":  {"name": "Ultra Ball",  "price": 1200,  "bonus": 2.0, "desc": "A great ball. x2 catch rate."},
    "master-ball": {"name": "Master Ball", "price": 50000, "bonus": 255.0, "desc": "Catches anything, guaranteed."},
}


# Items that used to be sold (medicine, X items, EV berries) and no longer exist: HP and status always reset between battles
# here, and EVs are now removed for free with !lowerevs. Whatever a trainer still owns is paid back at the old price the
# next time the bot starts (see refund_removed_items), so nobody loses value.
REMOVED_ITEM_PRICES = {
    "potion": 100, "super-potion": 300, "hyper-potion": 800, "max-potion": 1500, "full-heal": 400, "antidote": 50,
    "burn-heal": 50, "ice-heal": 50, "awakening": 50, "paralyze-heal": 50,
    "x-attack": 500, "x-defense": 500, "x-sp-atk": 500, "x-sp-def": 500, "x-speed": 500, "dire-hit": 500,
    "pomeg-berry": 600, "kelpsy-berry": 600, "qualot-berry": 600, "hondew-berry": 600, "grepa-berry": 600,
    "tamato-berry": 600,
}


# Held items: equipped with !hold, stored in the "held_item" DB column, and wired into the battle
# engine's existing ability-style hooks (calc_damage, effective_speed, use_attack, end-of-turn,
# inflict_status) via the it(p) helper below - the same pattern as ab(p) for abilities.
HELD_ITEMS = {
    "leftovers":    {"name": "Leftovers", "price": 2000, "desc": "Restores a little HP every turn."},
    "life-orb":     {"name": "Life Orb", "price": 3000, "desc": "Boosts move power 30%; costs 1/10 max HP per attack that deals damage."},
    "choice-band":  {"name": "Choice Band", "price": 2500, "desc": "Boosts Attack by 50%."},
    "choice-specs": {"name": "Choice Specs", "price": 2500, "desc": "Boosts Sp. Atk by 50%."},
    "choice-scarf": {"name": "Choice Scarf", "price": 2500, "desc": "Boosts Speed by 50%."},
    "focus-sash":   {"name": "Focus Sash", "price": 1500, "desc": "Survives a KO hit from full HP with 1 HP, once."},
    "oran-berry":   {"name": "Oran Berry", "price": 300, "desc": "Heals 10 HP once, when HP drops to 25% or below."},
    "sitrus-berry": {"name": "Sitrus Berry", "price": 800, "desc": "Heals 25% max HP once, when HP drops to 25% or below."},
    "lum-berry":    {"name": "Lum Berry", "price": 900, "desc": "Cures any status condition or confusion once, immediately."},
}


# Evolution stones: consumed by !evolve to trigger item-based evolutions, matched against the same
# PokeAPI evolution_details the level-up path already reads (trigger "use-item").
STONE_ITEMS = {
    "fire-stone":    {"name": "Fire Stone", "price": 2000, "desc": "Evolves certain Pokemon when used."},
    "water-stone":   {"name": "Water Stone", "price": 2000, "desc": "Evolves certain Pokemon when used."},
    "thunder-stone": {"name": "Thunder Stone", "price": 2000, "desc": "Evolves certain Pokemon when used."},
    "leaf-stone":    {"name": "Leaf Stone", "price": 2000, "desc": "Evolves certain Pokemon when used."},
    "moon-stone":    {"name": "Moon Stone", "price": 2000, "desc": "Evolves certain Pokemon when used."},
    "sun-stone":     {"name": "Sun Stone", "price": 2000, "desc": "Evolves certain Pokemon when used."},
    "shiny-stone":   {"name": "Shiny Stone", "price": 2500, "desc": "Evolves certain Pokemon when used."},
    "dusk-stone":    {"name": "Dusk Stone", "price": 2500, "desc": "Evolves certain Pokemon when used."},
    "dawn-stone":    {"name": "Dawn Stone", "price": 2500, "desc": "Evolves certain Pokemon when used."},
    "ice-stone":     {"name": "Ice Stone", "price": 2500, "desc": "Evolves certain Pokemon when used."},
}


# Training items (expensive on purpose). Effects live in pokebot/training.py and are used with !use.
#   mints            change a Pokemon's nature
#   ability-capsule  swaps between the two regular (non-hidden) abilities
#   ability-patch    turns the ability into the species' Hidden Ability
#   bottle caps      silver: one IV of your choice to 31, gold: every IV to 31
#   tera shards      change a Pokemon's Tera Type (one shard per type)
TERA_SHARD_PRICE = 10000
MINT_PRICE, ABILITY_CAPSULE_PRICE, ABILITY_PATCH_PRICE, SILVER_CAP_PRICE, GOLD_CAP_PRICE = 15000, 40000, 75000, 25000, 100000


TRAINING_ITEMS = {}


for _nature, _nat in NATURES.items():
    _plus, _minus = _nat["plus"], _nat["minus"]
    _effect = f"+{STAT_LABELS[_plus]} / -{STAT_LABELS[_minus]}" if _plus else "no stat change"
    TRAINING_ITEMS[f"{_nature.lower()}-mint"] = {
        "name": f"{_nature} Mint", "price": MINT_PRICE, "kind": "mint", "nature": _nature,
        "desc": f"Changes a Pokemon's nature to {_nature} ({_effect}). Use with !use."}
    if not _plus and _nature != "Serious":      # like the games: one neutral mint (Serious) is enough
        del TRAINING_ITEMS[f"{_nature.lower()}-mint"]


del _nature, _nat, _plus, _minus, _effect


TRAINING_ITEMS["ability-capsule"] = {
    "name": "Ability Capsule", "price": ABILITY_CAPSULE_PRICE, "kind": "capsule",
    "desc": "Switches a Pokemon between its two regular abilities (not Hidden Abilities). Use with !use."}
TRAINING_ITEMS["ability-patch"] = {
    "name": "Ability Patch", "price": ABILITY_PATCH_PRICE, "kind": "patch",
    "desc": "Turns a Pokemon's ability into its Hidden Ability. Use with !use."}
TRAINING_ITEMS["silver-bottle-cap"] = {
    "name": "Silver Bottle Cap", "price": SILVER_CAP_PRICE, "kind": "silver-cap",
    "desc": "Maxes one IV of your choice to 31: !use silver-bottle-cap <stat> [party slot]."}
TRAINING_ITEMS["gold-bottle-cap"] = {
    "name": "Gold Bottle Cap", "price": GOLD_CAP_PRICE, "kind": "gold-cap",
    "desc": "Maxes every IV to 31. Use with !use."}
for _type in ALL_TYPE_NAMES + ["Stellar"]:
    TRAINING_ITEMS[f"{_type.lower()}-tera-shard"] = {
        "name": f"{_type} Tera Shard", "price": TERA_SHARD_PRICE, "kind": "tera-shard", "tera_type": _type,
        "desc": f"Changes a Pokemon's Tera Type to {_type}. Use with !use."}
del _type


# Held items that change how many EVs the holder gains after a win (like the games' Power items).
POWER_ITEMS = {"power-weight": "hp", "power-bracer": "attack", "power-belt": "defense",
               "power-lens": "special-attack", "power-band": "special-defense", "power-anklet": "speed"}


POWER_ITEM_BONUS = 8


EV_HELD_ITEMS = {
    "macho-brace": {"name": "Macho Brace", "price": 3000, "desc": "Doubles EVs gained after a win, but halves Speed."},
}


for _slug, _stat in POWER_ITEMS.items():
    EV_HELD_ITEMS[_slug] = {"name": _slug.replace("-", " ").title(), "price": 3000,
                            "desc": f"Adds +{POWER_ITEM_BONUS} {STAT_LABELS[_stat]} EVs after a win, but halves Speed."}


SPEED_HALVING_ITEMS = set(POWER_ITEMS) | {"macho-brace"}


# Mega stones / primal orbs are held items that unlock a form (see mega_info()). Generated from the tables above.
FORM_HELD_ITEMS = {}


for _slug, (_species, _form) in MEGA_STONES.items():
    FORM_HELD_ITEMS[_slug] = {"name": _slug.replace("-", " ").title(), "price": MEGA_STONE_PRICE,
                              "desc": f"Lets {_species.title()} Mega Evolve once per battle (use the Mega Evolve button)."}


for _slug, (_species, _form) in PRIMAL_ORBS.items():
    FORM_HELD_ITEMS[_slug] = {"name": _slug.replace("-", " ").title(), "price": PRIMAL_ORB_PRICE,
                              "desc": f"{_species.title()} reverts to its Primal form as soon as it enters battle."}


del _slug, _species, _form


ITEMS = {}


for _slug, _d in BALL_ITEMS.items():
    ITEMS[_slug] = {**_d, "slug": _slug, "category": "ball"}


for _slug, _d in HELD_ITEMS.items():
    ITEMS[_slug] = {**_d, "slug": _slug, "category": "held"}


for _slug, _d in STONE_ITEMS.items():
    ITEMS[_slug] = {**_d, "slug": _slug, "category": "evolution"}


for _slug, _d in TRAINING_ITEMS.items():
    ITEMS[_slug] = {**_d, "slug": _slug, "category": "training"}


# Sinnoh's legendary orbs (sold): only their own Pokemon gets the boost
for _slug, (_species, _types) in LEGEND_ORBS.items():
    HELD_ITEMS[_slug] = {"name": _slug.replace("-", " ").title(), "price": LEGEND_ORB_PRICE,
                         "desc": f"Held by {_species.title()}: its {_types[0]} and {_types[1]} moves x1.2."}
    ITEMS[_slug] = {**HELD_ITEMS[_slug], "slug": _slug, "category": "held"}
del _species, _types


# Signature held items that are not sold (bosses carry them; a player who gets one can !hold it)
for _slug, _type in PLATES.items():
    HELD_ITEMS[_slug] = {"name": _slug.replace("-", " ").title(), "price": 0, "not_for_sale": True,
                         "desc": f"Arceus becomes {_type} type (Multitype) and Judgment turns {_type}; {_type} moves x1.2."}
    ITEMS[_slug] = {**HELD_ITEMS[_slug], "slug": _slug, "category": "held"}
del _type
for _slug, _desc in (("rusted-sword", "Zacian's sword: it fights in its Crowned form."),
                     ("rusted-shield", "Zamazenta's shield: it fights in its Crowned form."),
                     ("wellspring-mask", "Ogerpon's Wellspring Mask: its moves are 1.2x stronger."),
                     ("hearthflame-mask", "Ogerpon's Hearthflame Mask: its moves are 1.2x stronger."),
                     ("cornerstone-mask", "Ogerpon's Cornerstone Mask: its moves are 1.2x stronger.")):
    HELD_ITEMS[_slug] = {"name": _slug.replace("-", " ").title(), "price": 0, "not_for_sale": True, "desc": _desc}
    ITEMS[_slug] = {**HELD_ITEMS[_slug], "slug": _slug, "category": "held"}
del _desc


del _slug, _d


# ---- shop order -----------------------------------------------------------------------------------------
# Most used first. Held and training items are listed by how much players want them (competitive staples first, niche items
# last); anything not named here keeps going by price. Evolution stones lead the Evolution Items menu, and in the training
# menu every mint comes last, the most used natures first.
HELD_POPULARITY = (
    "leftovers", "life-orb", "choice-scarf", "choice-band", "choice-specs", "focus-sash", "assault-vest", "rocky-helmet",
    "sitrus-berry", "lum-berry", "heavy-duty-boots", "expert-belt", "eviolite", "weakness-policy", "booster-energy",
    "safety-goggles", "air-balloon", "light-clay", "damp-rock", "heat-rock", "smooth-rock", "icy-rock", "terrain-extender",
    "black-sludge", "red-card", "eject-button", "mental-herb", "white-herb",
    "power-herb", "oran-berry", "macho-brace",
    # type boosters
    "charcoal", "mystic-water", "magnet", "miracle-seed", "never-melt-ice", "black-belt", "soft-sand", "sharp-beak",
    "twisted-spoon", "dragon-fang", "black-glasses", "spell-tag", "hard-stone", "poison-barb", "silver-powder", "silk-scarf",
    "fairy-feather",
    # resist berries, then terrain seeds
    "yache-berry", "chople-berry", "shuca-berry", "occa-berry", "passho-berry", "coba-berry", "wacan-berry", "rindo-berry",
    "payapa-berry", "haban-berry", "babiri-berry", "charti-berry", "kasib-berry", "kebia-berry", "tanga-berry", "colbur-berry",
    "roseli-berry", "chilan-berry", "electric-seed", "grassy-seed", "misty-seed", "psychic-seed",
)


MINT_POPULARITY = ("Jolly", "Adamant", "Timid", "Modest", "Bold", "Impish", "Calm", "Careful", "Relaxed", "Brave", "Quiet",
                   "Sassy", "Naive", "Hasty", "Mild", "Lax", "Gentle", "Rash", "Naughty", "Lonely", "Serious")


TRAINING_POPULARITY = ("ability-capsule", "ability-patch", "gold-bottle-cap", "silver-bottle-cap") \
    + tuple(f"{nature.lower()}-mint" for nature in MINT_POPULARITY) \
    + tuple(f"{t.lower()}-tera-shard" for t in ALL_TYPE_NAMES + ["Stellar"])


SHOP_ORDER = {"held": HELD_POPULARITY, "evolution": tuple(STONE_ITEMS), "training": TRAINING_POPULARITY}


def shop_sort_key(meta):
    """Sort key of an item inside its category: listed (most used) items first in their listed order, the rest by price."""
    order = SHOP_ORDER.get(meta["category"], ())
    rank = order.index(meta["slug"]) if meta["slug"] in order else len(order)
    return rank, meta["price"], meta["name"]


def shop_items(category):
    """Every item of a category, in the order the shop and the bag show them."""
    return sorted((m for m in ITEMS.values() if m["category"] == category and not m.get("not_for_sale")), key=shop_sort_key)


def refund_removed_items():
    """Pays back, at the old price, every removed item (medicine, X items, EV berries) still sitting in a bag and deletes it.
    Safe to run on every start: once the rows are gone there is nothing left to do. Returns {user_id: coins refunded}."""
    slugs = tuple(REMOVED_ITEM_PRICES)
    marks = ",".join("?" * len(slugs))
    refunds = {}
    with db() as conn:
        for row in conn.execute(f"SELECT user_id, item_slug, quantity FROM items WHERE item_slug IN ({marks})", slugs).fetchall():
            refunds[row["user_id"]] = refunds.get(row["user_id"], 0) + REMOVED_ITEM_PRICES[row["item_slug"]] * max(0, row["quantity"])
        for user_id, coins in refunds.items():
            conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (coins, user_id))
        conn.execute(f"DELETE FROM items WHERE item_slug IN ({marks})", slugs)
    return refunds


BERRY_TRIGGER_ITEMS = {"oran-berry", "sitrus-berry"}


def ev_gains(base_yield, held):
    """EVs a winner gains: the loser's yield, doubled by Macho Brace or +8 in one stat with a Power item."""
    gains = dict(base_yield or {})
    if held == "macho-brace":
        gains = {k: v * 2 for k, v in gains.items()}
    elif held in POWER_ITEMS:
        stat = POWER_ITEMS[held]
        gains[stat] = gains.get(stat, 0) + POWER_ITEM_BONUS
    return gains


def item_name(slug):
    meta = ITEMS.get(normalize_name(slug or ""))
    if meta:
        return meta["name"]
    return slug.replace("-", " ").title() if slug else "item"          # "light-ball" -> "Light Ball"


ITEM_ICON_BASE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/items/"


def item_icon_url(slug):
    """PokeAPI's small picture of a held item (Z-Crystals are stored there as '<name>--held')."""
    if not slug:
        return None
    return f"{ITEM_ICON_BASE}{slug}--held.png" if slug.endswith("-z") else f"{ITEM_ICON_BASE}{slug}.png"


def find_item_slug(text):
    """Resolves user-typed item text to a catalog slug, matching by slug or display name."""
    norm = normalize_name(text)
    if norm in ITEMS:
        return norm
    for slug, meta in ITEMS.items():
        if normalize_name(meta["name"]) == norm:
            return slug
    return None


def get_inventory(user_id):
    with db() as conn:
        rows = conn.execute("SELECT item_slug, quantity FROM items WHERE user_id = ? AND quantity > 0", (user_id,)).fetchall()
    return {r["item_slug"]: r["quantity"] for r in rows}


def add_item(conn, user_id, slug, qty):
    conn.execute(
        "INSERT INTO items (user_id, item_slug, quantity) VALUES (?, ?, ?) "
        "ON CONFLICT(user_id, item_slug) DO UPDATE SET quantity = quantity + excluded.quantity",
        (user_id, slug, qty))


def remove_item(conn, user_id, slug, qty=1):
    """Returns True and decrements if the trainer has at least `qty`, else False (no partial spend)."""
    have = conn.execute("SELECT quantity FROM items WHERE user_id = ? AND item_slug = ?", (user_id, slug)).fetchone()
    if not have or have["quantity"] < qty:
        return False
    conn.execute("UPDATE items SET quantity = quantity - ? WHERE user_id = ? AND item_slug = ?", (qty, user_id, slug))
    return True


def ball_info(slug):
    """Name / bonus / description of any ball a trainer can throw (the free Poke Ball included), or None."""
    return FREE_BALL_INFO if slug == FREE_BALL else BALL_ITEMS.get(slug)


def ball_choices(user_id):
    """[(slug, quantity or None)] of the balls the trainer can throw right now: the infinite Poke Ball first (None = infinite),
    then every shop ball they own."""
    inv = get_inventory(user_id)
    return [(FREE_BALL, None)] + [(s, inv[s]) for s in BALL_ITEMS if inv.get(s, 0) > 0]
