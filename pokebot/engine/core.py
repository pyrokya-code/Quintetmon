"""Core battle mechanics that depend on each other: shared helpers, status conditions, stat stages and abilities."""

from __future__ import annotations

import random

from pokebot.api import move_title, normalize_name, species_label
from pokebot.engine.stats import apply_stats, get_stage_multiplier, get_type_multiplier
from pokebot.gamedata import (
    WEATHER_NAMES, GENDER_FEMALE,
    GENDER_MALE,
    MEGA_BY_MOVE,
    MEGA_STONES,
    NO_TERA_SPECIES,
    OGERPON_MASKS,
    PRIMAL_ABILITIES,
    STELLAR,
    PRIMAL_ORBS,
    STAGE_KEYS,
    STATUS_IMMUNE_TYPES,
    STAT_LABELS,
    TEMP_FORMS,
    WEATHER_END,
)
from pokebot.custom.registry import ABILITIES as CUSTOM_ABILITIES, MEGA_LABELS, run_ability_hook
from pokebot.engine.ability_flags import cant_suppress, no_skill_swap, no_trace
from pokebot.move_flags import FLAG_HEAL
from pokebot.items import item_name
from pokebot.movedata import SOUND_MOVES, WIND_MOVES, make_move, max_pp


def it(p):
    """Current held-item slug (normalized), or "" if none (Klutz ignores held items)."""
    if ab(p) == "klutz" or p.get("embargo") or p.get("magic_room"):    # Embargo / Magic Room: items do nothing
        return ""
    return normalize_name(p.get("held_item") or "")


ATE_ABILITIES = {"pixilate": "Fairy", "aerilate": "Flying", "refrigerate": "Ice", "galvanize": "Electric",
                 "dragonize": "Dragon"}


MOLD_BREAKERS = {"mold-breaker", "teravolt", "turboblaze", "born-to-rule"}
ANNOUNCED_ON_ENTRY = MOLD_BREAKERS | {"pressure", "dark-aura", "fairy-aura", "aura-break", "frisk", "forewarn",
                                     "anticipation", "unnerve", "as-one-glastrier", "as-one-spectrier", "cloud-nine",
                                     "air-lock", "neutralizing-gas", "intimidate", "trace", "download", "comatose"}


STAGE_BLOCKERS = {"clear-body", "white-smoke", "full-metal-body"}


STRUGGLE = make_move(slug="struggle", name="Struggle", power=50, accuracy=None, type="Typeless", recoil_max=0.25)


PASS_KEYS = ("stat_stages", "focus_energy", "substitute", "aqua_ring", "ingrain")


FLEE_EVENTS = {"player_fled", "wild_fled"}


FORCE_EVENT = {"player": "force_player_switch", "opp": "force_opp_switch"}   # Roar / Eject Button etc. (per side)


PIVOT_EVENT = {"player": "pivot", "opp": "pivot_opp"}                        # U-turn / Baton Pass / Wimp Out (per side)


STOP_EVENTS = FLEE_EVENTS | set(FORCE_EVENT.values())


TRANSFORM_KEYS = ("attack", "defense", "special-attack", "special-defense", "speed", "weight", "ability",
                  "front_sprite", "back_sprite")


UNTRANSFORMABLE_ABILITIES = {"imposter", "trace", "neutralizing-gas", "multitype", "disguise", "ice-face"}


CHARGE_TEXT = {
    "geomancy": "is absorbing power!",
    "fly": "flew up high!", "bounce": "sprang up!", "dig": "burrowed underground!",
    "dive": "hid underwater!", "phantom-force": "vanished instantly!",
    "shadow-force": "vanished instantly!", "razor-wind": "whipped up a whirlwind!",
    "skull-bash": "tucked in its head!", "sky-attack": "became cloaked in a harsh light!",
    "freeze-shock": "became cloaked in a freezing light!", "ice-burn": "became cloaked in freezing air!",
    "meteor-beam": "is overflowing with space power!", "electro-shot": "gathered electricity!",
    "solar-beam": "absorbed light!", "solar-blade": "absorbed light!",
}


def raw_ab(p):
    """The Pokemon's own ability, ignoring Neutralizing Gas."""
    return normalize_name(p.get("ability") or "")


def ab(p):
    """The Pokemon's active ability ("" while suppressed by Neutralizing Gas)."""
    return "" if p.get("ability_suppressed") or p.get("gastro_acid") else raw_ab(p)


def def_ab(att, dfn):
    """Defender's ability as seen by the attacker (Mold Breaker, Mycelium Might & co. ignore it)."""
    return "" if (ab(att) in MOLD_BREAKERS or att.get("mm_active") or att.get("ability_breaker")) else ab(dfn)

def side_key(p):
    return "player" if p.get("side", "player") == "player" else "opp"


def side(field, p):
    return field["sides"][side_key(p)]


def foe_side(field, p):
    return field["sides"]["opp" if side_key(p) == "player" else "player"]


def active_mons(field):
    """The two Pokemon currently on the field (singles only)."""
    return [m for m in ((field or {}).get("active") or {}).values() if m["current_hp"] > 0]


def wx(field):
    """Effective weather: None while Cloud Nine / Air Lock is on the field."""
    if not field:
        return None
    if any(ab(m) in ("cloud-nine", "air-lock") for m in active_mons(field)):
        return None
    return field.get("weather")


def refresh_gas(field):
    """Neutralizing Gas suppresses every other ability while its holder is on the field (not the ones that can't be
    suppressed: ability_flags.CANT_SUPPRESS)."""
    mons = list(((field or {}).get("active") or {}).values())
    gas = any(raw_ab(m) == "neutralizing-gas" and m["current_hp"] > 0 for m in mons)
    for m in mons:
        m["ability_suppressed"] = gas and raw_ab(m) != "neutralizing-gas" and not cant_suppress(m.get("ability")) \
            and it(m) != "ability-shield"


def forced_down(p):
    """Gravity, an Iron Ball or Smack Down / Thousand Arrows: grounded whatever its type, ability or Air Balloon."""
    return bool(p.get("gravity") or p.get("smacked_down") or it(p) == "iron-ball")


def is_grounded(p):
    if forced_down(p):                              # Gravity / an Iron Ball / Smack Down pull it down
        return True
    if p.get("magnet_rise") or p.get("telekinesis"):    # Magnet Rise / Telekinesis: floating for a few turns
        return False
    return "Flying" not in p["types"] and ab(p) != "levitate" and it(p) != "air-balloon"


GRAVITY_BLOCKED = {"fly", "bounce", "sky-drop", "high-jump-kick", "jump-kick", "magnet-rise", "telekinesis", "splash",
                   "flying-press", "floaty-fall"}


def set_gravity(field, on):
    """Starts / ends Gravity: every Pokemon of both parties is (or stops being) grounded."""
    field["gravity"] = 5 if on else 0
    for party in field.get("parties", {}).values():
        for mon in party:
            mon["gravity"] = on


