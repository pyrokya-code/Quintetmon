"""Filters for `!box`: species names / Pokedex numbers plus the shiny and legendary flags.

    !box                      everything
    !box 3                    page 3
    !box pikachu              every Pikachu (partial names work: `pika`)
    !box pikachu, eevee 2     Pikachu OR Eevee, page 2
    !box #25                  Pokedex number 25
    !box -rattata             everything except Rattata (a leading - excludes)
    !box shiny                only shiny Pokemon (combine with names: `!box shiny eevee`)
    !box legendary            only legendary / mythical / paradox / Ultra Beast Pokemon

Filtering never renumbers anything: every line keeps its real Box Slot so `!withdraw`, `!swap` and `!release` keep working.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from pokebot.api import normalize_name
from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET


SHINY_WORDS = {"shiny", "shinies", "brillante", "brillantes", "shinys"}
LEGENDARY_WORDS = {"legendary", "legendaries", "legend", "legendario", "legendarios", "legendarias"}


@dataclass
class BoxFilter:
    page: int = 1
    include: list = field(default_factory=list)       # name fragments (any may match)
    exclude: list = field(default_factory=list)       # name fragments (none may match)
    numbers: set = field(default_factory=set)         # Pokedex numbers (any may match, together with the names)
    shiny: bool = False
    legendary: bool = False

    @property
    def active(self):
        return bool(self.include or self.exclude or self.numbers or self.shiny or self.legendary)

    def describe(self):
        parts = []
        if self.include or self.numbers:
            parts.append(", ".join([t for t in self.include] + [f"#{n}" for n in sorted(self.numbers)]))
        if self.exclude:
            parts.append("not " + ", ".join(self.exclude))
        if self.shiny:
            parts.append("shiny")
        if self.legendary:
            parts.append("legendary")
        return " | ".join(parts)


def parse_box_args(text):
    """Turns the raw text after `!box` into a BoxFilter. A bare number is the page; `#25` is a Pokedex number.
    Commas separate species, so multi-word names need no quotes (`!box great tusk, mr mime`)."""
    flt = BoxFilter()
    page_set = False
    for group in str(text or "").split(","):
        words, negate = [], False
        for tok in group.split():
            low = tok.lower()
            if tok.isdigit() and not page_set:
                flt.page, page_set = max(1, int(tok)), True
            elif re.fullmatch(r"#\d+", tok):
                flt.numbers.add(int(tok[1:]))
            elif low in SHINY_WORDS:
                flt.shiny = True
            elif low in LEGENDARY_WORDS:
                flt.legendary = True
            elif low.startswith("-") and len(low) > 1 and not words:
                negate = True
                words.append(low[1:])
            else:
                words.append(tok)
        term = normalize_name(" ".join(words)) if words else ""
        if term:
            (flt.exclude if negate else flt.include).append(term)
    flt.include = list(dict.fromkeys(flt.include))
    flt.exclude = list(dict.fromkeys(flt.exclude))
    return flt


def matches(row, flt):
    """True when a pokedex row (needs pokemon_id, pokemon_name, shiny) passes every part of the filter."""
    name = normalize_name(row["pokemon_name"])
    if flt.shiny and not row["shiny"]:
        return False
    if flt.legendary and row["pokemon_id"] not in ALL_LEGENDARY_MYTHICAL_SET:
        return False
    if any(term in name for term in flt.exclude):
        return False
    if flt.include or flt.numbers:
        by_name = any(term in name for term in flt.include)
        by_number = row["pokemon_id"] in flt.numbers
        if not (by_name or by_number):
            return False
    return True
