"""The Activity's battle screen as data, so the browser draws it (Showdown style) instead of showing the bot's picture.

scene_json() turns any battle view the Activity shows (wild, legendary, gym, world boss, trainer and ranked
battles) into: both Pokemon (name, level, HP, types, status, stat changes, the other chips the picture shows, the
ability when it may be seen, sprites), each side's party balls and timed effects / hazards, the field (weather,
terrain, Trick Room...), the background, the whole battle log split by turns, and the newest turn line by line with
what each line does (who attacks, who is hit, who faints...) and both HP bars after it, so the browser can play the turn
back as an animation.

The browser only animates; every number comes from the battle itself. The rival's exact HP is never sent (a percentage,
as in the picture), and its ability only once it showed itself (rendering.reveal_abilities).
"""

from __future__ import annotations

import math
import re

from pokebot.i18n import tr
from pokebot.items import item_name

# what a log line does (the engine's English text, before it is translated)
ATTACK = re.compile(r" used (?P<move>.+?) for (?P<dmg>\d+) DMG")
USED = re.compile(r" used (?![i]ts )(?P<move>[^.!]+)")       # never "X used its Mirror Herb ...": an item, not a move
HIT_COUNT = re.compile(r"Hit (\d+) times?!$")
HP_LOSS = re.compile(r"\(-(\d+) HP\)\s*$")
HP_GAIN = re.compile(r"\(\+(\d+) HP\)\s*$")
FAINT = re.compile(r" fainted!(?:\s|$)")         # also "Torracat fainted! You earned 290 PokeCoins."
STAT = re.compile(r"'s (?:Atk|Def|SpA|SpD|Spe|Acc|Eva|accuracy|evasiveness|stats?)\b.* (?:rose|fell|won't go)")
SWITCH = re.compile(r"(?:^Go, |^Come back, | sent out | withdrew | was dragged out!)")
STATUS = re.compile(r" (?:was|is) (?:burned|paralyzed|poisoned|badly poisoned|frozen|put to sleep|fast asleep)|"
                    r" fell asleep| became confused")
# which status a STATUS line gives (None: not a major status, e.g. confusion) and the lines that cure one
STATUS_CODES = (("badly poisoned", "tox"), ("burned", "brn"), ("paralyzed", "par"), ("poisoned", "psn"),
                ("frozen", "frz"), ("asleep", "slp"), ("put to sleep", "slp"))
# Quark Drive / Protosynthesis: the HUD's box for the boosted stat shows from the line that names it (and goes with
# "The effects of X's Quark Drive wore off!")
PARADOX = re.compile(r"'s (?:Quark Drive|Protosynthesis|quark-drive|protosynthesis) boosted its (Atk|Def|SpA|SpD|Spe)!")
PARADOX_OFF = re.compile(r"^The effects of .+'s (?:Quark Drive|Protosynthesis|quark-drive|protosynthesis) wore off!")
PARADOX_STATS = {"Atk": "atk", "Def": "def", "SpA": "spa", "SpD": "spd", "Spe": "spe"}
# lines that set stat stages outright instead of raising / lowering them by an amount: the HUD's tags take the values
# the battle ends the turn with (less any later change), on that line. "who": the Pokemon the line starts with,
# "both": both sides.
STAGE_SETS = ((re.compile(r" copied .+'s stat changes!"), "who"), (re.compile(r"'s stat changes were all reversed!"), "who"),
              (re.compile(r"'s stat changes were removed!"), "who"),
              (re.compile(r"^All stat changes were eliminated!"), "both"),
              (re.compile(r" stole the target's boosted stats!"), "both"),
              (re.compile(r"'s White Herb restored its lowered stats!"), "who"),
              (re.compile(r" returned its decreased stats to normal"), "who"),
              (re.compile(r" maximised its Attack!|'s Anger Point maxed its Attack!"), "who"),
              (re.compile(r" transformed into "), "who"), (re.compile(r" switched .+ with "), "both"))
CURED = re.compile(r" woke up!$| thawed out!$| was cured!$|'s Lum Berry cured the status!$|(?<!Mental Herb) cured it!$"
                   r"|'s Hydration cured its status!$| shed its skin and cured its status!$|'s status returned to normal!$|'s burn was healed\.$| was cured of paralysis\.$")
# one stat change line: "Omastar's Atk sharply rose!" (engine/core.change_stages)
STAT_LINE = re.compile(r"^(?P<who>.+)'s (?P<stat>Atk|Def|SpA|SpD|Spe|Acc|Eva) (?P<deg>sharply |drastically )?"
                       r"(?P<dir>rose|fell)!$")
# a ball thrown at a wild Pokemon (wild_battle.throw_ball)
THROW = re.compile(r" threw an? (?P<ball>.+)!\s*$")
SHAKES = re.compile(r"^(?:Shake\.\.\. ?)+$")
INSTANT_FREE = re.compile(r"broke free instantly!")
CAUGHT = re.compile(r"^Gotcha! .+ was caught!")
CRITICAL = re.compile(r"^A critical capture!$")
BROKE_FREE = re.compile(r"^Aww! .+ broke free!")
# a move that doesn't land: missed (the target dodges), failed, didn't affect, or Protect stopped it
MISSED = re.compile(r"'s .+ missed(?: on hit #\d+)?!$")
PROTECTED = re.compile(r" protected itself from .+!$")
NO_EFFECT = re.compile(r"(?:But it failed!|doesn't affect |can't affect |fizzled out)")
# Mega Evolution / Primal Reversion / Ultra Burst (engine/core._apply_mega_form): the sprite changes on this line
FORM = re.compile(r" (?:Mega Evolved into|reverted to) (?P<new>.+)!$| regained its true power through Ultra Burst!$"
                  r"| transformed into .+!$"              # Transform / Imposter: redrawn as the copy
                  # the forms an ability or a move switches (engine change_form): drawn on that line, not before
                  r"| switched to (?:Hangry|Full Belly) Mode!$| changed to (?:Zen Mode|Noice Face|Blade Forme|Shield Forme)!$"
                  r"| returned to Standard Mode!$| formed a school!$| stopped schooling!$|'s shields were shattered!$"
                  r"|'s disguise was busted!$|'s Forecast changed its form!$| gulped up .+!$"
                  r"| underwent a heroic transformation!$| became Ash-Greninja!$")
# Terastallization (engine/core.terastallize): the HUD shows the Tera type from this line on, not from the turn's end
TERA = re.compile(r" terastallized into the (?P<type>.+) type!$")


STAT_KEYS_BY_LABEL = {"Atk": "atk", "Def": "def", "SpA": "spa", "SpD": "spd", "Spe": "spe", "Acc": "acc", "Eva": "eva"}
STAT_SENTENCE = re.compile(r"'s (?P<stats>(?:Atk|Def|SpA|SpD|Spe|Acc|Eva)(?:(?:, | and )(?:Atk|Def|SpA|SpD|Spe|Acc|Eva))*) "
                           r"(?P<deg>sharply |drastically )?(?P<dir>rose|fell)!")


def stat_deltas(line):
    """{stat key: stages} a (grouped) stat line reports: "X's Atk, SpA and Spe sharply rose!" -> +2 each."""
    out = {}
    for m in STAT_SENTENCE.finditer(line or ""):
        n = {"": 1, "sharply ": 2, "drastically ": 3}[m["deg"] or ""] * (1 if m["dir"] == "rose" else -1)
        for label in re.split(r", | and ", m["stats"]):
            out[STAT_KEYS_BY_LABEL[label]] = out.get(STAT_KEYS_BY_LABEL[label], 0) + n
    return out


def group_stat_lines(lines):
    """Consecutive stat changes of one Pokemon in one direction become one line, so they play as one block: Calm Mind
    "Gardevoir's SpA and SpD rose!"; Shell Smash its rises first ("Atk, SpA and Spe sharply rose!"), then its drops
    ("Def and SpD fell!"). Rises / drops by different amounts stay as their own sentences, in one block."""
    out, group = [], []

    def flush():
        if not group:
            return
        if len(group) == 1:
            out.append(group[0].string)
        elif len({m["deg"] for m in group}) == 1:
            stats = [m["stat"] for m in group]
            names = stats[0] if len(stats) == 1 else ", ".join(stats[:-1]) + " and " + stats[-1]
            out.append(f"{group[0]['who']}'s {names} {group[0]['deg'] or ''}{group[0]['dir']}!")
        else:
            out.append(" ".join(m.string for m in group))
        group.clear()

    for line in lines:
        m = STAT_LINE.match(line or "")
        if m and group and (m["who"], m["dir"]) == (group[0]["who"], group[0]["dir"]):
            group.append(m)
            continue
        flush()
        if m:
            group.append(m)
        else:
            out.append(line)
    flush()
    return out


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


