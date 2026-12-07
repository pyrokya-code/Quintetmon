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
# there is one (Hisuian Sliggoo -> Hisuian Goodra). A Pokemon with no form of a region can also take its evolution's form
# of that region, as a choice next to the normal one (Goomy -> Sliggoo or Hisuian Sliggoo, Pikachu -> Raichu or Alolan
# Raichu); one that has its own regional form doesn't (Vulpix -> Ninetales only: Alolan Ninetales is Alolan Vulpix's).
# Nincada's Shedinja (a bonus Pokemon in the games) isn't offered.
REGIONS = ("alola", "galar", "hisui", "paldea")
REGION_ADJ = {"alola": "Alolan", "galar": "Galarian", "hisui": "Hisuian", "paldea": "Paldean"}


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
    also into its evolutions' regional forms when it has no form of that region itself (extra choices). A regional Pokemon with an evolution of its own
    (Hisuian Sneasel's Sneasler, Galarian Meowth's Perrserker) doesn't take the normal line's (Weavile, Persian)."""
    region = regional_variant(form)
    own = set()
    if region:
        for evo in (node or {}).get("evolves_to", []):
            if any(regional_variant(_form_of(d)) == region for d in evo.get("evolution_details", [])):
                own.add(evo["species"]["name"])
    out = []
    for target in options:
        if region and await regional_form_exists(f"{target}-{region}"):
            target = f"{target}-{region}"
        elif own and target not in own:
            continue                                     # the normal line's evolution
        out.append(target)
    if not region:            # a normal Pokemon with no form of that region: its evolution's regional form as a choice
        for target in list(out):
            for r in REGIONS:
                if await regional_form_exists(f"{target}-{r}") and not await regional_form_exists(f"{normalize_name(species)}-{r}"):
                    out.append(f"{target}-{r}")
    return out


# every regional form PokeAPI has (its /pokemon list, Dec 2026): a fixed set, so evolving never waits on lookups that
# answer "not found" (they used to make every !evolve after a restart take seconds)
REGIONAL_FORMS = frozenset((
    "arcanine-hisui", "articuno-galar", "avalugg-hisui", "braviary-hisui", "corsola-galar", "darumaka-galar",
    "decidueye-hisui", "diglett-alola", "dugtrio-alola", "electrode-hisui", "exeggutor-alola", "farfetchd-galar",
    "geodude-alola", "golem-alola", "goodra-hisui", "graveler-alola", "grimer-alola", "growlithe-hisui",
    "lilligant-hisui", "linoone-galar", "marowak-alola", "meowth-alola", "meowth-galar", "moltres-galar",
    "mr-mime-galar", "muk-alola", "ninetales-alola", "persian-alola", "ponyta-galar", "qwilfish-hisui", "raichu-alola",
    "rapidash-galar", "raticate-alola", "rattata-alola", "samurott-hisui", "sandshrew-alola", "sandslash-alola",
    "sliggoo-hisui", "slowbro-galar", "slowking-galar", "slowpoke-galar", "sneasel-hisui", "stunfisk-galar",
    "typhlosion-hisui", "voltorb-hisui", "vulpix-alola", "weezing-galar", "wooper-paldea", "yamask-galar",
    "zapdos-galar", "zigzagoon-galar", "zoroark-hisui", "zorua-hisui",
))


async def regional_form_exists(name):
    """True when this regional form exists: PokeAPI's (REGIONAL_FORMS) or a custom one (custom/content.py)."""
    from pokebot.api import CUSTOM_POKEMON
    name = normalize_name(name)
    return name in REGIONAL_FORMS or name in CUSTOM_POKEMON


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


async def evolution_status(pokemon_id, level, gender):
    """What the Pokemon page shows about evolving: None when the line ends here, else {"ready": [evolution labels it
    can take now], "later": [{"target", "level", "gender"}: what each other evolution still needs]}."""
    base = await get_pokemon_base(pokemon_id)
    if not base:
        return None
    species = base.get("species") or base.get("name")
    node = await evolution_node(species)
    if not node or not node.get("evolves_to"):
        return None
    info = {"form": base.get("name"), "level": level or 1, "gender": gender}
    ready = await with_regional_forms(species, info["form"], evolution_options_from_node(node, info), node)
    region = regional_variant(info["form"])
    own = {evo["species"]["name"] for evo in node["evolves_to"]
           if region and any(regional_variant(_form_of(d)) == region for d in evo.get("evolution_details", []))}
    taken = {t.rsplit("-", 1)[0] if regional_variant(t) else t for t in ready}      # (sliggoo-hisui -> sliggoo)
    later = []
    for evo in node["evolves_to"]:
        target = evo["species"]["name"]
        if target in taken or (own and target not in own):
            continue
        needs = []
        for d in evo.get("evolution_details", []):
            if (d.get("trigger") or {}).get("name") == "shed":
                continue                                     # (Shedinja comes with Ninjask)
            form = _form_of(d)
            if form and regional_variant(form) != region:
                continue                                     # another form's evolution
            want = {1: GENDER_FEMALE, 2: GENDER_MALE}.get(d.get("gender"))
            needs.append({"level": d.get("min_level") if (d.get("min_level") or 0) > info["level"] else None,
                          "gender": want if want and want != gender else None})
        if not needs:
            continue
        need = min(needs, key=lambda n: (n["gender"] is not None, n["level"] or 0))   # the easiest way there
        label = evolution_label(f"{target}-{region}" if region and await regional_form_exists(f"{target}-{region}") else target)
        later.append({"target": label, **need})
    return {"ready": [evolution_label(t) for t in ready], "later": later}

