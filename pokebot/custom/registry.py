"""Data tables + tiny helpers for custom content. No engine imports here, so api.py / the engine can import it freely.

You normally never touch this file: `custom/content.py` calls the helpers below (define_ability, register_move ...)."""

from __future__ import annotations

import re
import unicodedata


def slugify(text):
    """'Static Surge' -> 'static-surge' (same rule as api.normalize_name, repeated here to avoid a circular import)."""
    text = unicodedata.normalize("NFKD", str(text).strip().lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"-+", "-", text.replace(" ", "-").replace(".", "").replace("'", ""))


# ---- abilities ---------------------------------------------------------------------------------------------
# slug -> {"name", "desc", <hook name>: callable}. The engine only looks a slug up here when the active ability is one of
# yours, so built-in abilities are never slowed down or changed.
ABILITIES = {}

HOOKS = ("on_entry", "power_mult", "incoming_mult", "after_hit", "on_ko", "immune", "on_absorb",
         "ignore_immunity")


def define_ability(name, desc="", desc_es="", **hooks):
    """Registers a custom ability. `desc` / `desc_es` are what `!ability` and the summary card show players (English /
    Spanish; without desc_es Spanish players see desc). See content.py for what each hook receives."""
    unknown = set(hooks) - set(HOOKS)
    if unknown:
        raise ValueError(f"Unknown ability hook(s) {sorted(unknown)}; valid hooks: {HOOKS}")
    ABILITIES[slugify(name)] = {"name": name, "desc": desc, "desc_es": desc_es, **hooks}


def run_ability_hook(kind, hab, *args):
    """Calls `kind` of ability `hab` (if it is a custom ability that has that hook). Returns the hook's result or None."""
    hook = (ABILITIES.get(hab) or {}).get(kind)
    return hook(*args) if hook else None


def ability_mult(kind, hab, *args):
    """Same as run_ability_hook but for multiplier hooks: returns 1.0 when there is no hook."""
    result = run_ability_hook(kind, hab, *args)
    return 1.0 if result is None else result


# ---- moves -------------------------------------------------------------------------------------------------
# slug -> {"name", "desc", "desc_es"}: the custom moves (register_move), listed in the Activity's Info tab
CUSTOM_MOVES = {}


# ---- Pokemon -----------------------------------------------------------------------------------------------
# slug -> recipe for a species / form PokeAPI does not have (or that you want to replace). Resolved lazily in
# api.get_pokemon_base, so the data it is based on is downloaded the first time it is needed.
CUSTOM_POKEMON = {}

# species slug -> extra data merged into the PokeAPI data of a REAL species (new level-up moves, new abilities...)
POKEMON_PATCHES = {}

# Mega form slug -> display label ("Mega Ampharos Z"); forms without an entry get the default "Mega <Name> <SUFFIX>"
MEGA_LABELS = {}
