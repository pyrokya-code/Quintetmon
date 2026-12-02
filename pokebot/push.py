"""Push notifications for the Android app, through Firebase Cloud Messaging (FCM HTTP v1).

The app registers its device token (POST /api/push/register) after the player allows notifications; every alert the
bot sends (alerts.send_alert: a legendary, the world boss, the daily reward, a rematch, a raid, friends) also goes to
that player's phones, in their language, following the same on/off switches in Profile. Players who signed in with
Google only (no Discord DMs) get their alerts this way.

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


def _tables(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS push_tokens (token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, "
                 "platform TEXT, updated INTEGER NOT NULL)")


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


def tokens_of(user_id):
    with db() as conn:
        _tables(conn)
        return [r["token"] for r in conn.execute("SELECT token FROM push_tokens WHERE user_id = ?", (user_id,))]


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
    """Pushes one notification to every phone of this player. Returns how many accepted it. Tokens Firebase says are
    gone (the app was uninstalled) are forgotten."""
    tokens = tokens_of(user_id)
    if not tokens or not configured():
        return 0
    try:
        access, project = await asyncio.to_thread(_access_token)
    except Exception as e:
        LOGGER.warning("Push: no Firebase access (%s)", e)
        return 0
    from pokebot.api import get_session
    session = await get_session()
    url = f"https://fcm.googleapis.com/v1/projects/{project}/messages:send"
    sent = 0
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
