"""Item catalogue, bag helpers, medicine and item-evolution checks."""

from __future__ import annotations

from pokebot.api import normalize_name
from pokebot.database import db
from pokebot.gamedata import (
    ALL_TYPE_NAMES, LEGEND_ORB_PRICE, LEGEND_ORBS, MEGA_STONES, MEGA_STONE_PRICE, NATURES, PLATES, PRIMAL_ORBS, PRIMAL_ORB_PRICE, STAT_LABELS,
)


ITEM_CATEGORIES = {
    "ball": "Poke Balls", "held": "Held Items", "training": "Training Items",
    "mega": "Mega Stones", "z": "Z-Crystals",
}


# Balls: "bonus" multiplies the catch-rate formula the same way the games' ball bonus does. Every ball is used up on
# each throw; they drop in battles in packs (loot.py), the daily reward gives Poke Balls and new trainers start with
# STARTER_BALLS. The Catch button throws a plain Poke Ball (or the next ball up when there are none left).
BASIC_BALL = "poke-ball"
STARTER_BALLS = 10
BALL_ITEMS = {
    "poke-ball":   {"name": "Poke Ball",   "price": 200,   "bonus": 1.0, "desc": "A basic ball. x1 catch rate."},
    "great-ball":  {"name": "Great Ball",  "price": 600,   "bonus": 1.5, "desc": "A good ball. x1.5 catch rate."},
    "ultra-ball":  {"name": "Ultra Ball",  "price": 1200,  "bonus": 2.0, "desc": "A great ball. x2 catch rate."},
    "quick-ball":  {"name": "Quick Ball",  "price": 1000,  "bonus": 1.0,
                    "desc": "x5 catch rate on the first turn of a battle, x1 after that."},
    "master-ball": {"name": "Master Ball", "price": 50000, "bonus": 255.0, "desc": "Catches anything, guaranteed."},
}


