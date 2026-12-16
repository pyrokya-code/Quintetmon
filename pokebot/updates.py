"""Game updates in the official Discord's updates channel (announce kind "updates", picked in the dev panel).

The text lives in changelog.py (ENTRIES, oldest first). On every boards.board_loop tick, post_new() sends each entry
that was never posted, in order, as one message with two embeds (English, then Spanish), and edits a posted one whose
text changed since (a typo fix). Nothing goes out without a picked channel. Posted entries are remembered in
announce_settings ("updates_posted": {entry id: [channel id, message id, text signature]}), so a restart, a reload or
picking another channel never posts anything twice: a new channel only gets the entries added after the switch.
A message deleted by hand is left deleted.
"""

from __future__ import annotations

import hashlib
import json

import discord

from pokebot.config import LOGGER
from pokebot.database import db

MARK = "updates_posted"
COLORS = {"en": 0x5865F2, "es": 0xEB459E}
LIMITS = {"title": 256, "description": 4096, "message": 6000}     # Discord's embed limits
_busy = [False]


def entries():
    from pokebot.changelog import ENTRIES
    return ENTRIES


def _body(text):
    return "\n".join(line.strip() for line in str(text).strip().splitlines())


def embeds_for(entry):
    out = []
    for lang in ("en", "es"):
        title, body = entry[lang]
        out.append(discord.Embed(title=title, description=_body(body), color=COLORS[lang]))
    return out


def sig(entry):
    return hashlib.sha256(json.dumps([entry["en"], entry["es"]], ensure_ascii=False).encode()).hexdigest()[:16]


def problems(items=None):
    """What's wrong with the changelog (tests): ids, both languages, Discord's sizes."""
    out, seen = [], set()
    for e in entries() if items is None else items:
        eid = e.get("id")
        if not eid or eid in seen:
            out.append(f"bad or repeated id {eid!r}")
        seen.add(eid)
        total = 0
        for lang in ("en", "es"):
            pair = e.get(lang)
            if not (isinstance(pair, tuple) and len(pair) == 2 and all(str(x).strip() for x in pair)):
                out.append(f"{eid}: {lang} must be (title, body)")
                continue
            title, body = pair[0], _body(pair[1])
            if len(title) > LIMITS["title"] or len(body) > LIMITS["description"]:
                out.append(f"{eid}: {lang} too long")
            total += len(title) + len(body)
        if total > LIMITS["message"]:
            out.append(f"{eid}: over {LIMITS['message']} characters in one message")
    return out


def _load():
    from pokebot.announce import _get, _table
    with db() as conn:
        _table(conn)
        raw = _get(conn, MARK)
    try:
        return json.loads(raw) if raw else {}
    except ValueError:
        return {}


def _save(posted):
    from pokebot.announce import _set, _table
    with db() as conn:
        _table(conn)
        _set(conn, MARK, json.dumps(posted))


async def post_new():
    """Posts the entries never posted and edits changed ones. Returns {"posted": n, "edited": n}, or None when there is
    no channel or a run is going on. Stops at the first failure (tried again on the next tick)."""
    from pokebot.announce import _channel, wanted
    channel_id = wanted("updates")
    if channel_id is None or _busy[0]:
        return None
    _busy[0] = True
    done = {"posted": 0, "edited": 0}
    try:
        posted = _load()
        channel = None
        for entry in entries():
            mark = posted.get(entry["id"])
            if mark and mark[2] == sig(entry):
                continue
            if mark and int(mark[0]) != channel_id:                # posted in an earlier channel: not again
                continue
            if channel is None:
                channel = await _channel(channel_id)
            if mark:
                try:
                    await channel.get_partial_message(int(mark[1])).edit(embeds=embeds_for(entry))
                    done["edited"] += 1
                except discord.NotFound:
                    pass                                         # deleted by hand: stays deleted
                posted[entry["id"]] = [mark[0], mark[1], sig(entry)]
            else:
                message = await channel.send(embeds=embeds_for(entry), allowed_mentions=discord.AllowedMentions.none())
                posted[entry["id"]] = [channel_id, message.id, sig(entry)]
                done["posted"] += 1
            _save(posted)
    except Exception as e:
        LOGGER.warning("Updates channel: %s", e)
    finally:
        _busy[0] = False
    if done["posted"] or done["edited"]:
        LOGGER.info("Updates channel: %d posted, %d edited", done["posted"], done["edited"])
    return done
