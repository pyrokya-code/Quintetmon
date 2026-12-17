"""Filters for `!box`: species names / Pokedex numbers plus the shiny and legendary flags.

    !box                      everything
    !box 3                    page 3
    !box pikachu              every Pikachu (partial names work: `pika`); a nickname matches too (`!box sparky`)
    !box pikachu, eevee 2     Pikachu OR Eevee, page 2
    !box #25                  Pokedex number 25
    !box -rattata             everything except Rattata (a leading - excludes)
    !box shiny                only shiny Pokemon (combine with names: `!box shiny eevee`)
    !box legendary            only legendary / mythical / paradox / Ultra Beast Pokemon
    !box baby                 only baby Pokemon (Pichu, Cleffa, Magby...: BABIES); Spanish `bebe`
    !box gift                 only 🎁 reward Pokemon (battle pass, first-win prizes: no_breed); Spanish `regalo`
    !box item                 only Pokemon holding an item (`noitem`: holding nothing); Spanish `objeto` / `sinobjeto`
    !box item:leftovers       holding that item (partial names work: `item:orb`); Spanish `objeto:leftovers`
    !box ability:levitate     that ability (partial names work); Spanish `habilidad:`; `ha` / `oculta`: hidden ability only
    !box nature:adamant       that nature; Spanish `naturaleza:`
    !box region:kanto         that region (its National Dex range; forms count where their species is from); also
                              `gen:1`...`gen:9`; Spanish `región:` / `generacion:`
    !box egg:field            that egg group (field, monster, water1, human-like...); Spanish `huevo:campo`
    !box move:earthquake      species that can learn that move (level-up at any level, TM, tutor, egg); partial names
                              work (`move:quake`); Spanish `aprende:` / `movimiento:`
    !box male / female        by gender; Spanish `macho` / `hembra`
    !box 6iv                  at least 6 (5, 4...) IVs at 31; 0iv: none at 31
    !box iv>=150              IV total compared (>=, <=, >, <, =)
    !box atk:0  spe>=30       one stat's IV (hp atk def spa spd spe)
    !box lv>=50               level compared (lv, nivel)
    !box !legendary  !shiny   a leading ! excludes whatever the word means (`!egg:field`, `!nature:jolly`, `!ha`,
                              `!female`, `!6iv`, `!pikachu`...); `-name` excludes a name too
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
from pokebot.route_data import REGION_ROUTES


SORT_PREFIXES = ("sort:", "orden:", "ordenar:")
ASC_WORDS, DESC_WORDS = {"asc", "up", "ascendente", "menor"}, {"desc", "down", "descendente", "mayor"}


def _json_total(text):
    if isinstance(text, dict):
        return sum(text.values())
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
ABILITY_PREFIXES = ("ability:", "habilidad:", "hab:")
NATURE_PREFIXES = ("nature:", "naturaleza:", "nat:")
EGG_PREFIXES = ("egg:", "huevo:", "eggs:", "huevos:")
REGION_PREFIXES = ("region:", "región:", "reg:", "gen:", "generation:", "generacion:", "generación:")
REGIONS = {k: (name, lo, hi) for k, name, lo, hi in REGION_ROUTES}
MOVE_PREFIXES = ("move:", "mov:", "learns:", "learn:", "aprende:", "movimiento:", "mv:")
# PokeAPI's egg group slugs, by every name a player may type (English and Spanish, as normalize_name leaves them)
EGG_GROUPS = ("monster", "water1", "bug", "flying", "ground", "fairy", "plant", "humanshape", "water3", "mineral",
              "indeterminate", "water2", "ditto", "dragon", "no-eggs")
EGG_ALIASES = {
    "water-1": "water1", "water-2": "water2", "water-3": "water3", "agua1": "water1", "agua-1": "water1",
    "agua2": "water2", "agua-2": "water2", "agua3": "water3", "agua-3": "water3",
    "field": "ground", "campo": "ground", "grass": "plant", "planta": "plant", "human-like": "humanshape",
    "humanlike": "humanshape", "human": "humanshape", "humanoide": "humanshape", "amorphous": "indeterminate",
    "amorfo": "indeterminate", "monstruo": "monster", "bicho": "bug", "volador": "flying", "hada": "fairy",
    "dragon": "dragon", "undiscovered": "no-eggs", "none": "no-eggs", "desconocido": "no-eggs", "ninguno": "no-eggs",
    "noeggs": "no-eggs", "sin-huevos": "no-eggs",
}


def region_of(word):
    """'kanto' / 'Kanto' / '1' / 'gen1' -> 'kanto'; None when unknown."""
    word = normalize_name(word).replace("gen", "").replace("-", "")
    if word.isdigit():
        n = int(word)
        return REGION_ROUTES[n - 1][0] if 1 <= n <= len(REGION_ROUTES) else None
    return word if word in REGIONS else None


def egg_group_of(word):
    word = normalize_name(word)
    return word if word in EGG_GROUPS else EGG_ALIASES.get(word)


HIDDEN_WORDS = {"ha", "hidden", "oculta", "hiddenability"}
GIFT_WORDS = {"gift", "gifts", "reward", "rewards", "regalo", "regalos", "recompensa", "recompensas", "🎁"}
BABY_WORDS = {"baby", "babies", "bebe", "bebes", "bebé", "bebés"}
# the baby Pokemon (PokeAPI's is_baby): a form counts as its species (dex_registry.species_number)
BABIES = frozenset((172, 173, 174, 175, 236, 238, 239, 240, 298, 360, 406, 433, 438, 439, 440, 446, 447, 458, 848))
FAV_WORDS = {"fav", "favs", "favorite", "favorites", "favorito", "favoritos", "♥"}
MALE_WORDS, FEMALE_WORDS = {"male", "macho", "♂"}, {"female", "hembra", "♀"}
IV_STATS = {"hp": "hp", "ps": "hp", "atk": "attack", "attack": "attack", "def": "defense", "defense": "defense",
            "spa": "special-attack", "spatk": "special-attack", "spd": "special-defense", "spdef": "special-defense",
            "spe": "speed", "speed": "speed", "vel": "speed"}
COMPARE = re.compile(r"^(iv|ivs|lv|lvl|level|nivel|nv|" + "|".join(sorted(IV_STATS, key=len, reverse=True)) + r")(>=|<=|>|<|=|:)(\d+)$")
PERFECT = re.compile(r"^([0-6])ivs?$")              # 0iv: none at 31 (breeding / release fodder)
OPS = {">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, "<": lambda a, b: a < b,
       "=": lambda a, b: a == b, ":": lambda a, b: a == b}


def _ivs(row):
    value = row.get("ivs")
    if isinstance(value, dict):                       # (market listings keep the row as JSON: already a dict there)
        return value
    try:
        return json.loads(value or "{}") or {}
    except (TypeError, ValueError, AttributeError):
        return {}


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
    ability: str = None                               # part of the ability's name
    hidden: bool = False                              # hidden ability only
    favorite: bool = False                            # ♥ favorites only
    gift: bool = False                                # 🎁 rewards only (rows need "no_breed")
    baby: bool = False                                # baby Pokemon only (BABIES)
    nature: str = None
    egg: str = None                                   # an egg group (PokeAPI slug); rows need "egg_groups" (attach_egg_groups)
    bad_egg: str = None                               # the text of an unknown egg group
    region: str = None                                # a key of REGIONS (kanto...): by the species' National Dex number
    bad_region: str = None                            # the text of an unknown region
    move: str = None                                  # part of a move's slug; rows need "learnset" (attach_learnsets)
    gender: str = None                                # "M" / "F"
    perfect: int | None = None                        # at least this many IVs at 31 (0: exactly none)
    checks: list = field(default_factory=list)        # [(what, op, n)]: "iv" (total), "level", or a stat's IV
    sort: str = None                                  # key of SORTS, or None for the Box Slot order
    descending: bool = None                           # None = that sort's natural direction
    bad_sort: str = None                              # the text of an unknown sort, to tell the player
    nots: list = field(default_factory=list)          # "!word": BoxFilters a row must NOT match

    @property
    def needs_eggs(self):
        return bool(self.egg or any(n.egg for n in self.nots))

    @property
    def needs_moves(self):
        return bool(self.move or any(n.move for n in self.nots))

    @property
    def active(self):
        return bool(self.include or self.exclude or self.numbers or self.shiny or self.legendary
                    or self.held is not None or self.item or self.ability or self.hidden or self.nature or self.egg or self.region or self.bad_region or self.move or self.gender
                    or self.perfect is not None or self.checks or self.favorite or self.gift or self.baby or self.nots)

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
        if self.baby:
            parts.append("baby")
        if self.gift:
            parts.append("gift")
        if self.item:
            parts.append(f"holding {self.item}")
        elif self.held is not None:
            parts.append("holding an item" if self.held else "no item")
        if self.ability:
            parts.append(f"ability {self.ability}")
        if self.hidden:
            parts.append("hidden ability")
        if self.nature:
            parts.append(f"{self.nature} nature")
        if self.egg:
            parts.append(f"egg group {self.egg}")
        if self.region:
            parts.append(f"from {REGIONS[self.region][0]}")
        if self.move:
            parts.append(f"learns {self.move}")
        if self.gender:
            parts.append("male" if self.gender == "M" else "female")
        if self.perfect == 0:
            parts.append("no perfect IVs")
        elif self.perfect:
            parts.append(f"{self.perfect}+ perfect IVs")
        for what, op, n in self.checks:
            parts.append(f"{what}{'=' if op == ':' else op}{n}")
        for n in self.nots:
            parts.append("not " + n.describe())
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
            if low.startswith("!") and len(low) > 1:                 # !legendary, !egg:field...: the opposite
                sub = parse_box_args(tok[1:])
                sub.page, sub.sort = 1, None
                if sub.bad_egg:
                    flt.bad_egg = sub.bad_egg
                if sub.bad_region:
                    flt.bad_region = sub.bad_region
                if sub.active:
                    flt.nots.append(sub)
                continue
            if low.startswith(ITEM_PREFIXES):
                wanted = normalize_name(low.split(":", 1)[1])
                if wanted:
                    flt.item = wanted
                else:
                    flt.held = True
                continue
            if low.startswith(ABILITY_PREFIXES):
                flt.ability = normalize_name(low.split(":", 1)[1]) or None
                continue
            if low.startswith(NATURE_PREFIXES):
                flt.nature = normalize_name(low.split(":", 1)[1]) or None
                continue
            if low.startswith(MOVE_PREFIXES):
                flt.move = normalize_name(low.split(":", 1)[1]) or None
                continue
            if low.startswith(REGION_PREFIXES):
                word = low.split(":", 1)[1]
                flt.region = region_of(word) if word else None
                if word and not flt.region:
                    flt.bad_region = word
                continue
            if low.startswith(EGG_PREFIXES):
                word = low.split(":", 1)[1]
                flt.egg = egg_group_of(word) if word else None
                if word and not flt.egg:
                    flt.bad_egg = word
                continue
            if low in HIDDEN_WORDS:
                flt.hidden = True
                continue
            if low in FAV_WORDS:
                flt.favorite = True
                continue
            if low in GIFT_WORDS:
                flt.gift = True
                continue
            if low in BABY_WORDS:
                flt.baby = True
                continue
            if low in MALE_WORDS or low in FEMALE_WORDS:
                flt.gender = "M" if low in MALE_WORDS else "F"
                continue
            m = PERFECT.match(low)
            if m:
                flt.perfect = int(m.group(1))
                continue
            m = COMPARE.match(low)
            if m:
                key, op, n = m.group(1), m.group(2), int(m.group(3))
                what = "iv" if key in ("iv", "ivs") else "level" if key in ("lv", "lvl", "level", "nivel", "nv") else IV_STATS[key]
                flt.checks.append((what, op, n))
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
    nick = _nickname(row)
    if flt.shiny and not row["shiny"]:
        return False
    if flt.legendary and row["pokemon_id"] not in ALL_LEGENDARY_MYTHICAL_SET:
        return False
    held = row.get("held_item")
    if flt.held is not None and bool(held) != flt.held:
        return False
    if flt.item and not (held and (flt.item in held or flt.item in normalize_name(held_name(row)))):
        return False
    if flt.ability and flt.ability not in normalize_name(row.get("ability") or ""):
        return False
    if flt.hidden and not row.get("is_hidden_ability"):
        return False
    if flt.favorite and not row.get("favorite"):
        return False
    if flt.gift and not row.get("no_breed"):
        return False
    if flt.baby and not _is_baby(row["pokemon_id"]):
        return False
    if flt.nature and flt.nature not in normalize_name(row.get("nature") or ""):
        return False
    if flt.egg and flt.egg not in (row.get("egg_groups") or ()):
        return False
    if flt.bad_region or (flt.region and not _in_region(row["pokemon_id"], flt.region)):     # unknown: nothing
        return False
    if flt.move and not _learns(row.get("learnset") or (), flt.move):
        return False
    if flt.gender and (row.get("gender") or "") not in ((flt.gender, "♂") if flt.gender == "M" else (flt.gender, "♀")):
        return False
    if flt.perfect is not None or flt.checks:
        ivs = _ivs(row)
        perfect = sum(1 for v in ivs.values() if v == 31)
        if flt.perfect is not None and (perfect > 0 if flt.perfect == 0 else perfect < flt.perfect):
            return False
        for what, op, n in flt.checks:
            value = sum(ivs.values()) if what == "iv" else (row.get("level") or 0) if what == "level" else ivs.get(what, 0)
            if not OPS[op](value, n):
                return False
    if any(term in name or term in nick for term in flt.exclude):
        return False
    if any(matches(row, n) for n in flt.nots):
        return False
    if flt.include or flt.numbers:
        by_name = any(term in name or term in nick for term in flt.include)
        by_number = row["pokemon_id"] in flt.numbers
        if not (by_name or by_number):
            return False
    return True


def _nickname(row):
    """The row's nickname as names are compared ("" without one): a plain name in a search matches it too."""
    try:
        nick = row["nickname"]
    except (KeyError, IndexError):
        return ""
    return normalize_name(nick) if nick else ""