# Items that used to be sold and no longer exist: medicine and X items (HP and status always reset between battles here),
# EV berries, Macho Brace and the Power items (EVs are set freely in Training now, battles don't give any), evolution
# stones and items (evolving only needs the level, or nothing). Whatever a
# trainer still owns, in the bag or held by a Pokemon, is paid back at the old price the next time the bot starts (see
# refund_removed_items), so nobody loses value.
REMOVED_ITEM_PRICES = {
    "potion": 100, "super-potion": 300, "hyper-potion": 800, "max-potion": 1500, "full-heal": 400, "antidote": 50,
    "burn-heal": 50, "ice-heal": 50, "awakening": 50, "paralyze-heal": 50,
    "x-attack": 500, "x-defense": 500, "x-sp-atk": 500, "x-sp-def": 500, "x-speed": 500, "dire-hit": 500,
    "pomeg-berry": 600, "kelpsy-berry": 600, "qualot-berry": 600, "hondew-berry": 600, "grepa-berry": 600,
    "tamato-berry": 600,
    "macho-brace": 3000, "power-weight": 3000, "power-bracer": 3000, "power-belt": 3000, "power-lens": 3000,
    "power-band": 3000, "power-anklet": 3000,
    # evolution stones and items: evolving needs no item now (!evolve, evolution.py)
    "kings-rock": 2500, "dragon-scale": 2500, "up-grade": 2000, "dubious-disc": 3000, "protector": 3000,
    "electirizer": 3000, "magmarizer": 3000, "reaper-cloth": 3000, "prism-scale": 2500, "oval-stone": 2000,
    "deep-sea-tooth": 3000, "deep-sea-scale": 3000, "whipped-dream": 3000, "sachet": 3000, "cracked-pot": 2500,
    "chipped-pot": 2500, "galarica-cuff": 2500, "galarica-wreath": 2500, "black-augurite": 3500, "peat-block": 3500,
    "auspicious-armor": 3500, "malicious-armor": 3500, "masterpiece-teacup": 4000, "unremarkable-teacup": 3000,
    "syrupy-apple": 3000, "strawberry-sweet": 1500, "love-sweet": 1500, "berry-sweet": 1500, "clover-sweet": 1500,
    "flower-sweet": 1500, "star-sweet": 1500, "ribbon-sweet": 1500, "razor-fang": 3000,          # razor-claw: back as a held item (crit +1)
    "sweet-apple": 2500, "tart-apple": 2500, "metal-alloy": 3500, "fire-stone": 2000, "water-stone": 2000,
    "thunder-stone": 2000, "leaf-stone": 2000, "moon-stone": 2000, "sun-stone": 2000, "shiny-stone": 2500,
    "dusk-stone": 2500, "dawn-stone": 2500, "ice-stone": 2500,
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
    "oran-berry":   {"name": "Oran Berry", "price": 300, "desc": "Heals 10 HP once, when HP drops to half or below."},
    "sitrus-berry": {"name": "Sitrus Berry", "price": 800, "desc": "Heals 25% max HP once, when HP drops to half or below."},
    "lum-berry":    {"name": "Lum Berry", "price": 900, "desc": "Cures any status condition or confusion once, immediately."},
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


for _slug, _d in TRAINING_ITEMS.items():
    ITEMS[_slug] = {**_d, "slug": _slug, "category": "training"}


# Sinnoh's legendary orbs (sold): only their own Pokemon gets the boost
for _slug, (_species, _types) in LEGEND_ORBS.items():
    HELD_ITEMS[_slug] = {"name": _slug.replace("-", " ").title(), "price": LEGEND_ORB_PRICE,
                         "desc": f"Held by {_species.title()}: its {_types[0]} and {_types[1]} moves x1.2."}
    ITEMS[_slug] = {**HELD_ITEMS[_slug], "slug": _slug, "category": "held"}
del _species, _types

# The Origin Forme items (Gen 9): held, they turn Dialga / Palkia / Giratina into their Origin Forme and boost them like
# the orbs (builder.held_item_form, engine/more_items.ORB_ALIASES)
for _slug, _name, _who in (("adamant-crystal", "Adamant Crystal", "Dialga"), ("lustrous-globe", "Lustrous Globe", "Palkia"),
                           ("griseous-core", "Griseous Core", "Giratina")):
    HELD_ITEMS[_slug] = {"name": _name, "price": LEGEND_ORB_PRICE,
                         "desc": f"Held by {_who}: it takes its Origin Forme, and its signature types' moves are x1.2."}
    ITEMS[_slug] = {**HELD_ITEMS[_slug], "slug": _slug, "category": "held"}
del _slug, _name, _who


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
    "loaded-dice", "covert-cloak", "clear-amulet", "wide-lens", "zoom-lens", "scope-lens", "razor-claw", "punching-glove", "throat-spray", "blunder-policy", "mirror-herb", "room-service", "eject-pack", "adrenaline-orb", "protective-pads", "utility-umbrella", "ability-shield", "flame-orb", "toxic-orb", "muscle-band", "wise-glasses", "focus-band", "light-ball", "thick-club", "leek", "soul-dew", "custap-berry", "starf-berry", "quick-claw", "bright-powder", "lax-incense", "shed-shell", "iron-ball", "lagging-tail", "ring-target", "sticky-barb", "grip-claw", "binding-band", "big-root", "shell-bell", "lucky-punch", "metal-powder", "quick-powder", "liechi-berry", "ganlon-berry", "salac-berry", "petaya-berry", "apicot-berry", "micle-berry", "lansat-berry", "kee-berry", "maranga-berry", "jaboca-berry", "rowap-berry", "figy-berry", "wiki-berry", "mago-berry", "aguav-berry", "iapapa-berry", "cheri-berry", "chesto-berry", "pecha-berry", "rawst-berry", "aspear-berry", "persim-berry", "leppa-berry",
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


SHOP_ORDER = {"held": HELD_POPULARITY, "training": TRAINING_POPULARITY}


def shop_sort_key(meta):
    """Sort key of an item inside its category: listed (most used) items first in their listed order, the rest by price."""
    order = SHOP_ORDER.get(meta["category"], ())
    rank = order.index(meta["slug"]) if meta["slug"] in order else len(order)
    return rank, meta["price"], meta["name"]


def refund_removed_items():
    """Pays back, at the old price, every removed item still sitting in a bag or held by a Pokemon, and takes it away.
    Safe to run on every start: once the items are gone there is nothing left to do. Returns {user_id: coins refunded}."""
    slugs = tuple(REMOVED_ITEM_PRICES)
    marks = ",".join("?" * len(slugs))
    refunds = {}
    with db() as conn:
        for row in conn.execute(f"SELECT user_id, item_slug, quantity FROM items WHERE item_slug IN ({marks})", slugs).fetchall():
            refunds[row["user_id"]] = refunds.get(row["user_id"], 0) + REMOVED_ITEM_PRICES[row["item_slug"]] * max(0, row["quantity"])
        for row in conn.execute(f"SELECT user_id, held_item FROM pokedex WHERE held_item IN ({marks})", slugs).fetchall():
            refunds[row["user_id"]] = refunds.get(row["user_id"], 0) + REMOVED_ITEM_PRICES[row["held_item"]]
        conn.execute(f"UPDATE pokedex SET held_item = NULL WHERE held_item IN ({marks})", slugs)
        for user_id, coins in refunds.items():
            conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (coins, user_id))
        conn.execute(f"DELETE FROM items WHERE item_slug IN ({marks})", slugs)
    return refunds