def _tags(p, lang, stages=None):
    """The HUD's tags for `p` (Tera, status, stat changes, other effects); `stages`: other stat stages to show."""
    from pokebot.rendering import battle_tags
    shown = {**p, "stat_stages": stages} if stages is not None else p
    return [{"text": tr(text, lang), "color": _hex(color)} for text, color in battle_tags(shown)]


def ball_sprite(ball):
    """A ball's picture (PokeAPI's item sprite), from its slug or name: "Great Ball" -> .../items/great-ball.png."""
    from pokebot.activity_api import SPRITE_PREFIX, sprite_url
    from pokebot.api import normalize_name
    slug = normalize_name(ball or "poke-ball").replace("pokeball", "poke-ball") or "poke-ball"
    return sprite_url(f"{SPRITE_PREFIX}master/sprites/items/{slug}.png")


def _cries(p):
    """Showdown's cry of this Pokemon (its form's: Mega Charizard X, Dusk Mane...) and of its species, as a fallback."""
    try:
        from pokebot.activity_api import showdown_id
        import re as _re
        species = p.get("species") or ""
        form = ((p.get("forms") or {}).get(p.get("form") or "base") or {}).get("name") or species
        base = _re.sub(r"[^a-z0-9]", "", species.lower())
        return {"cry": f"/api/cry/{showdown_id(species, form)}.mp3", "cry_base": f"/api/cry/{base}.mp3"} if base else {}
    except Exception:
        return {}


def skin_sprite(skin, back=False):
    """A battle pass skin's picture (pokebot/activity/skins), served with the Activity's own files."""
    return f"/static/skins/{skin}-{'back' if back else 'front'}.png"


def _mon(p, own, lang, pvp):
    from pokebot.pvp import plain_text
    from pokebot.activity_api import sprite_url
    pct = max(0.0, min(1.0, p["current_hp"] / max(1, p["max_hp"])))
    tags = _tags(p, lang)
    from pokebot.engine.hints import known_ability_of, possible_abilities
    ability = p.get("ability") if own else known_ability_of(p)       # revealed, or the only one its species has
    maybe = None if own or ability else possible_abilities(p)       # not yet: what it could be
    if ability and p.get("is_hidden_ability") and p.get("ability") == p.get("original_ability"):
        ability += " (HA)"
    sprite = (p.get("back_sprite") or p.get("front_sprite")) if own else p.get("front_sprite")
    from pokebot.movedata import max_pp, pp_left
    known = [] if own else [{"name": tr(m["name"], lang), "pp": pp_left(p, m), "max": max_pp(m)}
                            for slug in p.get("revealed") or [] for m in p.get("moves") or [] if m["slug"] == slug]
    look = p.get("illusion") if not own else None       # Illusion: the rival sees the disguise
    skin = p.get("skin") if not look and not p.get("transform_backup") else None
    if look:
        p = {**p, **{k: v for k, v in look.items() if v is not None}, "label": p.get("label")}
        sprite = p.get("front_sprite")
        tags = _tags(p, lang)
    return {
        "name": plain_text(p.get("name") or p.get("label") or "?"), "level": p.get("level"),
        "gender": p.get("gender"), "shiny": bool(p.get("shiny")),
        # a Terastallized one shows only its "Tera <type>" tag (its original types no longer count)
        "types": [] if p.get("terastallized") else list(p.get("types") or []), "pct": round(pct * 100, 1),
        "hp": p["current_hp"] if own else None, "max_hp": p["max_hp"] if own else None,
        "status": p.get("status"), "tags": tags, "ability": ability, "abilities": maybe,
        "item": item_name(p["held_item"]) if p.get("held_item") and (own or p.get("item_revealed") == p["held_item"]) else None,
        "sprite": skin_sprite(skin, own) if skin else sprite_url(sprite),
        "low": bool(skin),                               # a 96 px picture with room under the feet (like Gen 5's)
        "aura": None if look else p.get("aura"),          # battle pass particles around it
        "fainted": p["current_hp"] <= 0, "hidden": bool(p.get("invulnerable")),
        "sub": p.get("substitute", 0) > 0 and p["current_hp"] > 0,              # the Substitute doll stands in
        "ball": ball_sprite(p.get("ball") or "poke-ball"),                      # the ball it comes out of
        **_cries(p),                                                            # its cry (and its species' one, if missing)
        "known": known,                                  # the rival's moves seen so far, with the PP they have left
    }


def _team(party, active, own, seen, lang, preview=False, field=None):
    """A side's Pokemon as small icons (Showdown's team bar): sprite, HP, status. The rival's stay a closed ball until
    they have been on the field (`seen`: labels), unless the battle had a team preview (ranked, PvP, gyms, the Elite Four,
    world bosses: views with TEAM_PREVIEW), where both teams
    were already shown; an Illusion keeps its disguise."""
    from pokebot.activity_api import sprite_url
    from pokebot.pvp import plain_text
    from pokebot.rendering import STATUS_COLORS, STATUS_LABELS
    out = []
    for i, m in enumerate(party or []):
        if not m:
            continue
        if not own and not preview and m is not active and m.get("label") not in seen:
            out.append({"hidden": True})
            continue
        look = (m.get("illusion") or {}) if not own else {}
        shown = {**m, **{k: v for k, v in look.items() if v is not None}}
        st = m.get("status") if m.get("current_hp", 0) > 0 else None
        skin = m.get("skin") if not look and not m.get("transform_backup") else None
        out.append({"name": plain_text(shown.get("name") or shown.get("label") or "?"),
                    "sprite": skin_sprite(skin) if skin else sprite_url(shown.get("front_sprite")),
                    "pct": round(100 * max(0, m.get("current_hp", 0)) / max(1, m.get("max_hp", 1)), 1),
                    "status": STATUS_LABELS.get(st, st.upper()) if st else None,
                    "status_color": _hex(STATUS_COLORS[st]) if st in STATUS_COLORS else None,
                    "fainted": m.get("current_hp", 0) <= 0, "active": m is active, "i": i,
                    "tip": None if look else _tip(m, own, lang, field if m is active else None)})
    return out


SPEED_STAT = "speed"


def _tera_shown(m):
    from pokebot.engine.core import tera_shown
    return tera_shown(m)


def _tip(m, own, lang, field=None):
    """What hovering / tapping a team icon shows (Showdown's tooltip): level, types, HP, status, ability (yours, or the
    rival's revealed / possible ones), item, moves with PP (the rival's seen ones), stats (yours; the rival's Speed as a
    range at its level), stat changes and the next poison / burn tick. Never more than the player could know."""
    from pokebot.engine.hints import known_ability_of, possible_abilities
    from pokebot.movedata import max_pp, pp_left
    from pokebot.engine.core import ab
    alive = m.get("current_hp", 0) > 0
    out = {"level": m.get("level"), "types": list(m.get("types") or []),
           "tera": m.get("tera_type") if m.get("terastallized") else None,
           "tera_type": m.get("tera_type") if own and not m.get("terastallized") and _tera_shown(m) else None,     # yours: what it would become
           "hp": [m.get("current_hp", 0), m.get("max_hp", 1)] if own else None,
           "status": m.get("status") if alive else None}
    if own:
        a = m.get("ability")
        out["ability"] = (tr(a, lang) if a else None, bool(m.get("is_hidden_ability")))
        out["abilities"] = None
        out["item"] = item_name(m["held_item"]) if m.get("held_item") else "-"
        moves = m.get("moves") or []
        out["stats"] = {k: m.get(k) for k in ("attack", "defense", "special-attack", "special-defense", "speed")}
        if field is not None and alive:                    # on the field: what they are right now (stages, ability...)
            try:
                from pokebot.engine.damage import shown_stats
                now = shown_stats(m, field)
                out["now"] = {k: v for k, v in now.items() if v != out["stats"].get(k)} or None
            except Exception:                              # noqa: BLE001 (the plain stats still show)
                out["now"] = None
    else:
        a = known_ability_of(m)
        out["ability"] = (tr(a, lang), False) if a else None
        out["abilities"] = None if a else [tr(x, lang) for x in (possible_abilities(m) or [])]
        held = m.get("held_item")
        out["item"] = item_name(held) if held and m.get("item_revealed") == held else None
        moves = [mv for slug in m.get("revealed") or [] for mv in m.get("moves") or [] if mv["slug"] == slug]
        base = (m.get("base_stats") or {}).get(SPEED_STAT)
        lv = m.get("level") or 1
        if base:
            lo = math.floor((math.floor(2 * base * lv / 100) + 5) * 0.9)
            hi = math.floor((math.floor((2 * base + 31 + 63) * lv / 100) + 5) * 1.1)
            out["speed"] = [lo, hi]
    out["moves"] = [[tr(mv["name"], lang), pp_left(m, mv), max_pp(mv)] for mv in moves]
    out["boosts"] = {k: v for k, v in (m.get("stat_stages") or {}).items() if v}
    tick = None                                            # the next end-of-turn poison / burn change, % of max HP
    st, hab = m.get("status"), ab(m)
    if alive and hab != "magic-guard":
        if st in ("psn", "tox") and hab == "poison-heal":
            tick = 100 / 8
        elif st == "psn":
            tick = -100 / 8
        elif st == "tox":
            tick = -100 * max(1, m.get("tox_count") or 1) / 16
        elif st == "brn":
            tick = -100 / (32 if hab == "heatproof" else 16)
    if tick is not None:
        out["tick"] = round(tick, 1)
    return out


