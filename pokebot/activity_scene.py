"""The Activity's battle screen as data, so the browser draws it (Showdown style) instead of showing the bot's picture.

scene_json() turns any battle view the Activity shows (wild, legendary, gym, world boss, EV Tower, trainer and ranked
battles) into: both Pokemon (name, level, HP, types, status, stat changes, the other chips the picture shows, the
ability when it may be seen, sprites), each side's party balls and timed effects / hazards, the field (weather,
terrain, Trick Room...), the background, the whole battle log split by turns, and the newest turn line by line with
what each line does (who attacks, who is hit, who faints...) and both HP bars after it, so the browser can play the turn
back as an animation.

The browser only animates; every number comes from the battle itself. The rival's exact HP is never sent (a percentage,
as in the picture), and its ability only once it showed itself (rendering.reveal_abilities).
"""

from __future__ import annotations

import re

from pokebot.i18n import tr
from pokebot.items import item_name

# what a log line does (the engine's English text, before it is translated)
ATTACK = re.compile(r" used (?P<move>.+?) for (?P<dmg>\d+) DMG")
USED = re.compile(r" used (?P<move>[^.!]+)")
HP_LOSS = re.compile(r"\(-(\d+) HP\)\s*$")
HP_GAIN = re.compile(r"\(\+(\d+) HP\)\s*$")
FAINT = re.compile(r" fainted!\s*$")
STAT = re.compile(r"'s (?:Atk|Def|SpA|SpD|Spe|Acc|Eva|accuracy|evasiveness|stats?)\b.* (?:rose|fell|won't go)")
SWITCH = re.compile(r"(?:^Go, |^Come back, | sent out | withdrew | was dragged out!)")
STATUS = re.compile(r" (?:was|is) (?:burned|paralyzed|poisoned|badly poisoned|frozen|put to sleep|fast asleep)|"
                    r" fell asleep| became confused")
# a ball thrown at a wild Pokemon (wild_battle.throw_ball)
THROW = re.compile(r" threw an? .+!\s*$")
SHAKES = re.compile(r"^(?:Shake\.\.\. ?)+$")
INSTANT_FREE = re.compile(r"broke free instantly!")
CAUGHT = re.compile(r"^Gotcha! .+ was caught!")
BROKE_FREE = re.compile(r"^Aww! .+ broke free!")


def _hex(color):
    return "#%02x%02x%02x" % tuple(color[:3])


def _sides(view, viewer_id):
    """(me, foe, my party, their party, field as `me` sees it, pvp, the side name the log uses for `me`)."""
    from pokebot.pvp import PvPBattleView, field_for, other_side
    if isinstance(view, PvPBattleView):
        side = view.side_of(viewer_id) or "player"
        other = other_side(side)
        return (view.mon(side), view.mon(other), view.parties[side], view.parties[other], field_for(view.field, side),
                True, side)
    field = view.field
    return view.player, view.opp, view.party, (field.get("parties") or {}).get("opp") or [view.opp], field, False, "player"


def _mon(p, own, lang, pvp):
    from pokebot.rendering import battle_tags
    from pokebot.pvp import plain_text
    from pokebot.activity_api import sprite_url
    pct = max(0.0, min(1.0, p["current_hp"] / max(1, p["max_hp"])))
    tags = [{"text": tr(text, lang), "color": _hex(color)} for text, color in battle_tags(p)]
    if p.get("substitute", 0) > 0 and p["current_hp"] > 0:
        tags.insert(0, {"text": tr("Substitute", lang), "color": "#58606f"})
    shows_ability = own or bool(p.get("ability_revealed"))
    ability = p.get("ability") if shows_ability else None
    if ability and p.get("is_hidden_ability") and p.get("ability") == p.get("original_ability"):
        ability += " (HA)"
    sprite = (p.get("back_sprite") or p.get("front_sprite")) if own else p.get("front_sprite")
    return {
        "name": plain_text(p.get("name") or p.get("label") or "?"), "level": p.get("level"),
        "gender": p.get("gender"), "shiny": bool(p.get("shiny")),
        "types": list(p.get("types") or []), "pct": round(pct * 100, 1),
        "hp": p["current_hp"] if own else None, "max_hp": p["max_hp"] if own else None,
        "status": p.get("status"), "tags": tags, "ability": ability,
        "item": item_name(p["held_item"]) if p.get("held_item") and (own or p.get("item_revealed") == p["held_item"]) else None,
        "sprite": sprite_url(sprite), "fainted": p["current_hp"] <= 0, "hidden": bool(p.get("invulnerable")),
    }