BERRY_TRIGGER_ITEMS = {"oran-berry", "sitrus-berry"}


def item_name(slug):
    meta = ITEMS.get(normalize_name(slug or ""))
    if meta:
        return meta["name"]
    return slug.replace("-", " ").title() if slug else "item"          # "light-ball" -> "Light Ball"


ITEM_ICON_BASE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/items/"


ICON_NAMES = {"silver-bottle-cap": "bottle-cap"}      # PokeAPI's own name for the picture
NO_ICON = {"stellar-tera-shard"}                        # PokeAPI has no picture of these
CUSTOM_MEGA_ICON = "/api/play/art/custom-mega-stone.png"  # drawn by the bot (field_art.mega_stone)


def item_icon_url(slug):
    """PokeAPI's small picture of an item (Z-Crystals are stored there as '<name>--held'), or None. A custom Mega Stone
    shows the stone of the Mega it is based on, or the bot's own drawing (a local path) when there is none."""
    if not slug or slug in NO_ICON:
        return None
    meta = ITEMS.get(slug) or {}
    if meta.get("custom_mega"):
        if not meta.get("icon_of"):
            return CUSTOM_MEGA_ICON
        slug = meta["icon_of"]
    slug = ICON_NAMES.get(slug, slug)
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
    """Name / bonus / description of a ball, or None."""
    return BALL_ITEMS.get(slug)


def ball_choices(user_id):
    """[(slug, quantity)] of the balls the trainer owns, weakest first."""
    inv = get_inventory(user_id)
    return [(s, inv[s]) for s in BALL_ITEMS if inv.get(s, 0) > 0]


QUICK_BALL_BONUS = 5.0


def ball_bonus(slug, target):
    """The ball's catch-rate multiplier against this Pokemon: a Quick Ball is x5 on the battle's first turn."""
    if slug == "quick-ball":
        return QUICK_BALL_BONUS if not target.get("turns_out") else 1.0
    return BALL_ITEMS[slug]["bonus"]


def last_ball(user_id):
    """The ball this trainer threw last, while they still own one (the 'last ball' button)."""
    with db() as conn:
        row = conn.execute("SELECT last_ball FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    slug = row["last_ball"] if row else None
    qty = get_inventory(user_id).get(slug, 0) if slug in BALL_ITEMS else 0
    return (slug, qty) if qty > 0 else None


def remember_ball(user_id, slug):
    with db() as conn:
        conn.execute("UPDATE trainers SET last_ball = ? WHERE user_id = ?", (slug, user_id))


def catch_ball(user_id):
    """The ball the Catch button throws: a plain Poke Ball, else the next one up (never a Master Ball by itself)."""
    return next((s for s, _ in ball_choices(user_id) if s != "master-ball"), None)


def give_starter_balls(conn, user_id):
    add_item(conn, user_id, BASIC_BALL, STARTER_BALLS)


def grant_starter_balls_once():
    """When the infinite Poke Ball went away: every trainer who registered before gets the starter Poke Balls, once.
    Returns how many trainers got them (0 after the first time)."""
    from pokebot.database import disk_get, disk_set
    done, _ = disk_get("items:starter_balls_granted")
    if done:
        return 0
    with db() as conn:
        users = [r["user_id"] for r in conn.execute("SELECT user_id FROM trainers")]
        for uid in users:
            give_starter_balls(conn, uid)
    disk_set("items:starter_balls_granted", 1)
    return len(users)
