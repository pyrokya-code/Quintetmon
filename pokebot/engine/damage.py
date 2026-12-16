"""Power and damage calculation."""

from __future__ import annotations

import random

from pokebot.api import normalize_name
from pokebot.custom.registry import ability_mult, run_ability_hook
from pokebot.battle_items import TYPE_BOOST_ITEMS, resist_berry_works
from pokebot.engine.core import (
    ATE_ABILITIES,
    ab,
    aura_mult,
    forced_down,
    boosted_stat,
    def_ab,
    eff_weight,
    has_secondary,
    hp_frac,
    is_grounded,
    it,
    move_type_for,
    ogerpon_mask,
    side,
    side_key,
    tera_stab,
    wx,
)
from pokebot.engine.stats import TYPE_CHART, get_stage_multiplier, get_type_multiplier
from pokebot.gamedata import LEGEND_ORBS, PLATES

MASK_ITEMS = ("wellspring-mask", "hearthflame-mask", "cornerstone-mask")
from pokebot.gamedata import GENDER_FEMALE, GENDER_MALE
from pokebot.movedata import PUNCHING_MOVES, SOUND_MOVES


def poke_mod(value, mult):
    """value x mult as the games do it: the multiplier in 4096ths, the result rounded to the nearest whole number
    with an exact half rounded down (Showdown's modify / pokeRound)."""
    if mult == 1:
        return value
    x = value * round(mult * 4096) / 4096
    return int(x) + (1 if x - int(x) > 0.5 else 0)


def dynamic_power(move, att, dfn, field=None):
    slug = move.get("slug", "")
    field = field or {}
    base = move.get("power", 40) or 40
    terrain = field.get("terrain")

    if slug == "echoed-voice":
        return 40 * min(5, field.get("echoed_voice_count", 0) + 1)
    if slug == "lash-out" and att is not None:      # double when one of its stats fell this turn
        from pokebot.engine.core import stats_changed_this_turn
        return base * 2 if stats_changed_this_turn(att, field, raised=False) else base
    if slug == "water-shuriken" and att is not None and att.get("form") == "ash":
        return 20                                    # Ash-Greninja's Water Shuriken: 20 power (and always 3 hits)
    if slug in ("magnitude", "present", "fling", "natural-gift", "spit-up") and move.get("_power"):
        return move["_power"]                     # rolled / worked out once when the move was used (execution.py)
    if slug == "trump-card":
        left = (att.get("pp") or {}).get(slug, 5)
        return {0: 200, 1: 80, 2: 60, 3: 50}.get(left, 40)
    if slug == "hard-press":
        return max(1, int(100 * dfn["current_hp"] / max(1, dfn["max_hp"])))
    if slug in ("pika-papow", "veevee-volley"):
        return max(1, min(102, int(att.get("friendship", 70) * 10 / 25)))
    if slug in ("grass-knot", "low-kick"):
        kg = eff_weight(dfn) / 10.0
        for limit, p in ((10.0, 20), (25.0, 40), (50.0, 60), (100.0, 80), (200.0, 100)):
            if kg < limit:
                return p
        return 120
    if slug in ("heavy-slam", "heat-crash"):
        ratio = eff_weight(att) / max(1, eff_weight(dfn))
        return 120 if ratio >= 5 else 100 if ratio >= 4 else 80 if ratio >= 3 else 60 if ratio >= 2 else 40
    if slug == "acrobatics":
        return 110 if not it(att) else 55
    if slug == "assurance":
        return 120 if sum(dfn["dmg_taken"].values()) > 0 else 60
    if slug in ("flail", "reversal"):
        p = 48 * att["current_hp"] // max(1, att["max_hp"])
        return 200 if p <= 1 else 150 if p <= 4 else 100 if p <= 9 else 80 if p <= 16 else 40 if p <= 32 else 20
    if slug in ("eruption", "water-spout", "dragon-energy"):
        return max(1, int(150 * att["current_hp"] / max(1, att["max_hp"])))
    if slug == "gyro-ball":
        return min(150, max(1, int(25 * dfn["speed"] / max(1, att["speed"])) + 1))
    if slug == "electro-ball":
        r = att["speed"] / max(1, dfn["speed"])
        return 150 if r >= 4 else 120 if r >= 3 else 80 if r >= 2 else 60 if r >= 1 else 40
    if slug == "hex":
        return 130 if dfn.get("status") else 65
    if slug == "venoshock":
        return 130 if dfn.get("status") in ("psn", "tox") else 65
    if slug == "brine":
        return 130 if hp_frac(dfn) <= 0.5 else 65
    if slug == "facade":
        return 140 if att.get("status") in ("brn", "psn", "tox", "par") else 70
    if slug in ("stored-power", "power-trip"):
        return 20 + 20 * sum(max(0, s) for s in att["stat_stages"].values())
    if slug == "punishment":
        return min(200, 60 + 20 * sum(max(0, s) for s in dfn["stat_stages"].values()))
    if slug in ("wring-out", "crush-grip"):
        return max(1, int(120 * dfn["current_hp"] / max(1, dfn["max_hp"])))
    if slug == "weather-ball":
        return 100 if wx(field) else 50
    if slug == "terrain-pulse":
        return 100 if terrain and is_grounded(att) else 50
    if slug == "rising-voltage":
        return 140 if terrain == "electric" and is_grounded(dfn) else 70
    if slug in ("barb-barrage", "infernal-parade"):
        return 120 if dfn.get("status") else 60
    if slug in ("avalanche", "revenge"):
        return 120 if sum(att["dmg_taken"].values()) > 0 else 60
    if slug == "retaliate":
        return 140 if field.get("ally_fainted_prev", {}).get(side_key(att)) else 70
    if slug == "last-respects":
        return 50 + 50 * sum(1 for x in field.get("parties", {}).get(side_key(att), []) if x["current_hp"] <= 0)
    if slug in ("stomping-tantrum", "temper-flare") and att is not None:     # its move failed last turn
        ft = att.get("failed_turn")
        return base * 2 if ft is not None and ft == field.get("turn_id", 0) - 1 else base
    if slug == "rage-fist" and att is not None:
        return min(350, 50 + 50 * att.get("rage_fist_count", 0))
    terrain = field.get("terrain")
    if slug == "expanding-force" and terrain == "psychic" and att is not None and is_grounded(att):
        return 120
    if slug == "misty-explosion" and terrain == "misty" and att is not None and is_grounded(att):
        return 150
    if slug == "psyblade" and terrain == "electric":
        return int(base * 1.5)
    if slug in ("solar-beam", "solar-blade") and wx(field) in ("rain", "sand", "snow"):
        return base // 2
    if slug == "grav-apple" and field.get("gravity"):
        return base * 3 // 2
    if slug in ("fusion-bolt", "fusion-flare"):                 # right after the other one this turn
        last = field.get("fusion_used")
        return base * 2 if last and last[0] == field.get("turn_id", 0) and last[1] != slug else base
    if slug == "payback":
        return 100 if dfn.get("moved") else 50
    if slug in ("bolt-beak", "fishious-rend"):
        return 170 if not dfn.get("moved") else 85
    if slug == "return":
        return max(1, int(att.get("friendship", 70) / 2.5))
    if slug == "frustration":
        return max(1, int((255 - att.get("friendship", 70)) / 2.5))
    return base


