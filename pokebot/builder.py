"""Builds battle-ready Pokemon dicts from API data or database rows; move lists and learnsets."""

from __future__ import annotations

import asyncio
import json
import random
import re

from pokebot.api import TACKLE, get_evolution_chain, get_move, get_pokemon_base, get_species, normalize_name, species_label
from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET, HIDDEN_ODDS, MAX_LEVEL
from pokebot.database import db
from pokebot.engine.core import fresh_volatile, mega_info
from pokebot.engine.damage import dynamic_power
from pokebot.engine.stats import apply_stats, exp_for_level, generate_random_ivs
from pokebot.evs import clean_evs
from pokebot.formchange import form_label, form_slug
from pokebot.gamedata import BATTLE_FORMS, GENDER_FEMALE, GENDER_MALE, GENDER_NONE, NATURES, ROLLED_NATURES, STAT_LABELS, fixed_tera_type
from pokebot.zmoves import multitype_type
from pokebot.movedata import CONDITIONAL_DOUBLE_MOVES, SOUND_MOVES, UNSPECIFIED_POWER_MOVES, VARIABLE_POWER_MOVES, max_pp, pp_left


OWNED_COLS = ("id, user_id, pokemon_id, pokemon_name, level, moves, ivs, evs, friendship, exp, nature, shiny, "
              "slot, box_slot, ability, is_hidden_ability, gender, held_item, nickname, form, tera_type, battle_level, "
              "fused_with, favorite, ball, extra_moves, skin, aura, ot_id, ot_name, no_breed, met")


NON_LEVEL_EVOLUTION_LEVEL = 30     # a Pokemon whose line has NO level-up evolution to leave by is treated as "leaves at 30"
                                   # (only used for the upper band of pre-evolutions, e.g. Eevee spawns up to 29)


def gender_tag(gender):
    """Text-only gender marker for embeds: "(M)", "(F)" or "" for genderless."""
    return f"({gender})" if gender in (GENDER_MALE, GENDER_FEMALE) else ""


def shown_name(nickname, species):
    """\"Sparky (Pikachu)\" for a nicknamed Pokemon, plain \"Pikachu\" otherwise."""
    return f"{nickname} ({species})" if nickname else species


def move_line(m):
    if not m:
        return "- Unknown"
    slug = m.get("slug", "")
    dmg_class = m.get("class", "physical")
    power = m.get("power", 0)
    acc = m.get("accuracy")
    type_class = f"{m['type']} ({dmg_class.capitalize()})"

    if slug in UNSPECIFIED_POWER_MOVES:
        pwr_str = "Var PWR"
    elif slug in CONDITIONAL_DOUBLE_MOVES:
        pwr_str = f"{CONDITIONAL_DOUBLE_MOVES[slug][0]} PWR"
    elif power:
        pwr_str = f"{power} PWR"
    else:
        pwr_str = "-"
    acc_str = f"{acc}% Acc" if acc else "Never Miss"

    effects = []
    if m.get("stat_changes"):
        st_desc = [f"{'+' if sc['change'] > 0 else ''}{sc['change']} {STAT_LABELS.get(sc['stat'], sc['stat'].upper())}"
                   for sc in m["stat_changes"]]
        target = "self" if m.get("stat_target") == "user" else "target"
        chance = m.get("stat_chance", 100)
        effects.append(f"{f'{chance}% ' if chance < 100 else ''}{', '.join(st_desc)} ({target})")
    if m.get("status_effect"):
        names = {"par": "Paralyze", "brn": "Burn", "psn": "Poison", "tox": "Badly Poison", "slp": "Sleep",
                 "conf": "Confuse", "frz": "Freeze"}
        effects.append(f"{m.get('effect_chance') or 100}% {names.get(m['status_effect'], m['status_effect'].title())}")
    if m.get("flinch_chance"):
        effects.append(f"{m['flinch_chance']}% Flinch")
    if m.get("recoil_max"):
        effects.append(f"Recoil {int(m['recoil_max'] * 100)}% max HP")
    if m.get("drain", 0) > 0:
        effects.append(f"Drain {m['drain']}%")
    elif m.get("drain", 0) < 0:
        effects.append(f"Recoil {abs(m['drain'])}% of damage")
    if m.get("crit_rate", 0) >= 3:
        effects.append("Always Crit")
    elif m.get("crit_rate", 0) > 0:
        effects.append("High Crit")
    if m.get("min_hits", 1) > 1:
        effects.append(f"Hits {m['min_hits']}-{m['max_hits']}x")
    if m.get("priority", 0):
        effects.append(f"{m['priority']:+d} Priority")
    if slug in SOUND_MOVES:
        effects.append("Bypasses Substitute")
    if slug in CONDITIONAL_DOUBLE_MOVES:
        effects.append(CONDITIONAL_DOUBLE_MOVES[slug][2])
    elif slug == "echoed-voice":
        effects.append("PWR +40 each consecutive turn (max 200)")
    elif slug == "triple-axel":
        effects.append("Hits up to 3x (20/40/60 PWR)")
    elif slug == "triple-kick":
        effects.append("Hits up to 3x (10/20/30 PWR)")
    elif slug in ("grass-knot", "low-kick"):
        effects.append("PWR scales with target weight")
    elif slug in ("flail", "reversal"):
        effects.append("PWR increases as user HP drops")
    elif slug in ("eruption", "water-spout"):
        effects.append("PWR increases with higher user HP")
    elif slug in ("heavy-slam", "heat-crash"):
        effects.append("PWR scales with weight ratio")
    elif slug in ("gyro-ball", "electro-ball"):
        effects.append("PWR scales with speed difference")

    desc_text = f" | {', '.join(effects)}" if effects else ""
    return f"- **{m['name']}** ({type_class} | {pwr_str} | {acc_str} | PP {max_pp(m)}){desc_text}"


