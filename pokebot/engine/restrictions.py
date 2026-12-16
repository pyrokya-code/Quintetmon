"""Hazards, accuracy / crits / protection and move restrictions."""

from __future__ import annotations

import random

from pokebot.engine.core import (
    pct_hp,
    GRAVITY_BLOCKED,
    STRUGGLE,
    ab,
    change_stages,
    def_ab,
    heal_hp,
    hp_frac,
    inflict_status,
    is_grounded,
    it,
    lose_hp,
    move_type_for,
    side,
    side_key,
    status_block_reason,
    wx,
)
from pokebot.engine.damage import confusion_damage
from pokebot.engine.stats import accuracy_stage_mult, get_type_multiplier
from pokebot.gamedata import CHOICE_ITEMS, CRIT_CHANCES
from pokebot.items import BERRY_TRIGGER_ITEMS, item_name
from pokebot.movedata import SEMI_INV_HITS, THAW_MOVES, pp_left


def apply_hazards(p, field, log):
    """Everything that greets a Pokemon coming in: hazards, then a pending Z-Memento / Z-Parting Shot heal."""
    _hazards(p, field, log)
    check_berry_trigger(p, log)                                   # Stealth Rock to half HP: the Sitrus Berry acts
    s = side(field, p)
    if s.get("z_heal_next") and p["current_hp"] > 0:
        s["z_heal_next"] = False
        heal_hp(p, p["max_hp"], log, f"{p['label']}'s HP was restored by the Z-Power!")
    if s.get("healing_wish") and p["current_hp"] > 0:              # Healing Wish / Lunar Dance
        s["healing_wish"] = False
        p["status"], p["status_turns"] = None, 0
        heal_hp(p, p["max_hp"], log)
        log.append(f"The healing wish came true for {p['label']}!")


