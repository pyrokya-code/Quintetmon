"""The bot's small web server, reachable from the internet through Tailscale Funnel (it forwards the HTTPS address to
WEB_HOST:WEB_PORT on this PC).

It serves the Discord Activity (the page at /, its files under /static, its API under /api: activity_api.py), a status
page (/status) and a health check (/health). It listens on WEB_HOST:WEB_PORT (default 127.0.0.1:8080).
"""

from __future__ import annotations

import asyncio
import json
import hashlib
import os
import time

from aiohttp import web

from pokebot import activity_api
from pokebot.config import LOGGER, WEB_HOST, WEB_PORT

STARTED = time.time()
ACTIVITY_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "activity")

STATUS_PAGE = """<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Quintetmon</title>
<style>
  body{margin:0;min-height:100vh;display:grid;place-items:center;background:#11151d;color:#eef0f4;
       font:16px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
  main{text-align:center;padding:24px}
  h1{margin:0 0 8px;font-size:28px}
  p{margin:0;color:#aab3c2}
  .ok{display:inline-block;margin-top:16px;padding:4px 12px;border-radius:999px;background:#1f7a45;color:#fff;font-size:14px}
</style></head>
<body><main><h1>Quintetmon</h1><p>El bot está en línea. La interfaz llega pronto.</p>
<span class="ok">online</span></main></body></html>
"""


async def status_page(request):
    return web.Response(text=STATUS_PAGE, content_type="text/html")