def move_label(move, att=None, dfn=None, field=None):
    """Button text of a move. With `att` it also shows the PP left, e.g. "Roost (Status) 8/8"."""
    pp = f" {pp_left(att, move)}/{max_pp(move)}" if att is not None and move.get("slug") != "struggle" else ""
    if move["class"] == "status":
        return f"{move['name']} (Status){pp}"
    slug = move.get("slug", "")
    if att and dfn and (move.get("power") or slug in VARIABLE_POWER_MOVES):
        from pokebot.engine.damage import shown_power      # the real power: abilities (Tough Claws...), items, terrain
        try:
            real = shown_power(att, dfn, move, field)
        except Exception:
            real = None
        if real:
            star = "*" if slug in VARIABLE_POWER_MOVES or real != move.get("power") else ""
            return f"{move['name']} ({real} PWR{star}){pp}"
    if slug in VARIABLE_POWER_MOVES:
        if att and dfn:
            return f"{move['name']} ({dynamic_power(move, att, dfn, field)} PWR*){pp}"
        return f"{move['name']} (Var PWR){pp}"
    if move.get("power"):
        return f"{move['name']} ({move['power']} PWR){pp}"
    return f"{move['name']} (Fixed){pp}"


def safe_json(raw, fallback=None):
    if not raw:
        return fallback if fallback is not None else {}
    try:
        return json.loads(raw)
    except Exception:
        return fallback if fallback is not None else {}


# moves a wild Pokemon never gets: they only stall the trainer (protecting moves, Endure, Fake Out)
STALL_MOVES = frozenset(("protect", "detect", "endure", "kings-shield", "spiky-shield", "baneful-bunker", "obstruct",
                         "silk-trap", "burning-bulwark", "quick-guard", "wide-guard", "mat-block", "crafty-shield",
                         "fake-out"))
# ...nor the ones that make it faint by itself while the trainer tries to catch it (wild Pokemon, legendaries): every
# recoil move (drain < 0: Double-Edge, Brave Bird...), Mind Blown / Steel Beam, the self-KO ones, the kicks that crash,
# and the rampages that leave it confused (Outrage, Thrash, Petal Dance, Raging Fury)
SELF_HARM_MOVES = frozenset(("explosion", "self-destruct", "misty-explosion", "memento", "final-gambit", "healing-wish",
                             "lunar-dance", "jump-kick", "high-jump-kick", "axe-kick", "supercell-slam", "mind-blown",
                             "steel-beam", "chloroblast", "shadow-end",
                             "outrage", "thrash", "petal-dance", "raging-fury"))   # (rampages that confuse it)


# raid bosses: the moves that make the user faint by itself (the floor would be over without a fight)
SELF_FAINT_MOVES = frozenset(("explosion", "self-destruct", "misty-explosion", "memento", "final-gambit", "healing-wish",
                              "lunar-dance"))


