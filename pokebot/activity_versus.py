"""Phase 5 of the Activity: playing with other trainers.

- Lobby: who else has this Activity open (same Discord Activity instance: the same call or chat), kept by a ping the
  Activity sends every few seconds.
- Challenges and trades: the bot's own ChallengeView / TradeView, posted once and shown on both players' screens
  (Screen.mirror), so both see and answer the same thing. Accepting a challenge starts the usual trainer battle, which
  goes to each player's "DMs", i.e. their Activity screen.
- Ranked: `!ranked` itself (activity_play.START_COMMANDS); the match it finds is played on the Activity screen too,
  against anyone in the global queue, Discord players included.

Discord expires a challenge after a minute and a trade after a while without answers; nothing does that for messages
that only live in the Activity, so expire() does it.
"""

from __future__ import annotations

import time

from pokebot import activity_play as play
from pokebot.checks import ACTIVE_BATTLES, TRADES
from pokebot.database import db
from pokebot.i18n import tr

LOBBY = {}                              # user id -> {"name", "instance", "seen"}
LOBBY_TTL = 25                          # seconds without a ping before a player leaves the lobby
INVITES = []                            # [{"view", "kind", "created", "message", "from", "to"}]
CHALLENGE_TTL = 60                      # like ChallengeView(timeout=60)
TRADE_WAIT_TTL = 120                    # a trade nobody accepted
TRADE_IDLE_TTL = 600                    # an accepted trade with no changes (like TradeView's 600)


def busy(user_id):
    return user_id in ACTIVE_BATTLES or user_id in TRADES


def ping(user_id, name, instance):
    """Marks the player present and returns the other players in the same Activity instance."""
    now = time.time()
    LOBBY[user_id] = {"name": name, "instance": str(instance or "")[:80], "seen": now}
    for uid, entry in list(LOBBY.items()):
        if now - entry["seen"] > LOBBY_TTL:
            LOBBY.pop(uid, None)
    mine = LOBBY[user_id]["instance"]
    return [{"id": str(uid), "name": entry["name"], "busy": busy(uid)}
            for uid, entry in sorted(LOBBY.items(), key=lambda kv: kv[1]["name"].lower())
            if uid != user_id and entry["instance"] == mine]


def pending_for(user_id):
    """The open challenge / trade invitation someone sent this player, if any."""
    for inv in INVITES:
        if inv["to"] == user_id and not _answered(inv):
            return {"kind": inv["kind"], "from": inv["from_name"]}
    return None


def _answered(inv):
    view = inv["view"]
    if inv["kind"] == "challenge":
        return view.done
    return view.session.done or view.session.accepted


def _check_pair(user_id, target_id, lang):
    """Why these two can't play together right now, or None."""
    if target_id == user_id:
        return tr("Usage: `!challenge @someone` (another trainer, not yourself or a bot).", lang)
    if target_id not in LOBBY or user_id not in LOBBY or LOBBY[target_id]["instance"] != LOBBY[user_id]["instance"]:
        return tr("That trainer isn't in the Activity anymore.", lang)
    if busy(user_id):
        return tr("Finish your current battle or trade first!", lang)
    if busy(target_id):
        return tr(f"**{LOBBY[target_id]['name']}** is busy right now (battle or trade).", lang)
    if any(inv["from"] == user_id and not _answered(inv) for inv in INVITES):
        return tr("You already have an open challenge. Wait for an answer first.", lang)
    with db() as conn:
        for uid in (user_id, target_id):
            if not conn.execute("SELECT 1 FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6", (uid,)).fetchone():
                return tr("You are not registered yet. Use `!register` first.", lang) if uid == user_id else \
                    tr(f"**{LOBBY[target_id]['name']}**'s party is empty.", lang)
    return None


def _post_shared(screen_a, screen_b, view, content=None, embed=None):
    msg = screen_a.post(content=content, embed=embed, view=view)
    screen_b.mirror(msg)
    view.message = msg
    return msg


async def challenge(user_id, name, target_id, lang):
    """A trainer battle challenge to someone in the lobby. Returns (status, state)."""
    from pokebot.pvp import CHALLENGES, ChallengeView
    problem = _check_pair(user_id, target_id, lang)
    me = play.screen_for(user_id, name)
    if problem:
        return 409, {**play.state_json(me, lang), "notes": [problem]}
    them = play.screen_for(target_id, LOBBY[target_id]["name"])
    async with me.lock:
        await play.settle_panel(me)
        me.hunt = None
        view = ChallengeView(me.channel, me.user, them.user)
        CHALLENGES[user_id] = view
        msg = _post_shared(me, them, view, content=(
            f"{them.user.mention}, **{me.user.display_name}** challenges you to a trainer battle! "
            f"Full parties, no items, nothing is lost except bragging rights."))
        INVITES.append({"view": view, "kind": "challenge", "created": time.time(), "message": msg, "from": user_id,
                        "from_name": name, "to": target_id})
        return 200, play.state_json(me, lang)


async def trade(user_id, name, target_id, lang):
    """A trade with someone in the lobby (TradeView: accept, both offer, both confirm). Returns (status, state)."""
    from pokebot.trading import TradeSession, TradeView
    problem = _check_pair(user_id, target_id, lang)
    me = play.screen_for(user_id, name)
    if problem:
        return 409, {**play.state_json(me, lang), "notes": [problem]}
    them = play.screen_for(target_id, LOBBY[target_id]["name"])
    async with me.lock:
        await play.settle_panel(me)
        me.hunt = None
        session = TradeSession(me.user, them.user)
        view = TradeView(session)
        session.view = view
        TRADES[user_id] = TRADES[target_id] = session
        msg = _post_shared(me, them, view, embed=view.make_embed())
        INVITES.append({"view": view, "kind": "trade", "created": time.time(), "message": msg, "from": user_id,
                        "from_name": name, "to": target_id})
        return 200, play.state_json(me, lang)


async def expire(now=None):
    """Ends challenges nobody answered and trades left alone, the way Discord's timeouts would."""
    now = now if now is not None else time.time()
    for inv in list(INVITES):
        view = inv["view"]
        if inv["kind"] == "challenge":
            if view.done:
                INVITES.remove(inv)
            elif now - inv["created"] > CHALLENGE_TTL:
                INVITES.remove(inv)
                await view.on_timeout()
            continue
        session = view.session
        if session.done:
            INVITES.remove(inv)
            continue
        idle = now - max(inv["created"], inv["message"].edited)
        if idle > (TRADE_IDLE_TTL if session.accepted else TRADE_WAIT_TTL):
            INVITES.remove(inv)
            await view.on_timeout()
