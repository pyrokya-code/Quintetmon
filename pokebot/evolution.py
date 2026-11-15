"""Evolution rules: item / level / condition checks used by !evolve and after battles."""

from __future__ import annotations

import datetime

from pokebot.api import get_evolution_chain, get_species, normalize_name, species_label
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
}


for _slug, _d in EVOLUTION_ITEMS.items():
    ITEMS[_slug] = {**_d, "slug": _slug, "category": "evolution"}


del _slug, _d


async def check_item_evolution(name, owned_slugs):
    """Matches an evolution unlocked by any owned item, whether PokeAPI lists its trigger as "use-item"
    (stones, sweets, Peat Block...) or "trade" with a held item (Metal Coat, Protector, Reaper Cloth...).
    Trading isn't modelled, so owning the item is treated as sufficient on its own."""
    if not owned_slugs:
        return None, None
    name = normalize_name(name)
    species = await get_species(name)
    chain = await get_evolution_chain(species.get("evolution_chain")) if species else None
    node = find_evolution_node(chain, name) if chain else None
    if not node:
        return None, None
    for evo in node.get("evolves_to", []):
        for d in evo.get("evolution_details", []):
            trigger = (d.get("trigger") or {}).get("name")
            if trigger not in ("use-item", "trade"):
                continue
            item_field = d.get("item") or d.get("held_item")
            slug = normalize_name((item_field or {}).get("name", "")) if item_field else None
            if slug and slug in owned_slugs:
                return evo["species"]["name"], slug
    return None, None


# ---- evolution -------------------------------------------------------
UNSUPPORTED_EVO_CONDITIONS = ("item", "held_item", "known_move", "known_move_type", "location", "min_affection",
                              "min_beauty", "needs_overworld_rain", "party_species", "party_type",
                              "relative_physical_stats", "turn_upside_down", "trade_species")


def evolution_ready(detail, level, friendship, gender):
    """True if a level-up evolution's requirements are met (items/locations/trades aren't modelled)."""
    if (detail.get("trigger") or {}).get("name") != "level-up":
        return False
    if any(detail.get(k) for k in UNSUPPORTED_EVO_CONDITIONS):
        return False
    if detail.get("min_level") and level < detail["min_level"]:
        return False
    if detail.get("min_happiness") and friendship < detail["min_happiness"]:       # PokeAPI key is min_happiness
        return False
    if detail.get("gender") and {1: GENDER_FEMALE, 2: GENDER_MALE}.get(detail["gender"]) != gender:
        return False
    tod, hour = detail.get("time_of_day"), datetime.datetime.now().hour
    night = hour < 6 or hour >= 18
    if (tod == "day" and night) or (tod == "night" and not night):
        return False
    return True


async def check_pokemon_evolution(name, level, friendship, gender=None):
    name = normalize_name(name)
    species = await get_species(name)
    chain = await get_evolution_chain(species.get("evolution_chain")) if species else None
    if not chain:
        return None, f"**{species_label(name)}** has no known evolutions."
    node = find_evolution_node(chain, name)
    if not node or not node.get("evolves_to"):
        return None, f"**{species_label(name)}** cannot evolve."
    for evo in node["evolves_to"]:
        if any(evolution_ready(d, level, friendship, gender) for d in evo.get("evolution_details", [])):
            return evo["species"]["name"], None
    return None, f"**{species_label(name)}** doesn't meet the requirements to evolve yet."
