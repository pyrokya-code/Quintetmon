"""Saved teams: a trainer keeps up to MAX_TEAMS parties by name ("raid", "ranked", "explore"...) and puts one back
in a tap. Loading sends the party Pokemon that aren't in the team to the box and brings the team's ones out of it, in
the saved order; a saved Pokemon that was released, sold, traded or given away since is skipped. A team also keeps
each member's held item: loading puts it back, from the bag or taken off another of the trainer's Pokemon outside the
team (a built-in plate / memory is left alone). Teams saved before this have no items and leave them as they are.
"""

from __future__ import annotations

import json

from pokebot.database import db
from pokebot.items import ITEMS, add_item, remove_item
from pokebot.ownership import first_free_box_slot, strip_item


def _real(slug):
    """The held item a team remembers: a real one, not a built-in plate / memory."""
    return slug if slug and not ITEMS.get(slug, {}).get("built_in") else None

MAX_TEAMS = 6
NAME_LEN = 20


class TeamError(Exception):
    """A refused team action; the message is shown to the player."""


def _clean(name):
    name = " ".join(str(name or "").split())[:NAME_LEN]
    if not name:
        raise TeamError("Give the team a name.")
    return name


def teams(user_id):
    """[{"name", "members": [{"id", "pokemon_id", "name", "shiny", "here"}]}], members in party order."""
    with db() as conn:
        rows = conn.execute("SELECT name, ids FROM saved_teams WHERE user_id = ? ORDER BY name", (user_id,)).fetchall()
        mons = {r["id"]: r for r in conn.execute(
            "SELECT id, pokemon_id, pokemon_name, nickname, shiny FROM pokedex WHERE user_id = ?", (user_id,))}
    out = []
    for r in rows:
        members = []
        for pid in json.loads(r["ids"]):
            m = mons.get(pid)
            members.append({"id": pid, "pokemon_id": m["pokemon_id"] if m else None,
                            "name": (m["nickname"] or m["pokemon_name"]) if m else None, "shiny": bool(m and m["shiny"]),
                            "here": m is not None})
        out.append({"name": r["name"], "members": members})
    return out


def team_ids(conn, user_id):
    """Every Pokemon id kept in one of the trainer's saved teams (mass release leaves them alone)."""
    return {pid for r in conn.execute("SELECT ids FROM saved_teams WHERE user_id = ?", (user_id,))
            for pid in json.loads(r["ids"])}


def save(user_id, name):
    """Saves the current party (its order too) under `name`; the same name overwrites."""
    name = _clean(name)
    with db() as conn:
        rows = conn.execute("SELECT id, held_item FROM pokedex WHERE user_id = ? AND slot IS NOT NULL ORDER BY slot",
                            (user_id,)).fetchall()
        ids = [r["id"] for r in rows]
        held = {str(r["id"]): _real(r["held_item"]) for r in rows}
        if not ids:
            raise TeamError("Your party is empty.")
        known = conn.execute("SELECT 1 FROM saved_teams WHERE user_id = ? AND name = ?", (user_id, name)).fetchone()
        count = conn.execute("SELECT COUNT(*) FROM saved_teams WHERE user_id = ?", (user_id,)).fetchone()[0]
        if not known and count >= MAX_TEAMS:
            raise TeamError(f"You can save up to {MAX_TEAMS} teams: delete one first.")
        conn.execute("INSERT INTO saved_teams (user_id, name, ids, items) VALUES (?, ?, ?, ?) "
                     "ON CONFLICT(user_id, name) DO UPDATE SET ids = excluded.ids, items = excluded.items",
                     (user_id, name, json.dumps(ids), json.dumps(held)))
    return name


def delete(user_id, name):
    with db() as conn:
        conn.execute("DELETE FROM saved_teams WHERE user_id = ? AND name = ?", (user_id, name))


def load(user_id, name):
    """Puts the saved team in the party, with its held items. Returns (how many came out, how many are gone, the
    item slugs that couldn't be found for it)."""
    from pokebot.activity_versus import busy
    if busy(user_id):
        raise TeamError("Finish your current battle or trade first!")
    with db() as conn:
        row = conn.execute("SELECT ids, items FROM saved_teams WHERE user_id = ? AND name = ?", (user_id, name)).fetchone()
        if not row:
            raise TeamError("That team doesn't exist anymore.")
        owned = {r["id"]: r for r in conn.execute("SELECT id, slot, box_slot, held_item FROM pokedex WHERE user_id = ?",
                                                  (user_id,))}
        wanted = [pid for pid in json.loads(row["ids"]) if pid in owned][:6]
        gone = len(json.loads(row["ids"])) - len(wanted)
        if not wanted:
            raise TeamError("None of that team's Pokemon are yours anymore.")
        for pid, r in owned.items():                       # the others in the party go to the box, items to the bag
            if r["slot"] is not None and pid not in wanted:
                conn.execute("UPDATE pokedex SET slot = NULL, box_slot = ? WHERE user_id = ? AND id = ?",
                             (first_free_box_slot(conn, user_id), user_id, pid))
                if strip_item(conn, user_id, pid):
                    owned[pid] = {**dict(r), "held_item": None}
        top = conn.execute("SELECT COALESCE(MAX(box_slot), 0) FROM pokedex WHERE user_id = ?", (user_id,)).fetchone()[0]
        for n, pid in enumerate(wanted, start=1):          # parked past the box's end, so no two share a place meanwhile
            conn.execute("UPDATE pokedex SET slot = NULL, box_slot = ? WHERE user_id = ? AND id = ?", (top + n, user_id, pid))
        for n, pid in enumerate(wanted, start=1):
            conn.execute("UPDATE pokedex SET slot = ?, box_slot = NULL WHERE user_id = ? AND id = ?", (n, user_id, pid))
        missing = _restore_items(conn, user_id, wanted, json.loads(row["items"]) if row["items"] else None, owned)
    return len(wanted), gone, missing


def _restore_items(conn, user_id, wanted, saved, owned):
    """Gives each member the item it held when the team was saved (None = nothing): from the bag first, else taken off
    another of the trainer's Pokemon outside the team. What it holds now goes back to the bag. Returns the missing slugs."""
    if saved is None:                                      # a team saved before items were remembered
        return []
    held = {pid: owned[pid]["held_item"] for pid in owned}
    plan = {pid: _real(saved[str(pid)]) for pid in wanted if str(pid) in saved}
    for pid, want in plan.items():                         # first everything that changes goes back to the bag, so
        now = _real(held[pid])                             # members can swap items between them
        if now and now != want:
            add_item(conn, user_id, now, 1)
            conn.execute("UPDATE pokedex SET held_item = NULL WHERE user_id = ? AND id = ?", (user_id, pid))
            held[pid] = None
    missing = []
    for pid, want in plan.items():
        if not want or _real(held[pid]) == want:
            continue
        got = remove_item(conn, user_id, want, 1)
        if not got:
            donor = next((o for o in owned if o not in plan and held.get(o) == want), None)
            if donor is not None:
                conn.execute("UPDATE pokedex SET held_item = NULL WHERE user_id = ? AND id = ?", (user_id, donor))
                held[donor], got = None, True
        if got:
            conn.execute("UPDATE pokedex SET held_item = ? WHERE user_id = ? AND id = ?", (want, user_id, pid))
            held[pid] = want
        else:
            missing.append(want)
    return missing
