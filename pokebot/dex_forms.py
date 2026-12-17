"""The Pokedex page's other forms of a species: its Megas, Primal, regional forms, Origin / Therian / Rotom appliances...
every PokeAPI variety that shares its National Dex number, as the game has it.

Left out: looks the game never uses (Gigantamax, Totem, Pikachu's caps and costumes, Let's Go starters, Eternamax),
duplicates (Zygarde's Power Construct entries, Battle Bond Greninja: the same Pokemon) and Megas no stone in the game
gives yet (`gamedata.MEGA_STONES`). Pictures are PokeAPI's, as everywhere else in the Pokedex (no official art).
"""

from __future__ import annotations

import asyncio
from collections import OrderedDict

from pokebot.api import API, cached_lookup, get_pokemon_base, move_title, normalize_name, species_label
from pokebot.gamedata import MEGA_BY_MOVE, MEGA_STONES, PRIMAL_ORBS

MAX_FORMS = 20
SKIP_WORDS = ("-gmax", "-totem", "-cap", "-starter", "-eternamax", "-power-construct", "-cosplay")
SKIP = {"pikachu-rock-star", "pikachu-belle", "pikachu-pop-star", "pikachu-phd", "pikachu-libre", "greninja-battle-bond"}

# a Mega / Primal / Ultra Burst form -> the item it takes (the page names it)
FORM_ITEMS = {form: stone for stone, (_species, form) in MEGA_STONES.items()}
FORM_ITEMS["meowstic-female-mega"] = "meowsticite"     # one stone, a Mega for each gender (core.mega_info)
FORM_ITEMS.update({form: orb for orb, (_species, form) in PRIMAL_ORBS.items()})
FORM_ITEMS["necrozma-ultra"] = "ultranecrozium-z"
FORM_ITEMS.update({"zacian-crowned": "rusted-sword", "zamazenta-crowned": "rusted-shield",
                   "giratina-origin": "griseous-core", "dialga-origin": "adamant-crystal",
                   "palkia-origin": "lustrous-globe", "ogerpon-wellspring-mask": "wellspring-mask",
                   "ogerpon-hearthflame-mask": "hearthflame-mask", "ogerpon-cornerstone-mask": "cornerstone-mask"})
# Megas the game has: by a stone, or by a move (Rayquaza: Dragon Ascent)
USABLE_MEGAS = set(FORM_ITEMS) | {form for form, _move in MEGA_BY_MOVE.values()}
BY_MOVE = {form: move for form, move in MEGA_BY_MOVE.values()}

REGIONS = {"alola": ("Alolan", "de Alola"), "galar": ("Galarian", "de Galar"), "hisui": ("Hisuian", "de Hisui"),
           "paldea": ("Paldean", "de Paldea")}
# the Spanish word of a form's name, when the game's Spanish name is known; any other stays as in English
FORM_WORDS_ES = {
    "heat": "Calor", "wash": "Lavado", "frost": "Frío", "fan": "Ventilador", "mow": "Corte", "therian": "Tótem",
    "incarnate": "Avatar", "origin": "Origen", "sky": "Cielo", "land": "Tierra", "unbound": "Desatado",
    "resolute": "Brío", "attack": "Ataque", "defense": "Defensa", "speed": "Velocidad", "normal": "Normal",
    "black": "Negro", "white": "Blanco", "dusk mane": "Melena Crepuscular", "dawn wings": "Alas del Alba",
    "ultra": "Ultra", "ice": "Jinete Glacial", "shadow": "Jinete Espectral", "rapid strike": "Fluido",
    "single strike": "Brusco", "busted": "Descubierta", "blade": "Filo", "shield": "Escudo", "zen": "Daruma",
    "galar zen": "Daruma de Galar", "school": "Banco", "hangry": "Voraz", "pirouette": "Danza", "aria": "Lírica",
    "hero": "Heroica", "complete": "Completa", "10": "10 %", "10%": "10 %", "50": "50 %", "ice rider": "Jinete Glacial", "shadow rider": "Jinete Espectral", "ash": "Ash", "sunny": "Sol",
    "rainy": "Lluvia", "snowy": "Nieve", "gulping": "Tragona", "gorging": "Glotona", "noice": "Cara Deshielo",
    "midnight": "Nocturna", "midday": "Diurna", "dusk": "Crepuscular", "own tempo": "Ritmo Propio",
    "crowned": "Suprema", "terastal": "Teracristal", "stellar": "Astral", "combat breed": "Raza Combatiente",
    "blaze breed": "Raza Ardiente", "aqua breed": "Raza Acuática", "low key": "Grave", "amped": "Aguda",
    "plant": "Planta", "sandy": "Arena", "trash": "Basura", "overcast": "Encapotado", "sunshine": "Soleado",
    "red striped": "Raya Roja", "blue striped": "Raya Azul", "white striped": "Raya Blanca",
    "baile": "Apasionado", "pom pom": "Animado", "pau": "Plácido", "sensu": "Refinado",
}

def _form_labels():
    from pokebot.formchange import FORMS
    return {f["slug"]: f["label"] for data in FORMS.values() for f in data["forms"].values()}


