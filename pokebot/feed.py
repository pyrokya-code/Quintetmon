"""The global feed on Home: what every trainer just achieved, newest first ("Siegleicht caught Rayquaza!").

    catch     a legendary / mythical (builder's is_legendary) or a shiny caught in battle
    hatch     a shiny hatched from an egg
    champion  the Elite Four beaten (the Champion fell)
    title     an epic or legendary title unlocked by playing (titles.check; never one given by hand)

Kept in the `feed` table (the newest KEEP), wiped at point zero. post() never raises: a feed line must never break
a catch. The screen builds the sentence in the reader's language (app.js `feed_*`).
"""

from __future__ import annotations

import json
import time

from pokebot.config import LOGGER
from pokebot.database import db

KEEP = 100
SHOWN = 15
TITLE_TIERS = ("epic", "legendary", "mythical")


def _table(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS feed (id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, "
                 "user_id INTEGER NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL)")


def post(user_id, kind, now=None, **data):
    try:
        with db() as conn:
            _table(conn)
            conn.execute("INSERT INTO feed (at, user_id, kind, data) VALUES (?, ?, ?, ?)",
                         (time.time() if now is None else now, int(user_id), kind, json.dumps(data)))
            conn.execute("DELETE FROM feed WHERE id NOT IN (SELECT id FROM feed ORDER BY id DESC LIMIT ?)", (KEEP,))
    except Exception as e:
        LOGGER.warning("feed post %s for %s: %s", kind, user_id, e)
    try:
        from pokebot.announce import from_feed                          # and to the official Discord's channel
        from_feed(user_id, kind, data)
    except Exception as e:
        LOGGER.warning("announce %s for %s: %s", kind, user_id, e)


def _species(poke):
    return poke.get("species") or poke.get("name") or "?"


def worth(poke):
    """A catch Home's feed posts: a legendary / mythical or a shiny."""
    return bool(poke.get("shiny") or poke.get("is_legendary"))


def caught(user_id, poke, dex, mon=None):
    """A Pokemon caught in battle: posted when it's a legendary / mythical or a shiny. `mon`: its summary snapshot
    (activity_api.battle_mon_snapshot), opened when the line is tapped."""
    if worth(poke):
        post(user_id, "catch", species=_species(poke), dex=dex, shiny=bool(poke.get("shiny")),
             legendary=bool(poke.get("is_legendary")), mon=mon)


def hatched(user_id, poke, mon=None):
    if poke.get("shiny"):
        post(user_id, "hatch", species=_species(poke), dex=poke.get("id"), shiny=True, mon=mon)


def champion(user_id, rematch=False):
    post(user_id, "champion", rematch=bool(rematch))


def titles(user_id, keys):
    from pokebot.titles import TITLES
    for k in keys:
        if TITLES.get(k, {}).get("tier") in TITLE_TIERS:
            post(user_id, "title", key=k)


def recent(viewer=None, lang="en", limit=SHOWN, user=None):
    """The newest lines for the screen: [{kind, at, who, me, ...}] with names in `lang` (ids stay on the server)."""
    from pokebot.api import species_label
    from pokebot.i18n import tr
    from pokebot.titles import TITLES, shown
    with db() as conn:
        _table(conn)
        where, args = ("WHERE f.user_id = ? ", (user,)) if user is not None else ("", ())    # (one trainer's: their profile)
        rows = conn.execute("SELECT f.at, f.user_id, f.kind, f.data, t.name FROM feed f "
                            f"JOIN trainers t ON t.user_id = f.user_id {where}ORDER BY f.id DESC LIMIT ?", (*args, limit)).fetchall()
    out = []
    for r in rows:
        data = json.loads(r["data"])
        line = {"kind": r["kind"], "at": r["at"], "who": r["name"] or "?", "me": r["user_id"] == viewer}
        if "species" in data:
            line["species"] = tr(species_label(data["species"]), lang)
            line["shiny"] = bool(data.get("shiny"))
            line["legendary"] = bool(data.get("legendary"))
            if data.get("dex"):
                from pokebot.activity_api import dex_sprite
                line["sprite"] = dex_sprite(data["dex"], line["shiny"])
            if data.get("mon"):
                line["mon"] = data["mon"]
        if r["kind"] == "title":
            if data.get("key") not in TITLES:
                continue
            line["title"] = shown(data["key"])
        if r["kind"] == "champion":
            line["rematch"] = bool(data.get("rematch"))
        out.append(line)
    return out
