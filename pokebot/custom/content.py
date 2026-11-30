"""YOUR custom content. Edit this file, restart the bot, done. Everything here is loaded by app.load_features().

Worked example (the one asked for): an AMPHAROS with 4 custom moves and a custom ability that can Mega Evolve into a
custom "Mega Ampharos Z" with its own stats and its own custom Mega ability, handed to a player with `!give`.

    1. register_move(...)        creates a move
    2. define_ability(...)       creates an ability (hooks into the battle engine)
    3. register_pokemon(...)     creates a form / species (here: the Mega form)
    4. register_mega(...)        creates the Mega Stone that links species -> form
    5. GIFTS = {...}             a preset you give with `!give @player <preset>`

Rules of thumb
    * Slugs are the lowercase-with-dashes form of a name: "Static Lance" -> "static-lance". register_move returns it.
    * Never reuse a real move / ability name unless you WANT to replace it (replacing a real move changes it for everybody).
    * Custom ids start at 90000.  Everything is re-created at every start, so editing this file is all you need to do;
      Pokemon already given to players keep working because the database only stores slugs and names.
    * If you delete a move / ability / form that players already own, those Pokemon fall back (missing moves are skipped,
      an unknown ability simply does nothing), nothing crashes.
"""

from __future__ import annotations

from pokebot.custom.tools import (
    define_ability, patch_pokemon, register_mega, register_move, register_pokemon,
)
from pokebot.engine.core import ab, change_stages, lose_hp, set_terrain, set_weather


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

STATIC_LANCE = register_move(
    "Static Lance", "Electric", 120, category="special", accuracy=100, pp=10,
    status_effect="par", effect_chance=30, drain=50,
)

SUCKER_BOLT = register_move(
    "Sucker Bolt", "Electric", 70, category="special", accuracy=100, pp=15,
    priority=3,
)

DRACO_PLANET = register_move(
    "Draco Planet", "Dragon", 120, category="special", accuracy=100, pp=10,
    stat_changes=[{"stat": "spa", "change": 2}],stat_target="user",stat_chance=100
 
)

# A priority move, for reference (not given to anyone, but learnable at level 1 by Pikachu):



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

# --- Zuperbia Blessing: Electric Terrain on entry, special moves x1.5 on it, Electric moves hit Ground types.
#     Only the type chart's immunity is ignored: Volt Absorb / Lightning Rod / Motor Drive still work.
def _zuper_entry(att, dfn, log, field):
    set_terrain(field, "electric", log, f"{att['label']}'s Zuperbia's Blessing lit up the battlefield!")
    
def _zuper_power(att, dfn, move, mtype, field):
    if move.get("class") == "special" and field.get("terrain") == "electric":
        return 1.5
    return 1.0

def _zuper_ignore_immunity(att, dfn, move, mtype, field):
    return mtype == "Electric"

define_ability(
    "Zuperbia Blessing",
    "Sets Electric Terrain on entry. Special moves are 1.5x stronger on Electric Terrain. Electric moves can hit Ground "
    "types (Ground counts as neutral); abilities like Volt Absorb still block them.",
    desc_es="Activa el Electric Terrain al entrar. Los movimientos especiales hacen 1.5x de daño con Electric Terrain. "
            "Los movimientos de tipo Electric pueden golpear a los tipo Ground (cuenta como daño neutro); habilidades "
            "como Volt Absorb los siguen bloqueando.",
    on_entry=_zuper_entry, power_mult=_zuper_power,
    ignore_immunity=_zuper_ignore_immunity,
)
    


# =================================================================================================================
# 3) A REAL SPECIES GETS NEW OPTIONS (patch_pokemon)
# =================================================================================================================
# Ampharos can now roll Static Reservoir as its hidden ability in the wild (1% like every hidden ability).
# Leave abilities / hidden_abilities out to keep PokeAPI's. A gifted Pokemon does NOT need this: give_pokemon accepts any ability.



# =================================================================================================================
# 4) A CUSTOM MEGA EVOLUTION
# =================================================================================================================
# A Mega is a FORM of the species. Based on the real Mega Ampharos so it keeps its sprites; only what you pass changes.
# stats = [HP, Atk, Def, SpA, SpD, Spe].  Unique id >= 90000.  Types and the (single) ability are what the Mega gets.
Zuper_Ampharos_Z = register_pokemon(
    "zuper-ampharos-z", id=90001, based_on="ampharos-mega",
    types=["Electric", "Dragon"],
    stats=[120, 50, 120, 150, 120, 152],
    abilities=["Zuperbia Blessing"],                       # the first entry becomes the Mega's ability
    label="Zuper Ampharos Z",                          # shown in battle: "Ampharos Mega Evolved into Mega Ampharos Z!"
    is_form=True,                                     # a form of Ampharos, not a new species
)