def _balls(party):
    return [("fainted" if m["current_hp"] <= 0 else "status" if m.get("status") else "ok") for m in party]


DRAWN_SCREENS = ("reflect", "light-screen", "aurora-veil")


def _side_chips(side, lang):
    """A side's timed effects as text (Tailwind (2), Safeguard (4)...). Hazards, screens and Substitute aren't here:
    the scene draws them (field_fx)."""
    from pokebot.rendering import side_lines
    return [tr(t, lang) for t in side_lines(side or {})]      # (screens too: drawn, but their turns left only show here)


def field_fx(side):
    """What the scene draws on one side of the field: Stealth Rock, Spikes / Toxic Spikes layers, Sticky Web, and the
    screens up (Reflect, Light Screen, Aurora Veil)."""
    side = side or {}
    return {"rocks": bool(side.get("stealth-rock")), "spikes": int(side.get("spikes") or 0),
            "toxic": int(side.get("toxic-spikes") or 0), "web": bool(side.get("sticky-web")),
            "screens": [k for k in DRAWN_SCREENS if side.get(k)]}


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
    sides = (getattr(battle, "field", None) or {}).get("sides") or {}
    out["_fx"] = {key: field_fx(sides.get(key)) for key in ("player", "opp")}     # hazards / screens then
    from pokebot.engine.core import wx
    from pokebot.rendering import field_items, side_lines
    field = getattr(battle, "field", None) or {}
    out["_wx"] = wx(field)                                                          # and the weather then,
    try:                                    # (never in the way of the battle: without them, the old way)
        out["_terrain"] = field.get("terrain")                                      # the terrain,
        out["_field"] = field_items(field)                                          # the field's chips,
        out["_chips"] = {key: side_lines(sides.get(key) or {}) for key in ("player", "opp")}   # each side's,
        out["_balls"] = {key: _balls([m for m in party if m])                       # and the party balls
                         for key, party in _parties(battle).items()}
    except Exception:
        for key in ("_terrain", "_field", "_chips", "_balls"):
            out.pop(key, None)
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
    return opposing(tr(pov_text(line, viewer_side) if pvp else line, lang), lang)


# A name the engine tags "X (rival)" (up to three capitalized words: "Mega Garchomp", "Tapu Koko", "Mr. Mime").
_RIVAL_RE = re.compile(r"((?:[A-ZÁÉÍÓÚÑ][\w.'’:-]*(?<!'s) ){0,2}[A-ZÁÉÍÓÚÑ][\w.'’:-]*) \(rival\)")


def opposing(text, lang):
    """The log as Showdown says it: "Pikachu (rival) used Thunderbolt!" -> "The opposing Pikachu used Thunderbolt!"
    ("¡El Pikachu rival usó Rayo!"). Only the words shown change: labels inside the engine keep "(rival)"."""
    if "(rival)" not in text:
        return text

    def one(m):
        before = text[:m.start()]
        if before.endswith(("sent out ", "withdrew ", "'s ", "sacó a ", "envió a ", "retiró a ")):    # whose it is is already said
            return m.group(1)
        lead = before.rstrip(" *_>")
        start = not lead or lead.endswith(("\n", "!", ".", "?", "¡", "¿", ":", "•", "-"))
        if lang == "es":
            return f"{'El' if start else 'el'} {m.group(1)} rival"
        return f"{'The' if start else 'the'} opposing {m.group(1)}"
    out = _RIVAL_RE.sub(one, text)
    if lang == "es":
        out = re.sub(r"\b([Aa]) el ", r"\1l ", out)
        out = re.sub(r"\b([Dd])e el ", r"\1el ", out)
    return out


def _cut(line, label, start):
    """True when `label` at `start` is only the front of a longer rival name: "Groudon" in "Groudon (rival)" is never your
    own Groudon, even when the rival's is now known by another name (Primal Groudon (rival))."""
    return not label.endswith(")") and line.startswith(" (rival)", start + len(label))


def _finds(line, label):
    i = line.find(label)
    while i != -1:
        yield i
        i = line.find(label, i + 1)


def _subject(line, labels):
    """"me" / "foe" when the line starts with one of that side's Pokemon's names (as the log writes them), else None."""
    best, best_len = None, 0
    for who, names_ in labels.items():
        for label in names_:
            if label and line.startswith(label) and len(label) > best_len and not _cut(line, label, 0):
                best, best_len = who, len(label)
    return best


def _switch_side(line, labels):
    """The side a line is about when the Pokemon isn't its first word ("Go, Gengar!", "Pointed stones dug into Gengar!",
    "It doesn't affect Gengar..."): the side whose Pokemon is named in it. A name inside a longer one doesn't count: in a
    mirror match "Pikachu" is inside "Pikachu (rival)", and a line about the rival's must not move your bar."""
    spans = []
    for who, names_ in labels.items():
        for label in names_:
            if not label:
                continue
            start = line.find(label)
            while start != -1:
                if not _cut(line, label, start):
                    spans.append((start, start + len(label), who))
                start = line.find(label, start + 1)
    kept = [s_ for s_ in spans if not any(o[0] <= s_[0] and s_[1] <= o[1] and (o[1] - o[0]) > (s_[1] - s_[0])
                                          for o in spans)]
    return min(kept)[2] if kept else None


def _parties(view):
    """Every Pokemon of each battle side ("player" / "opp")."""
    if hasattr(view, "parties"):                                        # trainer battles (pvp.py)
        return dict(view.parties)
    field = getattr(view, "field", None) or {}
    return {"player": list(getattr(view, "party", []) or []),
            "opp": list((field.get("parties") or {}).get("opp") or [getattr(view, "opp", None)])}


def _by_label(parties):
    """label -> (side, Pokemon), also under the name it had before a Mega Evolution / Primal Reversion this battle (the
    turn's lines before the change call it that: "... sent out Kyogre!", then "Kyogre reverted to Primal Kyogre!")."""
    out = {m["label"]: (side, m) for side, party in parties.items() for m in party if m and m.get("label")}
    for side, party in parties.items():
        for m in party:
            if m and m.get("base_label"):
                out.setdefault(m["base_label"], (side, m))
    return out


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
    multi = None                  # a multi-hit move's hits so far: [attacker, move, target, damage]
    for line in lines:
        count = HIT_COUNT.match(line)
        if count and multi and int(count.group(1)) > 1 and multi[2] in by_label:
            line = f"{line} ({_pct(multi[3], by_label[multi[2]][1])}% DMG in total)"
        if count:
            multi = None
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
                key = (starter, hit.group("move"), target_label)
                multi = [*key, (multi[3] if multi and tuple(multi[:3]) == key else 0) + dmg]
                line = line[:hit.start("dmg")] + f"{_pct(dmg, by_label[target_label][1])}%" + line[hit.end("dmg"):]
        elif (loss or gain) and starter:
            m = loss or gain
            amount = int(m.group(1))
            line = line[:m.start(1)] + f"{_pct(amount, by_label[starter][1])}%" + line[m.end(1):]
        if starter and not SWITCH.search(line) and out_now.get(by_label[starter][0]) is None:
            out_now[by_label[starter][0]] = starter
        result.append(line)
    return result


