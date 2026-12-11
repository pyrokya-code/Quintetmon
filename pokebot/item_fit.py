"""Which held items make sense on which Pokemon: the equip picker hides the ones that would do nothing on it.

    species items   Mega Stones, Primal orbs, Sinnoh's orbs / crystals, signature Z-Crystals, Zacian's / Zamazenta's,
                    Ogerpon's masks, Light Ball, Thick Club, Leek, Lucky Punch, Metal / Quick Powder, Soul Dew, the
                    Deep Sea items: only for their own species (any of its forms: "charizard" covers "charizard-mega-x").
    Eviolite        only on a Pokemon that can still evolve.
    the rest        anyone.

only(slug) -> the species names it's for (None: anyone); fits(slug, names, can_evolve).
"""

from __future__ import annotations

from pokebot.api import normalize_name
from pokebot.gamedata import LEGEND_ORBS, MEGA_STONES, PRIMAL_ORBS

ONLY = {}
for _slug, (_species, _form) in {**MEGA_STONES, **PRIMAL_ORBS}.items():
    ONLY[_slug] = (_species,)
for _slug, (_species, _types) in LEGEND_ORBS.items():
    ONLY[_slug] = (_species,)
ONLY.update({
    "adamant-crystal": ("dialga",), "lustrous-globe": ("palkia",), "griseous-core": ("giratina",),
    "rusted-sword": ("zacian",), "rusted-shield": ("zamazenta",),
    "wellspring-mask": ("ogerpon",), "hearthflame-mask": ("ogerpon",), "cornerstone-mask": ("ogerpon",),
    "light-ball": ("pikachu",), "thick-club": ("cubone", "marowak"), "leek": ("farfetchd", "sirfetchd"),
    "stick": ("farfetchd", "sirfetchd"), "lucky-punch": ("chansey",), "metal-powder": ("ditto",),
    "quick-powder": ("ditto",), "soul-dew": ("latios", "latias"), "deep-sea-tooth": ("clamperl",),
    "deep-sea-scale": ("clamperl",),
})
try:                                                       # the signature Z-Crystals (Pikanium Z: Pikachu...)
    from pokebot.zmoves import SIGNATURE_Z
    for _slug, _entry in SIGNATURE_Z.items():
        ONLY[_slug] = tuple(s.split("-ultra")[0] for s in _entry[0])    # Ultranecrozium Z: any Necrozma
except Exception:                                          # never a reason the items don't load
    pass

EVOLVING_ONLY = {"eviolite"}


def only(slug):
    """The species names this item is for, or None when anyone can use it."""
    return list(ONLY[slug]) if slug in ONLY else None


def names_of(poke, row=None):
    """The names an item's species can match: the species, its form, the row's name (normalized)."""
    forms = (poke or {}).get("forms") or {}
    out = {normalize_name(x) for x in ((poke or {}).get("species"), (poke or {}).get("name"), (row or {}).get("pokemon_name"),
                                         (forms.get("base") or {}).get("name")) if x}
    return sorted(out)


def fits(slug, names, can_evolve=False):
    """Whether this held item does something on a Pokemon with these names."""
    if slug in EVOLVING_ONLY:
        return bool(can_evolve)
    species = ONLY.get(slug)
    if not species:
        return True
    return any(n == s or n.startswith(s + "-") for n in names for s in species)