# The stone links "ampharos holding this stone" -> the form above. Not sold in the shop (for_sale=True to sell it).
ZUPER_AMPHAROSITE = register_mega("zuper-ampharosite", species="Zuper Ampharos", form=Zuper_Ampharos_Z, name="Zuper Ampharosite")


# =================================================================================================================
# 5) A BRAND NEW SPECIES (optional example)
# =================================================================================================================
# No based_on = fully yours: types and stats are required. Sprites are URLs (None = the bot's placeholder);
# copying them from an existing Pokemon with based_on="pichu" is the quickest way to get art.
register_pokemon(
    "Zuper Ampharos", id=90100, based_on="ampharos", types=["Electric", "Dragon"], stats=[120, 75, 85, 150, 90, 55],
)


# =================================================================================================================
# 5b) ROYAL PIPLUP (the developer's own): Born to Rule + Twin Magnum, base stats 110/85/130/255/130/201, can't evolve
# =================================================================================================================
# Born to Rule is several abilities in one. Most of it lives in the engine (it checks for "born-to-rule"):
#   Mold Breaker (MOLD_BREAKERS) · every hit a critical hit (restrictions.crit_chance_for) doing Sniper's x2.25 (damage)
#   · Queenly Majesty: foes' priority moves fail (execution.priority_blocked) · Good as Gold: status moves fail (avoids_move)
#   · Royal Winds on entry: a primal weather like Delta Stream, but Water-type weaknesses are neutralised; it ends when no
#     Pokemon with Born to Rule is on the field (gamedata.PRIMAL_ABILITIES).
def _royal_entry(att, dfn, log, field):
    set_weather(field, "royal", log, f"{att['label']}'s Born to Rule summoned the royal winds!", turns=999, primal="royal")

define_ability(
    "Born to Rule",
    "Mold Breaker, Queenly Majesty and Good as Gold in one: it ignores the foe's abilities, the foe's priority moves and "
    "status moves don't work on it. Every hit it lands is a critical hit, and its critical hits do x2.25 (like Sniper). "
    "On entry it summons Royal Winds: like Delta Stream, but Water-type weaknesses are neutralised; they last while it "
    "is on the field.",
    desc_es="Mold Breaker, Queenly Majesty y Good as Gold juntas: ignora las habilidades del rival, y los movimientos con "
            "prioridad y de estado del rival no le afectan. Cada golpe que da es crítico, y sus críticos hacen x2.25 (como "
            "Sniper). Al entrar invoca Royal Winds: como Delta Stream, pero neutraliza las debilidades del tipo Water; "
            "duran mientras esté en el campo.",
    on_entry=_royal_entry,
)

TWIN_MAGNUM = register_move(
    "Twin Magnum", "Water", 100, category="special", accuracy=100, pp=8, min_hits=2, max_hits=2, makes_contact=False,
    crit_drop=[{"stat": "spd", "change": -2}],      # each critical hit: the target's Sp. Def -2
)

ROYAL_PIPLUP = register_pokemon(
    "Royal Piplup", id=90200, based_on="piplup", types=["Water"],
    stats=[110, 85, 130, 255, 130, 201], abilities=["Born to Rule"], hidden_abilities=[],
)                                                   # a species of its own: no evolution chain, so it can't evolve


# =================================================================================================================
# 6) GIFT PRESETS:  !give @player zuper-ampharos
# =================================================================================================================
# Every key of give_pokemon() works here: species, level, moves (max 4, slugs), ability, held_item, nature, ivs, evs,
# shiny, gender ("M" / "F" / "-"), nickname, friendship.
PERFECT_IVS = {"hp": 31, "attack": 31, "defense": 31, "special-attack": 31, "special-defense": 31, "speed": 31}

GIFTS = {
    "royal-piplup": dict(
        species="Royal Piplup", level=100, moves=[TWIN_MAGNUM, "ice-beam", "flash-cannon", "grass-knot"],
        ability="Born to Rule", nature="Timid", ivs=PERFECT_IVS, gender="F",
        evs={"hp": 4, "special-attack": 252, "speed": 252},
    ),
    "zuper-ampharos": dict(
        species="Zuper Ampharos", level=60, nickname="Zuper",
        moves=[STATIC_LANCE, DRACO_PLANET,SUCKER_BOLT],
        ability="Static",                   # custom ability while NOT mega evolved
        held_item=ZUPER_AMPHAROSITE,                      # holding the stone = it can Mega Evolve into Mega Ampharos Z
        nature="Timid", ivs=PERFECT_IVS,
        evs={"hp": 4, "special-attack": 252, "speed": 252},
    ),
}
