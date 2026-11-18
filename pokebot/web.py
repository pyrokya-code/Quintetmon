"""The bot's small web server, reachable from the internet through the host's HTTPS address (or Cloudflare Tunnel,
tunnel.py).

It serves the Discord Activity (the page at /, its files under /static, its API under /api: activity_api.py), a status
page (/status) and a health check (/health). It listens on WEB_HOST:WEB_PORT (default 127.0.0.1:8080; on Altare, its
HTTPS subdomain forwards to the server's port: WEB_HOST=0.0.0.0, WEB_PORT=<that port>).
"""

from __future__ import annotations

import asyncio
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


async def activity_page(request):
    return web.Response(text=activity_html(), content_type="text/html",
                        headers={"Cache-Control": "no-cache, no-store, must-revalidate"})


@web.middleware
async def fresh_static(request, handler):
    """The Activity's files are re-checked on every load (cheap: unchanged files answer 304)."""
    response = await handler(request)
    if request.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


async def health(request):
    return web.json_response({"ok": True, "uptime": int(time.time() - STARTED)})


def make_app():
    app = web.Application(middlewares=[fresh_static])
    app.router.add_get("/", activity_page)
    app.router.add_get("/status", status_page)
    app.router.add_get("/health", health)
    app.router.add_static("/static/", ACTIVITY_DIR)
    activity_api.add_routes(app)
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