def _version(name):
    """A short fingerprint of a file's contents: a new version of the file gets a new address, so Discord can't keep
    showing an old copy from its cache after an update."""
    with open(os.path.join(ACTIVITY_DIR, name), "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:10]


def activity_html():
    with open(os.path.join(ACTIVITY_DIR, "index.html"), encoding="utf-8") as f:
        html = f.read()
    for name in ("app.js", "style.css"):
        html = html.replace(f"/static/{name}\"", f"/static/{name}?v={_version(name)}\"")
    return html


GAME_QUERY = ("frame_id", "instance_id", "token", "error", "dev")       # Discord, a sign-in coming back, tests


def wants_game(request):
    """The game, or the download page? Discord's Activity (frame_id...), the Android app (its web view says "; wv)")
    and the Windows app ("Quintetmon" in its user agent) get the game; a plain browser gets the download page."""
    query = getattr(request, "query", {}) or {}
    if any(k in query for k in GAME_QUERY):
        return True
    agent = (getattr(request, "headers", {}) or {}).get("User-Agent", "")
    return "; wv)" in agent or "Electron/" in agent or "Quintetmon" in agent


def landing_html():
    try:
        with open(os.path.join(ACTIVITY_DIR, "downloads", "version.json"), encoding="utf-8") as f:
            name = json.load(f).get("version_name")
    except (OSError, ValueError):
        name = None
    with open(os.path.join(ACTIVITY_DIR, "landing.html"), encoding="utf-8") as f:
        return f.read().replace("{android}", f"APK {name}" if name else "APK")


async def help_page(request):
    """/help, /ayuda: the download page, which holds the guide (landing.html scrolls to it)."""
    return web.Response(text=landing_html(), content_type="text/html", headers={"Cache-Control": "no-cache, no-store, must-revalidate"})


async def activity_page(request):
    """/: the game for Discord and the apps; for anyone else opening the address in a browser, the download page."""
    html = activity_html() if wants_game(request) else landing_html()
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-cache, no-store, must-revalidate"})


async def play_page(request):
    """/play: the game in a plain browser (testing; not linked anywhere)."""
    return web.Response(text=activity_html(), content_type="text/html",
                        headers={"Cache-Control": "no-cache, no-store, must-revalidate"})


@web.middleware
async def fresh_static(request, handler):
    """The Activity's files are re-checked on every load (cheap: unchanged files answer 304)."""
    response = await handler(request)
    if request.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


async def privacy_page(request):
    """GET /privacy: the privacy policy (Spanish and English), for the Google sign-in consent screen and the app."""
    return web.FileResponse(os.path.join(ACTIVITY_DIR, "privacy.html"), headers={"Content-Type": "text/html; charset=utf-8"})


APK_PATH = os.path.join(ACTIVITY_DIR, "downloads", "quintetmon.apk")


async def app_download(request):
    """GET /app: the Android app (android-app/, built with `npm run apk`; copy it to activity/downloads/)."""
    if not os.path.exists(APK_PATH):
        return web.Response(status=404, text="The Android app isn't available yet.")
    return web.FileResponse(APK_PATH, headers={"Content-Type": "application/vnd.android.package-archive",
                                               "Content-Disposition": 'attachment; filename="Quintetmon.apk"'})


WINDOWS_PATH = os.path.join(ACTIVITY_DIR, "downloads", "Quintetmon-Setup.exe")   # desktop-app/ (Tauri), a few MB
# earlier Windows builds a bot may still keep in downloads/ (the updates don't delete files): removed at startup
OLD_WINDOWS = ("Quintetmon-Portable.exe", "Quintetmon-Portable.exe.part", "Quintetmon.exe")


def drop_old_windows_builds():
    for name in OLD_WINDOWS:
        try:
            os.remove(os.path.join(ACTIVITY_DIR, "downloads", name))
            LOGGER.info("Removed the old Windows build %s", name)
        except OSError:
            pass


async def windows_download(request):
    """GET /windows: the Windows app's installer (desktop-app/, built with `npm run dist`; it ships with the code)."""
    if not os.path.exists(WINDOWS_PATH):
        return web.Response(status=404, text="The Windows app isn't available yet.")
    return web.FileResponse(WINDOWS_PATH, headers={"Content-Type": "application/vnd.microsoft.portable-executable",
                                                   "Content-Disposition": 'attachment; filename="Quintetmon-Setup.exe"'})


async def app_version(request):
    """GET /api/app-version: the app version /app serves (an older install offers to download it)."""
    try:
        with open(os.path.join(ACTIVITY_DIR, "downloads", "version.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    return web.json_response({"version_code": data.get("version_code"), "version_name": data.get("version_name"),
                              "url": "/app"})


async def health(request):
    return web.json_response({"ok": True, "uptime": int(time.time() - STARTED)})


def client_ip(request):
    """The caller's address: the first X-Forwarded-For entry (Tailscale Funnel / Discord's proxy) or the socket's."""
    fwd = request.headers.get("X-Forwarded-For", "")
    return (fwd.split(",")[0].strip() if fwd else "") or (request.remote or "?")


MEDIA_PATHS = ("/static/", "/api/sprite", "/api/trainer/", "/api/cry/", "/api/music/", "/api/play/bg/", "/api/play/art/")


@web.middleware
async def rate_limits(request, handler):
    """security.py's request limits: per session when logged in, per IP otherwise; stricter for logging in and for
    the assistant. Over the limit: 429 (and a short block for whoever keeps going)."""
    from pokebot.security import allow
    path, ip = request.path, client_ip(request)
    auth = request.headers.get("Authorization", "")
    key = f"s:{auth[7:]}" if auth.startswith("Bearer ") and len(auth) > 20 else f"ip:{ip}"
    if request.method == "GET" and path.startswith(MEDIA_PATHS):
        checks = [("media", f"ip:{ip}")]          # pictures and sounds: their own roomy bucket, never a block
    else:
        checks = [("session" if key.startswith("s:") else "ip", key)]
    if path == "/api/token":
        checks.append(("login", f"ip:{ip}"))
    elif path == "/api/assistant" and request.method == "POST":
        checks.append(("assistant", key))
    if not all(allow(name, k) for name, k in checks):
        return web.json_response({"error": "slow down", "messages": ["Too many requests: slow down a little."]},
                                 status=429, headers={"Retry-After": "5"})
    return await handler(request)


def make_app():
    try:
        app = web.Application(middlewares=[rate_limits, fresh_static], client_max_size=64 * 1024)   # requests are small
    except TypeError:                                     # (the tests' stand-in aiohttp)
        app = web.Application(middlewares=[rate_limits, fresh_static])
    app.router.add_get("/", activity_page)
    app.router.add_get("/play", play_page)
    app.router.add_get("/status", status_page)
    app.router.add_get("/privacy", privacy_page)
    app.router.add_get("/help", help_page)
    app.router.add_get("/ayuda", help_page)
    app.router.add_get("/app", app_download)
    app.router.add_get("/api/app-version", app_version)
    app.router.add_get("/windows", windows_download)
    app.router.add_get("/health", health)
    app.router.add_static("/static/", ACTIVITY_DIR)
    activity_api.add_routes(app)
    from pokebot import web_auth                          # Discord / Google sign-in outside Discord (the app)
    web_auth.setup(app)
    return app


class WebServer:
    def __init__(self, host=WEB_HOST, port=WEB_PORT):
        self.host, self.port, self.runner, self.sweeper = host, port, None, None

    async def start(self):
        try:
            self.runner = web.AppRunner(make_app(), access_log=None)
            await self.runner.setup()
            await web.TCPSite(self.runner, self.host, self.port).start()
            LOGGER.info("Web server on http://%s:%s", self.host, self.port)
            drop_old_windows_builds()
            from pokebot.activity_play import sweeper          # ends Activity battles left alone
            self.sweeper = asyncio.create_task(sweeper())
        except OSError as e:                     # port taken: the bot keeps working without it
            LOGGER.warning("Could not start the web server on %s:%s: %s", self.host, self.port, e)
            self.runner = None

    async def stop(self):
        if self.sweeper is not None:
            self.sweeper.cancel()
            self.sweeper = None
        if self.runner is not None:
            await self.runner.cleanup()
            self.runner = None