# ...nor healing moves: a Pokemon the trainer is wearing down to catch shouldn't keep healing back up (Recover, Roost,
# Rest, Wish, Strength Sap, Leech Seed...). Attacks that drain HP (Giga Drain) are attacks first: they stay.
HEAL_EFFECTS = frozenset(("heal", "rest", "wish", "aqua-ring", "ingrain", "strength-sap", "heal-cure", "pain-split"))
HEAL_MOVES = frozenset(("swallow", "leech-seed", "floral-healing", "heal-pulse", "purify"))


def harms_itself(move):
    return move["slug"] in SELF_HARM_MOVES or (move.get("drain") or 0) < 0 or move.get("recoil_max") or move.get("self_ko")


def heals_itself(move):
    return move.get("effect") in HEAL_EFFECTS or move["slug"] in HEAL_MOVES


async def default_moves(base, level, skip=(), wild=False):
    names = [n for lvl, n in sorted(((l, n) for n, l in base["levelup"].items() if 0 < l <= level), reverse=True)
             if n not in skip]
    found = []
    for i in range(0, len(names), 8):
        batch = await asyncio.gather(*(get_move(n) for n in names[i:i + 8]))
        found += [m for m in batch if m and not (wild and (harms_itself(m) or heals_itself(m)))]   # (wild: see above)
        if len(found) >= 4:
            break
    found = found[:4]
    if not any(m["class"] != "status" for m in found):
        found = found[:3] + [dict(TACKLE)]
    return found


async def load_moves(entries):
    slugs = [e.get("slug") if isinstance(e, dict) else e for e in (entries or [])]
    result = await asyncio.gather(*(get_move(s) for s in slugs if s))
    if "nature-power" in slugs:              # the moves it turns into, ready for the (synchronous) engine
        await asyncio.gather(*(get_move(s) for s in ("tri-attack", "thunderbolt", "energy-ball", "moonblast", "psychic")))
    return [m for m in result if m][:4]


def learnable_names(poke):
    # level 0 is PokeAPI's "learned on evolution" (Spirit Shackle, Bullet Punch): learnable at any level, like the games'
    # move reminder
    lv = [n for l, n in sorted(((l, n) for n, l in poke["levelup"].items() if 0 <= l <= poke["level"]), reverse=True)]
    return lv + [n for n in poke["other_moves"] if n not in lv]


def build_move_entries(poke, fetched):
    active = {m["slug"] for m in poke["moves"]}
    levelup, other = [], []
    for m in fetched:
        if not m or m["slug"] in active:
            continue
        lvl = poke["levelup"].get(m["slug"])
        if lvl is not None and 0 <= lvl <= poke["level"]:
            levelup.append((lvl, m))
        else:
            other.append(m)
    levelup.sort(key=lambda x: (x[0], x[1]["name"]))
    other.sort(key=lambda m: (-m["power"], m["name"]))
    return [m for lvl, m in levelup] + other


