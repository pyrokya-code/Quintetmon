"""Custom content: none right now (Dec 17, 2026, the owner removed every custom Pokemon, ability and move; only the
battle pass Pokemon remain, and those are real species: battlepass.PASS_POKEMON). Loaded by app.load_features().

The helpers still work if custom content is ever wanted again (see custom/tools.py):
    register_move(...)      creates a move          define_ability(...)    creates an ability (engine hooks)
    register_pokemon(...)   creates a species/form  register_mega(...)     creates a Mega Stone for a form
    GIFTS = {...}           presets handed out with `!give @player <preset>` (the dev panel lists them)
Custom ids start at 90000. A move / ability / form that is deleted while players own it falls back safely (missing moves
are skipped, an unknown ability does nothing).
"""

from __future__ import annotations

# =================================================================================================================
# 1) CUSTOM MOVES
# =================================================================================================================
# register_move(name, type, power, category=..., accuracy=..., pp=..., learn={species: level}, **options)
#
# Damaging-move options (all optional):
#   status_effect="par"|"brn"|"psn"|"tox"|"slp"|"conf"|"frz" + effect_chance=30     -> secondary status
#   stat_changes=[{"stat": "spa", "change": -1}] + stat_target="target"|"user" + stat_chance=100   -> secondary stat change
#   drain=50 (heal 50% of damage)  | drain=-25 (recoil 25% of damage)  | recoil_max=0.33 (% of MAX hp)
#   crit_rate=1 (high crit) | crit_rate=3 (always crit) | flinch_chance=30 | priority=1 | min_hits=2, max_hits=5
#   makes_contact=False | pivot=True (U-turn style) | is_punching / is_slicing / is_biting / is_bullet / is_pulse=True
# Status-move options:   effect=... and arg=...   (category="status"; power is ignored)
#   effect="stats",   stat_changes=[...], target="user"|"target"      raise / lower stats (Swords Dance, Growl...)
#   effect="heal",    arg=0.5                                          heal a fraction of max HP
#   effect="ailment", arg="par"|"brn"|"psn"|"tox"|"slp"|"conf"         inflict a status (Thunder Wave...)
#   effect="weather", arg="rain"|"sun"|"sand"|"snow"                   effect="terrain", arg="electric"|"grassy"|"psychic"|"misty"
#   effect="screen",  arg="reflect"|"light-screen"|"aurora-veil"|"safeguard"|"mist"|"tailwind"
#   effect="hazard",  arg="spikes"|"toxic-spikes"|"stealth-rock"|"sticky-web"
#   effect="protect", arg="protect"      effect="volatile", arg="taunt"|"torment"|"disable"|"encore"|"focus_energy"
# Anything not covered here needs a new handler in engine/status_moves.py (STATUS_HANDLERS) - ask for it when you need it.


# =================================================================================================================
# 2) CUSTOM ABILITIES
# =================================================================================================================
# define_ability(name, description, desc_es=..., **hooks). The description (and its Spanish version desc_es) is what players
# read in `!ability <name>` and on the `!info` card, so say plainly what the ability does. Keep move, Pokemon, ability,
# type and stat names in English in desc_es too (`Electric Terrain`, `Ground`, `Attack`), like the rest of the bot. A hook is a plain function; it only
# runs for a Pokemon whose CURRENT ability is yours. Every hook may be left out. The arguments are the battle dicts (att = the attacker, dfn = the defender):
#
#   on_entry(att, dfn, log, field)                      att just entered the field (or Mega Evolved): att = the owner
#   power_mult(att, dfn, move, mtype, field) -> float   att is the owner and is attacking: multiplies the move's power
#   incoming_mult(att, dfn, move, mtype, type_mult, field) -> float
#                                                       dfn is the owner and is being hit: multiplies the final damage
#   after_hit(att, dfn, move, is_crit, hp_before, log, field)
#                                                       dfn is the owner and survived a damaging hit
#   on_ko(att, dfn, log, field)                         att is the owner and just fainted dfn
#   immune(att, dfn, move, mtype, field) -> bool        dfn is the owner: True makes the move do nothing (like Volt Absorb)
#   on_absorb(att, dfn, move, log, field)               what happens when `immune` said True (heal, stat boost, text...)
#
# Useful engine helpers (from pokebot.engine.core): change_stages(src, target, [{"stat": "spa", "change": 1}], log, field),
# heal_hp(p, amount, log, text), lose_hp(p, amount, log, text), set_terrain(field, "electric", log, text),
# set_weather(field, "rain", log, text), inflict_status(p, "par", log, src), ab(p) = the ability slug.
# Stat keys: atk def spa spd spe acc eva.   mtype = the type of the move that is actually used ("Electric", "Fire"...).


# =================================================================================================================
# GIFT PRESETS:  !give @player <key>
# =================================================================================================================
# Every key of give_pokemon() works here: species, level, moves (max 4, slugs), ability, held_item, nature, ivs, evs,
# shiny, gender ("M" / "F" / "-"), nickname, friendship.
GIFTS = {}
