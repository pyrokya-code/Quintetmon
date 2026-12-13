"""Helpers you call from custom/content.py: register_move, define_ability (re-exported), patch_pokemon, register_pokemon,
register_mega and give_pokemon. Importing this module needs the engine, so it is only imported by content.py."""

from __future__ import annotations

import json

from pokebot import api, gamedata, items
from pokebot.builder import build_pokemon
from pokebot.custom.registry import (  # noqa: F401  (define_ability is re-exported for content.py)
    CUSTOM_MOVES, CUSTOM_POKEMON, MEGA_LABELS, POKEMON_PATCHES, define_ability, slugify,
)
from pokebot.database import db
from pokebot.gamedata import GENDER_FEMALE, GENDER_MALE, GENDER_NONE, NATURES
from pokebot.movedata import _MOVE_DEFAULTS, make_move
from pokebot.ownership import allocate_id, first_free_box_slot, first_free_slot, trainer_name_of


# ---- moves -------------------------------------------------------------------------------------------------
def register_move(name, type, power=0, *, category="physical", accuracy=100, pp=10, learn=None, slug=None, desc="",
                  desc_es="", **effects):
    """Creates a move. `category` is physical / special / status. Anything the engine already understands can be passed
    as `effects` (they are the keys of movedata._MOVE_DEFAULTS): priority, drain, crit_rate, flinch_chance, min_hits,
    max_hits, recoil_max, status_effect + effect_chance, stat_changes + stat_target + stat_chance, makes_contact,
    pivot, is_punching ... and for STATUS moves effect + arg (see custom/content.py for every kind).

    `learn` makes the move learnable: {"ampharos": 1} (level-up at 1) or {"ampharos": 0} (machine/tutor style, shown in
    !moves but not auto-learned). `desc` / `desc_es`: what the move does, in plain words, for the Info tab (left out, the
    bot writes one from the options). Returns the move slug."""
    slug = slug or slugify(name)
    unknown = set(effects) - set(_MOVE_DEFAULTS)
    if unknown:
        raise ValueError(f"register_move({name!r}): unknown option(s) {sorted(unknown)}")
    if category not in ("physical", "special", "status"):
        raise ValueError("category must be physical, special or status")
    if category != "physical":
        effects.setdefault("makes_contact", False)      # like the games: special and status moves don't make contact
    if category == "status":
        if not effects.get("effect"):
            raise ValueError(f"Status move {name!r} needs effect=... (e.g. effect='heal', arg=0.5)")
        effects.setdefault("target", "user" if effects["effect"] in ("heal", "weather", "terrain", "screen", "protect") else "target")
        power = 0
    elif not power:
        raise ValueError(f"Damaging move {name!r} needs a power")
    move = make_move(slug=slug, name=name, type=type.capitalize(), power=power, accuracy=accuracy, pp=pp,
                     **{"class": category}, **effects)
    CUSTOM_MOVES[slug] = {"name": name, "desc": desc, "desc_es": desc_es}
    api.MOVE_CACHE[slug] = move                     # same trick the bot uses for Celebrate: get_move() finds it here first
    for species, level in (learn or {}).items():
        entry = POKEMON_PATCHES.setdefault(slugify(species), {})
        if level and level > 0:
            entry.setdefault("levelup", {})[slug] = level
        else:
            entry.setdefault("other", []).append(slug)
    return slug


# ---- abilities on existing species ----------------------------------------------------------------------------
def patch_pokemon(species, *, levelup=None, other=None, abilities=None, hidden_abilities=None):
    """Adds to a REAL species (applies to every Pokemon of it, including wild ones): extra level-up moves
    ({"slug": level}), extra learnable moves (list of slugs), and/or REPLACES its ability lists (display names)."""
    entry = POKEMON_PATCHES.setdefault(slugify(species), {})
    entry.setdefault("levelup", {}).update(levelup or {})
    entry.setdefault("other", []).extend(other or [])
    if abilities is not None:
        entry["std_abilities"] = list(abilities)
    if hidden_abilities is not None:
        entry["hidden_abilities"] = list(hidden_abilities)


# ---- new species / new forms ------------------------------------------------------------------------------------
STAT_ORDER = ("hp", "attack", "defense", "special-attack", "special-defense", "speed")
FIRST_CUSTOM_ID = 90000          # PokeAPI ids stop around 10300; everything from here up is yours


def register_pokemon(slug, *, id, based_on=None, types=None, stats=None, abilities=None, hidden_abilities=None,
                     levelup=None, other=None, weight=None, front=None, back=None, front_shiny=None, back_shiny=None,
                     capture_rate=45, growth="medium-slow", gender_rate=4, label=None, is_form=False):
    """Registers a new species or form. `based_on` copies everything from an existing PokeAPI form (stats, types, sprites,
    learnset...) and only the options you pass are changed; without it you must give types and stats yourself.

    stats: list [hp, atk, def, spa, spd, spe] or a dict keyed like STAT_ORDER.   id: a unique number >= 90000.
    A Mega form is just a form with a slug used by register_mega(): e.g. slug 'ampharos-mega-z', based_on='ampharos-mega',
    is_form=True (a FORM keeps the species of `based_on`; without is_form it is a new species called `slug`)."""
    slug = slugify(slug)
    if id < FIRST_CUSTOM_ID:
        raise ValueError(f"Custom ids start at {FIRST_CUSTOM_ID}, so they never collide with PokeAPI ids")
    if any(r["data"]["id"] == id and r["slug"] != slug for r in CUSTOM_POKEMON.values()):
        raise ValueError(f"Custom id {id} is already used")
    if not based_on and not (types and stats):
        raise ValueError("A species without based_on needs types and stats")
    data = {"id": id, "name": slug}
    if types:
        data["types"] = [t.capitalize() for t in types]
    if stats:
        data["stats"] = dict(zip(STAT_ORDER, stats)) if not isinstance(stats, dict) else dict(stats)
        if set(data["stats"]) != set(STAT_ORDER):
            raise ValueError(f"stats must cover {STAT_ORDER}")
    for key, val in (("std_abilities", abilities), ("hidden_abilities", hidden_abilities), ("levelup", levelup),
                     ("other", other), ("weight", weight), ("front", front), ("back", back),
                     ("front_shiny", front_shiny), ("back_shiny", back_shiny)):
        if val is not None:
            data[key] = list(val) if isinstance(val, (list, tuple)) else val
    recipe = {"slug": slug, "based_on": based_on, "data": data}
    if not is_form:
        data["species"] = slug
        recipe["species_data"] = {"capture_rate": capture_rate, "legendary": False, "growth": growth,
                                  "evolution_chain": None, "base_stage": True, "gender_rate": gender_rate,
                                  "evolves_from": None, "name": slug}
    CUSTOM_POKEMON[slug] = recipe
    CUSTOM_POKEMON[str(id)] = recipe                  # stored Pokemon are loaded by their number
    if label:
        MEGA_LABELS[slug] = label
    return slug