ENTRY = re.compile(r"(?:^Go, | sent out | was dragged out!)")


def _entering(line, side_labels):
    """The label of the Pokemon a switch line brings in ("Go, Gengar!", "... sent out Gengar!", "Gengar was dragged
    out!"), or None for a line about one leaving ("Come back, ...")."""
    if not ENTRY.search(line):
        return None
    best = None
    for label in side_labels:
        if label and label in line and (best is None or len(label) > len(best)) \
                and not all(_cut(line, label, i) for i in _finds(line, label)):
            best = label
    return best


FX_WORDS = ("Stealth Rock", "Spikes", "Sticky Web", "Reflect", "Light Screen", "Aurora Veil", "hazards",
            "battle effects", "wore off on", "Tidying up", "Pointed stones float", "scattered around",
            "shattered the barriers", "took effect on", "removed all screens")      # (Tailwind / Safeguard / Mist: their chips)


def fx_target(line, actor, labels):
    """Which side(s) of the field a line changes the hazards / screens of: "me", "foe", "both" or None."""
    if not any(w in line for w in FX_WORDS) or HP_LOSS.search(line):
        return None
    if re.search(r" used [^.!]+!$", line.strip()):       # "Gengar used Reflect!": the next line ("Reflect took effect
        return None                                       # on ...", "But it failed!") says what it did
    if ("foe's side" in line or "around the foe" in line or "shattered the barriers" in line) and actor:
        return {"me": "foe", "foe": "me"}[actor]          # set (or broken) by `actor` on its opponent's side
    if "took effect on" in line:
        return _switch_side(line, labels) or "both"
    if "binding effects" in line and actor:                # Rapid Spin / Mortal Spin: its own side
        return actor
    return "both"


def _ability_shown(line, by_label):
    """{"side", "who", "name"} when the line shows a Pokemon's ability at work ("Gyarados's Intimidate cuts...",
    "Gardevoir traced Gengar's Cursed Body!"), else None."""
    from pokebot.pvp import plain_text
    for side, labs in by_label.items():
        for label, mon in labs.items():
            ability = mon.get("ability")
            if ability and (f"{label}'s {ability}" in line or line.startswith(f"{label} traced ")):
                return {"side": side, "who": plain_text(mon.get("name") or label), "name": ability}
    return None


SUB_ON = re.compile(r"(?:put up a substitute|is protected by the decoy)")
SUB_OFF = re.compile(r"'s substitute faded!")


def weather_change(line):
    """The weather a log line starts ("Drizzle made it rain!", "Rain began! (...)"), "" for one that ends it, or None
    for a line that does neither."""
    from pokebot.gamedata import WEATHER_END, WEATHER_NAMES
    text = line.strip()
    began = re.match(r"(.+?) began! \(", text)
    if began:
        for key, name in WEATHER_NAMES.items():
            if name == began.group(1):
                return key
    for key, pattern in WEATHER_STARTS:
        if pattern.search(text):
            return key
    ends = {v for k, v in WEATHER_END.items() if k not in ("electric", "grassy", "psychic", "misty")}   # (not terrain)
    if text in ends or text in ("The extreme weather faded.", "The weather cleared.") \
            or "cleared the weather" in text:
        return ""
    return None


TERRAIN_STARTS = [(key, re.compile(pat)) for key, pat in (
    ("electric", r"set Electric Terrain!|Electric Terrain spread across|lit up the battlefield"),
    ("grassy", r"set Grassy Terrain!|Grassy Terrain spread across|Seed Sower spread grass!"),
    ("psychic", r"set Psychic Terrain!|Psychic Terrain spread across|The battlefield got weird!"),
    ("misty", r"set Misty Terrain!|Misty Terrain spread across"))]
TERRAIN_ENDS = re.compile(r"(?:^The (?:electric|grassy|psychic|misty) terrain faded\.|^The terrain faded\.|"
                          r"^The terrain was cleared away!|cleared the weather and terrain!)")


def terrain_change(line):
    """The terrain a log line sets ("Tapu Lele's Psychic Surge set Psychic Terrain!"), "" for one that ends it, or
    None for a line that does neither."""
    text = line.strip()
    for key, pattern in TERRAIN_STARTS:
        if pattern.search(text):
            return key
    return "" if TERRAIN_ENDS.search(text) else None


# Lines that start / end the field's other lasting effects (each drawn as a chip on top of the field)
FIELD_LINES = {"trick_room": (re.compile(r"twisted the dimensions!"), re.compile(r"twisted dimensions returned to normal")),
               "gravity": (re.compile(r"^Gravity intensified!"), re.compile(r"^Gravity returned to normal!"))}


def field_timeline(steps, lines, start, now):
    """The field's chips (weather, terrain, Trick Room, Gravity) step by step: `start` / `now` are field_items as the
    turn began and as it ended (English). A line that starts an effect shows it (with the turns it has at the end of
    the turn, or none if it is already gone), one that ends it takes it off; every other line changes nothing. Sets
    "field" (a list of texts) on the steps that change it and returns the starting list."""
    from pokebot.gamedata import WEATHER_NAMES
    cur = dict(start)
    order = ("weather", "terrain", "trick_room", "gravity")
    for st, line in zip(steps, lines):
        changed = False
        for key, value in (("weather", weather_change(line)), ("terrain", terrain_change(line))):
            if value is None:
                continue
            cur[key] = (now.get(key) if now.get(key, "").startswith(WEATHER_NAMES.get(value, "?")) else
                        WEATHER_NAMES.get(value)) if value else None
            changed = True
        for key, (on, off) in FIELD_LINES.items():
            if on.search(line):
                cur[key] = now.get(key) or {"trick_room": "Trick Room", "gravity": "Gravity"}[key]
                changed = True
            elif off.search(line):
                cur[key] = None
                changed = True
        if changed:
            st["field"] = [cur[k] for k in order if cur.get(k)]
    return [start[k] for k in order if start.get(k)]


WEATHER_STARTS = [(key, re.compile(pat)) for key, pat in (
    ("rain", r"made it rain!|made a heavy rain fall!"), ("sun", r"made the sunlight (fierce|extremely harsh)!"),
    ("sand", r"whipped up a sandstorm!"), ("snow", r"made it snow!"), ("wind", r"created mysterious strong winds!"))]


def _form_mon(steps, k, labels, now):
    """The Pokemon that changed form on steps[k] (Mega Evolution, Primal Reversion, Ultra Burst, Transform), or None
    when it can't be told. The log names the new form without the rival's tag ("Garchomp (rival) Mega Evolved into
    Mega Garchomp!", label "Mega Garchomp (rival)"); and the one out at the end of the turn is only it if nobody came
    in after (a Mega KOed and replaced the same turn must not be drawn as its replacement)."""
    new = steps[k].get("form")
    for label in ((new, f"{new} (rival)") if new else ()):
        if label in labels:
            return labels[label]
    side = steps[k]["target"]
    came = [st.get("enter") for st in steps if st["kind"] == "switch" and st["target"] == side and st.get("enter")]
    after = [st.get("enter") for st in steps[k + 1:] if st["kind"] == "switch" and st["target"] == side and st.get("enter")]
    if not after:
        return now
    entered = came[:len(came) - len(after)]
    return labels.get(entered[-1]) if entered else None


