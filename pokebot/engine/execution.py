"""Move execution (use_attack, execute_move ...)."""

from __future__ import annotations

import random

from pokebot.battle_items import (
    check_balloon_pop,
    check_eject_button,
    check_red_card,
    check_resist_berry_consumed,
    check_rocky_helmet,
    check_weakness_policy,
)
from pokebot.engine.core import (
    pct_hp,
    ab,
    absorb_effect,
    after_hit_abilities,
    apply_stat_changes,
    avoids_move,
    can_pivot,
    change_form,
    clear_terrain,
    check_contact_abilities,
    def_ab,
    foe_side,
    force_out,
    gulp_retaliate,
    has_secondary,
    heal_hp,
    inflict_status,
    is_grounded,
    it,
    lose_hp,
    move_priority,
    change_stages,
    move_type_for,
    on_ko,
    pivot_event,
    side,
    status_block_reason,
    try_inflict_status,
)
from pokebot.engine.damage import calc_damage, roll_hits, type_immune
from pokebot.engine.restrictions import cancel_charge, check_berry_trigger, contact_protection, crit_chance_for, hit_check
from pokebot.engine.stats import get_type_multiplier
from pokebot.items import item_name
from pokebot.movedata import (
    CRASH_MOVES,
    PROTECT_IGNORERS,
    STATUS_THROUGH_SHIELDS,
    HAZARD_ON_HIT,
    LOSE_TYPE_MOVES,
    POWDER_MOVES,
    PROTECT_BREAKERS,
    SCREEN_BREAKERS,
    SOUND_MOVES,
    SUCKER_MOVES,
    THREE_HIT_POWER_INCREASE_MOVES,
)