def _is_baby(pokemon_id):
    if pokemon_id in BABIES:
        return True
    from pokebot.dex_registry import species_number
    return pokemon_id > 10000 and species_number(pokemon_id) in BABIES


def _in_region(pokemon_id, region):
    """A form (Alolan Raichu, id 10100) counts where its species is from (Kanto), like the region routes."""
    from pokebot.dex_registry import species_number
    number = species_number(pokemon_id)
    _, lo, hi = REGIONS[region]
    return number is not None and lo <= number <= hi


def _learns(learnset, wanted):
    """The exact move when the species has it, else any move whose slug contains the text (`quake`)."""
    if wanted in learnset:
        return True
    flat = wanted.replace("-", "")                    # `swordsdance` and `swords-dance` alike
    return any(flat in m.replace("-", "") for m in learnset)


def sort_rows(rows, flt):
    """Rows in the filter's order (Box Slot order when no sort is set). Never changes the rows themselves."""
    rows = sorted(rows, key=lambda r: r.get("box_slot") or 0)
    if not flt.sort:
        return rows
    value = SORTS[flt.sort][0]
    return sorted(rows, key=value, reverse=flt.sort_descending)          # stable: ties stay in Box Slot order


async def attach_egg_groups(rows):
    """Copies of the rows with their species' egg groups ("egg_groups"), for `egg:` filters. One lookup per species, a
    few at a time (cached after the first time); legendaries are "no-eggs" like breeding sees them."""
    import asyncio
    from pokebot.api import get_egg_info, get_pokemon_base
    gate = asyncio.Semaphore(8)

    async def groups(dex):
        async with gate:
            try:
                base = await get_pokemon_base(dex)
                info = await get_egg_info(base["species"]) if base else None
            except Exception:
                return ()
            if not info:
                return ()
            if info.get("legendary") or dex in ALL_LEGENDARY_MYTHICAL_SET:
                return ("no-eggs",)
            return tuple(info["egg_groups"]) or ("no-eggs",)
    dexes = list(dict.fromkeys(r["pokemon_id"] for r in rows))
    known = dict(zip(dexes, await asyncio.gather(*(groups(d) for d in dexes))))
    return [{**r, "egg_groups": known.get(r["pokemon_id"], ())} for r in rows]


async def attach_learnsets(rows):
    """Copies of the rows with every move their species can learn ("learnset": level-up at any level, TM, tutor, egg),
    for `move:` filters. One lookup per species, a few at a time (cached after the first time)."""
    import asyncio
    from pokebot.api import get_pokemon_base
    gate = asyncio.Semaphore(8)

    async def moves(dex):
        async with gate:
            try:
                base = await get_pokemon_base(dex)
            except Exception:
                return frozenset()
            if not base:
                return frozenset()
            return frozenset(base.get("levelup") or ()) | frozenset(base.get("other") or ())
    dexes = list(dict.fromkeys(r["pokemon_id"] for r in rows))
    known = dict(zip(dexes, await asyncio.gather(*(moves(d) for d in dexes))))
    return [{**r, "learnset": known.get(r["pokemon_id"], frozenset())} for r in rows]


async def attach_needed(rows, flt):
    """Whatever per-species data the filter needs (egg groups, learnsets)."""
    if flt.needs_eggs:
        rows = await attach_egg_groups(rows)
    if flt.needs_moves:
        rows = await attach_learnsets(rows)
    return rows