async def build_pokemon(key, level=5, ivs=None, friendship=70, exp=0, nature=None,
                        shiny=False, moves=None, db_id=None, ability=None, is_hidden_ability=None, gender=None,
                        held_item=None, evs=None, dex_id=None, tera_type=None, level_cap=MAX_LEVEL, wild=False,
                        no_self_faint=False, no_stall=False, hidden_odds=None, skip_moves=()):
    base = await get_pokemon_base(key)
    if not base:
        return None
    look = held_item_form(base, held_item, ability)
    if not look and normalize_name(base.get("species") or "") in ITEM_FORMS and ability \
            and normalize_name(ability) not in {normalize_name(a) for a in
                                                (base.get("std_abilities") or []) + (base.get("hidden_abilities") or [])}:
        ability, is_hidden_ability = (base.get("std_abilities") or [ability])[0], False     # Giratina back to Pressure
    if look:                                          # Ogerpon's mask / Arceus' plate: that form, as in the games
        base = await get_pokemon_base(look) or base
        if normalize_name(base["species"]) == "ogerpon":
            ability, is_hidden_ability = (base.get("std_abilities") or [ability])[0], False
        elif ability and normalize_name(ability) not in {normalize_name(a) for a in
                                                         (base.get("std_abilities") or []) + (base.get("hidden_abilities") or [])}:
            ability, is_hidden_ability = (base.get("std_abilities") or [ability])[0], False   # Giratina: Pressure / Levitate
    base, moves = form_moves(base, moves)               # Crowned Zacian: Iron Head -> Behemoth Blade
    species = await get_species(base["species"]) or {}
    growth = species.get("growth", "medium")
    level = max(1, min(level_cap, level))        # players stop at MAX_LEVEL; bosses pass a higher cap
    # Legendary / mythical / paradox / Ultra Beast Pokemon are born with 3 random stats at 31 (only when the IVs are rolled
    # here, never when a stored Pokemon is loaded back).
    is_legend = base["id"] in ALL_LEGENDARY_MYTHICAL_SET or bool(species.get("legendary"))
    ivs = ivs or generate_random_ivs(perfect=3 if is_legend else 0)
    evs = clean_evs(evs)
    if nature not in NATURES:
        nature = random.choice(ROLLED_NATURES)          # (no neutral / Lax / Gentle: FREE_NATURES)

    from pokebot.gamedata import EVENT_ABILITIES
    std_abs = base.get("std_abilities") or ["Overgrow"]
    ha_abs = base.get("hidden_abilities") or []
    if ability is None:
        rollable = [a for a in std_abs if normalize_name(a) not in EVENT_ABILITIES] or std_abs
        if ha_abs and random.randint(1, hidden_odds or HIDDEN_ODDS) == 1:     # (config: 1/50, wild ones by rarity)
            ability, is_hidden_ability = random.choice(ha_abs), True
        else:
            ability, is_hidden_ability = random.choice(rollable), False
    else:
        is_hidden_ability = bool(is_hidden_ability)
    if normalize_name(ability) in EVENT_ABILITIES:      # the event Pokemon: always male, never shiny
        gender, shiny = GENDER_MALE, False

    gr = species.get("gender_rate", 4)
    if gender not in (GENDER_MALE, GENDER_FEMALE, GENDER_NONE):
        gender = GENDER_NONE if gr == -1 else (GENDER_FEMALE if random.randint(1, 8) <= gr else GENDER_MALE)

    not_fully_evolved = False
    if species.get("evolution_chain"):
        _chain = await get_evolution_chain(species["evolution_chain"])
        _node = find_evolution_node(_chain, normalize_name(base["species"])) if _chain else None
        not_fully_evolved = bool(_node and _node.get("evolves_to"))

    move_list = await load_moves(moves) if moves else []
    if not move_list:
        skip = (STALL_MOVES if wild or no_stall else frozenset()) | (SELF_FAINT_MOVES if no_self_faint else frozenset()) \
            | frozenset(skip_moves)
        move_list = await default_moves(base, level, skip, wild=wild)

    poke = {
        "id": dex_id or base["id"], "db_id": db_id, "name": species_label(base["species"]),
        "label": species_label(base["species"]), "level": level,
        "species": base["species"], "forms": {"base": base}, "form": "base", "form_temp": False,
        "mega_info": None, "mega_done": False,
        "exp": exp if exp and exp > 0 else exp_for_level(growth, level),
        "growth": growth, "base_exp": base["base_exp"],
        "capture_rate": species.get("capture_rate", 190), "is_legendary": is_legend,
        "base_stage": species.get("base_stage", True),
        "nature": nature, "base_stats": base["stats"], "ivs": ivs, "evs": evs,
        "weight": base["weight"],
        "friendship": friendship, "types": list(base["types"]), "base_types": list(base["types"]), "shiny": shiny,
        "ability": ability, "original_ability": ability, "is_hidden_ability": is_hidden_ability, "gender": gender,
        "held_item": held_item, "start_item": held_item, "transform_backup": None,
        "not_fully_evolved": not_fully_evolved,
        "levelup": base["levelup"], "other_moves": base["other"],
        "front_sprite": (base["front_shiny"] if shiny and base["front_shiny"] else base["front"]),
        "back_sprite": (base["back_shiny"] if shiny and base["back_shiny"] else base["back"]),
        "status": None, "status_turns": 0, "side": "player", **fresh_volatile(),
        "moves": move_list, "pp": {m["slug"]: max_pp(m) for m in move_list},
    }
    arceus_type = multitype_type(held_item, poke["ability"]) \
        if normalize_name(poke["ability"] or "") in ("multitype", "rks-system") else None
    if arceus_type:                                   # Multitype / RKS System: a plate / memory sets the type
        poke["types"], poke["base_types"] = [arceus_type], [arceus_type]
        if base["id"] in (493, 773):                  # and its look
            poke["front_sprite"] = arceus_sprite(poke["front_sprite"], arceus_type, base["id"])
            poke["back_sprite"] = arceus_sprite(poke["back_sprite"], arceus_type, base["id"])
    # Tera Type: kept when given (stored Pokemon), otherwise one of the species' own types, like in the games
    poke["tera_type"] = fixed_tera_type(base.get("name")) or tera_type or random.choice(list(base["types"]) or ["Normal"])
    apply_stats(poke, heal_to_full=True)
    return poke


