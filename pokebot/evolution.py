"""Evolution rules: which evolutions a Pokemon can take now (!evolve), and the evolution items."""

from __future__ import annotations

from pokebot.api import get_evolution_chain, get_species, normalize_name
from pokebot.builder import find_evolution_node
from pokebot.gamedata import GENDER_FEMALE, GENDER_MALE
from pokebot.items import ITEMS


# ---- Evolution items (non-elemental-stone): trade-only evolutions in the real games are simplified
# to direct item use here, the same way !evolve already treats stones, since trades aren't modelled. ----
EVOLUTION_ITEMS = {
    "metal-coat":     {"name": "Metal Coat", "price": 2500, "desc": "Evolves certain Pokemon when used. Also boosts Steel moves when held."},
    "kings-rock":     {"name": "King's Rock", "price": 2500, "desc": "Evolves certain Pokemon when used."},
    "dragon-scale":   {"name": "Dragon Scale", "price": 2500, "desc": "Evolves certain Pokemon when used."},
    "up-grade":       {"name": "Up-Grade", "price": 2000, "desc": "Evolves certain Pokemon when used."},
    "dubious-disc":   {"name": "Dubious Disc", "price": 3000, "desc": "Evolves certain Pokemon when used."},
    "protector":      {"name": "Protector", "price": 3000, "desc": "Evolves certain Pokemon when used."},
    "electirizer":    {"name": "Electirizer", "price": 3000, "desc": "Evolves certain Pokemon when used."},
    "magmarizer":     {"name": "Magmarizer", "price": 3000, "desc": "Evolves certain Pokemon when used."},
    "reaper-cloth":   {"name": "Reaper Cloth", "price": 3000, "desc": "Evolves certain Pokemon when used."},
    "prism-scale":    {"name": "Prism Scale", "price": 2500, "desc": "Evolves certain Pokemon when used."},
    "oval-stone":     {"name": "Oval Stone", "price": 2000, "desc": "Evolves certain Pokemon when used."},
    "deep-sea-tooth": {"name": "Deep Sea Tooth", "price": 3000, "desc": "Evolves certain Pokemon when used."},
    "deep-sea-scale": {"name": "Deep Sea Scale", "price": 3000, "desc": "Evolves certain Pokemon when used."},
    "whipped-dream":  {"name": "Whipped Dream", "price": 3000, "desc": "Evolves certain Pokemon when used."},
    "sachet":         {"name": "Sachet", "price": 3000, "desc": "Evolves certain Pokemon when used."},
    "cracked-pot":    {"name": "Cracked Pot", "price": 2500, "desc": "Evolves certain Pokemon when used."},
    "chipped-pot":    {"name": "Chipped Pot", "price": 2500, "desc": "Evolves certain Pokemon when used."},
    "galarica-cuff":  {"name": "Galarica Cuff", "price": 2500, "desc": "Evolves certain Pokemon when used."},
    "galarica-wreath": {"name": "Galarica Wreath", "price": 2500, "desc": "Evolves certain Pokemon when used."},
    "black-augurite": {"name": "Black Augurite", "price": 3500, "desc": "Evolves certain Pokemon when used."},
    "peat-block":     {"name": "Peat Block", "price": 3500, "desc": "Evolves certain Pokemon when used."},
    "auspicious-armor": {"name": "Auspicious Armor", "price": 3500, "desc": "Evolves certain Pokemon when used."},
    "malicious-armor": {"name": "Malicious Armor", "price": 3500, "desc": "Evolves certain Pokemon when used."},
    "masterpiece-teacup": {"name": "Masterpiece Teacup", "price": 4000, "desc": "Evolves certain Pokemon when used."},
    "unremarkable-teacup": {"name": "Unremarkable Teacup", "price": 3000, "desc": "Evolves certain Pokemon when used."},
    "syrupy-apple":   {"name": "Syrupy Apple", "price": 3000, "desc": "Evolves certain Pokemon when used."},
    "strawberry-sweet": {"name": "Strawberry Sweet", "price": 1500, "desc": "Evolves Milcery when used."},
    "love-sweet":     {"name": "Love Sweet", "price": 1500, "desc": "Evolves Milcery when used."},
    "berry-sweet":    {"name": "Berry Sweet", "price": 1500, "desc": "Evolves Milcery when used."},
    "clover-sweet":   {"name": "Clover Sweet", "price": 1500, "desc": "Evolves Milcery when used."},
    "flower-sweet":   {"name": "Flower Sweet", "price": 1500, "desc": "Evolves Milcery when used."},
    "star-sweet":     {"name": "Star Sweet", "price": 1500, "desc": "Evolves Milcery when used."},
    "ribbon-sweet":   {"name": "Ribbon Sweet", "price": 1500, "desc": "Evolves Milcery when used."},
    "razor-claw":     {"name": "Razor Claw", "price": 3000, "desc": "Evolves certain Pokemon when used."},
    "razor-fang":     {"name": "Razor Fang", "price": 3000, "desc": "Evolves certain Pokemon when used."},
    "sweet-apple":    {"name": "Sweet Apple", "price": 2500, "desc": "Evolves Applin when used."},
    "tart-apple":     {"name": "Tart Apple", "price": 2500, "desc": "Evolves Applin when used."},
    "metal-alloy":    {"name": "Metal Alloy", "price": 3500, "desc": "Evolves Duraludon when used."},
}