def _team_of(p, field):
    """`p`'s allies on the field (a raid's team, raid_combat.py), still standing; None outside a raid."""
    team = (field or {}).get("raid_allies")
    if not team or not any(m is p for m in team):
        return None
    return [m for m in team if m is not p and m["current_hp"] > 0]


def _base_type_mult(att, dfn, move, mtype, a_hab, field):
    """(the defender's types as this move sees them, their plain type multiplier): Scrappy / Mind's Eye, Foresight,
    Miracle Eye, Ring Target / Iron Ball and the ignore_immunity hooks."""
    d_types = dfn["types"]
    if a_hab in ("scrappy", "minds-eye") and mtype in ("Normal", "Fighting"):
        d_types = [t for t in d_types if t != "Ghost"]
    ignore_imm = bool(run_ability_hook("ignore_immunity", a_hab, att, dfn, move, mtype, field))
    if dfn.get("identified") and mtype in ("Normal", "Fighting"):      # Foresight / Odor Sleuth
        d_types = [t for t in d_types if t != "Ghost"] or ["Normal"]
    if dfn.get("miracle_eye") and mtype == "Psychic":                  # Miracle Eye
        d_types = [t for t in d_types if t != "Dark"] or ["Normal"]
    if mtype == "Ground" and "Flying" in d_types and (forced_down(dfn) or move.get("slug") == "thousand-arrows"):
        d_types = [t for t in d_types if t != "Flying"] or ["Normal"]      # grounded: Ground hits it, neutral
    if it(dfn) == "ring-target" or (mtype == "Ground" and it(dfn) == "iron-ball"):
        ignore_imm = True                                   # Ring Target / Iron Ball: no type immunity
    mult = get_type_multiplier(mtype, d_types, ignore_immunity=ignore_imm)
    if mtype == "Fire" and dfn.get("tar_shot") and not dfn.get("terastallized"):
        mult *= 2                                           # Tar Shot
    return d_types, mult


