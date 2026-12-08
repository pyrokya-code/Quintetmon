"""What a player's Pokemon most likely carries, from Smogon's ladder (data/smogon_sets.json, built by
dev/tools/build_smogon_sets.py): the AI fills in what it hasn't seen yet with these guesses (planner.ai_view), like a
player who knows the common sets. Nothing here looks at the real Pokemon's hidden moves, ability or item.

    moves(mon, known)   the most used moves it could carry that aren't known yet (only ones it can learn at its level,
                        and only moves already loaded: the engine is synchronous; warm() loads them ahead)
    ability(mon, names) the most used of the abilities it can have, or None
    item(mon)           the most held item the game has (no Mega Stones, Z-Crystals or form items), or None
"""

from __future__ import annotations

import json
import os
import re

from pokebot.api import normalize_name

_SETS = {}
MIN_MOVE_SHARE = 0.1      # moves used by fewer sets than this aren't guessed


def _data():
    if not _SETS:
        try:
            with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "smogon_sets.json"),
                      encoding="utf-8") as f:
                _SETS.update(json.load(f).get("species") or {})
        except (OSError, ValueError):
            pass
        _SETS.setdefault("_loaded", {})
    return _SETS


def compact(name):
    return re.sub(r"[^a-z0-9]", "", normalize_name(name or ""))


def entry(mon):
    """Its Smogon data: its current form (a Mega, Galarian Slowking...) when listed, else its species."""
    if mon.get("illusion"):
        return None                                   # (its own sets would give the disguise away)
    data = _data()
    for name in (mon.get("name"), mon.get("species")):
        if name:
            key = normalize_name(name)
            if key in data and key != "_loaded":
                return data[key]
    return None


def _learnable(mon):
    """The moves it can know at its level (None when the Pokemon doesn't carry its learnset: anything goes)."""
    if "levelup" not in mon and "other_moves" not in mon:
        return None
    lv = {n for n, l in (mon.get("levelup") or {}).items() if l <= (mon.get("level") or 100)}
    return lv | set(mon.get("other_moves") or ())


def cached_move(slug):
    """A move's data if already loaded (memory, then the disk cache), never fetched: None otherwise."""
    from pokebot import api
    if slug in api.MOVE_CACHE:
        return api.MOVE_CACHE[slug]
    try:
        from pokebot.database import disk_get
        hit, move = disk_get(f"move12:{slug}")
    except Exception:
        return None
    if not hit or not move:
        return None
    move = api._with_fixes(slug, move)
    api.MOVE_CACHE[slug] = move
    return move


def move_slugs(mon):
    """The moves Smogon's sets give it that it could learn, most used first."""
    e = entry(mon)
    if not e:
        return []
    can = _learnable(mon)
    return [s for s, share in e.get("moves", {}).items()
            if share >= MIN_MOVE_SHARE and (can is None or s in can)]


def moves(mon, known, limit=4):
    """Moves to fill its unknown slots with (fresh copies), up to `limit` moves in all with `known`."""
    have = {m.get("slug") for m in known}
    out = []
    for s in move_slugs(mon):
        if len(known) + len(out) >= limit:
            break
        if s in have:
            continue
        move = cached_move(s)
        if move:
            out.append(dict(move))
            have.add(s)
    return out


async def warm(mons):
    """Loads the moves the guesses could use (once per move: they stay cached), so `moves` finds them."""
    from pokebot.api import get_move
    for mon in mons or ():
        for s in move_slugs(mon)[:6]:
            if s not in _TRIED and cached_move(s) is None:
                _TRIED.add(s)                             # (one try each: a failed fetch isn't retried every turn)
                try:
                    await get_move(s)
                except Exception:
                    pass


def ability(mon, names):
    """The most used of `names` (the abilities it can have) on Smogon, or None without data."""
    e = entry(mon)
    if not e or not names:
        return None
    shares = e.get("abilities") or {}
    best = max(names, key=lambda n: shares.get(compact(n), -1))
    return best if shares.get(compact(best)) else None


def _guessable(slug):
    from pokebot.gamedata import MEGA_STONES, MEMORIES, PLATES, PRIMAL_ORBS
    from pokebot.items import ITEMS
    from pokebot.zmoves import SIGNATURE_Z, TYPE_CRYSTALS
    meta = ITEMS.get(slug)
    return bool(meta and meta.get("category") == "held" and not meta.get("built_in")) and not any(
        slug in table for table in (MEGA_STONES, PRIMAL_ORBS, PLATES, MEMORIES, TYPE_CRYSTALS, SIGNATURE_Z))


_ITEM_SLUGS = {}
_TRIED = set()


def item(mon):
    """The item it most likely holds (one the game has), or None."""
    e = entry(mon)
    if not e:
        return None
    if not _ITEM_SLUGS:
        from pokebot.items import ITEMS
        _ITEM_SLUGS.update({compact(s): s for s in ITEMS})
    for sid in e.get("items") or {}:
        slug = _ITEM_SLUGS.get(sid)
        if slug and _guessable(slug):
            return slug
    return None