def animation(lines, me, foe, viewer_side, pvp, lang, before=None, shown=None, party=None, mon_json=None,
              tags_json=None, fx=None, fx_start=None, weather=None):
    """The newest turn, line by line: {"steps": [{"text", "actor", "kind", "target", "me", "foe", "mon"?}], "start":
    {"me", "foe"}}. "me" / "foe" are the HP bars after that line (my exact HP, the rival's percentage) when they can be
    worked out; a switch step that brings a Pokemon in carries it as "mon" (drawn with `mon_json(side, mon)`), so one
    that comes in and faints in the same turn (hazards, an attack) is shown too.

    Each side's turn is cut into stretches, one per Pokemon that was out. The first one's HP goes forwards from the HP it
    had when the turn began (`before`); every later one's backwards from the HP it has now, undoing the damage and
    healing the lines report."""
    before = before or {}
    now = {"me": me, "foe": foe}
    party = party or {"me": [me], "foe": [foe]}
    by_label = {side: {} for side in now}
    for side in now:
        for m in list(party.get(side) or []) + [now[side]] + ([before[side]] if before.get(side) else []):
            if m and (m.get("label") or m.get("name")):
                by_label[side].setdefault(m.get("label") or m.get("name"), m)
        for m in list(party.get(side) or []) + [now[side]]:
            if m and m.get("base_label"):             # its name before a Mega / Primal form this battle (see _by_label)
                by_label[side].setdefault(m["base_label"], m)
    by_label = {side: {lab: (now[side] if lab == (now[side].get("label") or now[side].get("name")) else m)
                       for lab, m in labs.items()} for side, labs in by_label.items()}
    labels = {side: list(labs) for side, labs in by_label.items()}
    steps = []
    shown = shown or lines
    last_actor = prev_who = None
    for i, line in enumerate(lines):
        who = _subject(line, labels)
        if who is None and (HP_LOSS.search(line) or HP_GAIN.search(line) or FAINT.search(line)):
            who = _switch_side(line, labels)      # "Pointed stones dug into Kabutops! (-10 HP)": named, not first
            if who is None and steps and HP_LOSS.search(line):
                who = prev_who                    # "It hurt itself in its confusion! (-27 HP)": the one just named
        other = {"me": "foe", "foe": "me"}.get(who)
        step = {"text": _text(shown[i], viewer_side, pvp, lang), "actor": who, "kind": None, "target": None,
                "delta": {"me": 0, "foe": 0}}
        hit = ATTACK.search(line)
        if THROW.search(line):
            step.update(kind="throw", target="foe", actor=None,
                        ball=ball_sprite(THROW.search(line).group("ball")))    # that ball's own picture
        elif SHAKES.match(line.strip()) or INSTANT_FREE.search(line):
            step.update(kind="shake", target="foe", actor=None, shakes=line.count("Shake"))
        elif CRITICAL.match(line):
            step.update(kind="critical", target="foe", actor=None)
        elif CAUGHT.match(line):
            step.update(kind="caught", target="foe", actor=None)
        elif BROKE_FREE.match(line):
            step.update(kind="free", target="foe", actor=None)
        elif SWITCH.search(line):
            side = _switch_side(line, labels)
            step.update(kind="switch", target=side)
            entering = _entering(line, labels[side]) if side else None
            if entering:
                step["enter"] = entering
        elif TERA.search(line) and who:
            step.update(kind="tera", target=who, types={who: []})     # its Tera Type replaces its own in the HUD
            step["tera"] = TERA.search(line).group("type")
        elif FORM.search(line) and who:
            step.update(kind="form", target=who)
            step["form"] = FORM.search(line).group("new")
        elif hit and who:
            step.update(kind="attack", target=other)
            step["delta"][other] -= int(hit.group("dmg"))
        elif MISSED.search(line) and who:
            step.update(kind="miss", target=other)
        elif PROTECTED.search(line) and who:                # "Gengar protected itself from Tackle!": Gengar's shield
            step.update(kind="protect", target=who, actor=other)
        elif NO_EFFECT.search(line):
            # "X used Counter... But it failed!" (X) / "It doesn't affect Y..." (Y, named later in the line)
            hit_side = who if " used " in line or "But it failed" in line else _switch_side(line, labels)
            if " used " in line and "doesn't affect" in line:
                hit_side = other
            if hit_side or who:
                step.update(kind="nope", target=hit_side or who, actor=who if " used " in line else None)
        elif FAINT.search(line) and who:
            step.update(kind="faint", target=who)
        elif HP_LOSS.search(line) and who:
            step.update(kind="hurt", target=who)
            step["delta"][who] -= int(HP_LOSS.search(line).group(1))
        elif HP_GAIN.search(line) and who:
            step.update(kind="heal", target=who)
            step["delta"][who] += int(HP_GAIN.search(line).group(1))
        elif STAT.search(line) and who:
            step.update(kind="stat", target=who, dir="up" if " rose" in line else "down" if " fell" in line else None)
            step["stages"] = stat_deltas(line)
        elif STATUS.search(line) and who:
            step.update(kind="status", target=who)
            code = next((c for word, c in STATUS_CODES if word in line), None)
            if code:
                step["st"] = code                       # the HUD shows the status from this line on
        elif CURED.search(line) and who:
            step.update(target=who, st="")
        elif USED.search(line) and who:
            step["kind"] = "move"
        if who is None and line.startswith("A soothing bell cured the team's status") and last_actor:
            step.update(target=last_actor, st="")          # Heal Bell / Aromatherapy: the user's side
        elif who and " Synchronize passed " in line:           # "A's Synchronize passed paralyzed back to B!": B's
            code = next((c for word, c in STATUS_CODES if word in line), None)
            if code:
                step.update(kind="status", target=other, st=code)
        elif who and "st" not in step and STATUS.search(line):  # a status on a line that also moved HP (Rest)
            code = next((c for word, c in STATUS_CODES if word in line), None)
            if code:
                step["st"] = code
                step["target"] = step["target"] or who
        if who and STAT.search(line) and " drastically " in line:
            step["reset"] = {who}        # "drastically": 3 or more (Simple doubles a 2), so the value the battle has
        for rx, whom in STAGE_SETS:
            if rx.search(line):
                sides = ("me", "foe") if whom == "both" else ((who,) if who else ())
                if sides:
                    step["reset"] = set(sides)
                    step["target"] = step["target"] or sides[0]
                break
        px = PARADOX.search(line)
        if px and who:
            step.update(target=who, px=PARADOX_STATS[px.group(1)])
        elif PARADOX_OFF.search(line):
            px_side = _switch_side(line, labels)
            if px_side:
                step.update(target=px_side, px="")
        if USED.search(line) and who:
            last_actor = who
        elif " was bounced back by " in line and who:        # Magic Bounce / Coat: the move now works for the other side
            last_actor = {"me": "foe", "foe": "me"}[who]
        prev_who = who
        shows = _ability_shown(line, by_label)              # "Gyarados's Intimidate ...": the games' ability banner
        if shows and (not steps or steps[-1].get("ability") != shows):
            step["ability"] = shows
        if fx:                                              # hazards / screens: they show up (or go) on this line
            where = fx_target(line, who or last_actor, labels)
            if where:
                step["fx"] = {s: fx[s] for s in (("me", "foe") if where == "both" else (where,))}
        if SUB_ON.search(line) and (who or _switch_side(line, labels)):
            step["sub"] = {who or _switch_side(line, labels): True}
        elif SUB_OFF.search(line) and _switch_side(line, labels):
            step["sub"] = {_switch_side(line, labels): False}
        steps.append(step)

    start, start_tags = {}, {}
    for side, mon in now.items():
        scale = (lambda v, m: v) if side == "me" else (lambda v, m: round(100 * v / max(1, m["max_hp"]), 1))
        first = before.get(side) or mon
        # stretches: (the Pokemon, index of its first step, index after its last)
        cuts = [k for k, st in enumerate(steps) if st["kind"] == "switch" and st["target"] == side and st.get("enter")]
        bounds = [0] + cuts + [len(steps)]
        owners = [first] + [by_label[side].get(steps[k]["enter"], mon) for k in cuts]
        for n, owner in enumerate(owners):
            lo, hi = bounds[n], bounds[n + 1]
            top = max(1, owner["max_hp"])
            if n == 0 and before.get(side) is not None:          # forwards from the HP it began the turn with
                hp = owner["current_hp"]
                start[side] = scale(max(0, min(top, hp)), owner)
                for st in steps[lo:hi]:
                    hp += st["delta"][side]
                    if st["kind"] == "faint" and st["target"] == side:
                        hp = 0                           # whatever took it down (an explosion, Destiny Bond...)
                    st[side] = scale(max(0, min(top, hp)), owner)
            else:                                                # backwards from the HP it has now
                hp = owner["current_hp"]
                for st in reversed(steps[lo:hi]):
                    st[side] = scale(max(0, min(top, hp)), owner)
                    hp -= st["delta"][side]
                if n == 0:
                    start[side] = scale(max(0, min(top, hp)), owner)
                elif steps[lo].get("enter"):                     # on the line it comes in: its HP at that moment
                    steps[lo][side] = scale(max(0, min(top, hp + steps[lo]["delta"][side])), owner)
            if n > 0 and mon_json:
                steps[lo]["mon"] = mon_json(side, owner)
            if tags_json:                                        # the stat tags as they stand after each change
                _stage_tags(side, owner, steps, lo, hi, n == 0 and before.get(side) is not None, start_tags, tags_json,
                            mon if n == len(owners) - 1 else None)
    for k, step in enumerate(steps):
        if step["kind"] == "form" and mon_json:            # the new form, drawn as it is now (its sprite, its name)
            mon = _form_mon(steps, k, by_label[step["target"]], now[step["target"]])
            if mon is not None:
                step["mon"] = mon_json(step["target"], mon)
    for step in steps:
        del step["delta"]
        step.pop("form", None)
        step.pop("enter", None)
        step.pop("stages", None)
        step.pop("tera", None)
        step.pop("st", None)
        step.pop("reset", None)
    out = {"steps": steps, "start": start}
    if weather is not None:                                 # (weather as the turn began, weather now)
        was, now_wx = weather
        changes = [(st, weather_change(line)) for st, line in zip(steps, lines)] if len(steps) == len(lines) else []
        changes = [(st, w) for st, w in changes if w is not None]
        for st, w in changes:                            # the overlay comes in (or goes) on the line that does it
            st["weather"] = w or None
        out["start_weather"] = was                       # (a change no line names shows when the turn has played)
    if tags_json:
        out["start_tags"] = start_tags
    if fx:                                                  # the field as the turn began: its own, unless a line changed it
        start_fx = {}
        for side in ("me", "foe"):
            changed = any(side in st.get("fx", {}) for st in steps)
            start_fx[side] = (fx_start or {}).get(side) or fx[side] if changed else fx[side]
        out["start_fx"] = start_fx
    out["start_sub"] = {}
    for side in ("me", "foe"):
        first = next((st["sub"][side] for st in steps if side in st.get("sub", {})), None)
        was = (before or {}).get(side)
        out["start_sub"][side] = (was.get("substitute", 0) > 0 and was["current_hp"] > 0) if was is not None \
            else (not first if first is not None else bool(now[side].get("substitute", 0) > 0 and now[side]["current_hp"] > 0))
    return out


