"""Where a Pokemon was met (`pokedex.met`), shown in its summary under the Original Trainer.

    route:<key>   caught exploring a route (wild.find_route keys: "wild-area", "fire", "region-kanto", "egg-field")
    legendary     caught in a legendary encounter        dev      a developer's test battle
    egg           hatched                                starter  the starter
    raid          a raid's catch                         boss     a world boss's first-win gift
    gym           a gym's gift                           pass     a battle pass reward
    gift          given by hand (developers, presets)
Kept through trades, gifts, the market and fusions (KEPT / FUSION_KEEP). Older Pokemon have none (nothing shown).
"""

from __future__ import annotations

SPECIAL_ROUTES = {"Legendary Encounter": "legendary", "Dev Battle": "dev"}
LABELS = {          # key -> (English, Spanish)
    "legendary": ("Legendary encounter", "Encuentro legendario"),
    "dev": ("Developer test battle", "Combate de prueba"),
    "egg": ("Hatched from an egg", "Nació de un huevo"),
    "starter": ("Starter Pokémon", "Pokémon inicial"),
    "raid": ("Raid", "Raid"),
    "boss": ("World boss reward", "Premio de jefe mundial"),
    "gym": ("Gym reward", "Premio de gimnasio"),
    "pass": ("Battle pass reward", "Premio del pase de batalla"),
    "gift": ("Gift", "Regalo"),
}


def of_route(route):
    """The met key of a wild Pokemon found on `route` (a find_route dict, or a special one with only a name)."""
    if route.get("key"):
        return f"route:{route['key']}"
    return SPECIAL_ROUTES.get(route.get("name"), "wild")


def label(met, lang="en"):
    """The met location as the summary shows it, or None when unknown."""
    if not met:
        return None
    es = lang == "es"
    if met in LABELS:
        return LABELS[met][1 if es else 0]
    if met == "wild":
        return "Salvaje" if es else "In the wild"
    if not met.startswith("route:"):
        return None
    key = met[6:]
    from pokebot.route_data import EGG_ROUTES, OLD_EGG_KEYS, REGION_ROUTES, egg_route_name
    if key == "wild-area":
        return "Explorando: todos los Pokémon" if es else "Exploring: every Pokémon"
    if key.startswith("region-"):
        name = next((n for k, n, _lo, _hi in REGION_ROUTES if k == key[7:]), key[7:].title())
        return f"Región {name}" if es else f"{name} region"
    if key.startswith("egg-"):
        k = OLD_EGG_KEYS.get(key[4:], key[4:])
        groups = next((g for ek, g in EGG_ROUTES if ek == k), None)
        return egg_route_name(groups, lang) if groups else key
    from pokebot.locales.aliases_es import type_name
    name = type_name(key.title(), lang)
    return f"Ruta de tipo {name}" if es else f"{name} route"
