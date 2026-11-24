"""Evolution rules: which evolutions a Pokemon can take now (!evolve)."""

from __future__ import annotations

from pokebot.api import get_evolution_chain, get_species, normalize_name
from pokebot.builder import find_evolution_node
from pokebot.gamedata import GENDER_FEMALE, GENDER_MALE


# ---- evolution -------------------------------------------------------
# Simple on purpose: an evolution that happens at a level (Charmander at 16, Wurmple at 7, Cosmoem at 53) needs that
# level; any other way (stones and items, friendship, trades, moves, places, time of day...) needs nothing, !evolve
# is enough. The only other rule is gender (Gallade only from a male Kirlia, Froslass from a female Snorunt). When
# several evolutions are possible (Eevee, Tyrogue, Wurmple, Cosmoem...) the player picks one.
# Regional forms keep to their own line (Sneasler only from Hisuian Sneasel). Nincada's Shedinja (a bonus Pokemon in
# the games) isn't offered.
REGIONS = ("alola", "galar", "hisui", "paldea")


def regional_variant(name):
    """"hisui" for sneasel-hisui, None for sneasel / burmy-plant / rockruff-own-tempo."""
    parts = normalize_name(name or "").split("-")
    return next((p for p in parts[1:] if p in REGIONS), None)


def detail_requirements(detail, info):
    """True when one PokeAPI evolution_details entry is met. `info`: form (PokeAPI name of the Pokemon's form), level,
    gender. Only the level (when the entry has one) and the gender count."""
    if (detail.get("trigger") or {}).get("name") == "shed":
        return False
    form = (detail.get("required_pokemon_form") or {}).get("name") if isinstance(detail.get("required_pokemon_form"), dict) \
        else detail.get("required_pokemon_form")
    if form and regional_variant(form) != regional_variant(info.get("form")):
        return False                                     # e.g. Sneasler is for Hisuian Sneasel only
    if detail.get("min_level") and info["level"] < detail["min_level"]:
        return False
    if detail.get("gender") and {1: GENDER_FEMALE, 2: GENDER_MALE}.get(detail["gender"]) != info.get("gender"):
        return False
    return True


def evolution_options_from_node(node, info):
    """The species names of every evolution this Pokemon can take now."""
    out = []
    for evo in (node or {}).get("evolves_to", []):
        target = evo["species"]["name"]
        if target not in out and any(detail_requirements(d, info) for d in evo.get("evolution_details", [])):
            out.append(target)
    return out


async def evolution_node(species_name):
    name = normalize_name(species_name)
    species = await get_species(name)
    chain = await get_evolution_chain(species.get("evolution_chain")) if species else None
    return find_evolution_node(chain, name) if chain else None