def _stage_tags(side, owner, steps, lo, hi, forwards, start_tags, tags_json, final=None):
    """Stat stages through one Pokemon's stretch of the turn: forwards from those it began the turn with, or backwards
    from those it has now; each stat step gets the tags for its side as they stand after it."""
    def clamp(st):
        return {k: max(-6, min(6, v)) for k, v in st.items()}
    tera = next((st for st in steps[lo:hi] if st["kind"] == "tera" and st["target"] == side), None)
    plain = {**owner, "terastallized": False} if tera else owner       # not Terastallized yet before that line
    done = {**owner, "terastallized": True, "tera_type": tera["tera"]} if tera else owner
    mine = [st for st in steps[lo:hi] if ((st.get("stages") or st is tera or "st" in st or "px" in st)
                                          and st["target"] == side) or side in st.get("reset", ())]
    marks = [st["st"] for st in mine if "st" in st]
    if marks and not forwards:                         # before its first status line: none if that line gives one
        start = None if marks[0] else owner.get("status")
        plain, done = {**plain, "status": start}, {**done, "status": start}
    pxs = [st["px"] for st in mine if "px" in st]
    if pxs and not forwards:                           # Quark Drive's box: not before the line that turns it on
        start = None if pxs[0] else owner.get("paradox_stat")
        plain, done = {**plain, "paradox_stat": start}, {**done, "paradox_stat": start}
    stages = dict(owner.get("stat_stages") or {})
    def own(st):                                       # this side's stage changes on that step
        return (st.get("stages") or {}) if st["target"] == side else {}
    if not forwards:                                   # undo the changes back to the start of its stretch
        for st in reversed(mine):
            for k, v in own(st).items():
                stages[k] = stages.get(k, 0) - v
    stages = clamp(stages)
    now = plain
    if lo == 0:
        start_tags[side] = tags_json(side, now, dict(stages))
    elif mine or tera:                                 # it came in on steps[lo]: its tags as it entered
        steps[lo].setdefault("tags", {})[side] = tags_json(side, now, dict(stages))
    for st in mine:
        if st is tera:
            now = {**done, "status": now.get("status")}
        if "st" in st:
            now = {**now, "status": st["st"] or None}
        if "px" in st:
            now = {**now, "paradox_stat": st["px"] or None}
        if side in st.get("reset", ()) and (final is not None or not own(st)):
            # set outright: how it ends the turn, less what comes after (with no end to read: back to 0)
            later = mine[mine.index(st) + 1:]
            stages = dict((final or {}).get("stat_stages") or {k: 0 for k in stages})
            for nxt in later:
                if side in nxt.get("reset", ()):
                    break                              # a later reset sets them again anyway
                for k, v in own(nxt).items():
                    stages[k] = stages.get(k, 0) - v
        else:
            for k, v in own(st).items():
                stages[k] = stages.get(k, 0) + v
        stages = clamp(stages)
        st.setdefault("tags", {})[side] = tags_json(side, now, dict(stages))


def _dex_mark(view, foe):
    """A wild battle's box: "caught" when the trainer already has this species in their Pokedex, "new" when not (the
    Poke Ball icon, coloured or grey). None in any other battle. Worked out once per wild Pokemon."""
    from pokebot.views.wild_battle import BattleView
    if type(view) is not BattleView or getattr(view, "owner", None) is None:
        return None
    key = foe.get("id")
    cached = view.__dict__.get("_dex_mark")
    if cached and cached[0] == key:
        return cached[1]
    from pokebot.dex_registry import has_caught
    mark = "caught" if has_caught(view.owner.id, key) else "new"
    view.__dict__["_dex_mark"] = (key, mark)
    return mark


def _egg_names(groups, lang):
    """["Water 1", "Monster"]: a wild Pokemon's egg groups by their own names (route_data.EGG_GROUP_NAMES)."""
    from pokebot.route_data import EGG_GROUP_NAMES
    return [EGG_GROUP_NAMES.get(g, (g, g))[1 if lang == "es" else 0] for g in groups or []] or None


LEAD_PLACEHOLDER = "Choose your lead!"