def _balls(party):
    return [("fainted" if m["current_hp"] <= 0 else "status" if m.get("status") else "ok") for m in party]


def _side_chips(side, lang):
    from pokebot.rendering import side_lines
    chips = [tr(t, lang) for t in side_lines(side or {})]
    side = side or {}
    if side.get("stealth-rock"):
        chips.append(tr("Stealth Rock", lang))
    for key, name in (("spikes", "Spikes"), ("toxic-spikes", "Toxic Spikes")):
        if side.get(key):
            chips.append(tr(name, lang) + (f" ×{side[key]}" if side[key] > 1 else ""))
    if side.get("sticky-web"):
        chips.append(tr("Sticky Web", lang))
    return chips


def _actives(battle):
    """Both Pokemon out now, by battle side ("player" / "opp")."""
    if hasattr(battle, "mon") and hasattr(battle, "parties"):          # a trainer battle (pvp.py)
        return {"player": battle.mon("player"), "opp": battle.mon("opp")}
    return {"player": getattr(battle, "player", None), "opp": getattr(battle, "opp", None)}


def _snapshot(battle):
    """How both active Pokemon look right now (copies: the battle goes on changing them)."""
    out = {}
    for side, mon in _actives(battle).items():
        if mon is not None:
            out[side] = {**mon, "stat_stages": dict(mon.get("stat_stages") or {})}
    return out


def record_log(battle):
    """Keeps every turn's log for the Activity's battle log: (the battle's turn number, its log list, both active
    Pokemon as they were before it). Each action gives the view a new log list; the number is the view's own turn
    counter (0 = before the first action)."""
    log = getattr(battle, "log", None)
    turns = battle.__dict__.setdefault("_web_turns", [])
    if log and (not turns or turns[-1][1] is not log):
        turns.append((int(getattr(battle, "turn", len(turns)) or 0), log, battle.__dict__.get("_web_snap")))
    battle._web_snap = _snapshot(battle)


def _text(line, viewer_side, pvp, lang):
    from pokebot.pvp import pov_text
    return tr(pov_text(line, viewer_side) if pvp else line, lang)


def _subject(line, labels):
    """"me" / "foe" when the line starts with one of that side's Pokemon's names (as the log writes them), else None."""
    best, best_len = None, 0
    for who, names_ in labels.items():
        for label in names_:
            if label and line.startswith(label) and len(label) > best_len:
                best, best_len = who, len(label)
    return best


def _switch_side(line, labels):
    """The side a switch line is about: the one whose Pokemon is named in it."""
    for who, names_ in labels.items():
        if any(label and label in line for label in names_):
            return who
    return None


def _parties(view):
    """Every Pokemon of each battle side ("player" / "opp")."""
    if hasattr(view, "parties"):                                        # trainer battles (pvp.py)
        return dict(view.parties)
    field = getattr(view, "field", None) or {}
    return {"player": list(getattr(view, "party", []) or []),
            "opp": list((field.get("parties") or {}).get("opp") or [getattr(view, "opp", None)])}


def _by_label(parties):
    return {m["label"]: (side, m) for side, party in parties.items() for m in party if m and m.get("label")}


def _starting(line, by_label):
    best = None
    for label in by_label:
        if line.startswith(label) and (best is None or len(label) > len(best)):
            best = label
    return best


def _named(line, by_label):
    best = None
    for label in by_label:
        if label in line and (best is None or len(label) > len(best)):
            best = label
    return best


def _pct(amount, mon):
    pct = round(100 * amount / max(1, mon["max_hp"]))
    return max(1, pct) if amount > 0 else 0