def eff_weight(p):
    w = p.get("weight", 100)
    hab = ab(p)
    return max(1, w * 2 if hab == "heavy-metal" else w // 2 if hab == "light-metal" else w)


def hp_frac(p):
    return p["current_hp"] / max(1, p["max_hp"])


def pct_hp(p):
    """The HP that percentage damage is a share of. A raid boss's HP pool is many times its real HP, so (as in
    Scarlet / Violet's Tera Raids) poison, burn, Leech Seed, weather, recoil, Rocky Helmet and the like take a share
    of its real HP instead."""
    return p.get("raid_base_hp") or p["max_hp"]


def stats_changed_this_turn(p, field, raised=True):
    """Whether one of `p`'s stats rose (fell) this turn (Burning Jealousy / Alluring Voice; Lash Out)."""
    key = "raised_turn" if raised else "lowered_turn"
    return field is not None and key in p and p[key] == field.get("turn_id", 0)


def lose_hp(p, amount, log, text=None):
    amount = max(0, min(amount, p["current_hp"]))
    p["current_hp"] -= amount
    if text:
        log.append(f"{text} (-{amount} HP)")
    return amount


UNNERVE = ("unnerve", "as-one-glastrier", "as-one-spectrier")


def berry_effect(p, berry, log):
    """What eating a Berry does (Cud Chew, Bug Bite / Pluck): Sitrus / Oran heal, Lum cures; a resist Berry does
    nothing outside a hit."""
    if berry in ("sitrus-berry", "oran-berry"):
        amount = 10 if berry == "oran-berry" else max(1, p["max_hp"] // 4)
        heal_hp(p, amount * (2 if ab(p) == "ripen" else 1), log, f"{p['label']} restored HP!")
    elif berry == "lum-berry" and (p["status"] or p["confused"]):
        p["status"], p["confused"] = None, 0
        log.append(f"{p['label']} was cured!")


def ate_berry(p, slug):
    """A Berry was eaten: Cud Chew eats it again at the end of the next turn."""
    if ab(p) == "cud-chew" and not p.get("cud_chew"):
        p["cud_chew"] = {"berry": slug, "turns": 2}


ILLUSION_LOOK = ("name", "species", "front_sprite", "back_sprite", "types", "level", "gender", "shiny")


def illusion_enter(p, field):
    """Illusion (Zoroark): it comes in looking like the last Pokemon in its party that can still fight. Its name in the
    log is the disguise's until the illusion breaks; the rival's screen shows the disguise (activity_scene._mon)."""
    illusion_break(p, None)                              # a leftover one (an earlier switch-in) is gone
    if ab(p) != "illusion" or not field or field.get("raid_allies"):    # (a raid team: everyone sees who's who)
        return
    party = (field.get("parties") or {}).get(side_key(p)) or []
    pick = next((m for m in reversed(party) if m is not p and m["current_hp"] > 0), None)
    if pick is None:
        return
    p["illusion"] = {k: (list(pick[k]) if isinstance(pick.get(k), list) else pick.get(k)) for k in ILLUSION_LOOK}
    p["real_label"], p["label"] = p["label"], pick["label"]


def illusion_break(p, log):
    """Back to its own name and look (a damaging hit, its ability turned off, fainting, switching out)."""
    if not p.get("illusion"):
        return
    p["illusion"] = None
    p["label"] = p.pop("real_label", None) or p["label"]
    if log is not None:
        log.append(f"{p['label']}'s illusion wore off!")


def announce_faints(log, *mons):
    """ "X fainted!" right after whatever knocked it out (a hit, the end of the turn, hazards), once per faint."""
    for p in mons:
        if p is not None and p["current_hp"] <= 0 and not p.get("faint_logged"):
            p["faint_logged"] = True
            illusion_break(p, log)
            log.append(f"{p['label']} fainted!")
            for q in mons:                             # Soul-Heart: +1 Sp. Atk whenever another Pokemon faints
                if q is not None and q is not p and q["current_hp"] > 0 and ab(q) == "soul-heart":
                    change_stages(q, q, [{"stat": "spa", "change": 1}], log, {})


def heal_hp(p, amount, log, text=None):
    if p.get("heal_block") or p["current_hp"] <= 0:   # Heal Block; and nothing heals a fainted Pokemon back
        return 0
    amount = max(0, min(amount, p["max_hp"] - p["current_hp"]))
    p["current_hp"] += amount
    if text and amount:
        log.append(f"{text} (+{amount} HP)")
    return amount


def fresh_volatile():
    return {"stat_stages": {k: 0 for k in STAGE_KEYS}, "flinched": False, "recharge": False, "moves_used": [],
            "trapped_turns": 0, "trapped_move_name": "", "trapped_by": None, "no_escape_by": None, "tox_count": 1,
            "confused": 0, "infatuated": False, "seeded": False, "cursed": False, "yawn": 0, "substitute": 0, "protected": None,
            "protect_count": 0, "used_protect": False, "endure": False, "focus_energy": False,
            "ingrain": False, "aqua_ring": False, "no_escape": False, "perish": 0,
            "taunt": 0, "torment": False, "disable_slug": None, "disable_turns": 0, "encore_turns": 0,
            "last_move": None, "charging": None, "invulnerable": False, "turns_out": 0,
            "move_actions": 0, "fresh": False,
            "dmg_taken": {"physical": 0, "special": 0}, "roost_types": None, "moved": False,
            "chosen_move": None, "salt_cure": False, "syrup_bomb": 0, "tar_shot": False, "no_retreat": False, "smacked_down": False, "rampage": None, "glaive_rush": False,
            "flash_fire": False, "truant_skip": False, "booster_active": False, "paradox_announced": False, "paradox_stat": None,
            "protean_used": False, "charged": False, "mm_active": False, "ability_suppressed": False,
            "choice_lock": None, "gastro_acid": False, "magnet_rise": 0, "telekinesis": 0, "heal_block": 0, "throat_chop": 0,
            "embargo": 0, "destiny_bond": False, "stockpile": 0, "lock_on": False, "laser_focus": 0,
            "nightmare": False, "identified": False, "miracle_eye": False, "imprison": False, "grudge": False,
            "octolock": False, "powder": False, "magic_coat": False, "snatch": False, "electrified": False,
            "bide": None}


def backup_stat(p, *keys):
    """Remembers a value a move changes only for this battle stint (Skill Swap's ability, Power Trick's stats,
    Mimic's moves...): restore_transform puts it back when the Pokemon leaves, is caught or the battle ends."""
    store = p.get("battle_backup") or {}            # (None once restored: a fresh one for this stint)
    p["battle_backup"] = store
    for key in keys:
        if key not in store:
            value = p.get(key)
            store[key] = dict(value) if isinstance(value, dict) else [dict(m) if isinstance(m, dict) else m
                                                                       for m in value] if isinstance(value, list) else value


def transform_into(att, dfn, log):
    """Imposter / Transform: copy stats, types, moves, ability and stat stages of the target."""
    if att.get("transform_backup") or dfn["substitute"] > 0 or raw_ab(dfn) in UNTRANSFORMABLE_ABILITIES \
            or dfn.get("guild_boss") or att.get("guild_boss"):          # (the guild boss: no copies, raids.py)
        return False
    att["transform_backup"] = {k: att.get(k) for k in TRANSFORM_KEYS}
    att["transform_backup"]["types"] = list(att["types"])
    att["transform_backup"]["moves"] = [dict(m) for m in att["moves"]]
    att["transform_backup"]["pp"] = dict(att.get("pp") or {})
    for k in ("attack", "defense", "special-attack", "special-defense", "speed", "weight", "ability"):
        att[k] = dfn[k]
    for k in ("front_sprite", "back_sprite"):          # it looks like the target too
        if dfn.get(k):
            att[k] = dfn[k]
    if not att.get("terastallized") or att["tera_type"] == STELLAR:     # a Terastallized Pokemon keeps its Tera Type
        att["types"] = list(dfn["types"])
    att["moves"] = [dict(m) for m in dfn["moves"]]
    att["pp"] = {m["slug"]: min(5, max_pp(m)) for m in att["moves"]}       # copied moves come with 5 PP each
    att["stat_stages"] = dict(dfn["stat_stages"])
    log.append(f"{att['label']} transformed into {dfn['label']}!")
    return True


def restore_transform(p):
    backup = p.get("transform_backup")
    if backup:
        p.update(backup)
        p["transform_backup"] = None
    changed = p.get("battle_backup")
    if changed:
        p.update(changed)
        p["battle_backup"] = None


def pick_form_sprites(data, shiny):
    front = data["front_shiny"] if shiny and data.get("front_shiny") else data.get("front")
    back = data["back_shiny"] if shiny and data.get("back_shiny") else data.get("back")
    return front, back


def change_form(p, key, log=None, text=None, permanent=False):
    """Switches the Pokemon to a pre-fetched form ("base" restores the original one).
    Stats, types, weight and sprites come from the form's PokeAPI data. Returns True if the form changed."""
    data = (p.get("forms") or {}).get(key)
    if not data or p.get("form", "base") == key:
        return False
    old_max, old_hp = p["max_hp"], p["current_hp"]
    p["base_stats"], p["weight"] = data["stats"], data["weight"]
    p["base_types"], p["types"] = list(data["types"]), list(data["types"])
    if p.get("terastallized") and p["tera_type"] != STELLAR:   # it keeps its Tera Type; STAB follows the new form
        p["pre_tera_types"] = list(data["types"])
        p["base_types"], p["types"] = [p["tera_type"]], [p["tera_type"]]
    p["front_sprite"], p["back_sprite"] = pick_form_sprites(data, p.get("shiny"))
    p["form"] = key
    p["form_temp"] = key in TEMP_FORMS and not permanent
    apply_stats(p)
    if p["max_hp"] != old_max and old_hp > 0:
        p["current_hp"] = max(1, min(p["max_hp"], round(old_hp * p["max_hp"] / old_max)))
    if log is not None and text:
        log.append(text)
    return True


def check_forms(p, field, log):
    """Ability-driven form changes, evaluated on entry, after every move and at the end of each turn."""
    forms = p.get("forms") or {}
    if p["current_hp"] <= 0 or len(forms) < 2:
        return
    hab, frac, cur, who = ab(p), hp_frac(p), p.get("form", "base"), p["label"]
    if hab == "zen-mode" and "zen" in forms:
        if frac <= 0.5 and cur != "zen":
            change_form(p, "zen", log, f"{who} changed to Zen Mode!")
        elif frac > 0.5 and cur == "zen":
            change_form(p, "base", log, f"{who} returned to Standard Mode!")
    elif hab == "schooling" and "school" in forms:
        if p["level"] >= 20 and frac > 0.25 and cur != "school":
            change_form(p, "school", log, f"{who} formed a school!")
        elif (p["level"] < 20 or frac <= 0.25) and cur == "school":
            change_form(p, "base", log, f"{who} stopped schooling!")
    elif hab == "shields-down" and "core" in forms:
        if frac <= 0.5 and cur != "core":
            change_form(p, "core", log, f"{who}'s shields were shattered!")
    elif hab == "power-construct" and "complete" in forms and frac <= 0.5 and cur != "complete":
        old_max, hp = p["max_hp"], p["current_hp"]
        change_form(p, "complete", permanent=True)
        p["current_hp"] = min(p["max_hp"], hp + max(0, p["max_hp"] - old_max))     # the new HP comes on top
        log.append(f"You sense the presence of many! {who} transformed into its Complete Forme!")
    elif hab == "forecast":
        key = {"sun": "sunny", "rain": "rainy", "snow": "snowy"}.get(wx(field), "base")
        if key in forms and cur != key:
            change_form(p, key, log, f"{who}'s Forecast changed its form!")


def gulp_prey(p, log):
    """Gulp Missile: Cramorant catches prey when it uses Surf / Dive (Arrokuda above 50% HP, Pikachu at or below)."""
    if ab(p) != "gulp-missile" or p.get("form", "base") != "base" or p["current_hp"] <= 0:
        return
    key = "gulping" if hp_frac(p) > 0.5 else "gorging"
    change_form(p, key, log, f"{p['label']} gulped up {'an Arrokuda' if key == 'gulping' else 'a Pikachu'}!")


def gulp_retaliate(att, dfn, log, field):
    """Gulp Missile: when a Cramorant holding prey is hit, it spits it back (even if the hit knocked it out)."""
    form = dfn.get("form", "base")
    if ab(dfn) != "gulp-missile" or form not in ("gulping", "gorging") or att["current_hp"] <= 0:
        return
    log.append(f"{dfn['label']} spat out its prey at {att['label']}!")
    if ab(att) != "magic-guard":
        lose_hp(att, max(1, pct_hp(att) // 4), log, f"{att['label']} was hit by the prey!")
    if att["current_hp"] > 0:
        if form == "gulping":
            change_stages(dfn, att, [{"stat": "def", "change": -1}], log, field)
        elif status_block_reason(att, "par", field, dfn) is None:
            inflict_status(att, "par", log, dfn)
    change_form(dfn, "base")


def check_primal_weather(field, log):
    """Primal weather ends as soon as no Pokemon on the field has the matching ability."""
    key = field.get("primal")
    if key and not any(ab(m) == PRIMAL_ABILITIES[key] for m in active_mons(field)):
        log.append(WEATHER_END.get(field.get("weather"), "The extreme weather faded."))
        field["primal"], field["weather"], field["weather_turns"] = None, None, 0


def run_form_checks(field, log):
    for m in active_mons(field):
        check_forms(m, field, log)
    check_primal_weather(field, log)


def mega_label(form_slug):
    species, _, suffix = form_slug.partition("-mega")
    species = species.removesuffix("-male").removesuffix("-female")          # Meowstic
    suffix = suffix.strip("-")
    return f"Mega {species_label(species)}" + (f" {suffix.upper()}" if suffix else "")


def mega_info(poke):
    """The Mega Evolution / Primal Reversion this Pokemon can use with its held item and moves, or None."""
    if poke.get("skin"):                                 # a battle pass skin keeps its look: no Mega / Primal form
        return None
    species = poke.get("species")
    held = normalize_name(poke.get("held_item") or "")      # Klutz does not stop a Mega Stone from working
    entry = MEGA_STONES.get(held)
    if entry and normalize_name(poke.get("ability") or "") == "battle-bond":
        entry = None                                     # Battle Bond Greninja becomes Ash-Greninja, never Mega
    if entry and entry[0] == species:
        if entry[1] == "meowstic-male-mega" and poke.get("gender") in ("F", "♀"):
            entry = (species, "meowstic-female-mega")           # one stone, a Mega for each
        return {"kind": "mega", "form": entry[1], "label": MEGA_LABELS.get(entry[1]) or mega_label(entry[1]), "stone": held}
    orb = PRIMAL_ORBS.get(held)
    if orb and orb[0] == species:
        return {"kind": "primal", "form": orb[1], "label": f"Primal {species.title()}", "stone": held}
    base_form = ((poke.get("forms") or {}).get("base") or {}).get("name")
    if held == "ultranecrozium-z" and base_form in ULTRA_BURST_FORMS:
        return {"kind": "ultra", "form": "necrozma-ultra", "label": "Ultra Necrozma", "stone": None}
    forced = MEGA_BY_MOVE.get(species)
    if forced and any(m["slug"] == forced[1] for m in poke["moves"]):
        return {"kind": "mega", "form": forced[0], "label": mega_label(forced[0]), "stone": None}
    return None


def can_mega(poke):
    """Mega Evolution, or Necrozma's Ultra Burst (kind "ultra": its own once-per-battle option, not the trainer's Mega)."""
    info = poke.get("mega_info")
    return bool(info and info["kind"] in ("mega", "ultra") and "mega" in (poke.get("forms") or {})
                and not poke.get("mega_done"))


def is_ultra_burst(poke):
    return (poke.get("mega_info") or {}).get("kind") == "ultra"


def mega_label_for(p, info):
    """The name after Mega Evolving / Primal Reversion / Ultra Burst: "Primal Groudon" - keeping the rival's tag
    ("Primal Groudon (rival)": the trainer may have a Groudon of their own, and two Pokemon with one name mix up the
    battle screen) and a nickname (a nicknamed Pokemon keeps its name, as in the games)."""
    if p.get("nickname") and p.get("label") == p.get("nickname"):
        return p["label"]
    return info["label"] + (" (rival)" if str(p.get("label") or "").endswith(" (rival)") else "")


def _apply_mega_form(p, log):
    """Swaps in the Mega / Primal form (permanent for the rest of the battle). Entry abilities are NOT run here."""
    info, old, data = p["mega_info"], p["label"], p["forms"]["mega"]
    if p.get("battle_backup"):
        p["battle_backup"].pop("ability", None)     # the Mega's ability stays when it switches out (not a Skill Swap's)
    p.setdefault("base_label", old)     # the Activity's scene still finds it by this name in the turn's earlier lines
    if info["kind"] == "ultra":
        log.append(f"Bright light is about to burst out of {old}!")
        change_form(p, "mega", permanent=True)
        p["ability"] = (data.get("std_abilities") or [p["ability"]])[0]
        p["label"], p["mega_done"] = mega_label_for(p, info), True
        log.append(f"{old} regained its true power through Ultra Burst!")
        return
    if info["stone"]:
        log.append(f"{old}'s {item_name(info['stone'])} is reacting!")
    else:
        log.append(f"{old} is surging with Mega power!")
    change_form(p, "mega", permanent=True)
    p["ability"] = (data.get("std_abilities") or [p["ability"]])[0]
    p["label"], p["mega_done"] = mega_label_for(p, info), True
    log.append(f"{old} {'reverted to' if info['kind'] == 'primal' else 'Mega Evolved into'} {info['label']}!")


# ---- Terastallization -------------------------------------------------------------------------------------
# Once per battle per trainer (the battle views keep track). The Pokemon's type becomes its Tera Type until the battle ends
# (switching out does not undo it); its original types keep their STAB and a move of the Tera Type gets STAB too (2x when
# the Tera Type is one of the original types). A Pokemon holding a Mega Stone can't Terastallize, nor one that Mega Evolved.
ULTRA_BURST_FORMS = ("necrozma-dusk", "necrozma-dawn")       # Dusk Mane / Dawn Wings Necrozma + Ultranecrozium Z


def holds_mega_stone(p):
    return normalize_name(p.get("held_item") or "") in MEGA_STONES


def can_tera(p):
    """Like the games' rules here: no Tera for a Mega Evolved Pokemon or one holding a Mega Stone or a Z-Crystal."""
    from pokebot.zmoves import holds_z_crystal
    return bool(p.get("tera_type")) and not p.get("terastallized") and not p.get("mega_done") \
        and not holds_mega_stone(p) and not holds_z_crystal(p) and p.get("current_hp", 0) > 0 \
        and p.get("species") not in NO_TERA_SPECIES


def tera_shown(p):
    """Whether a Pokemon's Tera Type means anything (summaries, snapshots, tooltips): not for a Mega (Evolved, holding
    its Mega Stone, or a Mega look such as a showcase's) or a Z-Crystal holder, which can never Terastallize."""
    from pokebot.zmoves import holds_z_crystal
    return bool(p.get("tera_type")) and not p.get("mega_done") and not p.get("mega_look") \
        and not holds_mega_stone(p) and not holds_z_crystal(p) and p.get("species") not in NO_TERA_SPECIES


def ogerpon_mask(p):
    """The PokeAPI form of an Ogerpon ("ogerpon-cornerstone-mask"...), or None for any other Pokemon."""
    name = ((p.get("forms") or {}).get("base") or {}).get("name")
    return name if name in OGERPON_MASKS else None


def terastallize(p, log, field=None):
    """Terastallizes `p`. Returns False if it can't. Ogerpon's ability becomes Embody Aspect, which raises one stat."""
    if not can_tera(p):
        return False
    p["pre_tera_types"] = list(p.get("base_types") or p["types"])
    p["terastallized"] = True
    if p["tera_type"] != STELLAR:              # Stellar keeps the Pokemon's own types
        p["base_types"], p["types"] = [p["tera_type"]], [p["tera_type"]]
    log.append(f"{p['label']} terastallized into the {p['tera_type']} type!")
    if p.get("species") == "terapagos" and "stellar" in (p.get("forms") or {}):
        change_form(p, "stellar", log, f"{p['label']} transformed into its Stellar Form!", permanent=True)
        p["ability"] = "Teraform Zero"
        field = field if field is not None else {}
        if field.get("weather") or field.get("terrain"):          # Teraform Zero: weather and terrain are gone
            field["weather"], field["weather_turns"], field["primal"] = None, 0, None
            if not field.get("terrain_locked"):
                field["terrain"], field["terrain_turns"] = None, 0
            log.append(f"{p['label']}'s Teraform Zero cleared the weather and terrain!")
    mask = ogerpon_mask(p)
    if mask:
        p["ability"] = "Embody Aspect"
        log.append(f"{p['label']}'s Embody Aspect awakened!")
        change_stages(p, p, [{"stat": OGERPON_MASKS[mask][1], "change": 1}], log, field or {})
    return True


def stellar_first_use(att, mtype):
    """A Stellar Pokemon's first move of this type gets the Stellar boost (Terapagos: every time)."""
    return att.get("species") == "terapagos" or mtype not in att.get("stellar_used", ())


def tera_stab(att, mtype, adaptability=False):
    """STAB of a Terastallized attacker: (multiplier, is_tera_type_move). Stellar: 2x the first time for its own types,
    1.2x the first time for any other type, then the usual 1.5x / 1x."""
    original = att.get("pre_tera_types") or []
    if att["tera_type"] == STELLAR:
        first = stellar_first_use(att, mtype)
        if mtype in original:
            return (2.0 if first or adaptability else 1.5), False
        return (1.2 if first else 1.0), False
    if mtype == att["tera_type"]:
        return (2.0 if mtype in original else 1.5), True
    return (1.5 if mtype in original else 1.0), False


def mega_evolve(p, foe, field, log, entry=True):
    """Mega Evolves `p` and triggers its new ability. Returns False if it can't Mega Evolve.
    entry=False only swaps the form: the caller runs apply_on_entry_abilities later, against whoever is out then (a
    trainer AI Mega Evolves while planning, but its Trace / Intimidate act after the turn's switches, as in the games)."""
    if not can_mega(p):
        return False
    _apply_mega_form(p, log)
    if entry:
        apply_on_entry_abilities(p, foe, log, field)
    return True


def reset_volatile(p, keep=()):
    kept = {k: p[k] for k in keep}
    restore_transform(p)
    if p.get("form_temp"):
        change_form(p, "base")              # Blade / Zen / School / weather forms end when the Pokemon leaves
    p["types"] = list(p.get("base_types") or p["types"])      # undoes Roost / Burn Up / Protean etc.
    p.update(fresh_volatile())
    p.update(kept)


def trapped_by_ability(p, foe):
    """Shadow Tag / Arena Trap / Magnet Pull keep the Pokemon from switching or fleeing."""
    fh = ab(foe)
    if not fh or "Ghost" in p["types"]:
        return False
    if fh == "shadow-tag" and ab(p) != "shadow-tag":
        return True
    if fh == "arena-trap" and is_grounded(p):
        return True
    if fh == "magnet-pull" and "Steel" in p["types"]:
        return True
    return False


def release_stale_traps(p, foe):
    """A partial trap (Magma Storm, Fire Spin, Wrap...) and Mean Look / Block / Spider Web end as soon as the Pokemon
    that used them leaves the field or faints, as in the games. `foe` is the opposing Pokemon out now."""
    by = p.get("trapped_by")
    if p.get("trapped_turns", 0) > 0 and by is not None and (by is not foe or by["current_hp"] <= 0):
        p["trapped_turns"], p["trapped_by"] = 0, None
    by = p.get("no_escape_by")
    if p.get("no_escape") and by is not None and (by is not foe or by["current_hp"] <= 0):
        p["no_escape"], p["no_escape_by"] = False, None


def is_trapped(p, foe=None):
    if "Ghost" in p["types"] or it(p) == "shed-shell":        # Shed Shell: it can always switch out
        return False
    if foe is not None:
        release_stale_traps(p, foe)
    if p["trapped_turns"] > 0 or p["no_escape"] or p["ingrain"] or p.get("fairy_locked"):
        return True
    return bool(foe) and trapped_by_ability(p, foe)


def can_pivot(field, att):
    key = side_key(att)
    if key != "player" and not field.get("pvp") and not field.get("trainer"):   # a wild Pokemon never pivots
        return False
    return any(x is not att and x["current_hp"] > 0 for x in field["parties"][key])


def pivot_event(p):
    return PIVOT_EVENT[side_key(p)]


def has_secondary(m):
    if m["class"] == "status":
        return False
    return bool((m.get("status_effect") and m.get("effect_chance")) or m.get("flinch_chance")
                or m.get("slug") in ("psychic-noise", "throat-chop")
                or (m.get("stat_changes") and (m.get("stat_target") == "target" or m.get("stat_chance", 100) < 100)))


def move_type_for(att, move, field=None):
    field = field or {}
    t, slug, hab = move.get("type", "Normal"), move.get("slug", ""), ab(att)
    if slug == "weather-ball":
        return {"sun": "Fire", "rain": "Water", "sand": "Rock", "snow": "Ice"}.get(wx(field), t)
    if slug == "natural-gift":
        from pokebot.movedata import NATURAL_GIFT_TYPES
        return NATURAL_GIFT_TYPES.get(it(att) or move.get("_berry", ""), t)
    if slug == "tera-blast" and att.get("terastallized"):
        return att["tera_type"]
    if slug == "tera-starstorm" and att.get("terastallized") and att.get("species") == "terapagos":
        return STELLAR
    if slug == "multi-attack":                       # Silvally: its memory's type
        from pokebot.gamedata import MEMORIES
        if MEMORIES.get(att.get("held_item") or "") and ab(att) == "rks-system":
            return MEMORIES[att["held_item"]]
    if slug == "judgment":
        from pokebot.zmoves import multitype_type
        if multitype_type(att.get("held_item"), att.get("ability")):
            return multitype_type(att.get("held_item"), att.get("ability"))
    if slug == "ivy-cudgel" and ogerpon_mask(att):
        return OGERPON_MASKS[ogerpon_mask(att)][0]
    if slug == "aura-wheel" and att.get("form") == "hangry":     # Morpeko: Dark while Hangry
        return "Dark"
    if slug == "terrain-pulse" and is_grounded(att):
        return {"electric": "Electric", "grassy": "Grass", "psychic": "Psychic", "misty": "Fairy"}.get(field.get("terrain"), t)
    if att.get("electrified"):                       # Electrify: this turn's move is Electric
        return "Electric"
    if hab == "normalize":
        return "Normal"
    if t == "Normal" and hab in ATE_ABILITIES:
        return ATE_ABILITIES[hab]
    if hab == "liquid-voice" and slug in SOUND_MOVES:
        return "Water"
    if t == "Normal" and field.get("ion_deluge"):     # Ion Deluge: Normal moves are Electric this turn
        return "Electric"
    return t


def move_priority(p, move, field=None):
    pr, hab = move.get("priority", 0), ab(p)
    if move.get("slug") == "grassy-glide" and field and field.get("terrain") == "grassy" and is_grounded(p):
        pr += 1
    if hab == "prankster" and move["class"] == "status":
        pr += 1
    elif hab == "gale-wings" and move["type"] == "Flying" and p["current_hp"] == p["max_hp"]:
        pr += 1
    elif hab == "triage" and (move.get("slug") in FLAG_HEAL or move.get("effect") == "heal" or move.get("drain", 0) > 0):
        pr += 3
    return pr


def boosted_stat(p, field):
    """Protosynthesis (sun) / Quark Drive (Electric Terrain): highest stat gets boosted.
    Booster Energy substitutes for the weather/terrain requirement once per battle (see apply_on_entry_item)."""
    hab = ab(p)
    if not ((hab == "protosynthesis" and (wx(field) == "sun" or p.get("booster_active")))
            or (hab == "quark-drive" and (field.get("terrain") == "electric" or p.get("booster_active")))):
        return None
    if p.get("paradox_stat"):                   # picked when it turned on, kept until it wears off (as in the games)
        return p["paradox_stat"]
    stages = p.get("stat_stages") or {}
    st = {k: int(p[key] * get_stage_multiplier(stages.get(k, 0)))      # the highest stat counting stat changes
          for k, key in (("atk", "attack"), ("def", "defense"), ("spa", "special-attack"), ("spd", "special-defense"),
                         ("spe", "speed"))}
    return max(st, key=st.get)


def aura_mult(field, mtype):
    """Dark Aura / Fairy Aura boost every move of that type on the field; Aura Break inverts it."""
    act = active_mons(field)
    breaker = any(ab(m) == "aura-break" for m in act)
    for hab, t in (("dark-aura", "Dark"), ("fairy-aura", "Fairy")):
        if mtype == t and any(ab(m) == hab for m in act):
            return 0.75 if breaker else 4 / 3
    return 1.0


ABILITY_STATUS_IMMUNITY = {
    "insomnia": {"slp"}, "vital-spirit": {"slp"}, "sweet-veil": {"slp"},
    "limber": {"par"}, "water-veil": {"brn"}, "water-bubble": {"brn"}, "thermal-exchange": {"brn"},
    "magma-armor": {"frz"}, "immunity": {"psn", "tox"}, "pastel-veil": {"psn", "tox"}, "own-tempo": {"conf"},
    "comatose": {"slp", "par", "brn", "psn", "tox", "frz"},
    "purifying-salt": {"slp", "par", "brn", "psn", "tox", "frz"},
}


FREEZE_TURNS = 2       # Champions: a frozen Pokemon thaws on its 3rd try at the latest (25% each try before)
STATUS_TEXT = {"par": "paralyzed! It may be unable to move!", "brn": "burned!", "psn": "poisoned!",
               "tox": "badly poisoned!", "slp": "fell asleep!", "frz": "frozen solid!"}


def status_line(label, code):
    """The line that inflicts a major status: "X was burned!", but "X fell asleep!" (not "was fell asleep")."""
    return f"{label} fell asleep!" if code == "slp" else f"{label} was {STATUS_TEXT[code]}"


def flower_veil(p, field, src=None):
    """Flower Veil: a Grass-type Pokemon (with it, or with a raid teammate that has it) is safe from the foe's stat drops
    and status. Returns the Pokemon whose Flower Veil works, or None. Mold Breaker and co. ignore it."""
    if "Grass" not in p.get("types", ()) or src is None or src is p or src.get("side", "player") == p.get("side", "player"):
        return None
    for m in [p] + [a for a in (field or {}).get("raid_allies", ()) if a is not p and a["current_hp"] > 0]:
        if def_ab(src, m) == "flower-veil":
            return m
    return None


def status_block_reason(dfn, code, field, src=None):
    """Returns why `code` can't be inflicted on dfn (None = it can). `src` is the Pokemon causing it."""
    foe = src is not None and src is not dfn
    hab = def_ab(src, dfn) if foe else ab(dfn)
    if code == "conf":
        if dfn["confused"] > 0:
            return "status"
    elif dfn["status"]:
        return "status"
    if src is not dfn and side(field, dfn)["safeguard"] > 0 and not (src and ab(src) == "infiltrator"):
        return "safeguard"
    if code in ABILITY_STATUS_IMMUNITY.get(hab, ()) or (hab == "leaf-guard" and wx(field) == "sun"):
        return "ability"
    if code != "conf" and foe and flower_veil(dfn, field, src):
        return "ability"
    corrosion = src is not None and ab(src) == "corrosion" and code in ("psn", "tox")
    if not corrosion and any(t in STATUS_IMMUNE_TYPES.get(code, ()) for t in dfn["types"]):
        return "type"
    if is_grounded(dfn):
        terrain = field.get("terrain")
        if terrain == "misty" or (terrain == "electric" and code == "slp"):
            return "terrain"
    return None


def inflict_status(p, code, log, src=None):
    if code == "conf":
        p["confused"] = random.randint(2, 5)
        log.append(f"{p['label']} became confused!")
        if it(p) == "lum-berry" and not p.get("unnerved"):
            p["confused"] = 0
            ate_berry(p, "lum-berry")
            p["consumed_item"], p["held_item"] = p.get("held_item"), None     # Recycle can bring it back
            log.append(f"{p['label']}'s Lum Berry cured the confusion!")
        from pokebot.engine.more_items import status_berry
        status_berry(p, log)                               # Persim Berry
        return
    if code == "tox" and p.get("raid_base_hp"):            # a raid boss can only be regularly poisoned
        code = "psn"
    p["status"], p["tox_count"] = code, 1
    # Pokemon Champions: asleep 1 turn (1/3) or 2 (2/3), wakes on the 3rd at the latest; frozen at most 2 turns
    p["status_turns"] = random.choice((1, 2, 2)) if code == "slp" else FREEZE_TURNS if code == "frz" else 0
    log.append(status_line(p["label"], code))
    if it(p) == "lum-berry" and not p.get("unnerved"):
        ate_berry(p, "lum-berry")
        p["status"] = None
        p["consumed_item"], p["held_item"] = p.get("held_item"), None     # Recycle can bring it back
        log.append(f"{p['label']}'s Lum Berry cured the status!")
    from pokebot.engine.more_items import status_berry
    status_berry(p, log)                                   # Cheri / Chesto / Pecha / Rawst / Aspear Berry
    if src is not None and src is not p and ab(src) == "poison-puppeteer" and code in ("psn", "tox") \
            and not p.get("confused") and p["current_hp"] > 0:      # Pecharunt: its poison also confuses
        p["confused"] = random.randint(2, 5)
        log.append(f"{p['label']} became confused due to {src['label']}'s Poison Puppeteer!")
    if (ab(p) == "synchronize" and src is not None and src is not p and code in ("par", "brn", "psn", "tox")
            and not src["status"] and not any(t in STATUS_IMMUNE_TYPES[code] for t in src["types"])):
        src["status"], src["tox_count"], src["status_turns"] = code, 1, 0
        log.append(f"{src['label']} was {STATUS_TEXT[code].split('!')[0]} by {p['label']}'s Synchronize!")


def explain_block(dfn, reason, log):
    text = {"safeguard": "is protected by Safeguard!", "ability": f"is protected by its {dfn.get('ability')}!",
            "type": "isn't affected!", "terrain": "is protected by the terrain!", "status": None}.get(reason)
    log.append(f"{dfn['label']} {text}" if text else "But it failed!")


def try_inflict_status(att, dfn, move, log, field, serene=1):
    code = move.get("status_effect")
    if not code or dfn["current_hp"] <= 0 or move["class"] == "status":
        return
    if move.get("slug") in ("burning-jealousy", "alluring-voice") and not stats_changed_this_turn(dfn, field):
        return                                    # only on a target whose stats rose this turn
    if random.randint(1, 100) > min(100, (move.get("effect_chance") or 100) * serene):
        return
    if move.get("slug") == "secret-power":       # the terrain picks its effect (no terrain: paralysis)
        terr = (field or {}).get("terrain")
        if terr in ("misty", "psychic"):
            stat = "spa" if terr == "misty" else "spe"
            change_stages(att, dfn, [{"stat": stat, "change": -1}], log, field)
            return
        code = "slp" if terr == "grassy" else "par"
    if status_block_reason(dfn, code, field, att) is None:
        inflict_status(dfn, code, log, att)


def change_stages(src, tgt, changes, log, field, reflected=False):
    from pokebot.engine import more_items
    changed = False
    ups, downs = [], []
    if tgt.get("guild_boss") and changes:             # the guild boss (raids.py): its stats never change, either way
        log.append(f"{tgt['label']}'s stats can't be changed!")
        return False
    foe_caused = src is not tgt
    t_hab = def_ab(src, tgt) if foe_caused else ab(tgt)
    for sc in changes:
        stat, chg = sc["stat"], sc["change"]
        label = STAT_LABELS[stat]
        if t_hab == "contrary":
            chg = -chg
        elif t_hab == "simple":
            chg *= 2
        if chg < 0 and foe_caused:
            if t_hab == "mirror-armor" and not reflected:
                log.append(f"{tgt['label']}'s Mirror Armor reflected the stat drop!")
                change_stages(tgt, src, [{"stat": stat, "change": chg}], log, field, reflected=True)
                continue
            if side(field, tgt)["mist"] > 0 and ab(src) != "infiltrator":
                log.append(f"Mist protects {tgt['label']}'s stats!")
                continue
            if more_items.clear_amulet(tgt, log):
                continue
            veil = flower_veil(tgt, field, src)
            if veil:
                log.append(f"{tgt['label']} surrounded itself with a veil of petals thanks to {veil['label']}'s Flower Veil!")
                continue
            if t_hab in STAGE_BLOCKERS or (t_hab == "hyper-cutter" and stat == "atk") \
                    or (t_hab in ("keen-eye", "illuminate", "minds-eye") and stat == "acc") \
                    or (t_hab == "big-pecks" and stat == "def"):
                log.append(f"{tgt['label']}'s {tgt['ability']} prevents its {label} from being lowered!")
                continue
        cur = tgt["stat_stages"][stat]
        new = max(-6, min(6, cur + chg))
        if new == cur:
            log.append(f"{tgt['label']}'s {label} won't go any {'higher' if chg > 0 else 'lower'}!")
            continue
        tgt["stat_stages"][stat] = new
        changed = True
        if field is not None:                             # this turn's: Lash Out, Burning Jealousy, Alluring Voice
            tgt["raised_turn" if new > cur else "lowered_turn"] = field.get("turn_id", 0)
        (ups if new > cur else downs).append({"stat": stat, "change": new - cur})
        amount = abs(chg)
        sharp = "sharply " if amount == 2 else "drastically " if amount >= 3 else ""
        log.append(f"{tgt['label']}'s {label} {sharp}{'rose' if chg > 0 else 'fell'}!")
        if chg < 0 and foe_caused and tgt["current_hp"] > 0:
            if ab(tgt) == "defiant":
                change_stages(tgt, tgt, [{"stat": "atk", "change": 2}], log, field)
            elif ab(tgt) == "competitive":
                change_stages(tgt, tgt, [{"stat": "spa", "change": 2}], log, field)
    raises = [sc for sc in changes if sc["change"] > 0]
    if changed and raises and field and not field.get("_copying"):
        for m in active_mons(field):                   # Opportunist: the foe copies the stat raises
            if m is not tgt and m.get("side") != tgt.get("side") and m["current_hp"] > 0 and ab(m) == "opportunist":
                field["_copying"] = True
                try:
                    log.append(f"{m['label']}'s Opportunist copied the stat boosts!")
                    change_stages(m, m, raises, log, field)
                finally:
                    field["_copying"] = False
    more_items.after_stat_change(src, tgt, ups, downs, log, field)
    if it(tgt) == "white-herb" and any(v < 0 for v in tgt["stat_stages"].values()):
        for k in tgt["stat_stages"]:
            if tgt["stat_stages"][k] < 0:
                tgt["stat_stages"][k] = 0
        tgt["consumed_item"], tgt["held_item"] = tgt.get("held_item"), None     # Recycle can bring it back
        log.append(f"{tgt['label']}'s White Herb restored its lowered stats!")
    return changed


def apply_stat_changes(att, dfn, move, log, field, reached=True, serene=1, shield=False):
    kind = move.get("stat_target")
    if not move.get("stat_changes") or not kind:
        return
    chance = move.get("stat_chance", 100)
    if kind == "target":
        if not reached or dfn["current_hp"] <= 0 or shield:
            return
        chance = min(100, chance * serene)
    tgt = dfn if kind == "target" else att
    if tgt["current_hp"] <= 0 or random.randint(1, 100) > chance:
        return
    change_stages(att, tgt, move["stat_changes"], log, field)


WEATHER_ROCKS = {"rain": "damp-rock", "sun": "heat-rock", "sand": "smooth-rock", "snow": "icy-rock"}


def set_weather(field, w, log, text, turns=5, primal=None, setter=None):
    """`setter` is the Pokemon that started it: holding the matching rock makes ordinary weather last 8 turns."""
    if field.get("primal") and not primal:
        return False                        # primal weather can't be replaced by ordinary weather
    if field.get("primal") == "royal" and primal != "royal":
        # (custom) Born to Rule's Royal Aura can't be replaced at all while it's on the field - not even by another
        # primal weather (Desolate Land, Primordial Sea, Delta Stream), which in the games would take over
        log.append("The royal aura can't be replaced!")
        return False
    if field.get("weather") == w and field.get("primal") == primal:
        return False
    if setter is not None and not primal and it(setter) == WEATHER_ROCKS.get(w):
        turns = 8
    field["weather"], field["weather_turns"], field["primal"] = w, turns, primal
    log.append(text)
    for m in active_mons(field):                # Protosynthesis / Quark Drive switch on as it starts
        announce_paradox_boost(m, field, log)
    return True


def set_terrain(field, t, log, text, turns=5, setter=None):
    """A `setter` holding Terrain Extender makes the terrain last 8 turns."""
    if field.get("terrain") == t:
        return False
    if field.get("terrain_locked"):                 # a custom ability's permanent terrain (Zuperbia Blessing)
        log.append(f"The {WEATHER_NAMES.get(field['terrain'], field['terrain'])} can't be replaced!")
        return False
    if setter is not None and it(setter) == "terrain-extender":
        turns = 8
    field["terrain"], field["terrain_turns"] = t, turns
    log.append(text)
    from pokebot.battle_items import use_terrain_seed
    for m in active_mons(field):                # Protosynthesis / Quark Drive switch on as it starts, Seeds are used
        announce_paradox_boost(m, field, log)
        use_terrain_seed(m, log, field)
    return True


def clear_terrain(field, log):
    """Ice Spinner / Steel Roller / Mind's Eye-free terrain removal: ends it now (a locked one stays)."""
    if not field.get("terrain") or field.get("terrain_locked"):
        return False
    log.append(WEATHER_END.get(field["terrain"], "The terrain faded."))
    field["terrain"], field["terrain_turns"] = None, 0
    for m in active_mons(field):                # Quark Drive wears off on that line
        announce_paradox_boost(m, field, log)
    return True


def announce_paradox_boost(poke, field, log):
    """Protosynthesis/Quark Drive are silent in the damage/speed math, so without this the boost is
    invisible to the player. Announces once per time the condition turns on (sun/terrain, or Booster
    Energy), and re-announces if it turns off and later comes back on."""
    if poke["current_hp"] <= 0:
        return
    if not poke.get("paradox_announced"):
        poke["paradox_stat"] = None                 # a new activation picks the stat again
    stat = boosted_stat(poke, field)
    if stat and not poke.get("paradox_announced"):
        poke["paradox_announced"], poke["paradox_stat"] = True, stat      # the HUD's box: which stat (rendering)
        log.append(f"{poke['label']}'s {poke['ability']} boosted its {STAT_LABELS[stat]}!")
    elif not stat:
        if poke.get("paradox_announced"):
            log.append(f"The effects of {poke['label']}'s {poke['ability']} wore off!")
        poke["paradox_announced"], poke["paradox_stat"] = False, None


def update_forecast(p, field):
    """Forecast: the holder's type follows the weather (Castform line)."""
    if ab(p) != "forecast" or p.get("terastallized"):
        return
    new = {"sun": "Fire", "rain": "Water", "snow": "Ice"}.get(wx(field))
    p["types"] = [new] if new else list(p.get("base_types") or p["types"])


def apply_on_entry_abilities(att, dfn, log, field):
    info = att.get("mega_info")
    if info and info["kind"] == "primal" and not att.get("mega_done") and "mega" in (att.get("forms") or {}):
        _apply_mega_form(att, log)          # Primal Reversion happens on entry, before the new ability triggers
    if ab(att) == "tera-shift" and "terastal" in (att.get("forms") or {}) and att.get("form") != "terastal":
        change_form(att, "terastal", log, f"{att['label']} transformed into its Terastal Form!", permanent=True)
        att["ability"] = ((att["forms"]["terastal"].get("std_abilities") or ["Tera Shell"])[0])
    illusion_enter(att, field)
    sub_hp = side(field, att).pop("shed_tail_sub", 0) if field else 0
    if sub_hp and att["current_hp"] > 0:                   # Shed Tail: the decoy waits for whoever comes in next
        att["substitute"] = sub_hp
        log.append(f"{att['label']} is protected by the decoy!")
    refresh_gas(field)
    if att.get("hero_ready") and "hero" in (att.get("forms") or {}) and att.get("form") != "hero":
        att["hero_ready"] = False
        change_form(att, "hero", log, f"{att['label']} underwent a heroic transformation!", permanent=True)
    for foe_mon in (dfn,):                             # Unnerve / As One: the foe can't eat Berries while it's out
        if foe_mon is not None and ab(att) in UNNERVE:
            foe_mon["unnerved"] = True
            log.append(f"{foe_mon['label']}'s team is too nervous to eat Berries!")
    hab, who = ab(att), att["label"]
    used = att.setdefault("used_once", set())
    if raw_ab(att) == "neutralizing-gas":
        log.append(f"{who}'s Neutralizing Gas filled the area!")
    if hab == "intimidate":
        if def_ab(att, dfn) in ("inner-focus", "oblivious", "own-tempo", "scrappy"):
            log.append(f"{dfn['label']}'s {dfn['ability']} blocks Intimidate!")
        elif def_ab(att, dfn) == "guard-dog":
            log.append(f"{dfn['label']}'s Guard Dog turns Intimidate into power!")
            change_stages(dfn, dfn, [{"stat": "atk", "change": 1}], log, field)
        else:
            log.append(f"{who}'s Intimidate cuts {dfn['label']}'s Attack!")
            change_stages(att, dfn, [{"stat": "atk", "change": -1}], log, field)
            from pokebot.engine.more_items import adrenaline_orb
            adrenaline_orb(dfn, log, field)
            if def_ab(att, dfn) == "rattled" and dfn["current_hp"] > 0:
                change_stages(dfn, dfn, [{"stat": "spe", "change": 1}], log, field)
    elif hab == "download":
        stat = "atk" if dfn["defense"] < dfn["special-defense"] else "spa"
        log.append(f"{who}'s Download analysed {dfn['label']}!")
        change_stages(att, att, [{"stat": stat, "change": 1}], log, field)
    elif hab == "trace" and dfn is not None and dfn["current_hp"] > 0 and ab(dfn) and not no_trace(dfn.get("ability")):
        backup_stat(att, "ability")             # a traced ability lasts while it stays out: it is Trace again after
        att["ability"] = dfn["ability"]
        att["ability_revealed"] = dfn["ability_revealed"] = True
        log.append(f"{who} traced {dfn['label']}'s {dfn['ability']}!")
        apply_on_entry_abilities(att, dfn, log, field)
    elif hab == "imposter":
        transform_into(att, dfn, log)
    elif hab in ("supersweet-syrup", "dauntless-shield", "intrepid-sword") and hab not in used:
        used.add(hab)
        if hab == "supersweet-syrup":
            log.append(f"{who}'s Supersweet Syrup lowers {dfn['label']}'s evasiveness!")
            change_stages(att, dfn, [{"stat": "eva", "change": -1}], log, field)
        else:
            stat = "def" if hab == "dauntless-shield" else "atk"
            log.append(f"{who}'s {att['ability']} activated!")
            change_stages(att, att, [{"stat": stat, "change": 1}], log, field)
    elif hab == "screen-cleaner":
        for s in field["sides"].values():
            for k in ("reflect", "light-screen", "aurora-veil"):
                s[k] = 0
        log.append(f"{who}'s Screen Cleaner removed all screens!")
    elif hab == "drizzle":
        set_weather(field, "rain", log, f"{who}'s Drizzle made it rain!", setter=att)
    elif hab in ("drought", "orichalcum-pulse"):
        set_weather(field, "sun", log, f"{who}'s {att['ability']} made the sunlight fierce!", setter=att)
    elif hab == "desolate-land":
        set_weather(field, "sun", log, f"{who}'s Desolate Land made the sunlight extremely harsh!", turns=999, primal="sun")
    elif hab == "primordial-sea":
        set_weather(field, "rain", log, f"{who}'s Primordial Sea made a heavy rain fall!", turns=999, primal="rain")
    elif hab == "delta-stream":
        set_weather(field, "wind", log, f"{who}'s Delta Stream created mysterious strong winds!", turns=999, primal="wind")
    elif hab == "sand-stream":
        set_weather(field, "sand", log, f"{who}'s Sand Stream whipped up a sandstorm!", setter=att)
    elif hab == "snow-warning":
        set_weather(field, "snow", log, f"{who}'s Snow Warning made it snow!", setter=att)
    elif hab in ("electric-surge", "hadron-engine"):
        set_terrain(field, "electric", log, f"{who}'s {att['ability']} set Electric Terrain!", setter=att)
    elif hab == "grassy-surge":
        set_terrain(field, "grassy", log, f"{who}'s {att['ability']} set Grassy Terrain!", setter=att)
    elif hab == "psychic-surge":
        set_terrain(field, "psychic", log, f"{who}'s Psychic Surge set Psychic Terrain!", setter=att)
    elif hab == "misty-surge":
        set_terrain(field, "misty", log, f"{who}'s Misty Surge set Misty Terrain!", setter=att)
    elif hab in ("cloud-nine", "air-lock"):
        log.append(f"{who}'s {att['ability']}: the effects of weather disappeared!")
    elif hab == "anticipation":
        if any(m["class"] != "status" and get_type_multiplier(m["type"], att["types"]) > 1 for m in dfn["moves"]):
            log.append(f"{who} shuddered!")
    elif hab == "forewarn":
        best = max(dfn["moves"], key=lambda m: m.get("power", 0), default=None)
        if best:
            log.append(f"{who}'s Forewarn alerted it to {best['name']}!")
    elif hab == "frisk" and it(dfn):
        log.append(f"{who} frisked {dfn['label']} and found its {item_name(it(dfn))}!")
        dfn["item_revealed"] = dfn.get("held_item")          # Frisk shows the foe's item
    elif hab == "pressure":
        log.append(f"{who} is exerting its Pressure!")
    elif hab == "born-to-rule":                         # (custom) its own entrance
        log.append(f"All kneel! {who} takes the throne, and no ability stands before the crown!")
    elif hab in MOLD_BREAKERS:
        log.append(f"{who} breaks the mold!")
    elif hab in ("dark-aura", "fairy-aura", "aura-break"):
        log.append(f"{who}'s {att['ability']} is radiating!")
    if hab in ANNOUNCED_ON_ENTRY:                         # these show themselves when the Pokemon comes in
        att["ability_revealed"] = True
    if hab in CUSTOM_ABILITIES:
        run_ability_hook("on_entry", hab, att, dfn, log, field)
    update_forecast(att, field)
    update_forecast(dfn, field)
    run_form_checks(field, log)
    announce_paradox_boost(att, field, log)
    announce_paradox_boost(dfn, field, log)


def on_switch_out(p):
    illusion_break(p, None)
    hab = ab(p)
    if hab == "zero-to-hero" and p.get("form", "base") != "hero":
        p["hero_ready"] = True                         # Palafin: Hero Form the next time it comes in
    if hab == "natural-cure":
        p["status"] = None
    elif hab == "regenerator" and p["current_hp"] > 0:
        p["current_hp"] = min(p["max_hp"], p["current_hp"] + p["max_hp"] // 3)


def _maybe_status(att, dfn, code, chance, text, log, field):
    if random.randint(1, 100) <= chance and status_block_reason(att, code, field, dfn) is None:
        log.append(text)
        inflict_status(att, code, log, dfn)


def check_contact_abilities(att, dfn, move, log, field):
    from pokebot.engine.more_items import makes_contact
    if not makes_contact(att, move) or move["class"] == "status" or ab(att) == "long-reach":
        return
    hab, who, foe = ab(dfn), att["label"], dfn["label"]
    if att["current_hp"] <= 0:
        return
    if hab in ("rough-skin", "iron-barbs") and ab(att) != "magic-guard":
        lose_hp(att, max(1, pct_hp(att) // 8), log, f"{who} was hurt by {foe}'s {dfn['ability']}!")
    elif hab == "static":
        _maybe_status(att, dfn, "par", 30, f"{foe}'s Static paralyzed {who}!", log, field)
    elif hab == "flame-body":
        _maybe_status(att, dfn, "brn", 30, f"{foe}'s Flame Body burned {who}!", log, field)
    elif hab == "poison-point":
        _maybe_status(att, dfn, "psn", 30, f"{foe}'s Poison Point poisoned {who}!", log, field)
    elif hab == "effect-spore" and "Grass" not in att["types"] and ab(att) != "overcoat" and random.randint(1, 100) <= 30:
        code = random.choice(["psn", "par", "slp"])
        if status_block_reason(att, code, field, dfn) is None:
            log.append(f"{foe}'s Effect Spore affected {who}!")
            inflict_status(att, code, log, dfn)
    elif hab in ("gooey", "tangling-hair"):
        log.append(f"{foe}'s {dfn['ability']} lowered {who}'s Speed!")
        change_stages(dfn, att, [{"stat": "spe", "change": -1}], log, field)
    elif hab in ("mummy", "lingering-aroma") and ab(att) != hab and not cant_suppress(att.get("ability")):
        att["ability"] = dfn["ability"]
        att["ability_revealed"] = dfn["ability_revealed"] = True
        log.append(f"{who}'s ability became {dfn['ability']}!")
    elif hab == "wandering-spirit" and ab(att) and not no_skill_swap(att.get("ability")):
        att["ability"], dfn["ability"] = dfn["ability"], att["ability"]
        att["ability_revealed"] = dfn["ability_revealed"] = True
        log.append(f"{foe} swapped abilities with {who} through Wandering Spirit!")
    elif hab == "perish-body" and att["perish"] == 0 and dfn["perish"] == 0:
        att["perish"] = dfn["perish"] = 4
        log.append(f"{foe}'s Perish Body: both Pokemon will faint in 3 turns!")
    elif hab == "aftermath" and dfn["current_hp"] <= 0 and ab(att) != "magic-guard" \
            and not any(ab(m) == "damp" for m in active_mons(field)):
        lose_hp(att, max(1, pct_hp(att) // 4), log, f"{who} was hurt by {foe}'s Aftermath!")
    elif hab == "pickpocket" and dfn["current_hp"] > 0 and not dfn["held_item"] and att["held_item"] \
            and ab(att) != "sticky-hold":
        dfn["held_item"], att["held_item"] = att["held_item"], None
        log.append(f"{foe} pickpocketed {who}'s {item_name(dfn['held_item'])}!")
    elif hab == "cute-charm" and dfn["current_hp"] > 0 and not att["infatuated"] \
            and att.get("gender") in (GENDER_MALE, GENDER_FEMALE) and dfn.get("gender") in (GENDER_MALE, GENDER_FEMALE) \
            and att["gender"] != dfn["gender"] and ab(att) not in ("oblivious", "aroma-veil") \
            and random.randint(1, 100) <= 30:
        att["infatuated"] = True
        log.append(f"{foe}'s Cute Charm infatuated {who}!")


def after_hit_abilities(att, dfn, move, is_crit, hp_before, log, field):
    """Reactive abilities of the defender that trigger on damage (stat boosts, weather, hazards...)."""
    if dfn.get("illusion") and dfn["current_hp"] < hp_before and move.get("class") != "status":
        illusion_break(dfn, log)                         # a damaging hit breaks Zoroark's illusion
    hab, foe = ab(dfn), dfn["label"]
    if hab == "spicy-spray" and att["current_hp"] > 0 and not att["status"] \
            and status_block_reason(att, "brn", field, dfn) is None:          # Spicy Spray (Z-A): burns the attacker
        log.append(f"{foe}'s Spicy Spray burned {att['label']}!")
        inflict_status(att, "brn", log, dfn)
    if dfn["current_hp"] <= 0:
        return
    mtype = move_type_for(att, move, field)
    phys = move["class"] == "physical"
    if hab in CUSTOM_ABILITIES:
        run_ability_hook("after_hit", hab, att, dfn, move, is_crit, hp_before, log, field)
        if dfn["current_hp"] <= 0:
            return

    def boost(*pairs):
        change_stages(dfn, dfn, [{"stat": s, "change": c} for s, c in pairs], log, field)

    if hab == "weak-armor" and phys:
        boost(("def", -1), ("spe", 2))
    elif hab == "stamina":
        boost(("def", 1))
    elif hab == "justified" and mtype == "Dark":
        boost(("atk", 1))
    elif hab == "rattled" and mtype in ("Bug", "Ghost", "Dark"):
        boost(("spe", 1))
    elif hab == "water-compaction" and mtype == "Water":
        boost(("def", 2))
    elif hab == "steam-engine" and mtype in ("Fire", "Water"):
        boost(("spe", 6))
    elif hab == "thermal-exchange" and mtype == "Fire":
        boost(("atk", 1))
    elif hab == "anger-point" and is_crit:
        dfn["stat_stages"]["atk"] = 6
        log.append(f"{foe}'s Anger Point maxed its Attack!")
    elif hab == "sand-spit":
        set_weather(field, "sand", log, f"{foe}'s Sand Spit whipped up a sandstorm!", setter=dfn)
    elif hab == "seed-sower":
        set_terrain(field, "grassy", log, f"{foe}'s Seed Sower spread grass!", setter=dfn)
    elif hab == "cotton-down":
        change_stages(dfn, att, [{"stat": "spe", "change": -1}], log, field)
    elif hab == "toxic-debris" and phys:
        s = foe_side(field, dfn)
        if s["toxic-spikes"] < 2:
            s["toxic-spikes"] += 1
            log.append(f"Poison spikes were scattered around {att['label']}'s side!")
    elif hab == "color-change" and mtype != "Typeless" and dfn["types"] != [mtype] and not dfn.get("terastallized"):
        dfn["types"] = [mtype]
        log.append(f"{foe}'s Color Change made it a {mtype} type!")
    elif hab == "cursed-body" and att["last_move"] and not att["disable_turns"] and random.randint(1, 100) <= 30:
        att["disable_slug"], att["disable_turns"] = att["last_move"], 4
        log.append(f"{foe}'s Cursed Body disabled {move_title(att['last_move'])}!")
    elif hab == "electromorphosis" or (hab == "wind-power" and move.get("slug") in WIND_MOVES):
        dfn["charged"] = True
        log.append(f"{foe} became charged with power!")
    if dfn["current_hp"] > 0 and hp_before > dfn["max_hp"] / 2 >= dfn["current_hp"]:
        if hab == "berserk":
            boost(("spa", 1))
        elif hab == "anger-shell":
            boost(("atk", 1), ("spa", 1), ("spe", 1), ("def", -1), ("spd", -1))
        elif hab in ("wimp-out", "emergency-exit") and can_pivot(field, dfn):
            log.append(f"{foe} wants to leave the battle with {dfn['ability']}!")
            field["events"].add(pivot_event(dfn))


def on_ko(att, dfn, log, field):
    hab = ab(att)
    if att["current_hp"] <= 0:
        return
    if hab in CUSTOM_ABILITIES:
        run_ability_hook("on_ko", hab, att, dfn, log, field)
    if hab in ("moxie", "chilling-neigh", "as-one-glastrier"):
        change_stages(att, att, [{"stat": "atk", "change": 1}], log, field)
    elif hab in ("grim-neigh", "as-one-spectrier"):
        change_stages(att, att, [{"stat": "spa", "change": 1}], log, field)
    elif hab == "battle-bond" and not att.get("battle_bond_used"):
        att["battle_bond_used"] = True
        who = att["label"]
        if "ash" in (att.get("forms") or {}) and att.get("form", "base") != "ash":      # Gen 7: Ash-Greninja, for good
            log.append(f"{who} became fully charged due to its bond with its Trainer!")
            change_form(att, "ash", permanent=True)
            log.append(f"{who} became Ash-Greninja!")
        else:                                            # (anything else with Battle Bond: Gen 9's +1 Atk / Sp. Atk / Speed)
            change_stages(att, att, [{"stat": s_, "change": 1} for s_ in ("atk", "spa", "spe")], log, field)
    elif hab in ("beast-boost", "eelevate"):              # Eelevate (Z-A): the same, after a KO
        st = {"atk": att["attack"], "def": att["defense"], "spa": att["special-attack"],
              "spd": att["special-defense"], "spe": att["speed"]}
        change_stages(att, att, [{"stat": max(st, key=st.get), "change": 1}], log, field)


def avoids_move(att, dfn, move, field):
    """Ability/item-based immunity. Returns a reason string that negates the move, else False."""
    status = move["class"] == "status"
    if not status and it(dfn) == "air-balloon" and not forced_down(dfn) \
            and move_type_for(att, move, field) == "Ground" and move.get("slug") != "thousand-arrows":
        return "air-balloon"
    hab = def_ab(att, dfn)
    if not hab:
        return False
    mtype, slug = move_type_for(att, move, field), move.get("slug", "")

    if hab in CUSTOM_ABILITIES and run_ability_hook("immune", hab, att, dfn, move, mtype, field):
        return hab
    if hab in ("good-as-gold", "born-to-rule") and status:
        return hab
    if hab == "soundproof" and slug in SOUND_MOVES:
        return hab
    if hab == "bulletproof" and move.get("is_bullet"):
        return hab
    if hab == "wind-rider" and slug in WIND_MOVES:
        return hab
    # Absorbing abilities also stop STATUS moves of that type (Thunder Wave, Will-O-Wisp, Leech Seed...)
    if hab in ("flash-fire", "well-baked-body") and mtype == "Fire":
        return hab
    if hab in ("water-absorb", "dry-skin", "storm-drain") and mtype == "Water":
        return hab
    if hab in ("volt-absorb", "motor-drive", "lightning-rod") and mtype == "Electric":
        return hab
    if hab == "sap-sipper" and mtype == "Grass":
        return hab
    if status:
        return False
    if hab == "levitate" and mtype == "Ground" and slug != "thousand-arrows" and not forced_down(dfn):
        return hab
    if hab == "earth-eater" and mtype == "Ground":
        return hab
    if hab == "wonder-guard" and slug != "struggle" and get_type_multiplier(mtype, dfn["types"]) <= 1.0:
        return hab
    return False


def absorb_effect(att, dfn, reason, move, log, field):
    foe = dfn["label"]
    if reason == "air-balloon":
        log.append(f"{foe}'s Air Balloon kept it safe from {move['name']}!")
        return
    if reason in ("water-absorb", "volt-absorb", "earth-eater", "dry-skin"):
        if not heal_hp(dfn, max(1, dfn["max_hp"] // 4), log, f"{foe}'s {dfn['ability']} absorbed the move!"):
            log.append(f"{foe}'s {dfn['ability']} absorbed the move!")
    elif reason == "flash-fire":
        dfn["flash_fire"] = True
        log.append(f"{foe}'s Flash Fire powered up its Fire moves!")
    elif reason in ("storm-drain", "lightning-rod"):
        log.append(f"{foe}'s {dfn['ability']} drew in the move!")
        change_stages(dfn, dfn, [{"stat": "spa", "change": 1}], log, field)
    elif reason == "motor-drive":
        log.append(f"{foe}'s Motor Drive absorbed the move!")
        change_stages(dfn, dfn, [{"stat": "spe", "change": 1}], log, field)
    elif reason == "sap-sipper":
        log.append(f"{foe}'s Sap Sipper absorbed the move!")
        change_stages(dfn, dfn, [{"stat": "atk", "change": 1}], log, field)
    elif reason == "wind-rider":
        log.append(f"{foe}'s Wind Rider caught the wind!")
        change_stages(dfn, dfn, [{"stat": "atk", "change": 1}], log, field)
    elif reason == "well-baked-body":
        log.append(f"{foe}'s Well-Baked Body absorbed the move!")
        change_stages(dfn, dfn, [{"stat": "def", "change": 2}], log, field)
    elif reason in CUSTOM_ABILITIES and (CUSTOM_ABILITIES[reason].get("on_absorb")):
        run_ability_hook("on_absorb", reason, att, dfn, move, log, field)
    else:
        log.append(f"{foe}'s {dfn.get('ability', 'ability')} negated {att['label']}'s {move['name']}!")


def force_out(dfn, log, field, att=None):
    """Roar / Whirlwind / Dragon Tail / Circle Throw. Returns True if the target was forced out. (`att`: the user, whose
    Mold Breaker ignores Suction Cups.)"""
    if dfn["ingrain"] or (def_ab(att, dfn) if att else ab(dfn)) == "suction-cups":
        log.append(f"{dfn['label']} anchored itself!")
        return False
    key = side_key(dfn)
    if key == "opp" and not field.get("pvp") and not field.get("trainer"):     # a wild Pokemon just flees
        field["events"].add("wild_fled")
        return True
    if any(x is not dfn and x["current_hp"] > 0 for x in field["parties"][key]):
        field["events"].add(FORCE_EVENT[key])
        return True
    return False