def preview_json(msg, viewer_id, lang):
    """A team preview as the Activity draws it (Showdown's): both teams on the arena, each Pokemon with its tooltip (the
    rival's: species, level, possible abilities, Speed range; yours in full), and your lead as buttons. None elsewhere:
    PvP / ranked while `preview` (SidePanel), bosses / gyms / the Elite Four once Fight! was pressed (PreviewFightView)."""
    import discord
    view = getattr(msg, "view", None)
    select = next((c for c in getattr(view, "children", []) if isinstance(c, discord.ui.Select)
                   and c.placeholder == LEAD_PLACEHOLDER), None)
    battle = getattr(view, "battle", None)
    if battle is not None and getattr(battle, "preview", False) and hasattr(view, "side"):        # PvP / ranked
        from pokebot.pvp import other_side
        side = view.side
        rival = other_side(side)
        mine, theirs = battle.parties[side], battle.parties[rival]
        values = [str(i) for i in range(len(mine))]
        chosen = battle.leads.get(side)
        foe_name, theme = battle.users[rival].display_name, getattr(battle, "theme", 0)
    elif getattr(view, "team", None) and getattr(view, "party", None) and select is not None:      # a boss / gym leader
        mine, theirs = view.party, view.team
        values = [str(s) for s in view.slots]
        chosen, foe_name, theme = None, tr(view.opponent_name(), lang), getattr(view, "THEME", 0)
    else:
        return None
    ok = {o.value for o in select.options} if select is not None else set()
    me = _team(mine, None, True, set(), lang)
    for entry, value in zip(me, values):
        entry["lead"] = value if value in ok else None
    from pokebot.engine.core import ab
    return {"me": me, "foe": _team(theirs, None, False, set(), lang, preview=True), "foe_name": foe_name,
            "order": any(ab(m) == "illusion" for m in mine) and len(mine) > 2,     # Zoroark: who's last matters
            "lead": select.custom_id if select is not None else None, "chosen": chosen,
            "background": f"/api/play/bg/{int(theme or 0)}.png"}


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
    dex = _dex_mark(view, foe)
    if not view.__dict__.get("_sprites_warmed"):                 # both teams' battle sprites, fetched ahead (once)
        view._sprites_warmed = True
        try:
            from pokebot.activity_api import prewarm_sprites
            prewarm_sprites([m.get(k) for party in parties.values() for m in party if m
                             for k in ("front_sprite", "back_sprite")])
        except Exception:                                         # noqa: BLE001 (only a head start)
            pass
    seen = view.__dict__.setdefault("_web_seen", set())           # the rival Pokemon that have been on the field
    seen.add(foe.get("label"))
    return {
        "me": {**_mon(me, True, lang, pvp), "balls": _balls(my_party), "chips": _side_chips(sides.get("player"), lang),
               "exp": None if exp is None else round(exp * 100, 1), "team": _team(my_party, me, True, seen, lang, field=field)},
        "foe": {**_mon(foe, False, lang, pvp), "balls": _balls(their_party), "chips": _side_chips(sides.get("opp"), lang),
                "dex": dex, "rarity": None if pvp else foe.get("rarity"), "team": _team(their_party, foe, False, seen, lang,
                                                     preview=pvp or getattr(view, "TEAM_PREVIEW", False))},
        "field": [tr(t, lang) for t in field_lines(field)],
        "fx": {"me": field_fx(sides.get("player")), "foe": field_fx(sides.get("opp"))},
        "weather": wx(field), "terrain": field.get("terrain"),
        "background": f"/api/play/bg/{int(getattr(view, 'theme', 0) or 0)}.png",
        "log": _log_json(view, turns, parties, now, viewer_side, pvp, lang),
        "turn": len(turns),
        "anim": _anim(turns[-1], me, foe, viewer_side, pvp, lang, parties, now,
                      fx={"me": field_fx(sides.get("player")), "foe": field_fx(sides.get("opp"))},
                      weather=wx(field), field=field) if turns else None,
        "over": bool(getattr(view, "over", False)),
        "eggs": None if pvp else _egg_names(foe.get("egg_groups"), lang),    # its egg groups, met on an egg route
        "trace": None if pvp or not foe.get("traced") else       # Trace in the party: the wild one's ability (and HA)
            {"ability": foe.get("original_ability") or foe.get("ability"), "hidden": bool(foe.get("is_hidden_ability"))},
        "trainers": _trainers(view, viewer_id, viewer_side),
        "music": _music(view, viewer_id),
        "incubator": _incubator(view, viewer_id, lang),
        "chain": None if pvp else _hunt_chain(foe),               # a hunted family's wild one: the hunt's shiny chain
    }


def _hunt_chain(foe):
    """{"n", "odds", "shiny"} for a wild Pokemon of a hunted family (hunt.encounter): the chain it brought the hunt to
    and the shiny odds it was met at (a shiny: the chain it ended)."""
    n = (foe or {}).get("hunt_chain")
    if n is None or not foe.get("hunt_odds"):
        return None
    shiny = bool(foe.get("shiny"))
    return {"n": int(n) if shiny else int(n) + 1, "odds": int(foe["hunt_odds"]), "shiny": shiny}


def _incubator(view, viewer_id, lang):
    """The viewer's eggs: how many more wins each needs (a chip on the field, so they know when to stop)."""
    if getattr(view, "spectator", False) or not isinstance(viewer_id, int):
        return None
    from pokebot.breeding import incubator_status
    return incubator_status(viewer_id, lang, ranked=type(view).__name__ == "RankedBattleView")


def _music(view, viewer_id):
    try:
        from pokebot.music import music_url
        return music_url(view, viewer_id)
    except Exception:
        return None


GYM_TRAINERS = {"lt-surge": "ltsurge", "lorelei": "lorelei-gen3", "bruno": "bruno-gen3", "agatha": "agatha-gen3",
                "lance": "lance-gen3"}                 # (the others: Showdown's name is the gym's key)


def _log_json(view, turns, parties, now, viewer_side, pvp, lang):
    """Every turn's lines as the page shows them. A finished turn never changes, so its text is kept on the view
    (translating a long battle's whole log on every refresh took tens of milliseconds); the newest is done fresh."""
    cache = view.__dict__.setdefault("_web_log_text", {})
    out = []
    for k, (n, lines, snap) in enumerate(turns):
        key = (id(lines), len(lines), viewer_side, pvp, lang)
        text = cache.get(key) if k < len(turns) - 1 else None
        if text is None:
            text = [_text(line, viewer_side, pvp, lang) for line in percentify(group_stat_lines(lines), parties, snap, now)]
            if k < len(turns) - 1:
                cache[key] = text
        out.append({"turn": n, "lines": text})
    return out


def _trainers(view, viewer_id, viewer_side):
    """The trainers' sprites in a battle: the player's (chosen in Profile) and the foe's (a PvP rival's, a gym leader's,
    a boss's). None where there is none (wild Pokemon)."""
    try:
        from pokebot.activity_api import avatar_of, trainer_sprite
        users = getattr(view, "users", None)
        foe = None
        if users:                                     # PvP: the other player's choice
            from pokebot.pvp import other_side
            rival = users.get(other_side(viewer_side))
            foe = avatar_of(rival.id) if rival is not None else None
        elif getattr(view, "boss_key", None):
            kind = type(view).__name__
            if kind == "GymBattleView":
                foe = trainer_sprite(GYM_TRAINERS.get(view.boss_key, view.boss_key))
            else:
                from pokebot.bosses import BOSSES
                foe = trainer_sprite((BOSSES.get(view.boss_key) or {}).get("trainer"))
        return {"me": avatar_of(viewer_id), "foe": foe}
    except Exception:
        return {"me": None, "foe": None}


def _anim(entry, me, foe, viewer_side, pvp, lang, parties, now=None, fx=None, weather=None, field=None):
    """The newest turn's playback, plus how each side looked when it began if another Pokemon was out then."""
    from pokebot.pvp import other_side
    _turn, lines, snap = entry
    lines = group_stat_lines(lines)
    if not snap and not _turn:              # the battle's opening: the field starts empty (an entry ability's weather /
        snap = {"_wx": None, "_terrain": None, "_field": {}, "_chips": {"player": [], "opp": []},   # terrain on its line)
                "_fx": {"player": field_fx(None), "opp": field_fx(None)}}
    snap = snap or {}
    before = {"me": snap.get(viewer_side), "foe": snap.get(other_side(viewer_side))}
    party = {"me": parties.get(viewer_side) or [me], "foe": parties.get(other_side(viewer_side)) or [foe]}
    out = animation(lines, me, foe, viewer_side, pvp, lang, before, shown=percentify(lines, parties, snap, now),
                    party=party, mon_json=lambda side, m: _mon(m, side == "me", lang, pvp),
                    tags_json=lambda side, m, stages: _tags(m, lang, stages),
                    fx=fx, fx_start=({"me": snap["_fx"].get(viewer_side), "foe": snap["_fx"].get(other_side(viewer_side))}
                                     if snap.get("_fx") else None),
                    weather=(snap.get("_wx", weather), weather))
    out["before"] = {}
    for side, mon, own in (("me", me, True), ("foe", foe, False)):
        was = before.get(side)
        if was is None:
            continue
        then = _mon(was, own, lang, pvp)
        if any(st["kind"] in ("switch", "form") and st["target"] == side for st in out["steps"]) \
                or any(then.get(k) != v for k, v in _mon(mon, own, lang, pvp).items() if k in ("sprite", "name", "types")):
            # (also when the same Pokemon is out again at the end, Mega Evolves, or looks different now for any other
            # reason: drawn as it was when the turn began, the new look only from the line that changes it, or at the end)
            out["before"][side] = then
    try:
        _timeline(out, lines, snap, me, viewer_side, pvp, lang, parties, field or {})
    except Exception:                       # (a scene must always come out: then these show as the turn ended)
        import logging
        logging.getLogger(__name__).exception("field timeline")
        for st in out["steps"]:
            for key in ("terrain", "field", "chips", "balls", "exp", "level"):
                st.pop(key, None)
        for key in ("start_terrain", "start_field", "start_chips", "start_balls", "start_exp", "start_level"):
            out.pop(key, None)
    return out


GAINED_EXP = re.compile(r" gained \d+ EXP!$")
GREW = re.compile(r" grew to Level (\d+)!$")


