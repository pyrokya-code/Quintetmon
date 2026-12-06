"""The explore routes besides the type trails (wild.find_route): regions and egg groups. No imports, so i18n can
read the names without importing the wild code."""

REGION_ROUTES = (("kanto", "Kanto", 1, 151), ("johto", "Johto", 152, 251), ("hoenn", "Hoenn", 252, 386),
                 ("sinnoh", "Sinnoh", 387, 493), ("unova", "Unova", 494, 649), ("kalos", "Kalos", 650, 721),
                 ("alola", "Alola", 722, 809), ("galar", "Galar", 810, 905), ("paldea", "Paldea", 906, 1025))
# The 15 egg groups in 7 routes of a similar size that still make sense together (species, Gen 9): Field 278 (the
# biggest egg group on its own), Water 1-3 167, Bug & Grass 178, Monster, Dragon & Mineral 209, Flying & Fairy 137,
# Human-Like & Amorphous (and Ditto) 130, Undiscovered (babies and legends) 151.
EGG_ROUTES = (("field", "Field", ("ground",)), ("water", "Water", ("water1", "water2", "water3")),
              ("bug-grass", "Bug & Grass", ("bug", "plant")),
              ("monster-dragon", "Monster, Dragon & Mineral", ("monster", "dragon", "mineral")),
              ("flying-fairy", "Flying & Fairy", ("flying", "fairy")),
              ("human-amorphous", "Human-Like & Amorphous", ("humanshape", "indeterminate", "ditto")),
              ("undiscovered", "Undiscovered", ("no-eggs",)))
EGG_ROUTE_NAMES_ES = {"field": "Campo", "water": "Agua", "bug-grass": "Bicho y Planta",
                      "monster-dragon": "Monstruo, Dragón y Mineral", "flying-fairy": "Volador y Hada",
                      "human-amorphous": "Humanoide y Amorfo", "undiscovered": "Desconocido"}