OGERPON_MASK_ITEMS = ("wellspring-mask", "hearthflame-mask", "cornerstone-mask")


# species -> (the items that give the form, that form's PokeAPI slug, the form without them), as in the games (Gen 9)
ITEM_FORMS = {
    "zacian": ({"rusted-sword"}, "zacian-crowned", "zacian"),
    "zamazenta": ({"rusted-shield"}, "zamazenta-crowned", "zamazenta"),
    "giratina": ({"griseous-core"}, "giratina-origin", "giratina-altered"),
    "dialga": ({"adamant-crystal"}, "dialga-origin", "dialga"),
    "palkia": ({"lustrous-globe"}, "palkia-origin", "palkia"),
}


# Moves a form turns into, as in the games: Crowned Zacian's Iron Head is Behemoth Blade, Crowned Zamazenta's is Behemoth
# Bash (nobody learns those two in PokeAPI). Without the Rusted Sword / Shield they are Iron Head again.
FORM_MOVES = {"zacian-crowned": ("iron-head", "behemoth-blade"), "zamazenta-crowned": ("iron-head", "behemoth-bash")}


def form_moves(base, moves):
    """(base, moves) with a form's own moves swapped in (FORM_MOVES): in its learnset and its moves when the form has
    them, the plain move back when it doesn't."""
    name = normalize_name(base.get("name") or "")
    swap = FORM_MOVES.get(name)
    if swap:
        old, new = swap
        levelup = {(new if k == old else k): v for k, v in (base.get("levelup") or {}).items()}
        other = [new if m == old else m for m in base.get("other") or []]
        if new not in levelup and new not in other:
            other.append(new)
        base = {**base, "levelup": levelup, "other": other}
    else:
        back = {new: old for form, (old, new) in FORM_MOVES.items() if form.split("-")[0] == normalize_name(base.get("species") or "")}
        if not back:
            return base, moves
        old, new = None, None
    def fix(entry):
        slug = entry.get("slug") if isinstance(entry, dict) else entry
        to = (new if slug == old else slug) if swap else back.get(slug, slug)
        return to if not isinstance(entry, dict) else {**entry, "slug": to}
    return base, [fix(e) for e in moves] if moves else moves


def held_item_form(base, held_item, ability=None):
    """The form a held item puts a Pokemon in (PokeAPI slug), or None to keep it: Ogerpon wearing a mask (Teal Mask
    without one), Zacian / Zamazenta Crowned with the Rusted Sword / Shield, Giratina / Dialga / Palkia Origin with the
    Griseous Core / Adamant Crystal / Lustrous Globe (their usual form without it). (Arceus' plate changes only its type
    and sprite: arceus_sprite.)"""
    species = normalize_name(base.get("species") or "")
    item = normalize_name(held_item or "")
    name = normalize_name(base.get("name") or "")
    if species == "ogerpon":
        return f"ogerpon-{item}" if item in OGERPON_MASK_ITEMS else ("ogerpon" if base.get("name") != "ogerpon" else None)
    if species in ITEM_FORMS:
        items, form, plain = ITEM_FORMS[species]
        want = form if item in items else plain
        return want if want != name else None
    return None


def arceus_sprite(url, kind, dex=493):
    """Arceus' (or Silvally's, 773) sprite of a type (PokeAPI keeps them as cosmetic forms: ".../493.gif" ->
    ".../493-fire.gif")."""
    if not url or not kind or kind == "Normal":
        return url
    return re.sub(rf"/{dex}(\.\w+)$", lambda m: f"/{dex}-{kind.lower()}{m.group(1)}", url)


