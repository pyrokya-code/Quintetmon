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
# One route per egg group, named by it, but Undiscovered (without the legends it is only babies, Unown, Nidorina /
# Nidoqueen, the Galar fossils and Gimmighoul) and Ditto (Ditto alone). wild.route_pool leaves out legendaries, mythicals, paradox
# Pokemon and Ultra Beasts. Sizes (species, Gen 9, Dec 2026): Field 278, Water 1 112, Bug 91, Grass 89, Mineral 84,
# Monster 81, Flying 73, Dragon 72, Human-Like 70, Fairy 64, Amorphous 63, Water 3 37, Water 2 34.
EGG_ROUTES = (("field", ("ground",)), ("monster", ("monster",)), ("water-1", ("water1",)), ("water-2", ("water2",)),
              ("water-3", ("water3",)), ("bug", ("bug",)), ("flying", ("flying",)), ("fairy", ("fairy",)),
              ("grass", ("plant",)), ("human-like", ("humanshape",)), ("mineral", ("mineral",)),
              ("amorphous", ("indeterminate",)), ("dragon", ("dragon",)))
# keys of earlier egg routes (a hunt saved then still finds a route): the closest one now
OLD_EGG_KEYS = {"water": "water-1", "bug-grass": "bug", "monster-dragon": "monster", "flying-fairy": "flying",
                "human-amorphous": "human-like", "monster-bug": "monster", "water-fairy": "water-1",
                "water-human-dragon": "water-2", "water-flying-amorphous": "water-3", "grass-mineral-ditto": "grass"}


def egg_route_label(groups, lang="en"):
    """"Water 1 · Water 2 · Water 3": the route's egg groups by their own names."""
    return " · ".join(EGG_GROUP_NAMES[g][1 if lang == "es" else 0] for g in groups)


def egg_route_name(groups, lang="en"):
    """The route's name in battles: "Field Egg Group", "Bug · Grass Egg Groups" (Spanish: "Grupo(s) Huevo ...")."""
    label = egg_route_label(groups, lang)
    if lang == "es":
        return f"{'Grupos' if len(groups) > 1 else 'Grupo'} Huevo {label}"
    return f"{label} Egg Group{'s' if len(groups) > 1 else ''}"
