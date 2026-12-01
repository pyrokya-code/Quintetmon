"""Competitive held items the trainers' teams (gyms, the Elite Four, bosses) can carry, Gen 9 rules (Showdown's
data/items.ts). Each engine step calls the helper for its moment:

  end of turn     Flame Orb, Toxic Orb, Sticky Barb (turn._eot_items)
  move order      Quick Claw, Custap Berry (move first in their priority bracket), Lagging Tail / Full Incense (last)
  power           Muscle Band, Wise Glasses, Punching Glove, Soul Dew, Adamant Crystal / Lustrous Globe / Griseous Core
  stats           Metal Powder / Quick Powder (an untransformed Ditto), Iron Ball (half Speed, grounded)
  accuracy        Wide Lens, Zoom Lens, Micle Berry; Bright Powder / Lax Incense on the target
  critical hits   Scope Lens / Razor Claw, Leek (Farfetch'd, Sirfetch'd), Lucky Punch (Chansey), Lansat Berry
  contact         Protective Pads (no contact effects for the holder), Punching Glove (punches don't make contact)
  hits taken      Kee / Maranga, Jaboca / Rowap Berries; Focus Band (10%: hangs on at 1 HP)
  hits dealt      Shell Bell, Throat Spray, Big Root, Loaded Dice, Blunder Policy (a miss)
  stat changes    Clear Amulet (no stat drops from foes), Mirror Herb (copies a foe's boosts), Eject Pack (a drop: switches
                  out), Adrenaline Orb (Intimidate: +1 Speed), Room Service (Trick Room: -1 Speed)
  other           Covert Cloak (no secondary effects), Ability Shield, Ring Target, Binding Band, Grip Claw, Shed Shell,
                  Utility Umbrella (no sun / rain damage changes)
  Berries         Liechi / Ganlon / Salac / Petaya / Apicot / Starf / Lansat / Micle (a quarter of HP or less), Figy /
                  Wiki / Mago / Aguav / Iapapa (a third back, confusing a Pokemon whose nature dislikes the flavour),
                  Cheri / Chesto / Pecha / Rawst / Aspear / Persim (cure their status), Leppa (10 PP back)
"""

from __future__ import annotations

import random

from pokebot.movedata import PUNCHING_MOVES

PINCH_STATS = {"liechi-berry": "atk", "ganlon-berry": "def", "salac-berry": "spe", "petaya-berry": "spa",
               "apicot-berry": "spd"}
FLAVOR_BERRIES = {"figy-berry": "attack", "wiki-berry": "special-attack", "mago-berry": "speed",
                  "aguav-berry": "special-defense", "iapapa-berry": "defense"}     # confuses a nature lowering this
STATUS_BERRIES = {"cheri-berry": ("par",), "chesto-berry": ("slp",), "pecha-berry": ("psn", "tox"),
                  "rawst-berry": ("brn",), "aspear-berry": ("frz",)}
HIT_BERRIES = {"kee-berry": ("physical", "def"), "maranga-berry": ("special", "spd")}
PAYBACK_BERRIES = {"jaboca-berry": "physical", "rowap-berry": "special"}
PINCH_BERRIES = set(PINCH_STATS) | {"starf-berry", "lansat-berry", "micle-berry"} | set(FLAVOR_BERRIES)
ORB_ALIASES = {"adamant-crystal": "adamant-orb", "lustrous-globe": "lustrous-orb", "griseous-core": "griseous-orb"}
ABILITY_CHANGERS = {"gastro-acid", "worry-seed", "simple-beam", "entrainment", "skill-swap", "core-enforcer"}


def _it(p):
    from pokebot.engine.core import it
    return it(p)


def _consume(p):
    p["consumed_item"], p["held_item"] = p.get("held_item"), None        # Recycle can bring it back


def _ditto(p):
    return (p.get("species") or "").startswith("ditto") and not p.get("transform_backup")


# ---- contact ---------------------------------------------------------------------------------------------------------
def makes_contact(att, move):
    """Whether the contact effects (Rough Skin, Rocky Helmet, Static...) apply to this hit."""
    if not move.get("makes_contact"):
        return False
    item = _it(att)
    return item != "protective-pads" and not (item == "punching-glove" and move.get("slug") in PUNCHING_MOVES)