def percentify(lines, parties, snap, now=None):
    """The turn's lines with damage and healing as a share of the Pokemon's max HP ("for 45% DMG", "(-12% HP)"), the
    way Showdown shows them, instead of exact numbers. Who was hit is followed through the turn (switches included),
    starting from who was out when it began; a line it can't place keeps its text."""
    by_label = _by_label(parties)
    other = {"player": "opp", "opp": "player"}
    out_now = {side: ((snap or {}).get(side) or {}).get("label") or (now or {}).get(side) for side in ("player", "opp")}
    result = []
    for line in lines:
        if SWITCH.search(line):
            label = _named(line, by_label)
            if label:
                out_now[by_label[label][0]] = label
        hit, loss, gain = ATTACK.search(line), HP_LOSS.search(line), HP_GAIN.search(line)
        starter = _starting(line, by_label)
        if hit and starter:
            target_label = out_now.get(other[by_label[starter][0]])
            if target_label in by_label:
                dmg = int(hit.group("dmg"))
                line = line[:hit.start("dmg")] + f"{_pct(dmg, by_label[target_label][1])}%" + line[hit.end("dmg"):]
        elif (loss or gain) and starter:
            m = loss or gain
            amount = int(m.group(1))
            line = line[:m.start(1)] + f"{_pct(amount, by_label[starter][1])}%" + line[m.end(1):]
        if starter and not SWITCH.search(line) and out_now.get(by_label[starter][0]) is None:
            out_now[by_label[starter][0]] = starter
        result.append(line)
    return result


def animation(lines, me, foe, viewer_side, pvp, lang, before=None, shown=None):
    """The newest turn, line by line: {"steps": [{"text", "actor", "kind", "target", "me", "foe"}], "start": {"me",
    "foe"}} where "me" / "foe" are the HP bars after that line (my exact HP, the rival's percentage) when they can be worked out. They are found backwards from
    the HP each Pokemon has now, undoing the damage and healing the lines report, and stop at a switch (another
    Pokemon)."""
    before = before or {}
    now = {"me": me, "foe": foe}
    labels = {side: [m.get("label") or m.get("name")] + ([before[side].get("label")] if before.get(side) else [])
              for side, m in now.items()}
    steps = []
    shown = shown or lines
    for i, line in enumerate(lines):
        who = _subject(line, labels)
        other = {"me": "foe", "foe": "me"}.get(who)
        step = {"text": _text(shown[i], viewer_side, pvp, lang), "actor": who, "kind": None, "target": None,
                "delta": {"me": 0, "foe": 0}}
        hit = ATTACK.search(line)
        if THROW.search(line):
            step.update(kind="throw", target="foe", actor=None)
        elif SHAKES.match(line.strip()) or INSTANT_FREE.search(line):
            step.update(kind="shake", target="foe", actor=None, shakes=line.count("Shake"))
        elif CAUGHT.match(line):
            step.update(kind="caught", target="foe", actor=None)
        elif BROKE_FREE.match(line):
            step.update(kind="free", target="foe", actor=None)
        elif SWITCH.search(line):
            step.update(kind="switch", target=_switch_side(line, labels))
        elif hit and who:
            step.update(kind="attack", target=other)
            step["delta"][other] -= int(hit.group("dmg"))
        elif FAINT.search(line) and who:
            step.update(kind="faint", target=who)
        elif HP_LOSS.search(line) and who:
            step.update(kind="hurt", target=who)
            step["delta"][who] -= int(HP_LOSS.search(line).group(1))
        elif HP_GAIN.search(line) and who:
            step.update(kind="heal", target=who)
            step["delta"][who] += int(HP_GAIN.search(line).group(1))
        elif STAT.search(line) and who:
            step.update(kind="stat", target=who)
        elif STATUS.search(line) and who:
            step.update(kind="status", target=who)
        elif USED.search(line) and who:
            step["kind"] = "move"
        steps.append(step)
    # HP after each line. The Pokemon out now: backwards from its HP now, undoing what the lines report, back to the
    # line it came in on. Before that, the one that was out when the turn began: forwards from its HP then.
    start = {}
    for side, mon in now.items():
        was = before.get(side)
        swapped = was is not None and was.get("label") != mon.get("label")
        scale = (lambda v, m: v) if side == "me" else (lambda v, m: round(100 * v / max(1, m["max_hp"]), 1))
        hp, alive, came_in = mon["current_hp"], True, None
        for k in range(len(steps) - 1, -1, -1):
            step = steps[k]
            step[side] = scale(max(0, min(mon["max_hp"], hp)), mon) if alive else None
            if alive and step["kind"] == "switch" and step["target"] == side:
                alive, came_in = False, k             # it came in on this line
            elif alive:
                hp -= step["delta"][side]
        start[side] = scale(max(0, min(mon["max_hp"], hp)), mon) if alive else None
        if swapped and came_in is not None:            # the earlier Pokemon, forwards until it left
            hp = was["current_hp"]
            start[side] = scale(max(0, min(was["max_hp"], hp)), was)
            for step in steps[:came_in]:
                hp += step["delta"][side]
                step[side] = scale(max(0, min(was["max_hp"], hp)), was)
    for step in steps:
        del step["delta"]
    return {"steps": steps, "start": start}