def register_mega(stone, *, species, form, name=None, label=None, desc=None, for_sale=False, price=None):
    """Makes `stone` (a held item) let `species` Mega Evolve into the registered `form` once per battle.
    Not for sale by default: you hand it out (give_pokemon already hands the mon over holding it)."""
    stone, species = slugify(stone), slugify(species)
    form = slugify(form)
    if form not in CUSTOM_POKEMON:
        raise ValueError(f"Register the form first: register_pokemon({form!r}, ...)")
    based_on = CUSTOM_POKEMON[form].get("based_on")         # its picture: the stone of the Mega it is based on
    icon_of = next((s for s, (_, f) in gamedata.MEGA_STONES.items() if f == based_on and s != stone), None)
    gamedata.MEGA_STONES[stone] = (species, form)
    if label:
        MEGA_LABELS[form] = label
    meta = {"name": name or stone.replace("-", " ").title(), "price": price or gamedata.MEGA_STONE_PRICE,
            "desc": desc or f"Lets {species.title()} Mega Evolve once per battle (use the Mega Evolve button).",
            "slug": stone, "category": "mega", "not_for_sale": not for_sale, "icon_of": icon_of, "custom_mega": True}
    items.FORM_HELD_ITEMS[stone] = meta
    items.HELD_ITEMS[stone] = meta               # makes it equippable with !hold
    items.ITEMS[stone] = meta                    # makes it show up in the bag / summaries
    return stone


# ---- giving a Pokemon to a player -------------------------------------------------------------------------------
async def give_pokemon(user_id, species, level=50, *, moves=None, ability=None, held_item=None, nature=None, ivs=None,
                       evs=None, shiny=False, gender=None, nickname=None, friendship=70, tera_type=None, met="gift", to_box=False):
    """Creates a Pokemon and puts it in a registered trainer's party (or box when the party is full).
    Returns (pokemon dict, party slot or None, box slot or None). Raises ValueError when something does not exist.

    ivs / evs: dict keyed like STAT_KEYS (hp, attack, defense, special-attack, special-defense, speed) or None for random IVs.
    ability: any text, including a custom ability. held_item: an item slug (e.g. a custom Mega Stone)."""
    if nature is not None and nature not in NATURES:
        raise ValueError(f"Unknown nature {nature!r}")
    if gender not in (None, GENDER_MALE, GENDER_FEMALE, GENDER_NONE):
        raise ValueError("gender must be 'M', 'F' or '-'")
    if held_item and slugify(held_item) not in items.ITEMS:
        raise ValueError(f"Unknown item {held_item!r}")
    wanted = [slugify(m) for m in (moves or [])]
    if len(wanted) > 4:
        raise ValueError("A Pokemon knows at most 4 moves")
    poke = await build_pokemon(species, level=level, ivs=ivs, evs=evs, nature=nature, shiny=shiny, moves=wanted or None,
                               ability=ability, gender=gender, held_item=slugify(held_item) if held_item else None,
                               friendship=friendship, tera_type=tera_type.capitalize() if tera_type else None)
    if not poke:
        raise ValueError(f"Unknown species {species!r}")
    missing = [m for m in wanted if m not in {mv["slug"] for mv in poke["moves"]}]
    if missing:
        raise ValueError(f"Move(s) not found: {missing}. Check the slug (register_move returns it)")
    with db() as conn:
        if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (user_id,)).fetchone():
            raise ValueError("That player is not registered yet (they need to pick a starter first)")
        new_id = allocate_id(conn, user_id)
        slot = None if to_box else first_free_slot(conn, user_id)     # to_box: a catch (raids) goes to the box
        box_slot = None if slot else first_free_box_slot(conn, user_id)
        conn.execute(
            "INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, exp, moves, ivs, evs, nature, friendship, "
            "slot, box_slot, shiny, ability, is_hidden_ability, gender, held_item, nickname, tera_type, ot_id, ot_name, met) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (user_id, new_id, poke["id"], poke["name"], poke["level"], poke["exp"],
             json.dumps([m["slug"] for m in poke["moves"]]), json.dumps(poke["ivs"]), json.dumps(poke["evs"]),
             poke["nature"], friendship, slot, box_slot, int(poke["shiny"]), poke["ability"],
             int(poke["is_hidden_ability"]), poke["gender"], poke["held_item"], nickname, poke.get("tera_type"),
             user_id, trainer_name_of(conn, user_id), met))         # met: where it was met (met.py; "gift" by default)
    poke["db_id"] = new_id
    return poke, slot, box_slot