def type_immune(att, dfn, move, field=None):
    """True when `dfn`'s type makes it immune to `move` (a Normal type against Spectral Thief...)."""
    field = field or {}
    mtype = move_type_for(att, move, field)
    if mtype == "Stellar":
        return False
    return _base_type_mult(att, dfn, move, mtype, ab(att), field)[1] == 0


def stab_of(att, mtype, a_hab=None):
    """(STAB multiplier, is a Tera Type move) of `att` using a move of type `mtype`, as the damage formula counts it:
    1.5x for its own types, Adaptability 2x; Terastallized: the Tera rules (core.tera_stab), Adaptability on the
    Tera Type 2x / 2.25x, Stellar's boost as it is."""
    if a_hab is None:
        a_hab = ab(att)
    if att.get("terastallized"):
        stab, tera_move = tera_stab(att, mtype, adaptability=a_hab == "adaptability")
        if att["tera_type"] == "Stellar":
            pass                               # the Stellar boost already includes everything
        elif a_hab == "adaptability" and tera_move:
            stab = 2.25 if stab == 2.0 else 2.0
        elif a_hab == "adaptability" and stab > 1.0:
            stab = 2.0
        return stab, tera_move
    stab = 1.5 if mtype in att["types"] else 1.0
    if a_hab == "adaptability" and stab > 1.0:
        stab = 2.0
    return stab, False


