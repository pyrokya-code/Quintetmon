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
# The 15 egg groups in 6 routes of a similar size (species, Gen 9, without legendaries, mythicals, paradox Pokemon and
# Ultra Beasts: wild.route_pool leaves them out), each named by its real egg groups: Field 278 (the biggest egg group,
# on its own), Water 1-3 165, Bug + Grass 178, Monster + Dragon + Mineral 209, Flying + Fairy 135, Human-Like +
# Amorphous + Ditto + Undiscovered 158 (Undiscovered without the legends is 28: babies, Unown, Nidorina / Nidoqueen,
# the Galar fossils, Gimmighoul - too few alone, and many of the babies are Human-Like families).
EGG_ROUTES = (("field", ("ground",)), ("water", ("water1", "water2", "water3")), ("bug-grass", ("bug", "plant")),
              ("monster-dragon", ("monster", "dragon", "mineral")), ("flying-fairy", ("flying", "fairy")),
              ("human-amorphous", ("humanshape", "indeterminate", "ditto", "no-eggs")))


def egg_route_label(groups, lang="en"):
    """"Water 1 · Water 2 · Water 3": the route's egg groups by their own names."""
    return " · ".join(EGG_GROUP_NAMES[g][1 if lang == "es" else 0] for g in groups)


def egg_route_name(groups, lang="en"):
    """The route's name in battles: "Field Egg Group", "Bug · Grass Egg Groups" (Spanish: "Grupo(s) Huevo ...")."""
    label = egg_route_label(groups, lang)
    if lang == "es":
        return f"{'Grupos' if len(groups) > 1 else 'Grupo'} Huevo {label}"
    return f"{label} Egg Group{'s' if len(groups) > 1 else ''}"
