"""The bot's web server (web.py) and Cloudflare Tunnel (tunnel.py): routes, the tunnel only with a token, the right
cloudflared build per machine, the token passed by environment (never on the command line)."""
import asyncio, json, re
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot import tunnel as T
from pokebot import web as Wb

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

app = Wb.make_app()
assert {("GET", "/"), ("GET", "/status"), ("GET", "/health"), ("STATIC", "/static/"), ("POST", "/api/token")} <= set(app.router.routes)
page = run(app.router.routes[("GET", "/status")](None))
assert page.content_type == "text/html" and "Quintetmon" in page.text
home = run(app.router.routes[("GET", "/")](None))           # the Activity, its files addressed by version
assert re.search(r'/static/app\.js\?v=[0-9a-f]{10}"', home.text) and re.search(r'/static/style\.css\?v=[0-9a-f]{10}"', home.text)
assert "no-store" in home.headers["Cache-Control"] and Wb.fresh_static in app.middlewares
health = json.loads(run(app.router.routes[("GET", "/health")](None)).text)
assert health["ok"] is True and health["uptime"] >= 0
server = Wb.WebServer("127.0.0.1", 18080); run(server.start()); assert server.runner is not None
run(server.stop()); assert server.runner is None
print("web ok")

assert not T.Tunnel(token="").enabled and T.Tunnel(token="abc").enabled
T.Tunnel(token="").start()                                                         # no token: nothing starts
assert T.download_url("x86_64").endswith("cloudflared-linux-amd64")
assert T.download_url("aarch64").endswith("cloudflared-linux-arm64") and T.download_url("sparc") is None
assert T.download_url("AMD64", windows=True).endswith("cloudflared-windows-amd64.exe")      # Windows (platform.machine())
secret = "s3cr3t-token"
assert secret not in " ".join(T.command()) and T.command()[-2:] == ["--no-autoupdate", "run"]
assert T.child_env(secret)["TUNNEL_TOKEN"] == secret
print("WEB TESTS PASSED")