def _hazards(p, field, log):
    if p["current_hp"] <= 0 or it(p) == "heavy-duty-boots":
        return
    s, mg = side(field, p), ab(p) == "magic-guard"
    if s["stealth-rock"] and not mg:
        lose_hp(p, max(1, int(pct_hp(p) * get_type_multiplier("Rock", p["types"]) / 8)), log,
                f"Pointed stones dug into {p['label']}!")
    if not is_grounded(p):
        return
    if s["spikes"] and not mg:
        lose_hp(p, max(1, pct_hp(p) // {1: 8, 2: 6, 3: 4}[s["spikes"]]), log, f"{p['label']} was hurt by spikes!")
    if s["toxic-spikes"]:
        if "Poison" in p["types"]:
            s["toxic-spikes"] = 0
            log.append(f"{p['label']} absorbed the toxic spikes!")
        else:
            code = "tox" if s["toxic-spikes"] >= 2 else "psn"
            if status_block_reason(p, code, field, p) is None:
                inflict_status(p, code, log)
    if s["sticky-web"]:
        log.append(f"{p['label']} was caught in a sticky web!")
        change_stages(p, p, [{"stat": "spe", "change": -1}], log, field)


def check_berry_trigger(p, log, field=None):
    """Oran/Sitrus Berry: heals once when HP drops to half or below (as in the games since Gen 4), then is consumed.
    The pinch Berries (Salac, Liechi, Figy...: a quarter of HP or less) too (more_items.pinch_berry)."""
    from pokebot.engine.more_items import pinch_berry
    if pinch_berry(p, log, field):
        return
    if p["current_hp"] <= 0 or it(p) not in BERRY_TRIGGER_ITEMS or p.get("unnerved"):
        return
    if hp_frac(p) > 0.5:
        return
    slug = it(p)
    amount = 10 if slug == "oran-berry" else max(1, p["max_hp"] // 4)
    if ab(p) == "ripen":
        amount *= 2
    heal_hp(p, amount, log, f"{p['label']} ate its {item_name(slug)}!")
    p["consumed_item"], p["held_item"] = p.get("held_item"), None     # Recycle can bring it back
    from pokebot.engine.core import ate_berry
    ate_berry(p, slug)
    if ab(p) == "cheek-pouch":
        heal_hp(p, max(1, p["max_hp"] // 3), log, f"{p['label']}'s Cheek Pouch restored HP!")


def hit_check(att, dfn, move, field):
    slug = move.get("slug", "")
    if "no-guard" in (ab(att), ab(dfn)):         # No Guard connects even with a semi-invulnerable (Fly / Dig...) target
        return True
    if att.get("lock_on"):                     # Lock-On / Mind Reader: the next move can't miss
        att["lock_on"] = False
        return True
    inv = dfn.get("invulnerable")
    if inv:
        return slug in SEMI_INV_HITS.get(inv, ())
    if dfn.get("telekinesis") and move.get("fixed") != "ohko":      # lifted up: everything hits it
        return True
    acc = move.get("accuracy")
    if not acc:
        return True
    if move.get("fixed") == "ohko":
        if att["level"] < dfn["level"]:
            return False
        return random.randint(1, 100) <= (att["level"] - dfn["level"]) + 30
    weather = wx(field) if field else None
    if slug in ("thunder", "hurricane"):
        if weather == "rain":
            return True
        if weather == "sun":
            acc = 50
    if slug == "blizzard" and weather == "snow":
        return True
    d_hab = def_ab(att, dfn)
    if d_hab == "wonder-skin" and move["class"] == "status":
        acc = min(acc, 50)
    a_stage = 0 if d_hab == "unaware" else att["stat_stages"]["acc"]
    e_stage = 0 if ab(att) == "unaware" else dfn["stat_stages"]["eva"]
    eff = acc * accuracy_stage_mult(max(-6, min(6, a_stage - e_stage)))
    if field and field.get("gravity"):        # Gravity: every move is 5/3 as accurate
        eff = eff * 5 / 3
    a_hab = ab(att)
    if a_hab == "compound-eyes":
        eff *= 1.3
    if a_hab == "victory-star":
        eff *= 1.1
    if a_hab == "hustle" and move["class"] == "physical":
        eff *= 0.8
    if (d_hab == "sand-veil" and weather == "sand") or (d_hab == "snow-cloak" and weather == "snow"):
        eff *= 0.8
    if d_hab == "tangled-feet" and dfn["confused"] > 0:
        eff *= 0.5
    from pokebot.engine.more_items import accuracy_mult
    eff *= accuracy_mult(att, dfn)                 # Wide / Zoom Lens, Micle Berry; Bright Powder / Lax Incense
    return random.randint(1, 100) <= eff


def crit_chance_for(att, dfn, move, field=None):
    from pokebot.engine.more_items import crit_bonus
    if def_ab(att, dfn) in ("battle-armor", "shell-armor"):
        return 0.0
    if field and field["sides"][side_key(dfn)].get("lucky_chant"):
        return 0.0
    if ab(att) == "born-to-rule":              # (custom) every hit is a critical hit
        return 1.0
    if att.get("laser_focus"):                 # Laser Focus: the next attack is a critical hit
        att["laser_focus"] = 0
        return 1.0
    if ab(att) == "merciless" and dfn.get("status") in ("psn", "tox"):
        return 1.0
    stage = move.get("crit_rate", 0) + (2 if att["focus_energy"] else 0) + (1 if ab(att) == "super-luck" else 0) \
        + (att.get("dragon_cheer") or 0) \
        + crit_bonus(att)                                    # Dragon Cheer (an ally's, in a raid): +1, +2 for a Dragon
    return CRIT_CHANCES[min(3, stage)]


def contact_protection(att, dfn, move, log, field):
    prot = dfn.get("protected")
    from pokebot.engine.more_items import makes_contact
    if not prot or move["class"] == "status" or not makes_contact(att, move) or ab(att) == "long-reach":
        return
    if prot == "baneful-bunker" and status_block_reason(att, "psn", field, dfn) is None:
        inflict_status(att, "psn", log, dfn)
    elif prot == "burning-bulwark" and status_block_reason(att, "brn", field, dfn) is None:
        inflict_status(att, "brn", log, dfn)
    elif prot == "spiky-shield" and ab(att) != "magic-guard":
        lose_hp(att, max(1, pct_hp(att) // 8), log, f"{att['label']} was hurt by Spiky Shield!")
    elif prot == "obstruct":
        change_stages(dfn, att, [{"stat": "def", "change": -2}], log, field)
    elif prot == "silk-trap":
        change_stages(dfn, att, [{"stat": "spe", "change": -1}], log, field)
    elif prot == "kings-shield":
        change_stages(dfn, att, [{"stat": "atk", "change": -1}], log, field)


def try_protect(att):
    """Consecutive Protect uses succeed with chance 1/3^n."""
    n = att["protect_count"]
    if n > 0 and random.random() > 1 / (3 ** n):
        att["protect_count"] = 0
        return False
    att["protect_count"] += 1
    att["used_protect"] = True
    return True


# A Z-Move ignores Encore, Disable and Taunt (it can come from the encored-away, disabled or status move): Showdown's rules.
Z_IGNORES = ("taunted", "disabled", "encored")


from pokebot.move_flags import FLAG_HEAL, FLAG_SOUND


def move_blocker(p, move):
    reason = _move_blocker(p, move)
    return None if reason in Z_IGNORES and move.get("z_base") else reason


def _move_blocker(p, move):
    slug = move["slug"]
    if p["recharge"]:
        return None
    if p["taunt"] > 0 and move["class"] == "status":
        return "taunted"
    if p["disable_slug"] == slug and p["disable_turns"] > 0:
        return "disabled"
    if p["torment"] and p["last_move"] == slug:
        return "tormented"
    if p["encore_turns"] > 0 and p["last_move"] and p["last_move"] != slug:
        return "encored"
    if slug in ("gigaton-hammer", "blood-moon") and p.get("last_move") == slug:     # not twice in a row
        return "gigaton_hammer"
    if p.get("heal_block") and slug in FLAG_HEAL:          # Heal Block: no healing moves (drains included)
        return "heal_blocked"
    if p.get("throat_chop") and slug in FLAG_SOUND:        # Throat Chop: no sound moves for 2 turns
        return "throat_chopped"
    return None


def forced_move(p):
    """Moves the Pokemon is locked into: charging, rampaging (Outrage) or Encore."""
    if p["charging"]:
        slug = p["charging"]
    elif p.get("rampage"):
        slug = p["rampage"][0]
    elif p.get("bide"):
        slug = "bide"
    elif p["encore_turns"] > 0 and p["last_move"]:
        slug = p["last_move"]
        encored = next((m for m in p["moves"] if m["slug"] == slug), None)
        if encored is not None and pp_left(p, encored) <= 0:
            return STRUGGLE        # Encore shuts every other move: with the encored one out of PP, it Struggles
        return encored
    else:
        return None
    # Charging / rampaging (Outrage) / Bide go on even at 0 PP: those turns are the same use, as in the games.
    return next((m for m in p["moves"] if m["slug"] == slug), None)


def is_locked_in(p):
    """True while the Pokemon is in the middle of a move that takes it over for several turns (the second turn of Fly /
    Dig / Solar Beam..., an Outrage rampage). Like in the games, it can't do anything else then: no switching, no items,
    no Poke Balls."""
    return bool(p.get("charging") or p.get("rampage") or p.get("bide"))


LOCKED_TEXT = "**{0}** is in the middle of its move and can't do anything else!"


def locked_move(p, move):
    """The move `p` really uses this turn: its choice, or the move it is locked into (charging, Outrage, Encore). A Z-Move
    escapes Encore; charging and rampaging still lock it."""
    if move is not None and move.get("z_base") and not p["charging"] and not p.get("rampage"):
        return move
    return forced_move(p) or move


def z_base_moves(p):
    """The moves `p` could turn into a Z-Move this turn: any with PP left, even if Encore, Disable or Taunt block it
    (Torment, Choice lock and Assault Vest still apply). None while it is charging or rampaging."""
    if p["charging"] or p.get("rampage"):
        return []
    ok = [m for m in p["moves"] if pp_left(p, m) > 0 and move_blocker(p, {**m, "z_base": m}) is None]
    if it(p) == "assault-vest":
        ok = [m for m in ok if m["class"] != "status"]
    if it(p) in CHOICE_ITEMS and p.get("choice_lock"):
        ok = [m for m in ok if m["slug"] == p["choice_lock"]]
    return ok


def usable_moves(p):
    forced = forced_move(p)
    if forced:
        return [forced]
    ok = [m for m in p["moves"] if not move_blocker(p, m) and pp_left(p, m) > 0]      # a move with no PP left can't be picked
    if it(p) == "assault-vest":
        ok = [m for m in ok if m["class"] != "status"]
    if it(p) in CHOICE_ITEMS and p.get("choice_lock"):       # Choice Band / Specs / Scarf: locked until it switches out
        ok = [m for m in ok if m["slug"] == p["choice_lock"]]
    return ok or [STRUGGLE]


def cancel_charge(p):
    p["charging"] = None
    p["invulnerable"] = False


def can_act(att, move, log, field):
    """Runs the 'can this Pokemon move?' checks in game order. Returns False if the turn is lost."""
    who, slug, hab, st = att["label"], move["slug"], ab(att), att["status"]
    if att["recharge"]:
        att["recharge"] = False
        log.append(f"{who} must recharge!")
        return False
    if st == "slp":
        if att["status_turns"] > 0:
            att["status_turns"] = max(0, att["status_turns"] - (2 if hab == "early-bird" else 1))
            log.append(f"{who} is fast asleep.")
            return slug in ("sleep-talk", "snore")       # the two moves made for sleeping
        att["status"] = None
        log.append(f"{who} woke up!")
    elif st == "frz":
        if slug in THAW_MOVES or att.get("status_turns", 0) <= 0 or random.random() < 0.25:     # Champions
            att["status"], att["status_turns"] = None, 0
            log.append(f"{who} thawed out!")
        else:
            att["status_turns"] -= 1
            log.append(f"{who} is frozen solid!")
            return False
    if att["flinched"]:
        att["flinched"] = False
        log.append(f"{who} flinched and couldn't move!")
        if hab == "steadfast":
            change_stages(att, att, [{"stat": "spe", "change": 1}], log, field)
        return False
    if hab == "truant":
        if att["truant_skip"]:
            att["truant_skip"] = False
            log.append(f"{who} is loafing around!")
            return False
        att["truant_skip"] = True
    if field.get("gravity") and slug in GRAVITY_BLOCKED:
        log.append(f"{who} can't use {move['name']} because of gravity!")
        return False
    foe = next((m for k, m in (field.get("active") or {}).items() if m is not att), None)
    if foe is not None and foe.get("imprison") and foe["current_hp"] > 0 and not att.get("guild_boss") and any(m["slug"] == slug for m in foe["moves"]):
        log.append(f"{who} can't use its sealed {move['name']}!")
        return False
    if att.get("powder") and move_type_for(att, move, field) == "Fire":
        att["powder"] = False
        log.append(f"When the flame touched the powder on {who}, it exploded!")
        lose_hp(att, max(1, pct_hp(att) // 4), log)
        return False
    reason = move_blocker(att, move)
    if reason:
        text = {"taunted": f"can't use {move['name']} after the taunt!", "disabled": f"{move['name']} is disabled!",
                "tormented": "can't use the same move twice in a row!", "encored": "must repeat its last move!",
                "gigaton_hammer": f"cannot use {move['name']} twice in a row!",
                "heal_blocked": f"can't use {move['name']} because of Heal Block!",
                "throat_chopped": f"can't use {move['name']} because of the Throat Chop!"}[reason]
        log.append(f"{who}'s {text}" if reason == "disabled" else f"{who} {text}")
        return False
    if att["confused"] > 0:
        att["confused"] -= 1
        if att["confused"] == 0:
            log.append(f"{who} snapped out of its confusion!")
        else:
            log.append(f"{who} is confused!")
            if random.random() < 1 / 3:
                dmg = lose_hp(att, confusion_damage(att), log)
                log.append(f"It hurt itself in its confusion! (-{dmg} HP)")
                return False
    if att["infatuated"]:
        log.append(f"{who} is infatuated!")
        if random.random() < 0.5:
            log.append(f"{who} is immobilized by love!")
            return False
    if st == "par" and random.random() < 0.125:            # Champions: 1 in 8 (1 in 4 in the main games)
        log.append(f"{who} is paralyzed! It can't move!")
        return False
    return True