def _party_index(line, party, prefer=None):
    """The index in `party` of the Pokemon the line names (the longest label in it), or None. Two of one species share
    a label: then the first one `prefer(i)` accepts (the one whose end-of-turn state fits the line), else the first."""
    best = None
    for i, m in enumerate(party):
        label = (m or {}).get("label")
        if label and label in line and (best is None or len(label) > len(party[best]["label"])):
            best = i
    if best is None or prefer is None:
        return best
    same = [i for i, m in enumerate(party) if (m or {}).get("label") == party[best]["label"]]
    return next((i for i in same if prefer(i)), best) if len(same) > 1 else best


def _timeline(out, lines, snap, me, viewer_side, pvp, lang, parties, field):
    """Everything else the field shows, as the turn began ("start_*") and changed on the line that changes it (on that
    step): the terrain, the field's chips (weather / terrain / Trick Room / Gravity), each side's timed effects (Reflect
    (5), Tailwind (3)...), the party balls (a faint or a status on its line), the EXP bar and the level. Nothing may show
    before its line; what no line names changes when the turn has played."""
    from pokebot.pvp import other_side
    from pokebot.rendering import field_items, side_lines
    steps = out["steps"]
    if len(steps) != len(lines):
        return
    sides = {"me": viewer_side, "foe": other_side(viewer_side)}
    terrain_now = field.get("terrain")
    out["start_terrain"] = snap.get("_terrain", terrain_now) if "_wx" in snap else terrain_now
    for st, line in zip(steps, lines):
        t = terrain_change(line)
        if t is not None:
            st["terrain"] = t or None
    now_items = field_items(field)
    start_items = snap.get("_field", now_items)
    start_field = field_timeline(steps, lines, start_items, now_items)
    out["start_field"] = [tr(t, lang) for t in start_field]
    for st in steps:
        if "field" in st:
            st["field"] = [tr(t, lang) for t in st["field"]]
    # each side's timed effects: as the turn began, the turn's end ones from a line that changes that side's field on
    chips_now = {side: [tr(t, lang) for t in side_lines((field.get("sides") or {}).get(key) or {})]
                 for side, key in sides.items()}
    chips_then = snap.get("_chips")
    out["start_chips"] = {side: ([tr(t, lang) for t in chips_then.get(key) or []] if chips_then else chips_now[side])
                          for side, key in sides.items()}
    for st in steps:
        if st.get("fx"):
            st["chips"] = {side: chips_now[side] for side in st["fx"]}
    # the party balls: a faint / a status / a cure on its own line
    party = {side: [m for m in parties.get(key) or [] if m] for side, key in sides.items()}
    balls_then = snap.get("_balls") or {}
    balls = {side: list(balls_then.get(key) or _balls(party[side])) for side, key in sides.items()}
    out["start_balls"] = {side: list(b) for side, b in balls.items()}
    for st, line in zip(steps, lines):
        side = st.get("target")
        if st["kind"] == "switch" and side in balls and ("Come back, " in line or " withdrew " in line):
            i = _party_index(line, party[side], lambda j, b=balls[side], pt=party[side]:
                             j < len(b) and b[j] == "status" and not pt[j].get("status") and pt[j]["current_hp"] > 0)
                                                              # Natural Cure: cured as it leaves (silently, as in the games)
            if i is not None and i < len(balls[side]) and balls[side][i] == "status" \
                    and not party[side][i].get("status") and party[side][i]["current_hp"] > 0:
                balls[side][i] = "ok"
                st["balls"] = {side: list(balls[side])}
            continue
        if side not in balls and (line.startswith("The healing wish came true for ")
                                  or " was revived and is ready to fight again!" in line):   # a benched one
            named = {sd: _party_index(line, party[sd]) for sd in balls}       # the longest label: "X (rival)" over "X"
            named = {sd: len(party[sd][i]["label"]) for sd, i in named.items() if i is not None}
            side = max(named, key=named.get) if named else None
        if side not in balls:
            continue
        if st["kind"] == "faint":
            mark = "fainted"
        elif (STATUS.search(line) or " Synchronize passed " in line) \
                and any(word in line for word, _ in STATUS_CODES):
            mark = "status"                          # a major status (confusion isn't one), also on a line that heals
        elif (CURED.search(line) and "confusion" not in line) or line.startswith("The healing wish came true for "):
            mark = "ok"                              # (Healing Wish / Lunar Dance: the one coming in, cured)
        elif " was revived and is ready to fight again!" in line:
            mark = "revived"                         # Revival Blessing: a fainted one back on the bench
        elif line.startswith("A soothing bell cured the team's status"):
            balls[side] = ["fainted" if b == "fainted" else "ok" for b in balls[side]]      # Heal Bell: the whole team
            st["balls"] = {side: list(balls[side])}
            continue
        else:
            continue
        b, pt = balls[side], party[side]
        fits = {"fainted": lambda j: j < len(b) and b[j] != "fainted" and pt[j]["current_hp"] <= 0,
                "status": lambda j: j < len(b) and b[j] == "ok" and bool(pt[j].get("status")),
                "ok": lambda j: j < len(b) and b[j] == "status" and not pt[j].get("status"),
                "revived": lambda j: j < len(b) and b[j] == "fainted" and pt[j]["current_hp"] > 0}[mark]
        i = _party_index(line, pt, fits)
        if i is None or i >= len(balls[side]) or (mark not in ("fainted", "revived") and balls[side][i] == "fainted"):
            continue
        if mark == "revived":
            if balls[side][i] != "fainted":
                continue
            mark = "status" if pt[i].get("status") else "ok"
        balls[side][i] = mark
        st["balls"] = {side: list(balls[side])}
    # the EXP bar and the level (wild battles): as the turn began, the new ones on "gained EXP" / "grew to Level"
    then = snap.get(viewer_side)
    if pvp or not then or then.get("label") != me.get("label"):
        return
    try:
        from pokebot.engine.ai import exp_progress
        exp_then, exp_now = exp_progress(then), exp_progress(me)
    except Exception:
        return
    pct = lambda v: None if v is None else round(v * 100, 1)
    out["start_exp"], out["start_level"] = pct(exp_then), then.get("level")
    # only the active Pokemon's lines: the Exp. Share gives the rest of the party their own "gained EXP" / "grew to
    # Level" lines after it, and those must not move this bar or level. The active one's come first (grant_kill_rewards).
    names = {me.get("name"), me.get("label")} - {None}
    ours, seen_gain = False, False
    for st, line in zip(steps, lines):
        gained = GAINED_EXP.search(line)
        if gained:
            ours = not seen_gain and line[:gained.start()] in names
            seen_gain = True
            if ours:
                st["exp"] = pct(exp_now)
        grew = GREW.search(line)
        if grew and ours and line[:grew.start()] in names:
            st["level"] = int(grew.group(1))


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


_ART_CACHE = {}
ART = {                                       # the field's drawings (field_art.py, the same as the battle picture's)
    "rock1": lambda fa: fa.rock(1, 60, 60), "rock2": lambda fa: fa.rock(2, 60, 60), "rock3": lambda fa: fa.rock(3, 60, 60),
    "caltrop": lambda fa: fa.caltrop((176, 182, 196), 80, 64), "toxic": lambda fa: fa.caltrop(fa.TOXIC, 80, 64),
    "web": lambda fa: fa.web(400, 96),
    "screen-reflect": lambda fa: fa.screen("reflect", 240, 240),
    "screen-light-screen": lambda fa: fa.screen("light-screen", 240, 240),
    "screen-aurora-veil": lambda fa: fa.screen("aurora-veil", 240, 240),
    "sub-front": lambda fa: fa.substitute(False, 160), "sub-back": lambda fa: fa.substitute(True, 160),
    "custom-mega-stone": lambda fa: fa.mega_stone(96),       # a custom Mega Stone's icon when it has no base stone
}


def art_png(name):
    """One of the field's drawings as PNG (Stealth Rock, Spikes, Sticky Web, screens, the Substitute doll), cached."""
    from io import BytesIO
    from pokebot import field_art
    if name not in ART:
        return None
    if name not in _ART_CACHE:
        buf = BytesIO()
        ART[name](field_art).save(buf, format="PNG", optimize=True)
        _ART_CACHE[name] = buf.getvalue()
    return _ART_CACHE[name]
