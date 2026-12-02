"""Logging in outside Discord (the Android app and plain browsers): Discord or Google, through the browser.

  GET  /auth/{discord|google}/start[?app=1][&link=<session>]   -> the provider's sign-in page
  GET  /auth/{discord|google}/callback?code=..&state=..        -> back from it: an app token, then
         the app (quintetmon://auth?token=..) or this site (/?token=..)
  POST /api/app-session {"token"}                               -> a session for the other calls (like /api/token)

Accounts: a Discord login is the Discord user (the same account as inside Discord). A Google login is the account the
Google identity is linked to; the first time, it gets a new account of its own (an id from GOOGLE_ID_BASE up, far from
Discord's ids and from the ranked bots' negative ones). A trainer already logged in can link Google to their account
(`link` = their session): then Google opens that same account, on the phone too. Only the provider's subject id is
stored, no e-mail.

App tokens (app_tokens, stored hashed) last APP_TOKEN_DAYS and survive restarts and !reload, so the app doesn't ask
to log in again; sessions still live in memory like the Activity's.

Configuration (.env): DISCORD_CLIENT_SECRET (already used by the Activity), GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET
(a Google Cloud "Web application" OAuth client), and the redirect address <PUBLIC_URL>/auth/<provider>/callback
registered with both. PUBLIC_URL defaults to the address the request came to (the Tailscale Funnel one).
"""

from __future__ import annotations

import hashlib
import os
import secrets
import time
from urllib.parse import urlencode

from aiohttp import web

from pokebot.config import LOGGER
from pokebot.database import db

APP_SCHEME = "quintetmon"                  # the Android app opens quintetmon://auth?token=...
APP_TOKEN_DAYS = 60
STATE_TTL = 600                            # a sign-in has 10 minutes to come back
GOOGLE_ID_BASE = 7_000_000_000_000_000_000
PROVIDERS = {
    "discord": {"authorize": "https://discord.com/oauth2/authorize", "token": "https://discord.com/api/v10/oauth2/token",
                "me": "https://discord.com/api/v10/users/@me", "scope": "identify"},
    "google": {"authorize": "https://accounts.google.com/o/oauth2/v2/auth", "token": "https://oauth2.googleapis.com/token",
               "me": "https://openidconnect.googleapis.com/v1/userinfo", "scope": "openid profile"},
}
STATES = {}                                # state -> {"provider", "app", "link" (user id), "at"}


