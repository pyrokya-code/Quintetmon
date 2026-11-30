"""Training items used with !use: mints (nature), Ability Capsule / Ability Patch (ability) and Bottle Caps (IVs), plus !loweriv.

Every function here is pure (no Discord, no database) so it can be unit tested: the !use command in cmds/shop.py loads
the row, calls one of these, and writes the returned changes back inside the same transaction that spends the item.
"""

from __future__ import annotations

import unicodedata

from pokebot.gamedata import NATURES, STAT_KEYS, STAT_LABELS


def _fold(text):
    text = unicodedata.normalize("NFKD", str(text or "").lower())
    return "".join(ch for ch in text if ch.isalnum())


fold_word = _fold                  # public name for the commands that parse words the same way


# every way a player may type a stat (English, short forms and Spanish) -> the stat key used in the database
_STAT_WORDS = {
    "hp": ("hp", "ps", "health", "vida", "puntosdesalud"),
    "attack": ("attack", "atk", "att", "atq", "ataque"),
    "defense": ("defense", "defence", "def", "defensa"),
    "special-attack": ("specialattack", "spatk", "spa", "satk", "spatt", "atesp", "atqesp", "ataqueespecial", "ataqueesp",
                       "atespecial", "at.esp", "atkesp"),
    "special-defense": ("specialdefense", "specialdefence", "spdef", "spd", "sdef", "defesp", "defensaespecial", "defensaesp",
                        "defespecial"),
    "speed": ("speed", "spe", "vel", "velocidad"),
}
STAT_LOOKUP = {_fold(word): key for key, words in _STAT_WORDS.items() for word in words}


def parse_stat(text):
    """'speed' / 'Spe' / 'velocidad' / 'sp. atk' -> 'speed' / 'special-attack' ... or None."""
    return STAT_LOOKUP.get(_fold(text))


def split_stat_arg(text):
    """'speed pikachu' -> ('speed', 'pikachu'); 'pikachu' -> (None, 'pikachu'). Also takes 'sp. atk pikachu'."""
    words = (text or "").split()
    for take in (2, 1):                                # try 'special attack' (two words) before 'speed'
        if len(words) >= take:
            stat = parse_stat(" ".join(words[:take]))
            if stat:
                return stat, " ".join(words[take:]) or None
    return None, (text or None)


def use_mint(current_nature, mint_nature, name):
    """Returns (ok, message, updates). A mint simply replaces the stored nature."""
    if mint_nature not in NATURES:
        return False, "That mint doesn't match any nature.", {}
    if current_nature == mint_nature:
        return False, f"{name} already has a {mint_nature} nature.", {}
    nat = NATURES[mint_nature]
    effect = f"+{STAT_LABELS[nat['plus']]} / -{STAT_LABELS[nat['minus']]}" if nat["plus"] else "neutral"
    return True, f"{name}'s nature changed from {current_nature} to **{mint_nature}** ({effect})!", {"nature": mint_nature}


def use_ability_capsule(base, current_ability, is_hidden, name):
    """`base` is the cached PokeAPI data of the species. Swaps to the other regular ability."""
    if is_hidden:
        return False, f"{name} has a Hidden Ability, which an Ability Capsule can't change.", {}
    from pokebot.gamedata import EVENT_ABILITIES
    if _fold(current_ability) in {_fold(a) for a in EVENT_ABILITIES}:
        return False, f"{name}'s {current_ability} is an event ability: it can't be changed.", {}
    regular = [a for a in dict.fromkeys((base or {}).get("std_abilities") or []) if _fold(a) not in {_fold(e) for e in EVENT_ABILITIES}]
    if len(regular) < 2:
        return False, f"{name} only has one regular ability, so the Ability Capsule would do nothing.", {}
    others = [a for a in regular if _fold(a) != _fold(current_ability)]
    if not others or len(others) == len(regular):          # current ability isn't one of the regular ones
        return False, f"{name}'s ability can't be switched with an Ability Capsule.", {}
    new = others[0]
    return True, f"{name}'s ability changed from {current_ability} to **{new}**!", {"ability": new, "is_hidden_ability": 0}


def use_ability_patch(base, current_ability, is_hidden, name):
    """`base` is the cached PokeAPI data of the species. Turns the ability into the Hidden Ability (one way: a Capsule can't undo it)."""
    hidden = list(dict.fromkeys((base or {}).get("hidden_abilities") or []))
    from pokebot.gamedata import EVENT_ABILITIES
    if _fold(current_ability) in {_fold(a) for a in EVENT_ABILITIES}:
        return False, f"{name}'s {current_ability} is an event ability: it can't be changed.", {}
    if not hidden:
        return False, f"{name} has no Hidden Ability, so the Ability Patch would do nothing.", {}
    if is_hidden and _fold(current_ability) in {_fold(a) for a in hidden}:
        return False, f"{name} already has its Hidden Ability.", {}
    new = hidden[0]
    return True, f"{name}'s ability changed from {current_ability} to its Hidden Ability, **{new}**!", {"ability": new, "is_hidden_ability": 1}


def use_silver_cap(ivs, stat, name):
    ivs = dict(ivs or {})
    if stat not in STAT_KEYS:
        return False, "Pick a stat: hp, attack, defense, special-attack, special-defense or speed.", {}
    if ivs.get(stat, 0) >= 31:
        return False, f"{name}'s {STAT_LABELS[stat]} IV is already 31.", {}
    before = ivs.get(stat, 0)
    ivs[stat] = 31
    return True, f"{name}'s {STAT_LABELS[stat]} IV rose from {before} to **31**!", {"ivs": ivs}


def use_gold_cap(ivs, name):
    ivs = dict(ivs or {})
    if all(ivs.get(k, 0) >= 31 for k in STAT_KEYS):
        return False, f"{name} already has perfect IVs.", {}
    fixed = [STAT_LABELS[k] for k in STAT_KEYS if ivs.get(k, 0) < 31]
    for k in STAT_KEYS:
        ivs[k] = 31
    return True, f"{name}'s IVs were all raised to **31** (improved: {', '.join(fixed)})!", {"ivs": ivs}


def lower_iv(ivs, stat, value, name):
    """!loweriv: sets one IV to a LOWER value than it has now (never higher - that is what the Bottle Caps are for)."""
    ivs = dict(ivs or {})
    if stat not in STAT_KEYS:
        return False, "Pick a stat: hp, attack, defense, special-attack, special-defense or speed.", {}
    before = ivs.get(stat, 0)
    if value < 0:
        return False, "An IV can't go below 0.", {}
    if value >= before:
        if before == 0:
            return False, f"{name}'s {STAT_LABELS[stat]} IV is already 0, it can't go any lower.", {}
        return False, f"{name}'s {STAT_LABELS[stat]} IV is {before}: `!loweriv` only accepts a lower value (0-{before - 1}).", {}
    ivs[stat] = value
    return True, f"{name}'s {STAT_LABELS[stat]} IV was lowered from {before} to **{value}**!", {"ivs": ivs}


def use_tera_shard(current_type, new_type, name, species=None):
    """Returns (ok, message, updates). A Tera Shard replaces the stored Tera Type (not Ogerpon's or Terapagos')."""
    from pokebot.gamedata import NO_TERA_SPECIES, fixed_tera_type
    if fixed_tera_type(species) or species in NO_TERA_SPECIES:
        return False, f"{name}'s Tera Type can't be changed.", {}
    if current_type == new_type:
        return False, f"{name}'s Tera Type is already {new_type}.", {}
    return True, f"{name}'s Tera Type changed from {current_type or '-'} to **{new_type}**!", {"tera_type": new_type}