async def pokemon_from_row(row):
    ivs = safe_json(row["ivs"])
    form = row.get("form")
    poke = await build_pokemon(
        (form_slug(row["pokemon_id"], form) if form else None) or row["pokemon_id"], dex_id=row["pokemon_id"], level=row["level"] or 1, ivs=ivs,
        friendship=row["friendship"] if row["friendship"] is not None else 70,
        exp=row["exp"] or 0, nature=row["nature"], shiny=bool(row["shiny"]),
        moves=safe_json(row["moves"], []), db_id=row["id"],
        ability=row["ability"] or None, is_hidden_ability=row["is_hidden_ability"], gender=row["gender"] or None,
        held_item=row.get("held_item"), evs=safe_json(row.get("evs")), tera_type=row.get("tera_type"))
    if poke:
        poke["ball"] = row.get("ball") or "poke-ball"     # the ball it was caught in (the Activity's send-out animation)
        extra = safe_json(row.get("extra_moves"), []) or []   # battle pass Pokemon: moves it can always (re)learn
        if extra:
            poke["extra_moves"] = extra
            poke["other_moves"] = list(poke.get("other_moves") or []) + [m for m in extra if m not in (poke.get("other_moves") or [])]
        if row.get("skin"):                               # a cosmetic picture (battle pass), e.g. "messi"
            poke["skin"] = row["skin"]
        if row.get("aura"):                               # cosmetic particles around it in battle, e.g. "petals"
            poke["aura"] = row["aura"]

    if poke and not row.get("tera_type") and row.get("user_id"):     # caught before Tera existed: keep the rolled type
        with db() as conn:
            conn.execute("UPDATE pokedex SET tera_type = ? WHERE user_id = ? AND id = ?",
                         (poke["tera_type"], row["user_id"], row["id"]))
    if poke and form and form_label(row["pokemon_id"], form):
        poke["form_label"] = form_label(row["pokemon_id"], form)
    if poke and row.get("nickname"):        # a nicknamed Pokemon is called by its nickname in battle logs and sprites
        poke["nickname"] = poke["name"] = poke["label"] = row["nickname"]
    return poke


def held_form_info(poke):
    """Groudon / Kyogre holding their orb (Primal): the form they always take in battle, or None. Mega Evolution
    (a Mega Stone, or Rayquaza knowing Dragon Ascent) and Ultra Burst are a choice in battle, so they don't count:
    the summary shows those as the Mega with a "See normal form" button (as_mega)."""
    info = mega_info(poke)
    return info if info and info["kind"] == "primal" else None


async def as_shown(poke):
    """The Pokemon as the party / detail screens show it: Primal Groudon / Kyogre and Mega Rayquaza in that form (name,
    sprite, types, ability and stats). A copy: battles still start from the normal form and change in battle."""
    info = held_form_info(poke) if poke else None
    data = await get_pokemon_base(info["form"]) if info else None
    if not data:
        return poke
    shown = dict(poke)
    sprite = data["front_shiny"] if poke.get("shiny") and data.get("front_shiny") else data.get("front")
    shown.update(types=list(data["types"]), base_stats=data["stats"], shown_label=info["label"],
                 ability=(data.get("std_abilities") or [poke.get("ability")])[0], is_hidden_ability=False,
                 front_sprite=sprite or poke.get("front_sprite"))
    if not poke.get("nickname"):
        shown["name"] = info["label"]
    apply_stats(shown, heal_to_full=True)
    return shown


async def as_mega(poke):
    """A Mega Stone holder as the summary shows it: in its Mega form (name, sprite, types, ability, stats), or None.
    A copy: the Mega is still a choice in battle."""
    info = mega_info(poke) if poke else None
    if not info or info["kind"] != "mega":              # a Mega Stone, or Rayquaza knowing Dragon Ascent
        return None
    data = await get_pokemon_base(info["form"])
    if not data:
        return None
    shown = dict(poke)
    sprite = data["front_shiny"] if poke.get("shiny") and data.get("front_shiny") else data.get("front")
    shown.update(types=list(data["types"]), base_stats=data["stats"], shown_label=info["label"],
                 ability=(data.get("std_abilities") or [poke.get("ability")])[0], is_hidden_ability=False,
                 front_sprite=sprite or poke.get("front_sprite"))
    if not poke.get("nickname"):
        shown["name"] = info["label"]
    apply_stats(shown, heal_to_full=True)
    return shown


