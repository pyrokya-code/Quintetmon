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

Remote invitations: a trainer who isn't in this Activity can be found by name (find) and invited all the same. They
get a DM with a Play button, and the invitation waits REMOTE_TTL for them to open the Activity and answer it.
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
REMOTE_TTL = 600                        # an invitation to someone who isn't in the Activity: time to open it and answer


def busy(user_id):
    return user_id in ACTIVE_BATTLES or user_id in TRADES


def ping(user_id, name, instance):
    """Marks the player present and returns the other players in the same Activity instance."""
    now = time.time()
    was = LOBBY.get(user_id)
    LOBBY[user_id] = {"name": name, "instance": str(instance or "")[:80], "seen": now}
    if was is None or now - was["seen"] > LOBBY_TTL:          # just came online: friends who asked get a DM
        try:
            from pokebot.alerts import friend_online
            friend_online(user_id, name, now)
        except Exception:
            pass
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


def _name(user_id):
    entry = LOBBY.get(user_id)
    if entry:
        return entry["name"]
    from pokebot.activity_actions import trainer_name
    return trainer_name(user_id)


def find(user_id, text, limit=8):
    """Trainers whose name matches `text` (exact ones first), for a remote invitation: [{"id", "name", "busy"}]."""
    text = (text or "").strip()[:40]
    if len(text) < 2:
        return []
    with db() as conn:
        rows = conn.execute(
            "SELECT user_id, name FROM trainers WHERE user_id != ? AND (LOWER(name) = LOWER(?) OR LOWER(name) LIKE LOWER(?)) "
            "ORDER BY LOWER(name) != LOWER(?), name LIMIT ?", (user_id, text, f"%{text}%", text, limit)).fetchall()
    return [{"id": str(r["user_id"]), "name": r["name"], "busy": busy(r["user_id"])} for r in rows]


def _check_pair(user_id, target_id, lang, remote=False):
    """Why these two can't play together right now, or None. `remote`: the other one doesn't have to be here."""
    if target_id == user_id:
        return tr("Usage: `!challenge @someone` (another trainer, not yourself or a bot).", lang)
    here = target_id in LOBBY and user_id in LOBBY and LOBBY[target_id]["instance"] == LOBBY[user_id]["instance"]
    if not here and not remote:
        return tr("That trainer isn't in the Activity anymore.", lang)
    if busy(user_id):
        return tr("Finish your current battle or trade first!", lang)
    if busy(target_id):
        return tr(f"**{_name(target_id)}** is busy right now (battle or trade).", lang)
    if any(inv["from"] == user_id and not _answered(inv) for inv in INVITES):
        return tr("You already have an open challenge. Wait for an answer first.", lang)
    with db() as conn:
        for uid in (user_id, target_id):
            if not conn.execute("SELECT 1 FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6", (uid,)).fetchone():
                return tr("You are not registered yet. Use `!register` first.", lang) if uid == user_id else \
                    tr(f"**{_name(target_id)}**'s party is empty.", lang)
    return None


def _post_shared(screen_a, screen_b, view, content=None, embed=None):
    msg = screen_a.post(content=content, embed=embed, view=view)
    screen_b.mirror(msg)
    view.message = msg
    return msg


def _remote(user_id, target_id):
    """True when the other trainer isn't in this Activity right now."""
    return not (target_id in LOBBY and user_id in LOBBY and LOBBY[target_id]["instance"] == LOBBY[user_id]["instance"])


def _tell(target_id, kind, from_name):
    """The DM a remote invitation sends (with the Play button)."""
    from pokebot.alerts import _spawn, send_alert
    if kind == "challenge":
        _spawn(send_alert(target_id, f"{from_name} challenges you to a battle!",
                          "Open Quintetmon within 10 minutes to accept it (Friends tab)."))
    else:
        _spawn(send_alert(target_id, f"{from_name} wants to trade with you!",
                          "Open Quintetmon within 10 minutes to answer (Friends tab)."))


async def challenge(user_id, name, target_id, lang, remote=False):
    """A trainer battle challenge to someone in the lobby (or, `remote`, anyone). Returns (status, state)."""
    from pokebot.pvp import CHALLENGES, ChallengeView
    problem = _check_pair(user_id, target_id, lang, remote)
    me = play.screen_for(user_id, name)
    if problem:
        return 409, {**play.state_json(me, lang), "notes": [problem]}
    far = _remote(user_id, target_id)
    them = play.screen_for(target_id, _name(target_id))
    async with me.lock:
        await play.settle_panel(me)
        me.hunt = None
        view = ChallengeView(me.channel, me.user, them.user)
        CHALLENGES[user_id] = view
        msg = _post_shared(me, them, view, content=(
            f"{them.user.mention}, **{me.user.display_name}** challenges you to a trainer battle! "
            f"Full parties, no items, nothing is lost except bragging rights."))
        INVITES.append({"view": view, "kind": "challenge", "created": time.time(), "message": msg, "from": user_id,
                        "from_name": name, "to": target_id, "ttl": REMOTE_TTL if far else CHALLENGE_TTL})
        if far:
            _tell(target_id, "challenge", name)
        return 200, play.state_json(me, lang)


async def trade(user_id, name, target_id, lang, remote=False):
    """A trade with someone in the lobby (or, `remote`, anyone) (TradeView: accept, both offer, both confirm).
    Returns (status, state)."""
    from pokebot.trading import TradeSession, TradeView
    problem = _check_pair(user_id, target_id, lang, remote)
    me = play.screen_for(user_id, name)
    if problem:
        return 409, {**play.state_json(me, lang), "notes": [problem]}
    far = _remote(user_id, target_id)
    them = play.screen_for(target_id, _name(target_id))
    async with me.lock:
        await play.settle_panel(me)
        me.hunt = None
        session = TradeSession(me.user, them.user)
        view = TradeView(session)
        session.view = view
        TRADES[user_id] = TRADES[target_id] = session
        msg = _post_shared(me, them, view, embed=view.make_embed())
        INVITES.append({"view": view, "kind": "trade", "created": time.time(), "message": msg, "from": user_id,
                        "from_name": name, "to": target_id, "ttl": REMOTE_TTL if far else None})
        if far:
            _tell(target_id, "trade", name)
        return 200, play.state_json(me, lang)


async def expire(now=None):
    """Ends challenges nobody answered and trades left alone, the way Discord's timeouts would."""
    now = now if now is not None else time.time()
    for inv in list(INVITES):
        view = inv["view"]
        if inv["kind"] == "challenge":
            if view.done:
                INVITES.remove(inv)
            elif now - inv["created"] > (inv.get("ttl") or CHALLENGE_TTL):
                INVITES.remove(inv)
                await view.on_timeout()
            continue
        session = view.session
        if session.done:
            INVITES.remove(inv)
            continue
        idle = now - max(inv["created"], inv["message"].edited)
        if idle > (TRADE_IDLE_TTL if session.accepted else inv.get("ttl") or TRADE_WAIT_TTL):
            INVITES.remove(inv)
            await view.on_timeout()