def hit_damage(att, dfn, move, is_crit, field):
    dmg, mult, stab = _hit_damage(att, dfn, move, is_crit, field)
    if att.get("z_through_protect") and dmg > 0:          # a Z-Move through Protect deals a quarter
        dmg = max(1, dmg // 4)
    return dmg, mult, stab


def _hit_damage(att, dfn, move, is_crit, field):
    fx, counter = move.get("fixed"), move.get("counter")
    if fx is None and not counter:
        return calc_damage(att, dfn, move, is_crit, field)
    mult = get_type_multiplier(move["type"], dfn["types"])
    if mult == 0:
        return 0, 0.0, 1.0
    if counter:
        taken = att["dmg_taken"]
        amount = {"physical": taken["physical"], "special": taken["special"],
                  "both": taken["physical"] + taken["special"]}[counter]
        if amount <= 0:
            return -1, 1.0, 1.0
        return max(1, int(amount * (1.5 if counter == "both" else 2))), mult, 1.0
    if fx == "level":
        return att["level"], mult, 1.0
    if fx == "gambit":                                    # Final Gambit: all of its HP (it faints after)
        return att["current_hp"], mult, 1.0
    if fx == "psywave":
        return max(1, att["level"] * random.randint(50, 150) // 100), mult, 1.0
    if fx == "bide-release":
        return move["_stored"] * 2, 1.0, 1.0
    if fx == "bide":                                      # (the AI weighing Bide before it is used)
        stored = (att.get("bide") or {}).get("dmg", 0)
        return (stored * 2, 1.0, 1.0) if stored > 0 else (-1, 1.0, 1.0)
    if dfn.get("raid_base_hp") and fx in ("half", "three-quarters", "endeavor", "ohko"):
        return (0, 0.0, 1.0) if fx == "ohko" else (-1, 1.0, 1.0)      # a raid boss: no OHKO, no HP-share moves
    if fx == "half":
        return max(1, dfn["current_hp"] // 2), mult, 1.0
    if fx == "three-quarters":                            # Guardian of Alola
        return max(1, dfn["current_hp"] * 3 // 4), mult, 1.0
    if fx == "endeavor":
        return (dfn["current_hp"] - att["current_hp"], mult, 1.0) if dfn["current_hp"] > att["current_hp"] else (-1, 1.0, 1.0)
    if fx == "ohko":
        if (move["slug"] == "sheer-cold" and "Ice" in dfn["types"]) or def_ab(att, dfn) == "sturdy":
            return 0, 0.0, 1.0
        return dfn["current_hp"], mult, 1.0
    if not isinstance(fx, (int, float)):                  # a fixed-damage kind this function doesn't know: no damage
        return -1, 1.0, 1.0
    return fx, mult, 1.0


def priority_blocked(att, dfn, move, field):
    d_hab = def_ab(att, dfn)
    if move_priority(att, move, field) > 0:
        if d_hab in ("dazzling", "queenly-majesty", "armor-tail", "born-to-rule"):
            return dfn["ability"]
        if field.get("terrain") == "psychic" and is_grounded(dfn):
            return "Psychic Terrain"
    if ab(att) == "prankster" and move["class"] == "status" and "Dark" in dfn["types"]:
        return "Dark type"
    return None


def team_guard_against(att, dfn, move, field):
    """The guard on the target's side that stops this move (Wide / Quick Guard, Crafty Shield, Mat Block), or None."""
    if not field or att.get("side") == dfn.get("side") or move.get("slug") in PROTECT_BREAKERS:
        return None
    s = side(field, dfn)
    if s.get("wide_guard") and move.get("pk_target") in ("all-opponents", "all-other-pokemon"):
        return "Wide Guard"
    if s.get("quick_guard") and move_priority(att, move, field) > 0:
        return "Quick Guard"
    if s.get("crafty_shield") and move["class"] == "status":
        return "Crafty Shield"
    if s.get("mat_block") and move["class"] != "status":
        return "Mat Block"
    return None


def reach_target(att, dfn, move, log, field):
    """All the checks between 'move was selected' and 'move connects'. When it fails, the log says who used what first
    ("Koraidon used Counter!" then why it failed), as in the games."""
    out = []
    if _reach_target(att, dfn, move, out, field):
        log.extend(out)
        return True
    who = att["label"]
    if not (out and (out[0].startswith(f"{who}'s {move['name']} missed") or out[0].startswith(f"{who} used "))):
        out.insert(0, f"{who} used {move['name']}!")
    log.extend(out)
    return False


def _reach_target(att, dfn, move, log, field):
    who, foe, slug = att["label"], dfn["label"], move["slug"]
    blocker = priority_blocked(att, dfn, move, field)
    if blocker:
        log.append(f"{move['name']} can't affect {foe}! ({blocker})")
        return False
    if move["class"] != "status" and field.get("primal") in ("sun", "rain"):
        mt = move_type_for(att, move, field)
        if (field["primal"] == "sun" and mt == "Water") or (field["primal"] == "rain" and mt == "Fire"):
            log.append(f"The {mt}-type attack fizzled out in the "
                       f"{'harsh sunlight' if field['primal'] == 'sun' else 'heavy rain'}!")
            return False
    guard = team_guard_against(att, dfn, move, field)
    if guard:
        log.append(f"{guard} protected {foe}!")
        return False
    if dfn["protected"] and move["class"] != "status" and (move.get("z_base") or (
            ab(att) == "piercing-drill" and move.get("makes_contact"))):   # Piercing Drill (Z-A): through, at 1/4
        log.append(f"{foe} couldn't fully protect itself and got hurt!")
        att["z_through_protect"] = True
    elif dfn["protected"] and slug not in PROTECT_IGNORERS and not (
            move["class"] == "status" and dfn["protected"] in STATUS_THROUGH_SHIELDS):
        if slug in PROTECT_BREAKERS and type_immune(att, dfn, move, field):    # Feint / Shadow Force on an immune
            log.append(f"It doesn't affect {foe}...")                          # target: its protection stays
            return False
        if slug in PROTECT_BREAKERS or (ab(att) == "unseen-fist" and move.get("makes_contact")):
            log.append(f"{move['name']} broke through {foe}'s protection!")
            dfn["protected"] = None
        else:
            log.append(f"{foe} protected itself from {move['name']}!")
            contact_protection(att, dfn, move, log, field)
            if slug in CRASH_MOVES and ab(att) != "magic-guard" and att["current_hp"] > 0:   # High Jump Kick into
                lose_hp(att, pct_hp(att) // 2, log, f"{who} kept going and crashed!")          # Protect crashes too
            return False
    if slug in POWDER_MOVES and ("Grass" in dfn["types"] or def_ab(att, dfn) == "overcoat" or it(dfn) == "safety-goggles"):
        log.append(f"It doesn't affect {foe}...")
        return False
    if slug == "thunder-wave" and get_type_multiplier("Electric", dfn["types"]) == 0:
        log.append(f"It doesn't affect {foe}...")
        return False
    chosen = dfn.get("chosen_move")
    if slug in SUCKER_MOVES and (dfn["moved"] or not chosen or chosen["class"] == "status"):
        log.append("But it failed!")
        return False
    if slug == "upper-hand" and (dfn["moved"] or not chosen or move_priority(dfn, chosen, field) <= 0 or chosen["class"] == "status"):
        log.append("But it failed!")
        return False
    if slug == "dream-eater" and dfn["status"] != "slp":
        log.append(f"It doesn't affect {foe}...")
        return False
    reason = avoids_move(att, dfn, move, field)
    if reason:
        absorb_effect(att, dfn, reason, move, log, field)
        return False
    if not hit_check(att, dfn, move, field):
        log.append(f"{who}'s {move['name']} missed!")
        from pokebot.engine.more_items import blunder_policy
        blunder_policy(att, move, log, field)
        if slug in CRASH_MOVES and ab(att) != "magic-guard":
            lose_hp(att, pct_hp(att) // 2, log, f"{who} kept going and crashed!")
        return False
    return True


# Future Sight / Doom Desire: nothing happens now; the attack lands on that side two turns later (turn.py)
DELAYED_ATTACKS = {"future-sight": "{0} foresaw an attack!", "doom-desire": "{0} chose Doom Desire as its destiny!"}
DELAYED_TURNS = 3                                          # counted down at the end of this turn and the next two


MAGNITUDES = ((4, 10, 5), (5, 30, 10), (6, 50, 20), (7, 70, 30), (8, 90, 20), (9, 110, 10), (10, 150, 5))


def _fail(att, move, log):
    log.append(f"{att['label']} used {move['name']}... But it failed!")
    return None


def _magnitude(att, dfn, move, log, field):
    level, power, _ = random.choices(MAGNITUDES, weights=[w for *_, w in MAGNITUDES])[0]
    log.append(f"Magnitude {level}!")
    return {**move, "_power": power}


def _present(att, dfn, move, log, field):
    roll = random.random()
    if roll < 0.2:                                    # a "present" that heals the target
        log.append(f"{att['label']} used {move['name']}!")
        if not heal_hp(dfn, max(1, dfn["max_hp"] // 4), log, f"{dfn['label']} restored HP!"):
            log.append(f"{dfn['label']} can't receive the gift!")
        return None
    return {**move, "_power": 40 if roll < 0.6 else 80 if roll < 0.9 else 120}


def _natural_gift(att, dfn, move, log, field):
    from pokebot.movedata import NATURAL_GIFT_TYPES
    berry = it(att)
    if berry not in NATURAL_GIFT_TYPES or att.get("embargo"):
        return _fail(att, move, log)
    att["consumed_item"], att["held_item"] = att["held_item"], None
    return {**move, "_power": 80, "_berry": berry, "type": NATURAL_GIFT_TYPES[berry]}


def _fling(att, dfn, move, log, field):
    from pokebot.movedata import FLING_POWER
    from pokebot.engine.status_moves import _locked_item
    item = it(att)
    if not item or _locked_item(att) or att.get("embargo"):
        return _fail(att, move, log)
    att["consumed_item"], att["held_item"] = att["held_item"], None
    log.append(f"{att['label']} flung its {item_name(item)}!")
    return {**move, "_power": FLING_POWER.get(item, 10 if item.endswith("-berry") else 30)}


def _spit_up(att, dfn, move, log, field):
    n = att.get("stockpile", 0)
    if not n:
        return _fail(att, move, log)
    return {**move, "_power": 100 * n}


def _bide(att, dfn, move, log, field):
    """Bide: two turns storing the damage it takes, then hits back for double."""
    state = att.get("bide")
    if state is None:
        att["bide"] = {"turns": 2, "dmg": 0}
        log.append(f"{att['label']} is storing energy!")
        return None
    state["turns"] -= 1
    if state["turns"] > 0:
        log.append(f"{att['label']} is storing energy!")
        return None
    att["bide"] = None
    log.append(f"{att['label']} unleashed its energy!")
    if state["dmg"] <= 0:
        return _fail(att, move, log)
    return {**move, "fixed": "bide-release", "_stored": state["dmg"]}


def _beat_up(att, dfn, move, log, field):
    """Beat Up: one hit for each member of the party able to fight and without a status (the user included), each as
    strong as that member's base Attack (5 + base Attack / 10)."""
    key = "player" if att.get("side", "player") == "player" else "opp"
    crew = [m for m in field.get("parties", {}).get(key, [att]) if m["current_hp"] > 0 and not m.get("status")]
    if att not in crew:
        crew.insert(0, att)
    return {**move, "_hit_powers": [5 + (m.get("base_stats") or {}).get("attack", 50) // 10 for m in crew]}


def _poltergeist(att, dfn, move, log, field):
    """Poltergeist: attacks with the target's own item (and so shows it); with no item it fails."""
    item = dfn.get("held_item")
    if not item:
        return _fail(att, move, log)
    log.append(f"{dfn['label']} is about to be attacked by its {item_name(item)}!")
    return move


SPECIAL_SETUP = {"beat-up": _beat_up, "poltergeist": _poltergeist, "magnitude": _magnitude, "present": _present, "natural-gift": _natural_gift, "fling": _fling,
                 "spit-up": _spit_up, "bide": _bide}


HOLD_BACK_MOVES = ("false-swipe", "hold-back")
ITEM_MOVES = ("knock-off", "thief", "covet", "incinerate", "bug-bite", "pluck")


def removable_item(p, by):
    """The item `by` can take off `p` (Knock Off, Thief...): not a Mega Stone, Z-Crystal, plate, mask... (the same
    ones Trick can't move), not through Sticky Hold. None if there is none."""
    from pokebot.engine.status_moves import _locked_item
    item = p.get("held_item")
    if not item or _locked_item(p, by) or def_ab(by, p) == "sticky-hold":
        return None
    return item


FLING_STATUS = {"flame-orb": "brn", "toxic-orb": "tox", "light-ball": "par", "poison-barb": "psn"}
TRAP_ON_HIT = {"thousand-waves", "anchor-shot", "spirit-shackle"}


def _trap(p, by, log):
    if p["no_escape"] or "Ghost" in p["types"] or p["current_hp"] <= 0:
        return
    p["no_escape"], p["no_escape_by"] = True, by           # ends when `by` leaves (core.release_stale_traps)
    log.append(f"{p['label']} can no longer escape!")


def _after_hit_rules(att, dfn, move, log, field, sheer):
    """What some attacks do to a target still standing: ground it (Smack Down), trap it (Thousand Waves, Jaw Lock), cure
    it (Sparkling Aria, Smelling Salts), Fling's item."""
    slug, foe = move.get("slug"), dfn["label"]
    if slug in ("smack-down", "thousand-arrows") and not dfn["smacked_down"] \
            and (not is_grounded(dfn) or dfn.get("charging") in ("fly", "bounce")):
        dfn["smacked_down"], dfn["magnet_rise"], dfn["telekinesis"] = True, 0, 0
        if dfn.get("charging") in ("fly", "bounce"):
            cancel_charge(dfn)
        log.append(f"{foe} fell straight down!")
    if slug in TRAP_ON_HIT and att["current_hp"] > 0:
        _trap(dfn, att, log)
    if slug == "jaw-lock" and att["current_hp"] > 0:      # neither can switch out while both are in
        _trap(att, dfn, log)
        _trap(dfn, att, log)
    if slug == "sparkling-aria" and not sheer and dfn["status"] == "brn":
        dfn["status"] = None
        log.append(f"{foe}'s burn was healed.")
    if slug == "smelling-salts" and dfn["status"] == "par":
        dfn["status"] = None
        log.append(f"{foe} was cured of paralysis.")
    if slug == "fling" and not sheer:
        item = att.get("consumed_item") or ""
        shield = def_ab(att, dfn) == "shield-dust" or it(dfn) == "covert-cloak"
        if item in FLING_STATUS and not shield and status_block_reason(dfn, FLING_STATUS[item], field, att) is None:
            inflict_status(dfn, FLING_STATUS[item], log, att)
        elif item in ("kings-rock", "razor-fang") and not shield and not dfn["moved"] and def_ab(att, dfn) != "inner-focus":
            dfn["flinched"] = True
        elif item.endswith("-berry"):                     # the target gets the Berry's effect
            from pokebot.engine.core import berry_effect
            berry_effect(dfn, item, log)


def item_move_effect(att, dfn, slug, log):
    """After the hit: Knock Off removes the target's item, Thief / Covet steal it (the user holding none), Incinerate
    burns up a Berry, Bug Bite / Pluck eat the target's Berry (its effect goes to the user)."""
    who, foe = att["label"], dfn["label"]
    item = removable_item(dfn, att)
    if not item:
        return
    name = item_name(item)
    if slug == "knock-off":
        dfn["held_item"] = None
        dfn["item_revealed"] = None
        log.append(f"{who} knocked off {foe}'s {name}!")
    elif slug in ("thief", "covet") and not att.get("held_item"):
        att["held_item"], dfn["held_item"] = item, None
        att["item_revealed"] = item
        log.append(f"{who} stole {foe}'s {name}!")
    elif slug == "incinerate" and item.endswith("-berry"):
        dfn["held_item"] = None
        log.append(f"{foe}'s {name} was burnt up!")
    elif slug in ("bug-bite", "pluck") and item.endswith("-berry"):
        dfn["held_item"] = None
        log.append(f"{who} stole and ate its target's {name}!")
        from pokebot.engine.core import berry_effect
        berry_effect(att, item, log)


def use_attack(att, dfn, move, log, field):
    """Runs one damaging move. Returns True when it connected (hit the target or its substitute), False when it missed,
    was blocked or failed - Outrage-style locks need to know."""
    who, foe, slug = att["label"], dfn["label"], move["slug"]
    if slug in DELAYED_ATTACKS and not move.get("_dancer"):
        target_side = side(field, dfn)
        if target_side.get("future"):                       # one at a time on each side
            log.append(f"{who} used {move['name']}... But it failed!")
            return False
        target_side["future"] = {"turns": DELAYED_TURNS, "att": att, "move": move}
        log.append(f"{who} used {move['name']}!")
        log.append(DELAYED_ATTACKS[slug].format(who))
        return True
    if slug in SPECIAL_SETUP:
        move = SPECIAL_SETUP[slug](att, dfn, move, log, field)
        if move is None:                              # stored energy, failed for lack of a berry / item...
            return False
    if not reach_target(att, dfn, move, log, field):
        return False
    if slug in SCREEN_BREAKERS and not type_immune(att, dfn, move, field):    # (not through a type immunity)
        s = side(field, dfn)
        if s["reflect"] or s["light-screen"] or s["aurora-veil"]:
            s["reflect"] = s["light-screen"] = s["aurora-veil"] = 0
            log.append(f"{who} shattered the barriers!")

    if slug == "spectral-thief" and not type_immune(att, dfn, move, field):     # a Normal type keeps its boosts
        stolen = {k: v for k, v in dfn["stat_stages"].items() if v > 0}
        if stolen:
            for k, v in stolen.items():
                att["stat_stages"][k] = min(6, att["stat_stages"][k] + v)
                dfn["stat_stages"][k] = 0
            log.append(f"{who} stole the target's boosted stats!")

    powers = THREE_HIT_POWER_INCREASE_MOVES.get(slug) or move.get("_hit_powers")      # (Beat Up: one per member)
    if powers:
        n_hits = len(powers)
        if n_hits == 10 and it(att) == "loaded-dice" and ab(att) != "skill-link":    # Population Bomb: one accuracy
            n_hits -= random.randint(0, 6)                                          # check, then 4-10 hits (Showdown)
    elif ab(att) == "skill-link" and move.get("max_hits", 1) > 1:
        n_hits = move["max_hits"]
    elif slug == "water-shuriken" and att.get("form") == "ash":        # Ash-Greninja: always 3 hits
        n_hits = 3
    else:
        n_hits = roll_hits(move.get("min_hits", 1), move.get("max_hits", 1))
        from pokebot.engine.more_items import loaded_dice_hits
        n_hits = loaded_dice_hits(att, move, n_hits)
    plain = move.get("fixed") is None and not move.get("counter")
    parental = (ab(att) == "parental-bond" and n_hits == 1 and not powers and plain
                and not move.get("self_ko") and move.get("max_hits", 1) == 1)
    if parental:
        n_hits = 2
    crit_chance = crit_chance_for(att, dfn, move, field)
    total = landed = 0
    any_crit = reached = False
    mult = stab = 1.0
    block_note = "It hit the substitute."
    reactions = []          # messages that must appear AFTER the "X used Move for N DMG!" line
    multi = n_hits > 1      # a multi-hit move: each hit is logged as it lands, its effects right after it (the raid
                            # screen shows the state after every line: stat drops and HP move hit by hit)

    def hit_line(text, crit=False):
        shown = mult if plain else 1.0        # fixed damage (Seismic Toss, Super Fang...) says nothing of type matchups
        eff = (" It's super effective!" if shown >= 2 else " It's not very effective..." if 0 < shown < 1 else "") \
            + (" (STAB)" if stab > 1 and plain else "")
        log.append(text + (" A critical hit!" if crit else "") + (eff if landed == 1 else "") + f" (hit {landed})")

    def flush():
        log.extend(reactions)
        reactions.clear()

    for i in range(n_hits):
        if dfn["current_hp"] <= 0 or att["current_hp"] <= 0:
            break
        if powers and i > 0 and slug in THREE_HIT_POWER_INCREASE_MOVES and ab(att) != "skill-link" \
                and it(att) != "loaded-dice" \
                and not hit_check(att, dfn, move, field):
            reactions.append(f"{who}'s {move['name']} missed on hit #{i + 1}!")
            break
        hit = {**move, "power": powers[i]} if powers else move
        is_crit = plain and random.random() < crit_chance
        dmg, mult, stab = hit_damage(att, dfn, hit, is_crit, field)
        if dmg < 0:
            if landed == 0:                           # Counter with nothing to counter & co.
                log.append(f"{who} used {move['name']}... But it failed!")
                return False
            break
        if mult == 0:
            break
        if parental and i == 1 and dmg > 0:
            dmg = max(1, dmg // 4)

        if dfn["substitute"] > 0 and slug not in SOUND_MOVES and ab(att) not in ("infiltrator", "stalwart"):
            absorbed = min(dmg, dfn["substitute"])
            dfn["substitute"] -= absorbed
            total += absorbed
            landed += 1
            if dfn["substitute"] == 0:
                reactions.append(f"{foe}'s substitute faded!")
            if multi:
                hit_line(f"{who} used {move['name']}! It hit the substitute.")
                flush()
            continue

        d_hab = def_ab(att, dfn)
        if d_hab == "ice-face" and move["class"] == "physical" and not dfn.get("ice_face_broken"):
            dfn["ice_face_broken"] = True
            block_note = "Its Ice Face took the hit."
            reactions.append(f"{foe}'s Ice Face was broken!")
            change_form(dfn, "noice", reactions, f"{foe} changed to Noice Face!")
            landed += 1
            if multi:
                hit_line(f"{who} used {move['name']}! {block_note}")
                flush()
            continue
        if slug in HOLD_BACK_MOVES:                 # False Swipe / Hold Back: always leave it at 1 HP (before Sturdy / Sash)
            dmg = min(dmg, max(0, dfn["current_hp"] - 1))
        if d_hab == "disguise" and not dfn.get("disguise_broken"):
            dfn["disguise_broken"] = True
            dmg = max(1, pct_hp(dfn) // 8)
            reactions.append(f"{foe}'s Disguise served it as a decoy!")
            change_form(dfn, "busted", reactions, f"{foe}'s disguise was busted!")
        elif d_hab == "sturdy" and dfn["current_hp"] == dfn["max_hp"] and dmg >= dfn["current_hp"]:
            dmg = dfn["current_hp"] - 1
            reactions.append(f"{foe} hung on thanks to Sturdy!")
        elif it(dfn) == "focus-sash" and dfn["current_hp"] == dfn["max_hp"] and dmg >= dfn["current_hp"]:
            dmg = dfn["current_hp"] - 1
            reactions.append(f"{foe} hung on using its Focus Sash!")
            dfn["consumed_item"], dfn["held_item"] = dfn.get("held_item"), None     # Recycle can bring it back
        if dfn["endure"]:
            dmg = min(dmg, max(0, dfn["current_hp"] - 1))
        else:
            from pokebot.engine.more_items import focus_band
            dmg = focus_band(dfn, dmg)                       # Focus Band: 10% to hang on at 1 HP
        dmg = min(dmg, dfn["current_hp"])
        hp_before = dfn["current_hp"]
        dfn["current_hp"] -= dmg
        dfn["dmg_taken"]["special" if move["class"] == "special" else "physical"] += dmg
        if dfn.get("bide"):
            dfn["bide"]["dmg"] += dmg
        dfn["rage_fist_count"] = dfn.get("rage_fist_count", 0) + 1
        if dfn["status"] == "frz" and dfn["current_hp"] > 0 and (move_type_for(att, move, field) == "Fire" or slug in ("scald", "steam-eruption")):
            dfn["status"] = None
            reactions.append(f"{foe} thawed out!")
        total += dmg
        landed += 1
        reached = True
        any_crit = any_crit or is_crit
        if multi:
            hit_line(f"{who} used {move['name']} for {dmg} DMG!", is_crit)
        if is_crit and move.get("crit_drop") and dfn["current_hp"] > 0:     # (Twin Magnum: each critical hit lowers a stat)
            change_stages(att, dfn, move["crit_drop"], reactions, field)
        check_contact_abilities(att, dfn, move, reactions, field)
        check_rocky_helmet(att, dfn, move, reactions, field)
        after_hit_abilities(att, dfn, move, is_crit, hp_before, reactions, field)
        check_weakness_policy(dfn, mult, reactions, field)
        check_resist_berry_consumed(dfn, move_type_for(att, move, field), mult, reactions)
        check_balloon_pop(dfn, reactions)
        from pokebot.engine.more_items import after_hit
        after_hit(att, dfn, move, reactions, field)          # Kee / Maranga / Jaboca / Rowap Berries, Focus Band
        check_berry_trigger(dfn, reactions, field)
        gulp_retaliate(att, dfn, reactions, field)
        if dfn["current_hp"] <= 0 and d_hab == "innards-out" and ab(att) != "magic-guard":
            lose_hp(att, hp_before, reactions, f"{who} was hurt by {foe}'s Innards Out!")
        if multi:
            flush()

    if landed == 0:
        log.append(f"{who} used {move['name']}... it doesn't affect {foe}!")
        if slug in CRASH_MOVES and mult == 0 and ab(att) != "magic-guard":       # High Jump Kick on a Ghost type
            lose_hp(att, pct_hp(att) // 2, log, f"{who} kept going and crashed!")
        return False

    if multi:
        flush()                                           # (a miss on a later hit, Triple Axel)
        log.append(f"Hit {landed} time!" if landed == 1 else f"Hit {landed} times!")
    else:
        shown = mult if plain else 1.0        # fixed damage (Seismic Toss, Super Fang...) says nothing of type matchups
        effect = (" It's super effective!" if shown >= 2 else " It's not very effective..." if 0 < shown < 1 else "") \
            + (" (STAB)" if stab > 1 and plain else "")
        text = f"{who} used {move['name']} for {total} DMG!" if reached else f"{who} used {move['name']}! {block_note}"
        log.append(text + (" A critical hit!" if any_crit else "") + effect)
        log.extend(reactions)
    if dfn["endure"] and dfn["current_hp"] == 1:
        log.append(f"{foe} endured the hit!")
    if att.get("terastallized") and att.get("tera_type") == "Stellar":
        mtype = move_type_for(att, move, field)
        att.setdefault("stellar_used", set()).add(mtype)        # that type's Stellar boost is spent (not for Terapagos)
        if mtype == "Stellar" and slug == "tera-blast" and att["current_hp"] > 0:
            change_stages(att, att, [{"stat": "atk", "change": -1}, {"stat": "spa", "change": -1}], log, field)

    # ---- rider effects
    if reached and dfn["current_hp"] > 0 and move.get("is_trapping") and dfn["trapped_turns"] == 0:
        dfn["trapped_turns"] = 7 if it(att) == "grip-claw" else random.randint(4, 5)
        dfn["trapped_move_name"] = move["name"]
        dfn["trapped_by"] = att                       # it ends when this one leaves (core.release_stale_traps)
        log.append(f"{foe} was trapped by {move['name']}!")

    drain = move.get("drain", 0)
    if drain > 0:
        amount = max(1, total * drain // 100)
        if ab(dfn) == "liquid-ooze":                 # (Mold Breaker doesn't ignore it: not a "breakable" ability)
            if ab(att) != "magic-guard":
                lose_hp(att, amount, log, f"{who} sucked up liquid ooze!")
        else:
            heal_hp(att, int(amount * (1.3 if it(att) == "big-root" else 1)), log, f"{who} drained energy from {foe}!")
    elif drain < 0 and ab(att) not in ("rock-head", "magic-guard"):
        lose_hp(att, max(1, total * abs(drain) // 100), log, f"{who} is damaged by recoil!")
    if move.get("recoil_max") and ab(att) != "magic-guard":
        lose_hp(att, max(1, int(pct_hp(att) * move["recoil_max"])), log, f"{who} is damaged by recoil!")
    from pokebot.engine.more_items import after_attack
    after_attack(att, dfn, move, total if reached else 0, log, field)      # Shell Bell, Throat Spray
    if it(att) == "life-orb" and total > 0 and ab(att) != "magic-guard" \
            and not (ab(att) == "sheer-force" and has_secondary(move)):        # Sheer Force: no recoil, as in the games
        lose_hp(att, max(1, pct_hp(att) // 10), log, f"{who} is hurt by its Life Orb!")

    if move.get("is_recharge"):
        att["recharge"] = True
    if slug == "glaive-rush":
        att["glaive_rush"] = True
    if move.get("clears_hazards") and att["current_hp"] > 0:
        s = side(field, att)
        s.update({"spikes": 0, "toxic-spikes": 0, "stealth-rock": False, "sticky-web": False})
        att["seeded"], att["trapped_turns"] = False, 0
        log.append(f"{who} blew away hazards and binding effects!")
    if slug in LOSE_TYPE_MOVES and LOSE_TYPE_MOVES[slug] in att["types"] and not att.get("terastallized"):
        att["types"] = [t for t in att["types"] if t != LOSE_TYPE_MOVES[slug]] or ["Typeless"]
        log.append(f"{who} lost its {LOSE_TYPE_MOVES[slug]} type!")

    # secondary effects (Sheer Force removes them, Shield Dust blocks them, Serene Grace doubles them)
    sheer = ab(att) == "sheer-force" and has_secondary(move)
    if not sheer:
        serene = 2 if ab(att) == "serene-grace" else 1
        shield = def_ab(att, dfn) == "shield-dust" or it(dfn) == "covert-cloak"     # Covert Cloak: the same
        if att["current_hp"] > 0:
            apply_stat_changes(att, dfn, move, log, field, reached, serene, shield)
        if reached and not shield and dfn["current_hp"] > 0:
            try_inflict_status(att, dfn, move, log, field, serene)
            fl = move.get("flinch_chance", 0)
            if ab(att) == "stench" and not fl:
                fl = 10
            if fl and not dfn["moved"] and def_ab(att, dfn) != "inner-focus" and random.randint(1, 100) <= fl * serene:
                dfn["flinched"] = True
            if slug == "salt-cure":
                dfn["salt_cure"] = True
            if slug == "syrup-bomb" and not dfn.get("syrup_bomb"):
                dfn["syrup_bomb"] = 3                            # -1 Speed at the end of the next 3 turns
                log.append(f"{foe} got covered in sticky candy syrup!")
            if slug == "psychic-noise" and def_ab(att, dfn) != "soundproof":
                if not dfn.get("heal_block"):
                    log.append(f"{dfn['label']} was prevented from healing!")
                dfn["heal_block"] = max(dfn.get("heal_block") or 0, 2)  # 2 turns of Heal Block, back to 2 on every hit
            if slug == "throat-chop" and not dfn.get("throat_chop"):
                dfn["throat_chop"] = 2                           # no sound moves for 2 turns
            if ab(att) == "poison-touch" and move.get("makes_contact") and random.randint(1, 100) <= 30 * serene \
                    and status_block_reason(dfn, "psn", field, att) is None:
                inflict_status(dfn, "psn", log, att)
            elif ab(att) == "toxic-chain" and random.randint(1, 100) <= 30 * serene \
                    and status_block_reason(dfn, "tox", field, att) is None:
                inflict_status(dfn, "tox", log, att)
            if slug in HAZARD_ON_HIT:
                hz, s = HAZARD_ON_HIT[slug], foe_side(field, att)
                if hz == "spikes" and s["spikes"] < 3:
                    s["spikes"] += 1
                    log.append("Spikes were scattered around the foe!")
                elif hz == "stealth-rock" and not s["stealth-rock"]:
                    s["stealth-rock"] = True
                    log.append("Pointed stones float in the air around the foe!")
    if reached and dfn["current_hp"] > 0:
        _after_hit_rules(att, dfn, move, log, field, sheer)
    if reached and att["current_hp"] > 0 and slug in ITEM_MOVES:
        item_move_effect(att, dfn, slug, log)
    if reached and ab(att) == "magician" and att["current_hp"] > 0 and not att["held_item"] \
            and dfn["held_item"] and ab(dfn) != "sticky-hold":
        att["held_item"], dfn["held_item"] = dfn["held_item"], None
        log.append(f"{who} stole {foe}'s {item_name(att['held_item'])} with Magician!")

    if reached and slug == "clear-smog" and dfn["current_hp"] > 0 and any((dfn.get("stat_stages") or {}).values()):
        dfn["stat_stages"] = {k: 0 for k in dfn["stat_stages"]}
        log.append(f"{foe}'s stat changes were removed!")
    if reached and slug in ("ice-spinner", "steel-roller") and att["current_hp"] > 0:
        clear_terrain(field, log)
    if slug == "final-gambit" and reached:
        att["current_hp"] = 0
    if slug == "spit-up":
        n, att["stockpile"] = att.get("stockpile", 0), 0
        if n:
            change_stages(att, att, [{"stat": "def", "change": -n}, {"stat": "spd", "change": -n}], log, field)
    if dfn["current_hp"] <= 0:
        if slug == "fell-stinger" and reached and att["current_hp"] > 0:
            change_stages(att, att, [{"stat": "atk", "change": 3}], log, field)
        on_ko(att, dfn, log, field)
        if dfn.get("destiny_bond") and att["current_hp"] > 0 and not att.get("raid_base_hp"):
            att["current_hp"] = 0
            log.append(f"{foe} took its attacker down with it!")
        if dfn.get("grudge") and (att.get("pp") or {}).get(slug) and not att.get("guild_boss"):
            att["pp"][slug] = 0
            log.append(f"{who}'s {move['name']} lost all its PP due to the grudge!")
    elif move.get("force_switch") and reached and att["current_hp"] > 0:
        force_out(dfn, log, field, att)
    elif reached and att["current_hp"] > 0 and dfn["current_hp"] > 0:
        check_red_card(att, dfn, log, field)
        if dfn["current_hp"] > 0:
            check_eject_button(dfn, log, field)
    if move.get("pivot") and att["current_hp"] > 0 and can_pivot(field, att):
        field["events"].add(pivot_event(att))
    return True