# ---- power, stats -------------------------------------------------------------------------------------------------------
def power_mult(att, move, mtype):
    item, slug = _it(att), move.get("slug")
    m = 1.0
    if item == "muscle-band" and move["class"] == "physical":
        m *= 1.1
    elif item == "wise-glasses" and move["class"] == "special":
        m *= 1.1
    elif item == "punching-glove" and slug in PUNCHING_MOVES:
        m *= 1.1
    elif item == "soul-dew" and (att.get("species") or "").startswith(("latios", "latias")) and mtype in ("Psychic", "Dragon"):
        m *= 1.2
    return m


def orb_item(att):
    """The Adamant / Lustrous / Griseous Orb (or the Origin Forme's Crystal / Globe / Core) the holder has."""
    item = _it(att)
    return ORB_ALIASES.get(item, item)


def defense_mult(dfn, d_key):
    return 2.0 if _it(dfn) == "metal-powder" and d_key == "defense" and _ditto(dfn) else 1.0


def speed_mult(p):
    item = _it(p)
    if item == "iron-ball":
        return 0.5
    if item == "quick-powder" and _ditto(p):
        return 2.0
    return 1.0


# ---- accuracy, critical hits --------------------------------------------------------------------------------------------
def accuracy_mult(att, dfn):
    m = 1.0
    item = _it(att)
    if item == "wide-lens":
        m *= 1.1
    elif item == "zoom-lens" and dfn.get("moved"):
        m *= 1.2
    if att.pop("micle", False):
        m *= 1.2
    if _it(dfn) in ("bright-powder", "lax-incense"):
        m *= 0.9
    return m


def crit_bonus(att):
    item, species = _it(att), att.get("species") or ""
    stage = 2 if att.get("lansat") else 0
    if item in ("scope-lens", "razor-claw"):
        stage += 1
    elif item in ("leek", "stick") and species.startswith(("farfetchd", "sirfetchd")):
        stage += 2
    elif item == "lucky-punch" and species.startswith("chansey"):
        stage += 2
    return stage


# ---- move order ---------------------------------------------------------------------------------------------------------
def order_bracket(p, log):
    """+1: it moves first in its priority bracket (Quick Claw 20%, Custap Berry); -1: last (Lagging Tail, Full Incense)."""
    item = _it(p)
    if item == "quick-claw" and random.random() < 0.2:
        log.append(f"{p['label']}'s Quick Claw let it move first!")
        return 1
    if item == "custap-berry" and _pinch(p) and not p.get("unnerved"):
        _consume(p)
        log.append(f"{p['label']} ate its Custap Berry and can act faster than normal!")
        return 1
    if item in ("lagging-tail", "full-incense"):
        return -1
    return 0


