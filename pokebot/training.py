"""Training: the Tera Type rule (tera_change) and !loweriv. (IVs, nature, ability and gender: Quintetos, quintetos.py.)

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


def lower_iv(ivs, stat, value, name):
    """!loweriv: sets one IV to a LOWER value than it has now (never higher - that is what Quintetos are for)."""
    ivs = dict(ivs or {})
    if stat not in STAT_KEYS:
        return False, "Pick a stat: hp, attack, defense, special-attack, special-defense or speed.", {}
    before = ivs.get(stat, 0)
    if value < 0:
        return False, "An IV can't go below 0.", {}
    if value >= before:
        if before == 0:
            return False, f"{name}'s {STAT_LABELS[stat]} IV is already 0, it can't go any lower.", {}
        return False, f"{name}'s {STAT_LABELS[stat]} IV is {before}: it only accepts a lower value (0-{before - 1}).", {}
    ivs[stat] = value
    return True, f"{name}'s {STAT_LABELS[stat]} IV was lowered from {before} to **{value}**!", {"ivs": ivs}


def tera_change(current_type, new_type, name, species=None):
    """Returns (ok, message, updates): the stored Tera Type changes (free, on the Training page: quintetos.plan); not
    Ogerpon's or Terapagos'."""
    from pokebot.gamedata import NO_TERA_SPECIES, fixed_tera_type
    if fixed_tera_type(species) or species in NO_TERA_SPECIES:
        return False, f"{name}'s Tera Type can't be changed.", {}
    if current_type == new_type:
        return False, f"{name}'s Tera Type is already {new_type}.", {}
    return True, f"{name}'s Tera Type changed from {current_type or '-'} to **{new_type}**!", {"tera_type": new_type}
