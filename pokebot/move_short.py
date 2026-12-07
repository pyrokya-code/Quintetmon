"""What a move does, in a few words (the moves sheet, the Info tab): "Sleeps the target", "+1 priority", "30% burn",
"Target Def -1", "Drains 50%"... English and Spanish. Built from Showdown's short description (data/dexinfo.json) by
rules (RULES) and, for what no rule covers, by hand (data/move_short.json: sentence -> [English, Spanish]). A sentence
that says nothing ("No additional effect.") is dropped; the priority comes from the move's data, not the text."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data"

STATS = {"Attack": ("Atk", "Ata"), "Defense": ("Def", "Def"), "Sp. Atk": ("SpA", "AtE"), "Sp. Def": ("SpD", "DfE"),
         "Speed": ("Spe", "Vel"), "accuracy": ("Acc", "Prec"), "evasiveness": ("Eva", "Eva"), "evasion": ("Eva", "Eva"),
         "Accuracy": ("Acc", "Prec")}
STATUS = {"burn": ("burn", "quemadura"), "paralyze": ("paralysis", "parálisis"), "poison": ("poison", "veneno"),
          "badly poison": ("bad poison", "veneno grave"), "freeze": ("freeze", "congelación"), "confuse": ("confusion", "confusión"),
          "make the target flinch": ("flinch", "retroceso"), "sleep": ("sleep", "sueño"), "frostbite": ("frostbite", "congelación")}
STATUS_DO = {"Causes the target to fall asleep": ("Sleeps the target", "Duerme al objetivo"),
             "Paralyzes the target": ("Paralyzes the target", "Paraliza al objetivo"),
             "Burns the target": ("Burns the target", "Quema al objetivo"),
             "Poisons the target": ("Poisons the target", "Envenena al objetivo"),
             "Badly poisons the target": ("Badly poisons the target", "Envenena gravemente al objetivo"),
             "Confuses the target": ("Confuses the target", "Confunde al objetivo"),
             "Freezes the target": ("Freezes the target", "Congela al objetivo")}
WHO = {"user's": ("User", "propio"), "target's": ("Target", "rival"), "foe(s)": ("Foes", "rivales"), "foe's": ("Foe", "rival"),
       "user": ("User", "propio"), "target": ("Target", "rival"), "user and ally's": ("User + ally", "propio y aliado")}


def _stats(text):
    """"Defense and Sp. Def" -> [("Def", "Def"), ("SpD", "DfE")]; "all stats (not acc/eva)" -> [("All stats", "Todas")]."""
    if text.startswith("all stats") or text.startswith("all of"):
        return [("All stats", "Todas")]
    parts = [p.strip() for p in re.split(r",\s*(?:and\s+)?|\s+and\s+", text) if p.strip()]
    out = []
    for p in parts:
        if p not in STATS:
            return None
        out.append(STATS[p])
    return out


def _stat_phrase(who, stats, sign, n):
    names_en = "/".join(s[0] for s in stats)
    names_es = "/".join(s[1] for s in stats)
    w_en, w_es = WHO[who]
    if len(stats) > 1 and w_es == "propio":
        w_es = "propios"
    return f"{w_en} {names_en} {sign}{n}", f"{names_es} {w_es} {sign}{n}"


STAT_RE = re.compile(r"^(?:(?P<pct>\d+)% chance to )?(?P<dir>[Rr]aises?|[Ll]owers?|raise|lower) (?:the )?(?P<who>user's|target's|foe\(s\)|"
                     r"foe's|user and ally's|user|target) (?P<stats>.+?) by (?P<n>\d)\.?$")
CHANCE_RE = re.compile(r"^(?P<pct>\d+)% chance to (?P<what>burn|paralyze|poison|badly poison|freeze|confuse|sleep|frostbite)"
                       r" (?:the target|the foe\(s\)|the target\(s\)|it|foe\(s\))\.?$")
FLINCH_RE = re.compile(r"^(?P<pct>\d+)% chance to make the (?:target|foe\(s\)) flinch\.?$")


def _rule(s):
    """One Showdown sentence -> (English, Spanish), "" for nothing, or None when no rule knows it."""
    s = s.strip()
    if s in ("No additional effect.", "No additional effect", "No competitive use."):
        return ("", "")
    if s.startswith("Usually goes first") or s.startswith("Usually goes last") or s.startswith("Nearly always goes first"):
        return ("", "")                                   # the priority is shown from the move's own data
    base = s.rstrip(".")
    if base in STATUS_DO:
        return STATUS_DO[base]
    m = CHANCE_RE.match(s)
    if m:
        en, es = STATUS[m.group("what")]
        return (f"{m.group('pct')}% {en}", f"{m.group('pct')}% {es}")
    m = FLINCH_RE.match(s)
    if m:
        return (f"{m.group('pct')}% flinch", f"{m.group('pct')}% retroceso")
    m = STAT_RE.match(s)
    if m:
        stats = _stats(m.group("stats"))
        if stats:
            sign = "+" if m.group("dir").lower().startswith("raise") else "-"
            en, es = _stat_phrase(m.group("who"), stats, sign, m.group("n"))
            pct = m.group("pct")
            if pct and pct != "100":
                return (f"{pct}%: {en}", f"{pct}%: {es}")
            return (en, es)
    m = re.match(r"^Hits (\d(?:-\d)?) times in one turn\.?$", s)
    if m:
        return (f"{m.group(1)} hits", f"{m.group(1)} golpes")
    m = re.match(r"^User recovers (\d+)% of the damage dealt\.?$", s)
    if m:
        return (f"Drains {m.group(1)}%", f"Absorbe {m.group(1)}%")
    m = re.match(r"^Has (\d+%|1/\d|\d/\d) recoil\.?$", s)
    if m:
        return (f"{m.group(1)} recoil", f"{m.group(1)} de daño de rebote")
    m = re.match(r"^Heals the user by (\d+)% of its max HP\.?$", s)
    if m:
        return (f"Heals {m.group(1)}%", f"Cura {m.group(1)}%")
    fixed = {
        "High critical hit ratio.": ("High crit", "Crítico alto"),
        "Always results in a critical hit.": ("Always crits", "Siempre crítico"),
        "This move does not check accuracy.": ("Never misses", "Nunca falla"),
        "User cannot move next turn.": ("Recharge next turn", "Recarga el turno siguiente"),
        "Traps and damages the target for 4-5 turns.": ("Traps 4-5 turns", "Atrapa 4-5 turnos"),
        "Prevents the target from switching out.": ("Target can't switch", "El rival no puede cambiar"),
        "Forces the target to switch to a random ally.": ("Forces a switch", "Fuerza un cambio"),
        "User switches out after damaging the target.": ("User switches out", "El usuario se cambia"),
        "Hits adjacent foes.": ("Hits all foes", "Golpea a todos los rivales"),
        "Hits adjacent Pokemon.": ("Hits everyone else", "Golpea a todos los demás"),
        "Hits foe(s).": ("Hits all foes", "Golpea a todos los rivales"),
        "OHKOs the target.": ("OHKO", "KO directo"),
        "Fails if user is a lower level.": ("Fails vs higher level", "Falla contra nivel mayor"),
        "Thaws target.": ("Thaws target", "Descongela al rival"),
        "Thaws user.": ("Thaws user", "Descongela al usuario"),
        "Lasts 2-3 turns.": ("Lasts 2-3 turns", "Dura 2-3 turnos"),
        "Confuses the user afterwards.": ("Confuses user after", "Confunde al usuario al final"),
        "Ignores the target's stat stage changes.": ("Ignores target's stat changes", "Ignora los cambios de stats del rival"),
        "Cures the user's party of all status conditions.": ("Cures party status", "Cura el estado del equipo"),
        "Heals the user by a weather-dependent amount.": ("Heals (more in sun)", "Cura (más con sol)"),
        "Does damage equal to 1/2 target's current HP.": ("Halves target's HP", "Quita la mitad de los PS del rival"),
        "User is hurt by 50% of its max HP if it misses.": ("50% HP crash if it misses", "Pierde 50% PS si falla"),
        "Damages target based on Defense, not Sp. Def.": ("Hits Defense, not Sp. Def", "Golpea la Defensa, no la Def. Esp."),
        "More power the more HP the target has left.": ("Stronger vs high target HP", "Más fuerte con más PS del rival"),
        "Less power as user's HP decreases.": ("Weaker as user's HP drops", "Más débil con menos PS propios"),
        "Power doubles if user is damaged by the target.": ("2x if hit first", "x2 si recibió daño"),
    }
    return fixed.get(s)


@lru_cache(maxsize=1)
def _manual():
    try:
        return json.loads((DATA / "move_short.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def sentences(desc):
    return [x for x in re.split(r"(?<=\.)(?<!Sp\.) ", desc or "") if x.strip()]


def unknown(desc):
    """The sentences of a description that neither a rule nor move_short.json covers (for the build check)."""
    return [s for s in sentences(desc) if _rule(s) is None and s not in _manual()]


def short(desc, priority=0, lang="en"):
    """The move's effect in a few words, in `lang`, or "" when it has nothing beyond its damage."""
    i = 1 if lang == "es" else 0
    parts = []
    if priority:
        parts.append((f"{priority:+d} priority", f"Prioridad {priority:+d}")[i])
    for s in sentences(desc):
        got = _rule(s)
        if got is None:
            got = _manual().get(s)
        if got is None:
            got = (s.rstrip("."), s.rstrip("."))           # (the build check keeps this from happening)
        if got[i] and not (priority and got[0] in ("Goes first", "Goes last")):
            parts.append(got[i])
    return " · ".join(parts)
