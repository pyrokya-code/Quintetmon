"""Which abilities the ability-changing effects can't touch, Gen 9 (the per-ability flags of Pokemon Showdown's
data/abilities.ts). Names are compared as compact ids: lowercase letters and digits only ("Zen Mode" -> "zenmode").

  CANT_SUPPRESS   Gastro Acid, Neutralizing Gas, Worry Seed, Simple Beam, Entrainment (on the target), Mummy /
                  Lingering Aroma (on the attacker), Role Play / Doodle (on the user) can't change or turn these off
  NO_ROLE_PLAY    Role Play / Doodle can't copy these from the target
  NO_SKILL_SWAP   Skill Swap fails when either Pokemon has one; Wandering Spirit doesn't swap with these
  NO_ENTRAIN      Entrainment can't give the user's one of these away
  NO_TRACE        Trace can't copy these
  NO_RECEIVER     Receiver / Power of Alchemy can't take these from a fainted ally
"""

from __future__ import annotations

import re

CANT_SUPPRESS = frozenset((
    "asoneglastrier", "asonespectrier", "battlebond", "comatose", "disguise", "gulpmissile", "iceface", "multitype",
    "powerconstruct", "rkssystem", "schooling", "shieldsdown", "stancechange", "terashift", "zenmode", "zerotohero"))

# the abilities that keep a Pokemon in one piece or are tied to it: none of the copying effects work on them
_TIED = CANT_SUPPRESS - {"gulpmissile"} | {
    "commander", "embodyaspectcornerstone", "embodyaspecthearthflame", "embodyaspectteal", "embodyaspectwellspring",
    "hungerswitch", "illusion", "neutralizinggas", "poisonpuppeteer", "protosynthesis", "quarkdrive", "teraformzero",
    "terashell"}
_COPIERS = {"flowergift", "forecast", "imposter", "powerofalchemy", "receiver", "trace"}

NO_ROLE_PLAY = frozenset(_TIED | _COPIERS | {"wonderguard"})
NO_SKILL_SWAP = frozenset(_TIED | {"wonderguard"})
NO_ENTRAIN = frozenset(_TIED | _COPIERS | {"wonderguard"})
NO_TRACE = frozenset(_TIED | _COPIERS)
NO_RECEIVER = frozenset(_TIED | _COPIERS | {"wonderguard"})


def aid(name):
    """The compact id of an ability name or slug ("Embody Aspect (Teal)", "embody-aspect--teal" -> "embodyaspectteal")."""
    out = re.sub(r"[^a-z0-9]", "", (name or "").lower())
    if out.startswith("embodyaspect"):                  # PokeAPI may add the mask's name ("...-teal-mask")
        out = out.replace("mask", "")
    return out


def _has(flagged, name):
    return aid(name) in flagged


def cant_suppress(name):
    return _has(CANT_SUPPRESS, name)


def no_role_play(name):
    return _has(NO_ROLE_PLAY, name)


def no_skill_swap(name):
    return _has(NO_SKILL_SWAP, name)


def no_entrain(name):
    return _has(NO_ENTRAIN, name)


def no_trace(name):
    return _has(NO_TRACE, name)


def no_receiver(name):
    return _has(NO_RECEIVER, name)