def scene_json(msg, viewer_id, lang):
    """The battle on `msg` as the Activity draws it, or None (no battle there, or its team preview)."""
    view = getattr(msg, "battle", None)
    if view is None or getattr(view, "field", None) is None or getattr(view, "preview", False):
        return None
    from pokebot.engine.core import wx
    from pokebot.rendering import field_lines, reveal_abilities
    me, foe, my_party, their_party, field, pvp, viewer_side = _sides(view, viewer_id)
    if me is None or foe is None:
        return None
    record_log(view)
    seen = [line for _n, lines, _snap in view.__dict__.get("_web_turns", []) for line in lines]
    reveal_abilities([foe], seen + list(getattr(view, "log", None) or []))
    parties = _parties(view)
    now = {side: (mon or {}).get("label") for side, mon in _actives(view).items()}
    turns = view.__dict__.get("_web_turns", [])
    exp = None
    if not pvp and hasattr(view, "player"):
        try:
            from pokebot.engine.ai import exp_progress
            exp = exp_progress(me)
        except Exception:
            exp = None
    sides = field.get("sides") or {}
    return {
        "me": {**_mon(me, True, lang, pvp), "balls": _balls(my_party), "chips": _side_chips(sides.get("player"), lang),
               "exp": None if exp is None else round(exp * 100, 1)},
        "foe": {**_mon(foe, False, lang, pvp), "balls": _balls(their_party), "chips": _side_chips(sides.get("opp"), lang)},
        "field": [tr(t, lang) for t in field_lines(field)],
        "weather": wx(field), "terrain": field.get("terrain"),
        "background": f"/api/play/bg/{int(getattr(view, 'theme', 0) or 0)}.png",
        "log": [{"turn": n, "lines": [_text(line, viewer_side, pvp, lang) for line in percentify(lines, parties, snap, now)]}
                for n, lines, snap in turns],
        "turn": len(turns),
        "anim": _anim(turns[-1], me, foe, viewer_side, pvp, lang, parties, now) if turns else None,
        "over": bool(getattr(view, "over", False)),
    }


def _anim(entry, me, foe, viewer_side, pvp, lang, parties, now=None):
    """The newest turn's playback, plus how each side looked when it began if another Pokemon was out then."""
    from pokebot.pvp import other_side
    _turn, lines, snap = entry
    snap = snap or {}
    before = {"me": snap.get(viewer_side), "foe": snap.get(other_side(viewer_side))}
    out = animation(lines, me, foe, viewer_side, pvp, lang, before, shown=percentify(lines, parties, snap, now))
    out["before"] = {}
    for side, mon, own in (("me", me, True), ("foe", foe, False)):
        was = before.get(side)
        if was is not None and was.get("label") != mon.get("label") \
                and any(st["kind"] == "switch" and st["target"] == side for st in out["steps"]):
            out["before"][side] = _mon(was, own, lang, pvp)
    return out


_BG_CACHE = {}


def background_png(idx):
    """The arena background as PNG (the same one the battle picture uses), cached."""
    from io import BytesIO
    from pokebot.rendering import ARENA_THEMES, get_background
    if not 0 <= idx < len(ARENA_THEMES):
        return None
    if idx not in _BG_CACHE:
        buf = BytesIO()
        get_background(idx).save(buf, format="PNG", optimize=True)
        _BG_CACHE[idx] = buf.getvalue()
    return _BG_CACHE[idx]
