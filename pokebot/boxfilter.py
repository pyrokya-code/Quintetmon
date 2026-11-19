"""Filters for `!box`: species names / Pokedex numbers plus the shiny and legendary flags.

    !box                      everything
    !box 3                    page 3
    !box pikachu              every Pikachu (partial names work: `pika`)
    !box pikachu, eevee 2     Pikachu OR Eevee, page 2
    !box #25                  Pokedex number 25
    !box -rattata             everything except Rattata (a leading - excludes)
    !box shiny                only shiny Pokemon (combine with names: `!box shiny eevee`)
    !box legendary            only legendary / mythical / paradox / Ultra Beast Pokemon
    !box item                 only Pokemon holding an item (`noitem`: holding nothing); Spanish `objeto` / `sinobjeto`
    !box item:leftovers       holding that item (partial names work: `item:orb`); Spanish `objeto:leftovers`
    !box sort:level           sorted (see SORTS): level, dex, name, nature, ability, iv, ev, shiny, item, recent
    !box sort:level:asc       ... in the other direction (asc / desc); Spanish: `orden:nivel`, `orden:nivel:asc`

Filtering and sorting never renumber anything: every line keeps its real Box Slot so `!withdraw`, `!swap` and `!release` keep working.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from pokebot.api import normalize_name
from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET


SORT_PREFIXES = ("sort:", "orden:", "ordenar:")
ASC_WORDS, DESC_WORDS = {"asc", "up", "ascendente", "menor"}, {"desc", "down", "descendente", "mayor"}


def _json_total(text):
    try:
        return sum((json.loads(text or "{}") or {}).values())
    except (TypeError, ValueError, AttributeError):
        return 0


# key -> (row -> sort value, default "highest first", display name). Ties keep the Box Slot order.
SORTS = {
    "level":   (lambda r: r["level"] or 0, True, "level"),
    "dex":     (lambda r: r["pokemon_id"], False, "Pokedex number"),
    "name":    (lambda r: normalize_name(r["pokemon_name"]), False, "name"),
    "nature":  (lambda r: (r["nature"] or "").lower(), False, "nature"),
    "ability": (lambda r: (r["ability"] or "").lower(), False, "ability"),
    "iv":      (lambda r: _json_total(r.get("ivs")), True, "IV total"),
    "ev":      (lambda r: _json_total(r.get("evs")), True, "EV total"),
    "shiny":   (lambda r: int(bool(r["shiny"])), True, "shiny"),
    "item":    (lambda r: (0, held_name(r)) if r.get("held_item") else (1, ""), False, "held item"),
    "recent":  (lambda r: r.get("id") or 0, True, "newest"),
    "slot":    (lambda r: r.get("box_slot") or 0, False, "box slot"),
}
SORT_LABELS_ES = {"level": "nivel", "dex": "número de Pokédex", "name": "nombre", "nature": "naturaleza",
                  "ability": "habilidad", "iv": "total de IV", "ev": "total de EV", "shiny": "shiny", "recent": "más recientes",
                  "item": "objeto equipado",
                  "slot": "espacio de caja"}
SORT_ALIASES = {
    "lvl": "level", "lv": "level", "nivel": "level", "nv": "level",
    "pokedex": "dex", "number": "dex", "num": "dex", "numero": "dex", "id": "dex",
    "nombre": "name", "species": "name", "especie": "name",
    "naturaleza": "nature",
    "habilidad": "ability",
    "ivs": "iv", "evs": "ev",
    "variocolor": "shiny", "brillante": "shiny",
    "new": "recent", "newest": "recent", "latest": "recent", "reciente": "recent", "recientes": "recent", "nuevo": "recent",
    "nuevos": "recent",
    "box": "slot", "caja": "slot", "espacio": "slot",
    "objeto": "item", "items": "item", "held": "item",
}


def held_name(row):
    from pokebot.items import item_name
    return item_name(row.get("held_item")).lower() if row.get("held_item") else ""


def sort_key_of(word):
    word = normalize_name(word)
    return word if word in SORTS else SORT_ALIASES.get(word)


SHINY_WORDS = {"shiny", "shinies", "brillante", "brillantes", "shinys"}
LEGENDARY_WORDS = {"legendary", "legendaries", "legend", "legendario", "legendarios", "legendarias"}
HELD_WORDS = {"item", "items", "held", "objeto", "objetos", "equipado", "equipados"}
NO_HELD_WORDS = {"noitem", "no-item", "sinobjeto", "sin-objeto", "unheld"}
ITEM_PREFIXES = ("item:", "objeto:", "held:")


@dataclass
class BoxFilter:
    page: int = 1
    include: list = field(default_factory=list)       # name fragments (any may match)
    exclude: list = field(default_factory=list)       # name fragments (none may match)
    numbers: set = field(default_factory=set)         # Pokedex numbers (any may match, together with the names)
    shiny: bool = False
    legendary: bool = False
    held: bool = None                                 # True: holding something, False: holding nothing, None: either
    item: str = None                                  # part of a held item's name ("leftovers", "orb")
    sort: str = None                                  # key of SORTS, or None for the Box Slot order
    descending: bool = None                           # None = that sort's natural direction
    bad_sort: str = None                              # the text of an unknown sort, to tell the player

    @property
    def active(self):
        return bool(self.include or self.exclude or self.numbers or self.shiny or self.legendary
                    or self.held is not None or self.item)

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
        if self.item:
            parts.append(f"holding {self.item}")
        elif self.held is not None:
            parts.append("holding an item" if self.held else "no item")
        return " | ".join(parts)

    @property
    def sort_descending(self):
        return SORTS[self.sort][1] if self.descending is None else self.descending

    def describe_sort(self, lang="en"):
        """The box header line, e.g. "Sorted by **level**, highest first. ", in `lang`; "" when unsorted."""
        if not self.sort:
            return ""
        es = lang == "es"
        label = SORT_LABELS_ES[self.sort] if es else SORTS[self.sort][2]
        down = self.sort_descending
        if self.sort in ("name", "nature", "ability", "item"):
            direction = "Z-A" if down else "A-Z"
        elif self.sort in ("shiny", "recent"):
            direction = ("primero" if down else "al final") if es else ("shown first" if down else "shown last")
        else:
            direction = ("de mayor a menor" if down else "de menor a mayor") if es else ("highest first" if down else "lowest first")
        return f"{'Ordenado por' if es else 'Sorted by'} **{label}**, {direction}. "


def parse_box_args(text):
    """Turns the raw text after `!box` into a BoxFilter. A bare number is the page; `#25` is a Pokedex number.
    Commas separate species, so multi-word names need no quotes (`!box great tusk, mr mime`)."""
    flt = BoxFilter()
    page_set = False
    for group in str(text or "").split(","):
        words, negate = [], False
        for tok in group.split():
            low = tok.lower()
            if low.startswith(ITEM_PREFIXES):
                wanted = normalize_name(low.split(":", 1)[1])
                if wanted:
                    flt.item = wanted
                else:
                    flt.held = True
                continue
            if low in HELD_WORDS:
                flt.held = True
                continue
            if low in NO_HELD_WORDS:
                flt.held = False
                continue
            if low.startswith(SORT_PREFIXES):
                key, _, direction = low.split(":", 1)[1].partition(":")
                flt.sort = sort_key_of(key) if key else None
                if flt.sort is None:
                    flt.bad_sort = key or low
                elif direction in ASC_WORDS or direction in DESC_WORDS:
                    flt.descending = direction in DESC_WORDS
                continue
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
    held = row.get("held_item")
    if flt.held is not None and bool(held) != flt.held:
        return False
    if flt.item and not (held and (flt.item in held or flt.item in normalize_name(held_name(row)))):
        return False
    if any(term in name for term in flt.exclude):
        return False
    if flt.include or flt.numbers:
        by_name = any(term in name for term in flt.include)
        by_number = row["pokemon_id"] in flt.numbers
        if not (by_name or by_number):
            return False
    return True


def sort_rows(rows, flt):
    """Rows in the filter's order (Box Slot order when no sort is set). Never changes the rows themselves."""
    rows = sorted(rows, key=lambda r: r.get("box_slot") or 0)
    if not flt.sort:
        return rows
    value = SORTS[flt.sort][0]
    return sorted(rows, key=value, reverse=flt.sort_descending)          # stable: ties stay in Box Slot order