for _slug, _d in EVOLUTION_ITEMS.items():
    ITEMS[_slug] = {**_d, "slug": _slug, "category": "evolution"}


del _slug, _d


# ---- evolution -------------------------------------------------------
# Every branch whose requirements are met is offered and the player picks (`!evolve <name>`): Cosmoem can become
# Solgaleo or Lunala at any hour, Wurmple Silcoon or Cascoon, Eevee any evolution it qualifies for.
# Checked: level, friendship (affection counts as friendship 160), gender, the Pokemon's Attack vs Defense (Tyrogue),
# a known move / a move of a type, a Pokemon or a type in the party, and items (owned ones, used up on evolving).
# Ignored, because the bot can't model them: time of day (the player chooses), and - when that is the only way to
# evolve - places, rain, turning the console upside down, beauty, a trade or a trade partner (Kadabra, Karrablast...)
# and the special counts of newer games. Where another way exists (Leafeon: Leaf Stone) that one is required.
# Nincada's Shedinja (a bonus Pokemon in the games) isn't offered.
ITEM_FIELDS = ("item", "held_item")
UNMODELED = ("location", "near_special_rock", "needs_overworld_rain", "turn_upside_down", "min_beauty", "trade_species",
             "region")
REGIONS = ("alola", "galar", "hisui", "paldea")


def regional_variant(name):
    """"hisui" for sneasel-hisui, None for sneasel / burmy-plant / rockruff-own-tempo."""
    parts = normalize_name(name or "").split("-")
    return next((p for p in parts[1:] if p in REGIONS), None)
MODELED_TRIGGERS = ("level-up", "use-item", "trade", "shed")


def _item_of(detail):
    for key in ITEM_FIELDS:
        if detail.get(key):
            return normalize_name(detail[key].get("name", ""))
    return None


def unmodeled(detail):
    """True when the entry needs something the bot can't model (a place, rain, a trade without an item, a special
    count of a newer game...)."""
    trigger = (detail.get("trigger") or {}).get("name")
    if trigger not in MODELED_TRIGGERS:
        return True
    if trigger == "trade" and not _item_of(detail):
        return True
    return any(detail.get(k) for k in UNMODELED)


def detail_requirements(detail, info):
    """(met, item slug used or None) for one PokeAPI evolution_details entry. `info`: form (PokeAPI name of the
    Pokemon's form), level, friendship, gender, attack, defense, moves (slugs), move_types, party_species,
    party_types (lowercase names), items (owned slugs). Things the bot can't model are not checked here."""
    trigger = (detail.get("trigger") or {}).get("name")
    if trigger == "shed":
        return False, None
    form = (detail.get("required_pokemon_form") or {}).get("name") if isinstance(detail.get("required_pokemon_form"), dict) \
        else detail.get("required_pokemon_form")
    if form and regional_variant(form) != regional_variant(info.get("form")):
        return False, None                               # e.g. Sneasler is for Hisuian Sneasel only
    item = _item_of(detail)
    if item and item not in info.get("items", ()):
        return False, None
    if detail.get("min_level") and info["level"] < detail["min_level"]:
        return False, None
    if detail.get("min_happiness") and info["friendship"] < detail["min_happiness"]:
        return False, None
    if detail.get("min_affection") and info["friendship"] < 160:
        return False, None
    if detail.get("gender") and {1: GENDER_FEMALE, 2: GENDER_MALE}.get(detail["gender"]) != info.get("gender"):
        return False, None
    if detail.get("known_move") and normalize_name(detail["known_move"]["name"]) not in info.get("moves", ()):
        return False, None
    if detail.get("known_move_type") and detail["known_move_type"]["name"] not in info.get("move_types", ()):
        return False, None
    if detail.get("party_species") and normalize_name(detail["party_species"]["name"]) not in info.get("party_species", ()):
        return False, None
    if detail.get("party_type") and detail["party_type"]["name"] not in info.get("party_types", ()):
        return False, None
    rel = detail.get("relative_physical_stats")
    if rel is not None and info.get("attack") is not None:
        diff = info["attack"] - info["defense"]
        if (rel > 0 and diff <= 0) or (rel < 0 and diff >= 0) or (rel == 0 and diff != 0):
            return False, None
    if trigger == "use-item" and not item:
        return False, None
    return True, item


def usable_details(details):
    """The ways to evolve the bot goes by. An item nobody can get here doesn't count; a way needing something the bot
    can't model (Leafeon's Moss Rock, Kadabra's trade) only counts when there is no other way (the Leaf Stone)."""
    obtainable = [d for d in details if not _item_of(d) or _item_of(d) in ITEMS]
    modeled = [d for d in obtainable if not unmodeled(d)]
    return modeled or obtainable


def evolution_options_from_node(node, info):
    """[{"target", "item"}] for every evolution whose requirements are met; a target reachable without an item
    never spends one."""
    out = {}
    for evo in (node or {}).get("evolves_to", []):
        target = evo["species"]["name"]
        for d in usable_details(evo.get("evolution_details", [])):
            ok, item = detail_requirements(d, info)
            if ok and (target not in out or (out[target] and not item)):
                out[target] = item
    return [{"target": t, "item": i} for t, i in out.items()]


async def evolution_node(species_name):
    name = normalize_name(species_name)
    species = await get_species(name)
    chain = await get_evolution_chain(species.get("evolution_chain")) if species else None
    return find_evolution_node(chain, name) if chain else None