async def shown_sprite(poke):
    """The picture the party and the Box show: a Pokemon holding its Mega Stone (or Groudon / Kyogre their orb) in that
    form, else its own (its form or fusion included). Only the picture: the summary keeps its real stats."""
    info = mega_info(poke) if poke else None
    if info and info["kind"] in ("mega", "primal"):
        data = await get_pokemon_base(info["form"])
        if data:
            sprite = data.get("front_shiny") if poke.get("shiny") else None
            if sprite or data.get("front"):
                return sprite or data.get("front")
    return poke.get("front_sprite")


def apply_battle_level(poke, row):
    """!set: a Pokemon with a battle level below its real level fights at that level (stats recomputed). The real level is
    kept in poke["true_level"]: it gains no EXP while set, and nothing ever saves the lower level to the database."""
    cap = row.get("battle_level") if hasattr(row, "get") else None
    if poke and cap and cap < poke["level"]:
        poke["true_level"], poke["level"] = poke["level"], cap
        apply_stats(poke, heal_to_full=True)
    return poke


async def attach_forms(poke):
    """Pre-fetches every alternate form a Pokemon can take in this battle, so the synchronous engine never needs the
    network. A form that fails to load is skipped (the Pokemon just behaves as if it did not exist)."""
    species, forms = poke["species"], poke["forms"]
    wanted = dict(BATTLE_FORMS.get(species, {}))
    if species == "minior":
        wanted["core"] = forms["base"]["name"].replace("-meteor", "")
    info = mega_info(poke)
    poke["mega_info"] = info
    if info:
        wanted["mega"] = info["form"]
    if not wanted:
        return poke
    results = await asyncio.gather(*(get_pokemon_base(slug) for slug in wanted.values()))
    for key, data in zip(wanted, results):
        if data:
            forms[key] = data
    if info and "mega" not in forms:
        poke["mega_info"] = None
    return poke


def evolution_moves(poke):
    """The moves its species learns on evolving (PokeAPI: level-up at level 0) that it doesn't know yet."""
    known = {m["slug"] if isinstance(m, dict) else m for m in poke.get("moves") or []}
    return [n for n, l in (poke.get("levelup") or {}).items() if l == 0 and n not in known]


async def moves_learned_between(poke, old_level, new_level):
    names = [n for n, l in poke["levelup"].items() if old_level < l <= new_level]
    res = await asyncio.gather(*(get_move(n) for n in names))
    return [m for m in res if m]


def find_evolution_node(node, name):
    if not node:
        return None
    if normalize_name(node["species"]["name"]) == name:
        return node
    for child in node.get("evolves_to", []):
        res = find_evolution_node(child, name)
        if res:
            return res
    return None


def find_with_parent(node, name, parent=None):
    """(node, parent node) for `name` inside an evolution chain, or (None, None)."""
    if not node:
        return None, None
    if normalize_name(node["species"]["name"]) == name:
        return node, parent
    for child in node.get("evolves_to", []):
        found, par = find_with_parent(child, name, node)
        if found:
            return found, par
    return None, None


def path_to(node, name, trail=None):
    """Chain nodes from the root of an evolution chain down to `name` (inclusive), or None when it is not in the chain."""
    trail = (trail or []) + [node]
    if normalize_name(node["species"]["name"]) == name:
        return trail
    for child in node.get("evolves_to", []):
        found = path_to(child, name, trail)
        if found:
            return found
    return None


def min_obtainable_level(chain, name, floor=2):
    """Lowest level a species can be at in the wild: a level-up evolution sets it (Kirlia 20), while a stone / trade /
    friendship / other evolution adds nothing, so the species can exist as soon as its pre-evolution can (Gallade from a
    male Kirlia + Dawn Stone = 20). Walks the whole line, so a stone evolving from a stone evolution inherits both."""
    path = path_to(chain, normalize_name(name)) if chain else None
    level = floor
    for node in (path or [])[1:]:
        arrive = _evo_level(node.get("evolution_details"))
        if arrive:
            level = max(level, arrive)
    return level


def _evo_level(details):
    """Lowest level-up level among an evolution's requirements, or None when it is not level based."""
    levels = [d["min_level"] for d in details or [] if d.get("min_level")]
    return min(levels) if levels else None