def _tables(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS app_tokens (hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, "
                 "name TEXT, created INTEGER NOT NULL, expires INTEGER NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS google_accounts (sub TEXT PRIMARY KEY, user_id INTEGER NOT NULL UNIQUE, "
                 "linked INTEGER NOT NULL)")


def credentials(provider):
    if provider == "discord":
        from pokebot.activity_api import client_id, client_secret
        return client_id(), client_secret()
    return os.getenv("GOOGLE_CLIENT_ID", "").strip(), os.getenv("GOOGLE_CLIENT_SECRET", "").strip()


def configured(provider):
    cid, secret = credentials(provider)
    return bool(cid and secret)


def public_url(request):
    url = os.getenv("PUBLIC_URL", "").strip().rstrip("/")
    if url:
        return url
    proto = request.headers.get("X-Forwarded-Proto") or ("https" if request.headers.get("Tailscale-Funnel-Request") else request.scheme)
    return f"{proto}://{request.host}"


def redirect_uri(request, provider):
    return f"{public_url(request)}/auth/{provider}/callback"


# ---- accounts ---------------------------------------------------------------------------------------------------------
def google_user(sub, link_to=None, now=None):
    """The account a Google identity opens: the linked one, `link_to` (linking it now), or a new one. Returns
    (user id, error text or None)."""
    now = int(now or time.time())
    with db() as conn:
        _tables(conn)
        row = conn.execute("SELECT user_id FROM google_accounts WHERE sub = ?", (sub,)).fetchone()
        if row:
            if link_to is not None and row["user_id"] != link_to:
                return row["user_id"], "That Google account is already linked to another trainer."
            return row["user_id"], None
        if link_to is not None:
            if conn.execute("SELECT 1 FROM google_accounts WHERE user_id = ?", (link_to,)).fetchone():
                return link_to, "Your account already has a Google account linked."
            conn.execute("INSERT INTO google_accounts (sub, user_id, linked) VALUES (?, ?, ?)", (sub, link_to, now))
            return link_to, None
        top = conn.execute("SELECT MAX(user_id) FROM google_accounts WHERE user_id >= ?", (GOOGLE_ID_BASE,)).fetchone()[0]
        user_id = (top or GOOGLE_ID_BASE) + 1
        conn.execute("INSERT INTO google_accounts (sub, user_id, linked) VALUES (?, ?, ?)", (sub, user_id, now))
        return user_id, None


def has_google(user_id):
    with db() as conn:
        _tables(conn)
        return conn.execute("SELECT 1 FROM google_accounts WHERE user_id = ?", (user_id,)).fetchone() is not None


def is_google_only(user_id):
    """An account made by a Google login (no Discord behind it: no DMs, no Discord-only features)."""
    return user_id is not None and user_id >= GOOGLE_ID_BASE


# ---- app tokens -----------------------------------------------------------------------------------------------------
def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def new_app_token(user_id, name=None, now=None):
    now = int(now or time.time())
    token = secrets.token_urlsafe(32)
    with db() as conn:
        _tables(conn)
        conn.execute("DELETE FROM app_tokens WHERE expires < ?", (now,))
        conn.execute("INSERT INTO app_tokens (hash, user_id, name, created, expires) VALUES (?, ?, ?, ?, ?)",
                     (_hash(token), int(user_id), name, now, now + APP_TOKEN_DAYS * 86400))
    return token


def app_token_user(token, now=None):
    """(user id, name) for a valid app token, or None."""
    now = int(now or time.time())
    if not token:
        return None
    with db() as conn:
        _tables(conn)
        row = conn.execute("SELECT user_id, name, expires FROM app_tokens WHERE hash = ?", (_hash(token),)).fetchone()
    if not row or row["expires"] < now:
        return None
    return row["user_id"], row["name"]


def drop_app_token(token):
    with db() as conn:
        _tables(conn)
        conn.execute("DELETE FROM app_tokens WHERE hash = ?", (_hash(token or ""),))


# ---- the routes -------------------------------------------------------------------------------------------------------
def _purge_states(now):
    for k in [k for k, v in STATES.items() if now - v["at"] > STATE_TTL]:
        del STATES[k]


async def start(request):
    provider = request.match_info["provider"]
    if provider not in PROVIDERS or not configured(provider):
        return web.Response(status=404, text="This sign-in isn't set up.")
    now = time.time()
    _purge_states(now)
    link = None
    if request.query.get("link"):
        from pokebot.activity_api import SESSIONS
        entry = SESSIONS.get(request.query["link"])
        if not entry or entry[1] < now:
            return web.Response(status=401, text="Your session expired: open the game again.")
        link = entry[0]
    state = secrets.token_urlsafe(24)
    STATES[state] = {"provider": provider, "app": request.query.get("app") == "1", "link": link, "at": now}
    p = PROVIDERS[provider]
    query = {"client_id": credentials(provider)[0], "redirect_uri": redirect_uri(request, provider),
             "response_type": "code", "scope": p["scope"], "state": state}
    if provider == "google":
        query["prompt"] = "select_account"
    raise web.HTTPFound(f"{p['authorize']}?{urlencode(query)}")


async def _identify(request, provider, code):
    """Trades the code for the provider's user: (subject id, display name) or None."""
    from pokebot.api import get_session
    cid, secret = credentials(provider)
    p = PROVIDERS[provider]
    form = {"client_id": cid, "client_secret": secret, "grant_type": "authorization_code", "code": code,
            "redirect_uri": redirect_uri(request, provider)}
    session = await get_session()
    async with session.post(p["token"], data=form) as r:
        if r.status != 200:
            LOGGER.warning("%s sign-in: the code was refused (HTTP %s)", provider, r.status)
            return None
        access = (await r.json()).get("access_token")
    async with session.get(p["me"], headers={"Authorization": f"Bearer {access}"}) as r:
        if r.status != 200:
            return None
        me = await r.json()
    if provider == "discord":
        return str(me["id"]), me.get("global_name") or me.get("username")
    return str(me["sub"]), me.get("given_name") or me.get("name")


def _back(app, **params):
    query = urlencode(params)
    return f"{APP_SCHEME}://auth?{query}" if app else f"/play?{query}"      # (/ in a browser is the download page)


async def callback(request):
    provider = request.match_info["provider"]
    st = STATES.pop(request.query.get("state", ""), None)
    if provider not in PROVIDERS or not st or st["provider"] != provider or time.time() - st["at"] > STATE_TTL:
        return web.Response(status=400, text="This sign-in expired. Try again from the game.")
    if request.query.get("error") or not request.query.get("code"):
        raise web.HTTPFound(_back(st["app"], error="cancelled"))
    who = await _identify(request, provider, request.query["code"])
    if who is None:
        raise web.HTTPFound(_back(st["app"], error="failed"))
    subject, name = who
    if provider == "discord":
        user_id = int(subject)
        if st["link"] is not None and st["link"] != user_id:
            raise web.HTTPFound(_back(st["app"], error="link"))
    else:
        user_id, err = google_user(subject, st["link"])
        if err:
            raise web.HTTPFound(_back(st["app"], error="link"))
    raise web.HTTPFound(_back(st["app"], token=new_app_token(user_id, name), linked="1" if st["link"] else ""))


async def app_session(request):
    """POST /api/app-session {"token"}: a session for an app token (the app and browsers, like /api/token)."""
    from pokebot.activity_api import new_session
    try:
        body = await request.json()
    except Exception:
        body = {}
    found = app_token_user((body or {}).get("token"))
    if not found:
        return web.json_response({"error": "expired"}, status=401)
    user_id, name = found
    return web.json_response({"session": new_session(user_id, name), "user": {"id": str(user_id), "name": name},
                              "google_only": is_google_only(user_id)})


async def logout(request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    drop_app_token((body or {}).get("token"))
    return web.json_response({"ok": True})


async def providers(request):
    """GET /api/auth-providers: which sign-ins are set up (the login screen shows those buttons)."""
    return web.json_response({p: configured(p) for p in PROVIDERS})


def setup(app):
    app.router.add_get("/auth/{provider}/start", start)
    app.router.add_get("/auth/{provider}/callback", callback)
    app.router.add_post("/api/app-session", app_session)
    app.router.add_post("/api/logout", logout)
    app.router.add_get("/api/auth-providers", providers)
