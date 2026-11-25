"""Evolution rules: which evolutions a Pokemon can take now (!evolve)."""

from __future__ import annotations

from pokebot.api import get_evolution_chain, get_pokemon_base, get_species, normalize_name, species_label
from pokebot.builder import find_evolution_node
from pokebot.gamedata import GENDER_FEMALE, GENDER_MALE


# ---- evolution -------------------------------------------------------
# Simple on purpose: an evolution that happens at a level (Charmander at 16, Wurmple at 7, Cosmoem at 53) needs that
# level; any other way (stones and items, friendship, trades, moves, places, time of day...) needs nothing, !evolve
# is enough. The only other rule is gender (Gallade only from a male Kirlia, Froslass from a female Snorunt). When
# several evolutions are possible (Eevee, Tyrogue, Wurmple, Cosmoem...) the player picks one.
# Regional forms keep to their own line (Sneasler only from Hisuian Sneasel) and evolve into their region's form when
# there is one (Hisuian Sliggoo -> Hisuian Goodra). The regional forms the games let a normal Pokemon evolve into
# (Goomy -> Hisuian Sliggoo, Pikachu -> Alolan Raichu...: REGIONAL_FROM_NORMAL) are offered next to the normal one.
# Nincada's Shedinja (a bonus Pokemon in the games) isn't offered.
REGIONS = ("alola", "galar", "hisui", "paldea")
REGION_ADJ = {"alola": "Alolan", "galar": "Galarian", "hisui": "Hisuian", "paldea": "Paldean"}
REGIONAL_FROM_NORMAL = {
    "pikachu": ("raichu-alola",), "exeggcute": ("exeggutor-alola",), "cubone": ("marowak-alola",),
    "koffing": ("weezing-galar",), "mime-jr": ("mr-mime-galar",), "goomy": ("sliggoo-hisui",),
    "rufflet": ("braviary-hisui",), "bergmite": ("avalugg-hisui",), "petilil": ("lilligant-hisui",),
    "quilava": ("typhlosion-hisui",), "dewott": ("samurott-hisui",), "dartrix": ("decidueye-hisui",),
}


def evolution_label(name):
    """"sliggoo-hisui" -> "Hisuian Sliggoo"; any other name as species_label shows it."""
    region = regional_variant(name)
    if region:
        base = "-".join(p for p in normalize_name(name).split("-") if p != region)
        return f"{REGION_ADJ[region]} {species_label(base)}"
    return species_label(name)


def _form_of(detail):
    f = detail.get("required_pokemon_form")
    return f.get("name") if isinstance(f, dict) else f


async def with_regional_forms(species, form, options, node=None):
    """The evolutions as PokeAPI names: a regional Pokemon's into its region's form when it has one; a normal one's
    also into the regional forms REGIONAL_FROM_NORMAL allows. A regional Pokemon with an evolution of its own
    (Hisuian Sneasel's Sneasler, Galarian Meowth's Perrserker) doesn't take the normal line's (Weavile, Persian)."""
    region = regional_variant(form)
    own = set()
    if region:
        for evo in (node or {}).get("evolves_to", []):
            if any(regional_variant(_form_of(d)) == region for d in evo.get("evolution_details", [])):
                own.add(evo["species"]["name"])
    out = []
    for target in options:
        if region and await get_pokemon_base(f"{target}-{region}"):
            target = f"{target}-{region}"
        elif own and target not in own:
            continue                                     # the normal line's evolution
        out.append(target)
    if not region:
        for alt in REGIONAL_FROM_NORMAL.get(normalize_name(species), ()):
            if alt.rsplit("-", 1)[0] in options and alt not in out:
                out.append(alt)
    return out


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