def calc_damage(att, dfn, move, is_crit=False, field=None):
    """Returns (damage, type_multiplier, stab). Follows the Gen 5+ damage formula order."""
    field = field or {}
    slug = move.get("slug", "")
    level = att["level"]
    power = dynamic_power(move, att, dfn, field)
    mtype = move_type_for(att, move, field)
    a_hab, d_hab = ab(att), def_ab(att, dfn)
    weather, terrain = wx(field), field.get("terrain")
    special = move.get("class") == "special"
    if slug in ("tera-blast", "tera-starstorm") and mtype == "Stellar" or slug == "tera-blast" and att.get("terastallized") \
            or move.get("best_attack_stat"):
        # Tera Blast (and Terapagos' Stellar Tera Starstorm) hit with the higher attacking stat
        special = not (att["attack"] * get_stage_multiplier(att["stat_stages"]["atk"])
                       > att["special-attack"] * get_stage_multiplier(att["stat_stages"]["spa"]))

    # ---- type effectiveness
    d_types, type_mult = _base_type_mult(att, dfn, move, mtype, a_hab, field)
    if mtype == "Stellar":                      # neutral against everything, super effective on Terastallized Pokemon
        type_mult = 2.0 if dfn.get("terastallized") else 1.0
    if slug == "freeze-dry" and "Water" in d_types:
        type_mult *= 4                         # Ice is resisted by Water; Freeze-Dry flips it to x2
    if slug == "flying-press":
        type_mult *= get_type_multiplier("Flying", d_types)
    if field.get("primal") == "wind" and "Flying" in d_types:
        fly = TYPE_CHART.get(mtype, {}).get("Flying", 1.0)
        if fly > 1:
            type_mult /= fly                # Delta Stream: Flying-type weaknesses are neutralised
    if field.get("primal") == "royal" and "Water" in d_types:
        wat = TYPE_CHART.get(mtype, {}).get("Water", 1.0)
        if wat > 1:
            type_mult /= wat                # (custom) Royal Aura: Water-type weaknesses are neutralised
    if type_mult == 0:
        return 0, 0.0, 1.0
    if d_hab == "tera-shell" and dfn["current_hp"] == dfn["max_hp"]:
        type_mult = 0.5                        # Tera Shell: the first hit at full HP is always resisted

    if slug == "tera-blast" and mtype == "Stellar":
        power = 100
    stab, tera_move = stab_of(att, mtype, a_hab)

    # ---- offensive / defensive stat selection
    if slug == "foul-play":
        a_owner, a_key, a_st, d_key, d_st = dfn, "attack", "atk", "defense", "def"
    elif slug == "body-press":
        a_owner, a_key, a_st, d_key, d_st = att, "defense", "def", "defense", "def"
    elif slug in ("psyshock", "psystrike", "secret-sword"):
        a_owner, a_key, a_st, d_key, d_st = att, "special-attack", "spa", "defense", "def"
    elif special:
        a_owner, a_key, a_st, d_key, d_st = att, "special-attack", "spa", "special-defense", "spd"
    else:
        a_owner, a_key, a_st, d_key, d_st = att, "attack", "atk", "defense", "def"

    a_stage, d_stage = a_owner["stat_stages"][a_st], dfn["stat_stages"][d_st]
    if is_crit:
        a_stage, d_stage = max(0, a_stage), min(0, d_stage)
    if d_hab == "unaware":
        a_stage = 0
    if a_hab == "unaware" or slug in ("chip-away", "sacred-sword", "darkest-lariat"):
        d_stage = 0                                  # these moves ignore the target's stat changes
    atk = int(a_owner[a_key] * get_stage_multiplier(a_stage))
    raw_def = {"defense": "special-defense", "special-defense": "defense"}[d_key] if field.get("wonder_room") else d_key
    defn = int(dfn[raw_def] * get_stage_multiplier(d_stage))        # Wonder Room swaps the raw Defense and Sp. Def

    # ---- attack-stat modifiers
    am = 1.0
    b_att, b_dfn = boosted_stat(att, field), boosted_stat(dfn, field)
    if not special and slug != "body-press":
        if a_hab in ("huge-power", "pure-power"):
            am *= 2.0
        if a_hab in ("hustle", "gorilla-tactics"):
            am *= 1.5
        if a_hab == "guts" and att["status"]:
            am *= 1.5
        if a_hab == "toxic-boost" and att["status"] in ("psn", "tox"):
            am *= 2.0                                   # Champions patch (Dec 2026): x1.5 -> x2
        if a_hab == "orichalcum-pulse" and weather == "sun":
            am *= 4 / 3
        if a_hab == "flower-gift" and weather == "sun":
            am *= 1.5
        if b_att == "atk":
            am *= 1.3
        if ab(dfn) == "tablets-of-ruin" and a_hab != "tablets-of-ruin":
            am *= 0.75
        if it(att) == "choice-band":
            am *= 1.5
        if it(att) == "thick-club" and (att.get("species") or "").startswith(("cubone", "marowak")):   # Alolan Marowak too
            am *= 2
    elif special:
        if a_hab == "solar-power" and weather == "sun":
            am *= 1.5
        if a_hab == "flare-boost" and att["status"] == "brn":
            am *= 1.5
        if a_hab == "hadron-engine" and terrain == "electric":
            am *= 4 / 3
        if b_att == "spa":
            am *= 1.3
        if ab(dfn) == "vessel-of-ruin" and a_hab != "vessel-of-ruin":
            am *= 0.75
        if it(att) == "choice-specs":
            am *= 1.5
    if it(att) == "light-ball" and normalize_name(att.get("species") or "").startswith("pikachu"):
        am *= 2.0                                     # Light Ball: Pikachu's Attack and Sp. Atk doubled
    team = _team_of(att, field)                     # a raid's allies (raid_combat.py): their abilities help
    if team:
        if not special and weather == "sun" and any(ab(m) == "flower-gift" for m in team):
            am *= 1.5
        if special and a_hab in ("plus", "minus") and any(ab(m) in ("plus", "minus") for m in team):
            am *= 1.5
    if a_hab == "defeatist" and hp_frac(att) <= 0.5:
        am *= 0.5
    if a_hab == "slow-start" and att["turns_out"] < 5 and not special:
        am *= 0.5
    if a_hab == "stakeout" and dfn.get("fresh"):                     # the target came in this very turn
        am *= 2.0
    if a_hab == "fire-mane" and mtype == "Fire":                     # Fire Mane (Z-A)
        am *= 1.5
    atk = max(1, poke_mod(atk, am))

    # ---- defence-stat modifiers
    dm = 1.0
    if it(dfn) == "eviolite" and dfn.get("not_fully_evolved"):
        dm *= 1.5
    if it(dfn) == "assault-vest" and d_key == "special-defense":      # Assault Vest: +50% Sp. Def
        dm *= 1.5
    from pokebot.engine.more_items import defense_mult
    dm *= defense_mult(dfn, d_key)                                    # Metal Powder (Ditto)
    if d_key == "defense":
        if d_hab == "marvel-scale" and dfn["status"]:
            dm *= 1.5
        if d_hab == "grass-pelt" and terrain == "grassy":
            dm *= 1.5
        if d_hab == "fur-coat":
            dm *= 2.0
        if b_dfn == "def":
            dm *= 1.3
        if weather == "snow" and "Ice" in dfn["types"]:
            dm *= 1.5
        if a_hab == "sword-of-ruin" and d_hab != "sword-of-ruin":
            dm *= 0.75
    else:
        if b_dfn == "spd":
            dm *= 1.3
        if d_hab == "flower-gift" and weather == "sun":
            dm *= 1.5
        if weather == "sand" and "Rock" in dfn["types"]:
            dm *= 1.5
        if a_hab == "beads-of-ruin" and d_hab != "beads-of-ruin":
            dm *= 0.75
    defn = max(1, poke_mod(defn, dm))

    # ---- base power modifiers
    pm = power_mods(att, dfn, move, field, power, mtype, special, team)
    power = max(1, poke_mod(power, pm))
    if tera_move:                              # after every power modifier (Technician...), as Showdown's getDamage
        power = tera_floor(move, power)

    # ---- base damage
    dmg = ((2 * level // 5 + 2) * power * atk // defn) // 50 + 2

    if a_hab == "mega-sol":                                          # Mega Sol (Z-A): its moves act as in the sun
        weather = "sun"
    if weather in ("rain", "sun") and "utility-umbrella" in (it(att), it(dfn)):
        weather = None                                               # Utility Umbrella: no sun / rain changes
    if weather == "rain":
        dmg = poke_mod(dmg, 1.5 if mtype == "Water" else 0.5 if mtype == "Fire" else 1)
    elif weather == "sun":
        if slug == "hydro-steam":
            dmg = poke_mod(dmg, 1.5)
        else:
            dmg = poke_mod(dmg, 1.5 if mtype == "Fire" else 0.5 if mtype == "Water" else 1)

    if is_crit:
        dmg = int(dmg * (2.25 if a_hab in ("sniper", "born-to-rule") else 1.5))
    if slug in ("collision-course", "electro-drift") and type_mult > 1.0:
        dmg = int(dmg * 4 / 3)

    dmg = int(dmg * random.randint(85, 100) / 100)
    dmg = poke_mod(dmg, stab)
    dmg = int(dmg * type_mult)

    if not special and att.get("status") == "brn" and slug != "facade" and a_hab != "guts":
        dmg //= 2

    # ---- final modifiers (one chained modifier, rounded the games' way: poke_mod)
    fm = 1.0
    if it(att) == "expert-belt" and type_mult > 1:
        fm *= 4915 / 4096
    if it(att) == "life-orb":
        fm *= 5324 / 4096
    if field and not is_crit and a_hab != "infiltrator":
        s = side(field, dfn)
        if s["aurora-veil"] > 0 or (not special and s["reflect"] > 0) or (special and s["light-screen"] > 0):
            fm *= 0.5
    if d_hab in ("multiscale", "shadow-shield") and dfn["current_hp"] == dfn["max_hp"]:
        fm *= 0.5
    if d_hab in ("filter", "solid-rock", "prism-armor") and type_mult > 1:
        fm *= 0.75
    if d_hab == "aura-guard" and move.get("makes_contact"):        # Aura Guard (Z-A): contact x0.5
        fm *= 0.5
    if d_hab == "fluffy":
        fm *= (0.5 if move.get("makes_contact") else 1) * (2.0 if mtype == "Fire" else 1)
    if d_hab == "ice-scales" and special:
        fm *= 0.5
    if d_hab == "thick-fat" and mtype in ("Fire", "Ice"):
        fm *= 0.5
    if d_hab in ("heatproof", "water-bubble") and mtype == "Fire":
        fm *= 0.5
    if d_hab == "dry-skin" and mtype == "Fire":
        fm *= 1.25
    if d_hab == "punk-rock" and slug in SOUND_MOVES:
        fm *= 0.5
    if d_hab == "purifying-salt" and mtype == "Ghost":
        fm *= 0.5
    if a_hab == "tinted-lens" and type_mult < 1:
        fm *= 2.0
    if a_hab == "neuroforce" and type_mult > 1:
        fm *= 1.25
    if dfn.get("glaive_rush"):
        fm *= 2.0
    if resist_berry_works(dfn, mtype, type_mult):
        fm *= 0.5
    fm *= ability_mult("incoming_mult", d_hab, att, dfn, move, mtype, type_mult, field)
    if field and field.get("spread"):                   # a move hitting several targets at once
        fm *= 0.75
    d_team = _team_of(dfn, field)
    if d_team and any(ab(m) == "friend-guard" for m in d_team):
        fm *= 0.75
    if dfn.get("raid_shield"):           # a Tera Raid boss's shield (raids.py)
        fm *= shield_mult(att, mtype)
    if att.get("guild_power"):           # the guild boss: stronger for every HP bar broken (guild_weekly.power_for)
        fm *= att["guild_power"]
    if dfn.get("guild_power"):
        fm /= dfn["guild_power"]
    return max(1, poke_mod(dmg, fm)), type_mult, stab


def shield_mult(att, mtype):
    """The raid shield's cut on `att`'s move of type `mtype`: x0.20 / x0.35 / x0.75 by its Tera (a move of its Tera
    type gets the most through). A Mega Evolved Pokemon counts as Terastallized into its own types, a Z-Crystal holder
    into the crystal's type."""
    from pokebot.zmoves import crystal_type
    tera = att.get("terastallized") and att.get("tera_type")
    if tera:
        return 0.75 if tera == mtype else 0.35
    if att.get("mega_done") and att.get("form") == "mega":
        return 0.75 if mtype in (att.get("types") or ()) else 0.35
    crystal = crystal_type(att)
    if crystal:
        return 0.75 if crystal == mtype else 0.35
    return 0.20


def confusion_damage(p):
    atk = int(p["attack"] * get_stage_multiplier(p["stat_stages"]["atk"]))
    defn = max(1, int(p["defense"] * get_stage_multiplier(p["stat_stages"]["def"])))
    dmg = ((2 * p["level"] // 5 + 2) * 40 * atk // defn) // 50 + 2
    return max(1, int(dmg * random.randint(85, 100) / 100))


def roll_hits(lo, hi):
    if hi <= 1:
        return 1
    if (lo, hi) == (2, 5):
        return random.choices([2, 3, 4, 5], [35, 35, 15, 15])[0]
    return random.randint(lo, hi)


def effective_speed(p, field=None):
    field = field or {}
    spe = int(p["speed"] * get_stage_multiplier(p["stat_stages"]["spe"]))
    hab, w, t = ab(p), wx(field), field.get("terrain")
    if (w == "sun" and hab == "chlorophyll") or (w == "rain" and hab == "swift-swim") \
            or (w == "sand" and hab == "sand-rush") or (w == "snow" and hab == "slush-rush") \
            or (t == "electric" and hab == "surge-surfer"):
        spe *= 2
    if hab == "unburden" and p.get("start_item") and not p.get("held_item"):
        spe *= 2
    if boosted_stat(p, field) == "spe":
        spe = int(spe * 1.5)
    if it(p) == "choice-scarf":
        spe = int(spe * 1.5)
    from pokebot.engine.more_items import speed_mult
    spe = int(spe * speed_mult(p))                       # Iron Ball (half), Quick Powder (Ditto: double)
    if hab == "slow-start" and p["turns_out"] < 5:
        spe //= 2
    if p["status"] and hab == "quick-feet":
        spe = int(spe * 1.5)
    elif p["status"] == "par":
        spe //= 2
    if field and side(field, p)["tailwind"] > 0:
        spe *= 2
    return max(1, spe)

def shown_stats(p, field=None):
    """The Pokemon's stats as they stand on the field (Showdown's tooltip): stat stages plus its own ability, item,
    status and the weather / terrain - Quark Drive / Protosynthesis, Huge Power, Guts, Choice Band / Specs / Scarf,
    Eviolite, Assault Vest, sand / snow, Tailwind, paralysis... What depends on the foe or the move (Ruin abilities,
    Stakeout, Unaware, a crit) is left out. Same rules as calc_damage / effective_speed."""
    field = field or {}
    hab, weather, terrain, status = ab(p), wx(field), field.get("terrain"), p.get("status")
    stages = p.get("stat_stages") or {}
    boosted = boosted_stat(p, field)
    item = it(p)
    out = {}
    for key, st in (("attack", "atk"), ("defense", "def"), ("special-attack", "spa"), ("special-defense", "spd")):
        v, m = int(p[key] * get_stage_multiplier(stages.get(st, 0))), 1.0
        if boosted == st:
            m *= 1.3
        if key == "attack":
            if hab in ("huge-power", "pure-power"):
                m *= 2.0
            if hab in ("hustle", "gorilla-tactics"):
                m *= 1.5
            if hab == "guts" and status:
                m *= 1.5
            if hab == "toxic-boost" and status in ("psn", "tox"):
                m *= 2.0
            if hab == "orichalcum-pulse" and weather == "sun":
                m *= 4 / 3
            if hab == "flower-gift" and weather == "sun":
                m *= 1.5
            if item == "choice-band":
                m *= 1.5
            if item == "thick-club" and (p.get("species") or "").startswith(("cubone", "marowak")):
                m *= 2
            if hab == "slow-start" and p.get("turns_out", 0) < 5:
                m *= 0.5
        elif key == "special-attack":
            if hab == "solar-power" and weather == "sun":
                m *= 1.5
            if hab == "flare-boost" and status == "brn":
                m *= 1.5
            if hab == "hadron-engine" and terrain == "electric":
                m *= 4 / 3
            if item == "choice-specs":
                m *= 1.5
        elif key == "defense":
            if hab == "marvel-scale" and status:
                m *= 1.5
            if hab == "grass-pelt" and terrain == "grassy":
                m *= 1.5
            if hab == "fur-coat":
                m *= 2.0
            if weather == "snow" and "Ice" in (p.get("types") or []):
                m *= 1.5
        else:
            if hab == "flower-gift" and weather == "sun":
                m *= 1.5
            if weather == "sand" and "Rock" in (p.get("types") or []):
                m *= 1.5
            if item == "assault-vest":
                m *= 1.5
        if key in ("attack", "special-attack"):
            if item == "light-ball" and normalize_name(p.get("species") or "").startswith("pikachu"):
                m *= 2.0
            if hab == "defeatist" and hp_frac(p) <= 0.5:
                m *= 0.5
        else:
            if item == "eviolite" and p.get("not_fully_evolved"):
                m *= 1.5
            from pokebot.engine.more_items import defense_mult
            m *= defense_mult(p, key)
        out[key] = max(1, int(v * m))
    out["speed"] = effective_speed(p, field)
    return out


def power_mods(att, dfn, move, field, power, mtype, special, team):
    """The base power multiplier (abilities, items, terrain, auras...): calc_damage's, and the move buttons' "real power"."""
    slug, a_hab = move.get("slug", ""), ab(att)
    weather, terrain = wx(field), field.get("terrain")
    a_ground, d_ground = is_grounded(att), is_grounded(dfn)
    pm = 1.0
    if a_hab == "technician" and power <= 60:
        pm *= 1.5
    if a_hab == "sharpness" and move.get("is_slicing"):
        pm *= 1.5
    if a_hab == "iron-fist" and move.get("is_punching"):
        pm *= 1.2
    if a_hab == "strong-jaw" and move.get("is_biting"):
        pm *= 1.5
    if a_hab == "mega-launcher" and move.get("is_pulse"):
        pm *= 1.5
    if a_hab == "tough-claws" and move.get("makes_contact") and not (it(att) == "punching-glove" and slug in PUNCHING_MOVES):
        pm *= 1.3
    if a_hab == "reckless" and (move.get("drain", 0) < 0 or (move.get("recoil_max") and slug != "struggle")):
        pm *= 1.2
    if a_hab == "sheer-force" and has_secondary(move):
        pm *= 1.3
    if a_hab == "punk-rock" and slug in SOUND_MOVES:
        pm *= 1.3
    if a_hab == "analytic" and dfn.get("moved"):
        pm *= 1.3
    if a_hab == "rocky-payload" and mtype == "Rock":
        pm *= 1.5
    if a_hab == "steelworker" and mtype == "Steel":
        pm *= 1.5
    if a_hab == "transistor" and mtype == "Electric":
        pm *= 1.3
    if a_hab == "dragons-maw" and mtype == "Dragon":
        pm *= 1.5
    if a_hab == "water-bubble" and mtype == "Water":
        pm *= 2.0
    if a_hab == "sand-force" and weather == "sand" and mtype in ("Rock", "Ground", "Steel"):
        pm *= 1.3
    if a_hab == "rivalry" and att.get("gender") in (GENDER_MALE, GENDER_FEMALE) \
            and dfn.get("gender") in (GENDER_MALE, GENDER_FEMALE):
        pm *= 1.25 if att["gender"] == dfn["gender"] else 0.75
    if att.get("charged") and mtype == "Electric":
        pm *= 2.0
    if TYPE_BOOST_ITEMS.get(it(att)) == mtype or PLATES.get(it(att)) == mtype:
        pm *= 1.2
    from pokebot.engine import more_items
    pm *= more_items.power_mult(att, move, mtype)        # Muscle Band, Wise Glasses, Punching Glove, Soul Dew
    orb = LEGEND_ORBS.get(more_items.orb_item(att))
    if orb and normalize_name(att.get("species") or "").split("-")[0] == orb[0] and mtype in orb[1]:     # Adamant / Lustrous / Griseous Orb
        pm *= 1.2
    if att.get("flash_fire") and mtype == "Fire":       # Champions patch: the boost stays through Mega Evolution
        pm *= 1.5
    if slug == "knock-off" and dfn.get("held_item"):
        from pokebot.engine.status_moves import _locked_item
        if not _locked_item(dfn):                             # x1.5 when there's an item it can knock off
            pm *= 1.5
    if it(att) in MASK_ITEMS and ogerpon_mask(att):          # Ogerpon's Wellspring / Hearthflame / Cornerstone Mask
        pm *= 1.2
    if a_hab == "normalize":
        pm *= 1.2
    elif a_hab in ATE_ABILITIES and mtype != move.get("type") and slug != "weather-ball":
        pm *= 1.2
    if hp_frac(att) <= 1 / 3 and ((a_hab == "blaze" and mtype == "Fire") or (a_hab == "torrent" and mtype == "Water")
                                  or (a_hab == "overgrow" and mtype == "Grass") or (a_hab == "swarm" and mtype == "Bug")):
        pm *= 1.5
    if a_hab == "supreme-overlord":
        pm *= 1 + 0.1 * min(5, sum(1 for x in field.get("parties", {}).get(side_key(att), []) if x["current_hp"] <= 0))
    pm *= aura_mult(field, mtype)
    if (field.get("mud_sport") and mtype == "Electric") or (field.get("water_sport") and mtype == "Fire"):
        pm /= 3
    pm *= ability_mult("power_mult", a_hab, att, dfn, move, mtype, field)      # your own abilities (custom/content.py)
    if att.get("helping_hand"):                          # an ally's Helping Hand this turn
        pm *= 1.5
    if team is not None:
        if a_hab == "steely-spirit" and mtype == "Steel":
            pm *= 1.5
        for m in team:
            m_hab = ab(m)
            if m_hab == "battery" and special:
                pm *= 1.3
            elif m_hab == "power-spot":
                pm *= 1.3
            elif m_hab == "steely-spirit" and mtype == "Steel":
                pm *= 1.5
    if a_ground:
        if (terrain == "electric" and mtype == "Electric") or (terrain == "grassy" and mtype == "Grass") \
                or (terrain == "psychic" and mtype == "Psychic"):
            pm *= 1.3
    if d_ground:
        if terrain == "misty" and mtype == "Dragon":
            pm *= 0.5
        if terrain == "grassy" and slug in ("earthquake", "bulldoze", "magnitude"):
            pm *= 0.5
    return pm


def shown_power(att, dfn, move, field=None):
    """The power a move would hit with right now, as the move buttons show it (no crits, no random roll), or None."""
    field = field or {}
    if move.get("class") == "status":
        return None
    power = dynamic_power(move, att, dfn, field)
    if not power:
        return None
    mtype = move_type_for(att, move, field)
    special = move.get("class") == "special"
    if move.get("slug") == "tera-blast" and mtype == "Stellar":       # (as calc_damage)
        power = 100
    power = max(1, int(power * power_mods(att, dfn, move, field, power, mtype, special, _team_of(att, field))))
    if att.get("terastallized") and att.get("tera_type") == mtype:
        power = tera_floor(move, power)
    return power


# moves whose power is worked out each time from a listed 0 / 150 (Low Kick, Gyro Ball, Eruption...): no Tera floor
NO_TERA_FLOOR = {"eruption", "water-spout", "dragon-energy"}


def tera_floor(move, power):
    """A weak move of the Tera Type hits with at least 60 power (not multi-hit, priority or variable-power moves). As in
    Showdown's getDamage, it comes after the BasePower modifiers: Technician on a 40-power move makes 60, never 90."""
    if 0 < power < 60 and (move.get("max_hits") or 1) <= 1 and move.get("priority", 0) <= 0 \
            and move.get("power") and move.get("slug") not in NO_TERA_FLOOR:
        return 60
    return power