# ---- end of turn ---------------------------------------------------------------------------------------------------------
def end_of_turn(p, log, field):
    from pokebot.engine.core import ab, inflict_status, lose_hp, status_block_reason
    item, who = _it(p), p["label"]
    if item == "sticky-barb" and ab(p) != "magic-guard":
        lose_hp(p, max(1, (p.get("raid_base_hp") or p["max_hp"]) // 8), log, f"{who} was hurt by its Sticky Barb!")
    elif item in ("flame-orb", "toxic-orb") and not p["status"] and p["current_hp"] > 0:
        code = "brn" if item == "flame-orb" else "tox"
        if status_block_reason(p, code, field) is None:
            inflict_status(p, code, log)


# ---- Berries -------------------------------------------------------------------------------------------------------------
def _pinch(p, share=0.25):
    from pokebot.engine.core import ab
    limit = 0.5 if ab(p) == "gluttony" else share
    return p["current_hp"] <= p["max_hp"] * limit


def pinch_berry(p, log, field=None):
    """The Berries that work at a quarter of HP or less (half with Gluttony). True when one was eaten."""
    from pokebot.engine.core import ab, ate_berry, change_stages, heal_hp
    from pokebot.gamedata import NATURES
    from pokebot.items import item_name
    item = _it(p)
    if item not in PINCH_BERRIES or p["current_hp"] <= 0 or p.get("unnerved") or not _pinch(p):
        return False
    ripe = 2 if ab(p) == "ripen" else 1
    who = p["label"]
    log.append(f"{who} ate its {item_name(item)}!")
    _consume(p)
    ate_berry(p, item)
    if item in PINCH_STATS:
        change_stages(p, p, [{"stat": PINCH_STATS[item], "change": ripe}], log, field or {})
    elif item == "starf-berry":
        ups = [s for s in ("atk", "def", "spa", "spd", "spe") if p["stat_stages"][s] < 6]
        if ups:
            change_stages(p, p, [{"stat": random.choice(ups), "change": 2 * ripe}], log, field or {})
    elif item == "lansat-berry":
        p["lansat"] = True
        log.append(f"{who} is getting pumped!")
    elif item == "micle-berry":
        p["micle"] = True
        log.append(f"{who} boosted the accuracy of its next move!")
    elif item in FLAVOR_BERRIES:
        heal_hp(p, max(1, p["max_hp"] * ripe // 3), log, f"{who} restored HP!")
        if (NATURES.get(p.get("nature")) or {}).get("minus") == FLAVOR_BERRIES[item] and not p.get("confused"):
            p["confused"] = random.randint(2, 5)
            log.append(f"{who} became confused!")
    return True


def status_berry(p, log):
    """Cheri / Chesto / Pecha / Rawst / Aspear / Persim cure their status as soon as it comes."""
    from pokebot.engine.core import ate_berry
    from pokebot.items import item_name
    item = _it(p)
    if p.get("unnerved") or p["current_hp"] <= 0:
        return
    if item in STATUS_BERRIES and p["status"] in STATUS_BERRIES[item]:
        p["status"] = None
    elif item == "persim-berry" and p.get("confused"):
        p["confused"] = 0
    else:
        return
    _consume(p)
    ate_berry(p, item)
    log.append(f"{p['label']}'s {item_name(item)} cured it!")


def leppa(p, move, log=None):
    """Leppa Berry: a move that runs out of PP gets 10 back."""
    from pokebot.movedata import max_pp
    if _it(p) == "leppa-berry" and p.get("pp", {}).get(move["slug"]) == 0 and not p.get("unnerved"):
        p["pp"][move["slug"]] = min(10, max_pp(move))
        _consume(p)
        if log is not None:
            log.append(f"{p['label']} restored PP to {move['name']} with its Leppa Berry!")


# ---- hits ------------------------------------------------------------------------------------------------------------------
def focus_band(dfn, dmg):
    """Focus Band: a 10% chance to hang on at 1 HP. Returns the damage to deal."""
    if _it(dfn) == "focus-band" and dmg >= dfn["current_hp"] > 0 and random.random() < 0.1:
        dfn["focus_band_hung"] = True
        return dfn["current_hp"] - 1
    return dmg


def after_hit(att, dfn, move, log, field):
    """The holder of the target's item was just hit by `move` (it took damage)."""
    from pokebot.engine.core import ab, ate_berry, change_stages, lose_hp
    from pokebot.items import item_name
    if dfn.pop("focus_band_hung", False):
        log.append(f"{dfn['label']} hung on using its Focus Band!")
    item = _it(dfn)
    if dfn["current_hp"] <= 0 or dfn.get("unnerved"):
        return
    if item in HIT_BERRIES and move["class"] == HIT_BERRIES[item][0]:
        _consume(dfn)
        ate_berry(dfn, item)
        log.append(f"{dfn['label']} ate its {item_name(item)}!")
        change_stages(dfn, dfn, [{"stat": HIT_BERRIES[item][1], "change": 2 if ab(dfn) == "ripen" else 1}], log, field)
    elif item in PAYBACK_BERRIES and move["class"] == PAYBACK_BERRIES[item] and att["current_hp"] > 0:
        _consume(dfn)
        ate_berry(dfn, item)
        if ab(att) != "magic-guard":
            lose_hp(att, max(1, (att.get("raid_base_hp") or att["max_hp"]) // (4 if ab(dfn) == "ripen" else 8)), log,
                    f"{att['label']} was hurt by {dfn['label']}'s {item_name(item)}!")


def after_attack(att, dfn, move, total, log, field):
    """The attacker's item after its damaging move hit for `total`: Shell Bell, Throat Spray."""
    from pokebot.engine.core import change_stages, heal_hp
    from pokebot.movedata import SOUND_MOVES
    item = _it(att)
    if att["current_hp"] <= 0:
        return
    if item == "shell-bell" and total > 0:
        heal_hp(att, max(1, total // 8), log, f"{att['label']} restored a little HP using its Shell Bell!")
    elif item == "throat-spray" and move.get("slug") in SOUND_MOVES:
        _consume(att)
        change_stages(att, att, [{"stat": "spa", "change": 1}], log, field)


def drain_mult(p):
    return 1.3 if _it(p) == "big-root" else 1.0


def loaded_dice_hits(att, move, n_hits):
    """Loaded Dice: a 2-5 hit move hits 4 or 5 times; a 10-hit one (Population Bomb) 4 to 10."""
    if _it(att) != "loaded-dice":
        return n_hits
    hi = move.get("max_hits", 1)
    if hi == 5:
        return random.choice([4, 5])
    if hi >= 10:
        return random.randint(4, hi)
    return n_hits


def blunder_policy(att, move, log, field):
    from pokebot.engine.core import change_stages
    if _it(att) == "blunder-policy" and move.get("fixed") != "ohko" and att["current_hp"] > 0:
        _consume(att)
        change_stages(att, att, [{"stat": "spe", "change": 2}], log, field)


# ---- stat changes ---------------------------------------------------------------------------------------------------------
def after_stat_change(src, tgt, ups, downs, log, field):
    """After change_stages: `ups` / `downs` are the stats that really went up / down on `tgt`."""
    from pokebot.engine.core import change_stages, side_key
    if downs and _it(tgt) == "eject-pack" and tgt["current_hp"] > 0 and field and field.get("parties"):
        key = side_key(tgt)
        if (key == "player" or field.get("pvp") or field.get("trainer")) \
                and any(x is not tgt and x["current_hp"] > 0 for x in field["parties"].get(key, [])):
            from pokebot.engine.core import PIVOT_EVENT
            _consume(tgt)
            log.append(f"{tgt['label']} is switched out by the Eject Pack!")
            field["events"].add(PIVOT_EVENT[key])
    if ups and field and not tgt.get("_mirroring"):
        other = "opp" if side_key(tgt) == "player" else "player"
        holder = (field.get("active") or {}).get(other)
        if holder is not None and holder is not tgt and _it(holder) == "mirror-herb" and holder["current_hp"] > 0:
            _consume(holder)
            log.append(f"{holder['label']} used its Mirror Herb to mirror its opponent's stat changes!")
            holder["_mirroring"] = True
            try:
                change_stages(holder, holder, ups, log, field)
            finally:
                holder.pop("_mirroring", None)


def clear_amulet(tgt, log):
    if _it(tgt) == "clear-amulet":
        log.append(f"The effects of {tgt['label']}'s Clear Amulet prevent its stats from being lowered!")
        return True
    return False


def adrenaline_orb(p, log, field):
    from pokebot.engine.core import change_stages
    if _it(p) == "adrenaline-orb" and p["current_hp"] > 0 and p["stat_stages"]["spe"] < 6:
        _consume(p)
        change_stages(p, p, [{"stat": "spe", "change": 1}], log, field)


def room_service(field, log):
    """Trick Room just started: each Pokemon holding a Room Service loses a Speed stage."""
    from pokebot.engine.core import change_stages
    for p in list((field.get("active") or {}).values()) + [m for m in field.get("raid_allies", ())]:
        if p is not None and _it(p) == "room-service" and p["current_hp"] > 0 and p["stat_stages"]["spe"] > -6:
            _consume(p)
            change_stages(p, p, [{"stat": "spe", "change": -1}], log, field)


def ability_shielded(p, log=None):
    if _it(p) == "ability-shield":
        if log is not None:
            log.append(f"{p['label']}'s Ability is protected by the effects of its Ability Shield!")
        return True
    return False
