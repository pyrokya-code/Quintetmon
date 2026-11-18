"""The bot's small web server: the future Discord Activity talks to it, and Cloudflare Tunnel (tunnel.py) makes it reachable
from the internet without opening any port on the host.

For now it only serves a status page (/) and a health check (/health), so the tunnel can be tested end to end.
It listens on WEB_HOST:WEB_PORT (default 127.0.0.1:8080: only the tunnel, running on the same machine, can reach it).
"""

from __future__ import annotations

import time

from aiohttp import web

from pokebot.config import LOGGER, WEB_HOST, WEB_PORT

STARTED = time.time()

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


async def health(request):
    return web.json_response({"ok": True, "uptime": int(time.time() - STARTED)})


def make_app():
    app = web.Application()
    app.router.add_get("/", status_page)
    app.router.add_get("/health", health)
    return app


class WebServer:
    def __init__(self, host=WEB_HOST, port=WEB_PORT):
        self.host, self.port, self.runner = host, port, None

    async def start(self):
        try:
            self.runner = web.AppRunner(make_app(), access_log=None)
            await self.runner.setup()
            await web.TCPSite(self.runner, self.host, self.port).start()
            LOGGER.info("Web server on http://%s:%s", self.host, self.port)
        except OSError as e:                     # port taken: the bot keeps working without it
            LOGGER.warning("Could not start the web server on %s:%s: %s", self.host, self.port, e)
            self.runner = None

    async def stop(self):
        if self.runner is not None:
            await self.runner.cleanup()
            self.runner = None
