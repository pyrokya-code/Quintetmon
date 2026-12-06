"""Push notifications for the apps: the Android app through Firebase Cloud Messaging (FCM HTTP v1), the Windows app
through an inbox it checks every minute while it runs (open or in the tray) and shows as Windows notifications.

The app registers its device token (POST /api/push/register) after the player allows notifications; every alert the
bot sends (alerts.send_alert: a legendary, the world boss, the daily reward, a rematch, a raid, friends) also goes to
that player's phones, in their language, following the same on/off switches in Profile. Players who signed in with
Google only (no Discord DMs) get their alerts this way.

The Windows app registers a random id of its own (platform "desktop") and polls GET /api/push/inbox; an alert for a
player with a Windows app seen in the last DESKTOP_STALE seconds is queued in push_inbox (kept INBOX_KEEP seconds, shown
only if it is younger than INBOX_FRESH when the app picks it up).

Configuration (.env): FCM_CREDENTIALS = the path to the Firebase service account key (Project settings > Service
accounts > Generate new private key). It is a secret: it stays on the bot's computer. Without it, nothing is sent.
"""

from __future__ import annotations

import asyncio
import json
import os
import time

from pokebot.config import LOGGER
from pokebot.database import db

FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
_CREDS = {"creds": None, "project": None}
DESKTOP_STALE = 14 * 86400       # a Windows app not seen for this long gets nothing queued (it was uninstalled)
INBOX_KEEP = 86400               # queued alerts are deleted after a day
INBOX_FRESH = 3600               # an app that was off doesn't pop up alerts older than this when it starts again


def _tables(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS push_tokens (token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, "
                 "platform TEXT, updated INTEGER NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS push_inbox (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, "
                 "title TEXT NOT NULL, body TEXT NOT NULL, at INTEGER NOT NULL)")


def register(user_id, token, platform="android", now=None):
    """Remembers a device's token for this player (a token moves to whoever signed in on that phone last)."""
    token = str(token or "").strip()
    if not token or len(token) > 4096:
        return False
    with db() as conn:
        _tables(conn)
        conn.execute("INSERT INTO push_tokens (token, user_id, platform, updated) VALUES (?, ?, ?, ?) "
                     "ON CONFLICT(token) DO UPDATE SET user_id = excluded.user_id, updated = excluded.updated",
                     (token, int(user_id), platform, int(now or time.time())))
    return True


def unregister(token):
    with db() as conn:
        _tables(conn)
        conn.execute("DELETE FROM push_tokens WHERE token = ?", (token,))


def tokens_of(user_id, platform=None, now=None):
    """This player's devices (all of them, or one platform's). Windows apps not seen for DESKTOP_STALE don't count."""
    since = int(now or time.time()) - DESKTOP_STALE
    with db() as conn:
        _tables(conn)
        rows = conn.execute("SELECT token, platform, updated FROM push_tokens WHERE user_id = ?", (user_id,)).fetchall()
    return [r["token"] for r in rows if (platform is None or r["platform"] == platform)
            and not (r["platform"] == "desktop" and r["updated"] < since)]


def queue(user_id, title, body, now=None):
    """An alert into the player's inbox, for their Windows apps to pick up."""
    now = int(now or time.time())
    with db() as conn:
        _tables(conn)
        conn.execute("DELETE FROM push_inbox WHERE at < ?", (now - INBOX_KEEP,))
        conn.execute("INSERT INTO push_inbox (user_id, title, body, at) VALUES (?, ?, ?, ?)",
                     (user_id, title[:120], body[:500], now))


def inbox(user_id, token, after=None, now=None):
    """What a Windows app hasn't shown yet: {"last": newest id, "items": [{id, title, body}]}. Without `after` (the app
    just started) nothing is replayed, only where to start from. Each check also says the app is still installed."""
    now = int(now or time.time())
    with db() as conn:
        _tables(conn)
        conn.execute("UPDATE push_tokens SET updated = ? WHERE token = ? AND user_id = ?", (now, str(token or ""), user_id))
        last = conn.execute("SELECT COALESCE(MAX(id), 0) AS m FROM push_inbox WHERE user_id = ?", (user_id,)).fetchone()["m"]
        if after is None:
            return {"last": last, "items": []}
        rows = conn.execute("SELECT id, title, body FROM push_inbox WHERE user_id = ? AND id > ? AND at >= ? ORDER BY id",
                            (user_id, int(after), now - INBOX_FRESH)).fetchall()
    return {"last": max(last, int(after)), "items": [dict(r) for r in rows]}


def configured():
    path = os.getenv("FCM_CREDENTIALS", "").strip()
    return bool(path) and os.path.exists(path)


def _access_token():
    """A short-lived OAuth token for FCM from the service account key (refreshed when it expires)."""
    from google.auth.transport.requests import Request
    from google.oauth2 import service_account
    if _CREDS["creds"] is None:
        path = os.getenv("FCM_CREDENTIALS", "").strip()
        _CREDS["creds"] = service_account.Credentials.from_service_account_file(path, scopes=[FCM_SCOPE])
        with open(path, encoding="utf-8") as f:
            _CREDS["project"] = json.load(f).get("project_id")
    creds = _CREDS["creds"]
    if not creds.valid:
        creds.refresh(Request())
    return creds.token, _CREDS["project"]


async def send(user_id, title, body):
    """Pushes one notification to every device of this player: queued once for their Windows apps, sent to each phone
    through Firebase. Returns how many devices it reached. Tokens Firebase says are gone (the app was uninstalled) are
    forgotten."""
    desktops = tokens_of(user_id, "desktop")
    if desktops:
        queue(user_id, title, body)
    tokens = [t for t in tokens_of(user_id) if t not in desktops]
    if not tokens or not configured():
        return len(desktops)
    try:
        access, project = await asyncio.to_thread(_access_token)
    except Exception as e:
        LOGGER.warning("Push: no Firebase access (%s)", e)
        return len(desktops)
    from pokebot.api import get_session
    session = await get_session()
    url = f"https://fcm.googleapis.com/v1/projects/{project}/messages:send"
    sent = len(desktops)
    for token in tokens:
        message = {"message": {"token": token, "notification": {"title": title[:120], "body": body[:500]},
                               "android": {"priority": "high", "notification": {"channel_id": "alerts"}}}}
        try:
            async with session.post(url, json=message, headers={"Authorization": f"Bearer {access}"}) as r:
                if r.status == 200:
                    sent += 1
                elif r.status in (404, 400):
                    text = await r.text()
                    if "UNREGISTERED" in text or "INVALID_ARGUMENT" in text and "token" in text.lower():
                        unregister(token)
                else:
                    LOGGER.info("Push to %s failed: HTTP %s", user_id, r.status)
        except Exception as e:
            LOGGER.info("Push to %s failed: %s", user_id, e)
    return sent
