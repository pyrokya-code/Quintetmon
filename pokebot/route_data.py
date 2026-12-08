"""The explore routes besides the type trails (wild.find_route): regions and egg groups. No imports, so i18n can
read the names without importing the wild code."""

REGION_ROUTES = (("kanto", "Kanto", 1, 151), ("johto", "Johto", 152, 251), ("hoenn", "Hoenn", 252, 386),
                 ("sinnoh", "Sinnoh", 387, 493), ("unova", "Unova", 494, 649), ("kalos", "Kalos", 650, 721),
                 ("alola", "Alola", 722, 809), ("galar", "Galar", 810, 905), ("paldea", "Paldea", 906, 1025))
# The egg groups' own names (the same as the Box filter's, app.js).
EGG_GROUP_NAMES = {
    "monster": ("Monster", "Monstruo"), "water1": ("Water 1", "Agua 1"), "water2": ("Water 2", "Agua 2"),
    "water3": ("Water 3", "Agua 3"), "bug": ("Bug", "Bicho"), "flying": ("Flying", "Volador"), "ground": ("Field", "Campo"),
    "fairy": ("Fairy", "Hada"), "plant": ("Grass", "Planta"), "humanshape": ("Human-Like", "Humanoide"),
    "mineral": ("Mineral", "Mineral"), "indeterminate": ("Amorphous", "Amorfo"), "ditto": ("Ditto", "Ditto"),
    "dragon": ("Dragon", "Dragón"), "no-eggs": ("Undiscovered", "Desconocido"),
}
# 14 egg groups (Undiscovered isn't a route: without the legends it is only babies, Unown, Nidorina / Nidoqueen, the
# Galar fossils and Gimmighoul) in 6 routes, each named by its real egg groups. Species, Gen 9, without legendaries,
# mythicals, paradox Pokemon and Ultra Beasts (wild.route_pool leaves them out): Field 278 (the biggest egg group, on
# its own), then the most even split of the other 13 into 5 (searched over every split, Dec 2026): Monster + Bug 172,
# Water 1 + Fairy 174, Water 2 + Human-Like + Dragon 174, Water 3 + Flying + Amorphous 171, Grass + Mineral + Ditto 172.
EGG_ROUTES = (("field", ("ground",)), ("monster-bug", ("monster", "bug")), ("water-fairy", ("water1", "fairy")),
              ("water-human-dragon", ("water2", "humanshape", "dragon")),
              ("water-flying-amorphous", ("water3", "flying", "indeterminate")),
              ("grass-mineral-ditto", ("plant", "mineral", "ditto")))
# the routes before that split (a hunt saved then still finds a route): the closest one now
OLD_EGG_KEYS = {"water": "water-fairy", "bug-grass": "monster-bug", "monster-dragon": "monster-bug",
                "flying-fairy": "water-flying-amorphous", "human-amorphous": "water-human-dragon"}


def egg_route_label(groups, lang="en"):
    """"Water 1 · Water 2 · Water 3": the route's egg groups by their own names."""
    return " · ".join(EGG_GROUP_NAMES[g][1 if lang == "es" else 0] for g in groups)


def egg_route_name(groups, lang="en"):
    """The route's name in battles: "Field Egg Group", "Bug · Grass Egg Groups" (Spanish: "Grupo(s) Huevo ...")."""
    label = egg_route_label(groups, lang)
    if lang == "es":
        return f"{'Grupos' if len(groups) > 1 else 'Grupo'} Huevo {label}"
    return f"{label} Egg Group{'s' if len(groups) > 1 else ''}"
