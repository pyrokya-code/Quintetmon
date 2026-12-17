"""Auto-release: a freshly caught wild Pokemon that matches every condition the trainer turned on goes back to the wild
at once, instead of the Keep / Release prompt.

Conditions (all the ones turned on must match; they combine like the Box's filters):
- the presets in PRESETS ("0iv": no IV at 31, "noha": no Hidden Ability, "dup": a species already in the party / box);
- an optional extra filter in the Box's own syntax (boxfilter.py: "iv<100", "!nature:jolly", "lv<20"...).

Never released, whatever the conditions: shinies, legendaries / mythicals / paradox Pokemon / Ultra Beasts, the
first one of a species the trainer ever caught, and a catch whose species + ability the trainer has none of in the party /
box right now (`owned`): one of each of a species' abilities is always kept (the owner's ask, Dec 17). Kept in user_settings ("autorelease": JSON {on, rules, query}).
"""
from __future__ import annotations

import json

from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET
from pokebot.database import db

KEY = "autorelease"
PRESETS = {"0iv": "0iv", "noha": "!ha", "dup": None}       # preset -> its box filter word (dup is checked on its own)
MAX_QUERY = 120


def get(user_id):
    with db() as conn:
        row = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = ?", (user_id, KEY)).fetchone()
    try:
        data = json.loads(row["value"]) if row else {}
    except (TypeError, ValueError):
        data = {}
    rules = [r for r in data.get("rules") or [] if r in PRESETS]
    return {"on": bool(data.get("on")), "rules": rules, "query": str(data.get("query") or "")[:MAX_QUERY]}


def save(user_id, on, rules, query):
    """Stores the settings; refuses to turn it on with no condition at all (that would release everything)."""
    rules = [r for r in dict.fromkeys(rules or []) if r in PRESETS]
    query = " ".join(str(query or "").split())[:MAX_QUERY]
    on = bool(on) and bool(rules or query)
    with db() as conn:
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value",
                     (user_id, KEY, json.dumps({"on": on, "rules": rules, "query": query})))
    return get(user_id)


def _row(o):
    """The caught Pokemon as a pokedex row, for boxfilter.matches."""
    return {"pokemon_id": o.get("id"), "pokemon_name": o.get("species") or o.get("name") or "",
            "nickname": None, "shiny": 1 if o.get("shiny") else 0, "ability": o.get("original_ability") or o.get("ability"),
            "is_hidden_ability": 1 if o.get("is_hidden_ability") else 0, "nature": o.get("nature"),
            "gender": o.get("gender"), "level": o.get("level"), "ivs": o.get("ivs") or {},
            "held_item": o.get("held_item"), "favorite": 0}


def _ability_key(name):
    return "".join(ch for ch in str(name or "").lower() if ch.isalnum())


def ability_of(o):
    return o.get("original_ability") or o.get("ability")


def owned(user_id, o):
    """(species owned, species + this ability owned) over the party / box, before the catch is stored."""
    with db() as conn:
        rows = conn.execute("SELECT ability FROM pokedex WHERE user_id = ? AND pokemon_id = ?",
                            (user_id, o.get("id"))).fetchall()
    key = _ability_key(ability_of(o))
    return bool(rows), any(_ability_key(r["ability"]) == key for r in rows)


def protected(o, first_of_species, user_id=None):
    if o.get("shiny") or o.get("id") in ALL_LEGENDARY_MYTHICAL_SET or o.get("is_legendary") or first_of_species:
        return True
    return user_id is not None and not owned(user_id, o)[1]      # the last one of its species + ability: kept


async def should_release(user_id, o, first_of_species=False):
    """True when the trainer's auto-release is on and the caught Pokemon `o` matches every condition. Never raises."""
    from pokebot.boxfilter import attach_needed, matches, parse_box_args
    try:
        cfg = get(user_id)
        if not cfg["on"] or protected(o, first_of_species, user_id):
            return False                                    # (so "dup" always holds past this point)
        words = [PRESETS[r] for r in cfg["rules"] if PRESETS[r]]
        if cfg["query"]:
            words.append(cfg["query"])
        if not words:
            return bool(cfg["rules"])                       # only "dup", and it matched
        flt = parse_box_args(" ".join(words))
        rows = await attach_needed([_row(o)], flt)
        return matches(rows[0], flt)
    except Exception:
        return False


STAT_SHORT = {"hp": "HP", "attack": "Atk", "defense": "Def", "special-attack": "SpA", "special-defense": "SpD", "speed": "Spe"}


async def keep_reasons(user_id, o, first_of_species=False):
    """Why a catch was kept while auto-release is on: one log line per reason (shown in the battle log)."""
    from pokebot.boxfilter import attach_needed, matches, parse_box_args
    label = o.get("label") or o.get("name")
    if o.get("shiny"):
        return [f"Kept {label}: it's shiny."]
    if o.get("id") in ALL_LEGENDARY_MYTHICAL_SET or o.get("is_legendary"):
        return [f"Kept {label}: it's legendary."]
    if first_of_species:
        return [f"Kept {label}: the first of its species you've caught."]
    has_species, has_ability = owned(user_id, o)          # (runs before the catch is stored)
    if not has_species:
        return [f"Kept {label}: you don't have its species in your party or box."]
    if not has_ability:
        return [f"Kept {label}: you don't have one with {ability_of(o)} in your party or box."]
    cfg, out = get(user_id), []
    if "0iv" in cfg["rules"]:
        perfect = [STAT_SHORT[s] for s in STAT_SHORT if (o.get("ivs") or {}).get(s) == 31]
        if perfect:
            out.append(f"Kept {label}: it has {len(perfect)}x31 ({', '.join(perfect)}).")
    if "noha" in cfg["rules"] and o.get("is_hidden_ability"):
        out.append(f"Kept {label}: it has its Hidden Ability.")
    if cfg["query"]:
        try:
            flt = parse_box_args(cfg["query"])
            rows = await attach_needed([_row(o)], flt)
            if not matches(rows[0], flt):
                out.append(f"Kept {label}: it doesn't match your extra filter.")
        except Exception:
            pass
    return out or [f"Kept {label}."]