_FORM_LABELS = _form_labels()
VARIETY_CACHE = OrderedDict()


def _slim_varieties(d):
    return [v["pokemon"]["name"] for v in d.get("varieties") or [] if (v.get("pokemon") or {}).get("name")]


async def varieties(species):
    """PokeAPI's varieties of a species (its default form first), cached like every other lookup."""
    name = normalize_name(species)
    return await cached_lookup(VARIETY_CACHE, "varieties1", name, f"{API}/pokemon-species/{name}", _slim_varieties) or []


def shown(slug):
    """Whether the Pokedex lists this variety as a form."""
    if slug in SKIP or any(w in slug for w in SKIP_WORDS):
        return False
    if "-mega" in slug and slug not in USABLE_MEGAS:      # a Mega no stone gives yet
        return False
    return True


def labels(slug, species):
    """("Mega Charizard X", "Mega-Charizard X"), ("Alolan Raichu", "Raichu de Alola"), ("Rotom (Heat)", "Rotom
    (Calor)"): a form's name in English and Spanish."""
    from pokebot.engine.core import mega_label
    from pokebot.i18n import tr
    from pokebot.profiles import FORM_NAMES, _es_label
    species = normalize_name(species)
    en_species = species_label(species)
    es_species = tr(en_species, "es")
    if slug in FORM_NAMES:
        return FORM_NAMES[slug]
    named = _FORM_LABELS.get(slug)                      # formchange.FORMS' names ("Dusk Mane", "Ice Rider", "10%")
    if named:
        return f"{en_species} ({named})", f"{es_species} ({FORM_WORDS_ES.get(named.lower(), named)})"
    sex = ""
    parts = slug.removeprefix(species).strip("-").split("-") if slug.startswith(species) else slug.split("-")[1:]
    if "male" in parts or "female" in parts:
        sex = " ♀" if "female" in parts else " ♂"
        parts = [p for p in parts if p not in ("male", "female")]
    if "mega" in parts:
        label = mega_label(slug)
        return label + sex, _es_label(label) + sex
    if parts[:1] == ["primal"]:
        return f"Primal {en_species}", f"{es_species} Primigenio"
    if parts[:1] == ["ultra"]:
        return f"Ultra {en_species}", f"Ultra-{es_species}"
    region = next((p for p in parts if p in REGIONS), None)
    rest = " ".join(p for p in parts if p != region)
    if region:
        adj, de = REGIONS[region]
        extra_en = f" ({rest.title()})" if rest else ""
        extra_es = f" ({FORM_WORDS_ES.get(rest, rest.title())})" if rest else ""
        return f"{adj} {en_species}{extra_en}{sex}", f"{es_species} {de}{extra_es}{sex}"
    if not rest:
        return en_species + sex, es_species + sex
    return f"{en_species} ({rest.title()}){sex}", f"{es_species} ({FORM_WORDS_ES.get(rest, rest.title())}){sex}"


async def forms_json(base, lang, shiny=False):
    """The species' other forms for its Pokedex page: [{"key", "name", "types", "stats", "total", "abilities",
    "hidden_abilities", "sprite", "sprite_shiny" (only when the trainer has the species shiny), "item": {"name",
    "icon"} (the Mega Stone, orb or item it takes) or "move" (Mega Rayquaza's Dragon Ascent)}]. [] when it has none
    or the data can't load."""
    from pokebot.activity_api import item_icon_src, sprite_url
    from pokebot.items import item_icon_url, item_name
    species = base.get("species") or base["name"]
    try:
        names = await varieties(species)
    except Exception:
        return []
    slugs = [s for s in names if s != base["name"] and shown(s)][:MAX_FORMS]
    if not slugs:
        return []
    datas = await asyncio.gather(*(get_pokemon_base(s) for s in slugs), return_exceptions=True)
    es = lang == "es"
    def sig(d):
        return (tuple(d["types"]), tuple(sorted(d["stats"].items())), tuple(d.get("std_abilities") or ()),
                tuple(d.get("hidden_abilities") or ()), d.get("front"))
    seen = {sig(base)}
    out = []
    for slug, data in zip(slugs, datas):
        if not isinstance(data, dict) or not data.get("stats"):
            continue
        if sig(data) in seen:                            # the same Pokemon under another name
            continue
        seen.add(sig(data))
        name = labels(slug, species)[1 if es else 0]
        entry = {"key": slug, "name": name, "types": list(data["types"]), "stats": data["stats"],
                 "total": sum(data["stats"].values()), "abilities": list(data.get("std_abilities") or []),
                 "hidden_abilities": list(data.get("hidden_abilities") or []),
                 "sprite": sprite_url(data.get("front")) or sprite_url(base.get("front"))}
        if shiny and data.get("front_shiny"):
            entry["sprite_shiny"] = sprite_url(data["front_shiny"])
        if slug in FORM_ITEMS:
            stone = FORM_ITEMS[slug]
            entry["item"] = {"name": item_name(stone), "icon": item_icon_src(item_icon_url(stone))}
        elif slug in BY_MOVE:
            entry["move"] = move_title(BY_MOVE[slug])
        out.append(entry)
    return out
