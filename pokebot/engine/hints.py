"""What the move buttons tell the player before they pick (the Activity): the move's real type and how well it does
against the foe on the field, as far as the player can know it. Its type chart: the same special cases as calc_damage
(Scrappy, Foresight, Freeze-Dry, Flying Press, Ring Target, Delta Stream, Stellar). An ability that blocks the move
(Levitate, Flash Fire, Volt Absorb, Soundproof...) only counts once the foe's ability was revealed in this battle, and an
Air Balloon once it was seen. Nothing here changes the battle.
"""

from __future__ import annotations

from pokebot.engine.core import ab, avoids_move, it, move_type_for
from pokebot.engine.stats import TYPE_CHART, get_type_multiplier


def move_hint(att, dfn, move, field):
    """{"type": the move's type now, "mult": x0 / x0.25 ... x4 or None (status), "immune": the blocking ability or item
    (by name) or None}."""
    field = field or {}
    mtype = move_type_for(att, move, field)
    out = {"type": mtype, "mult": None, "immune": None}
    if dfn is None or dfn.get("current_hp", 0) <= 0:
        return out
    look = dfn.get("illusion") or {}
    shown = {**dfn, "types": look.get("types") or dfn.get("types")}
    known_ability = bool(dfn.get("ability_revealed")) and not look
    known_item = dfn.get("held_item") and dfn.get("item_revealed") == dfn.get("held_item")
    probe = shown if known_ability else {**shown, "ability": None}
    if not known_item and it(probe) == "air-balloon":
        probe = {**probe, "held_item": None}
    reason = avoids_move(att, probe, move, field)
    if reason:
        out["immune"] = "Air Balloon" if reason == "air-balloon" else (dfn.get("ability") or reason)
        out["mult"] = 0 if move.get("class") != "status" else None
        return out
    if move.get("class") == "status":
        return out
    slug, a_hab = move.get("slug", ""), ab(att)
    d_types = list(shown["types"] or [])
    ignore = it(probe) == "ring-target" or (mtype == "Ground" and it(probe) == "iron-ball")
    if a_hab in ("scrappy", "minds-eye") and mtype in ("Normal", "Fighting"):
        d_types = [t for t in d_types if t != "Ghost"] or ["Normal"]
    if dfn.get("identified") and mtype in ("Normal", "Fighting"):
        d_types = [t for t in d_types if t != "Ghost"] or ["Normal"]
    if dfn.get("miracle_eye") and mtype == "Psychic":
        d_types = [t for t in d_types if t != "Dark"] or ["Normal"]
    mult = get_type_multiplier(mtype, d_types, ignore_immunity=ignore)
    if mtype == "Stellar":
        mult = 2.0 if dfn.get("terastallized") else 1.0
    if slug == "freeze-dry" and "Water" in d_types:
        mult *= 4
    if slug == "flying-press":
        mult *= get_type_multiplier("Flying", d_types)
    if field.get("primal") == "wind" and "Flying" in d_types and TYPE_CHART.get(mtype, {}).get("Flying", 1.0) > 1:
        mult /= TYPE_CHART[mtype]["Flying"]
    if field.get("primal") == "royal" and "Water" in d_types and TYPE_CHART.get(mtype, {}).get("Water", 1.0) > 1:
        mult /= TYPE_CHART[mtype]["Water"]
    if mult == 0:
        out["immune"] = "type"
    out["mult"] = mult
    return out
