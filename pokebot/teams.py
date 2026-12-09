"""Saved teams: a trainer keeps up to MAX_TEAMS parties by name ("raid", "ranked", "explore"...) and puts one back
in a tap. Loading sends the party Pokemon that aren't in the team to the box and brings the team's ones out of it, in
the saved order; a saved Pokemon that was released, sold, traded or given away since is skipped.
"""

from __future__ import annotations

import json

from pokebot.database import db
from pokebot.ownership import first_free_box_slot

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
        ids = [r["id"] for r in conn.execute("SELECT id FROM pokedex WHERE user_id = ? AND slot IS NOT NULL ORDER BY slot",
                                             (user_id,))]
        if not ids:
            raise TeamError("Your party is empty.")
        known = conn.execute("SELECT 1 FROM saved_teams WHERE user_id = ? AND name = ?", (user_id, name)).fetchone()
        count = conn.execute("SELECT COUNT(*) FROM saved_teams WHERE user_id = ?", (user_id,)).fetchone()[0]
        if not known and count >= MAX_TEAMS:
            raise TeamError(f"You can save up to {MAX_TEAMS} teams: delete one first.")
        conn.execute("INSERT INTO saved_teams (user_id, name, ids) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id, name) DO UPDATE SET ids = excluded.ids", (user_id, name, json.dumps(ids)))
    return name


def delete(user_id, name):
    with db() as conn:
        conn.execute("DELETE FROM saved_teams WHERE user_id = ? AND name = ?", (user_id, name))


def load(user_id, name):
    """Puts the saved team in the party. Returns (how many came out, how many are gone)."""
    from pokebot.activity_versus import busy
    if busy(user_id):
        raise TeamError("Finish your current battle or trade first!")
    with db() as conn:
        row = conn.execute("SELECT ids FROM saved_teams WHERE user_id = ? AND name = ?", (user_id, name)).fetchone()
        if not row:
            raise TeamError("That team doesn't exist anymore.")
        owned = {r["id"]: r for r in conn.execute("SELECT id, slot, box_slot FROM pokedex WHERE user_id = ?", (user_id,))}
        wanted = [pid for pid in json.loads(row["ids"]) if pid in owned][:6]
        gone = len(json.loads(row["ids"])) - len(wanted)
        if not wanted:
            raise TeamError("None of that team's Pokemon are yours anymore.")
        for pid, r in owned.items():                       # the others in the party go to the box
            if r["slot"] is not None and pid not in wanted:
                conn.execute("UPDATE pokedex SET slot = NULL, box_slot = ? WHERE user_id = ? AND id = ?",
                             (first_free_box_slot(conn, user_id), user_id, pid))
        top = conn.execute("SELECT COALESCE(MAX(box_slot), 0) FROM pokedex WHERE user_id = ?", (user_id,)).fetchone()[0]
        for n, pid in enumerate(wanted, start=1):          # parked past the box's end, so no two share a place meanwhile
            conn.execute("UPDATE pokedex SET slot = NULL, box_slot = ? WHERE user_id = ? AND id = ?", (top + n, user_id, pid))
        for n, pid in enumerate(wanted, start=1):
            conn.execute("UPDATE pokedex SET slot = ?, box_slot = NULL WHERE user_id = ? AND id = ?", (n, user_id, pid))
    return len(wanted), gone
