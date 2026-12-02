"""The bot's web server (web.py): its routes, the Activity's files by version, start and stop."""
import asyncio, json, re
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot import web as Wb

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

app = Wb.make_app()
assert {("GET", "/"), ("GET", "/status"), ("GET", "/health"), ("STATIC", "/static/"), ("POST", "/api/token")} <= set(app.router.routes)
page = run(app.router.routes[("GET", "/status")](None))
assert page.content_type == "text/html" and "Quintetmon" in page.text
home = run(app.router.routes[("GET", "/")](Obj(query={"frame_id": "f"}, headers={})))   # the Activity (Discord)
assert re.search(r'/static/app\.js\?v=[0-9a-f]{10}"', home.text) and re.search(r'/static/style\.css\?v=[0-9a-f]{10}"', home.text)
assert "no-store" in home.headers["Cache-Control"] and Wb.fresh_static in app.middlewares
health = json.loads(run(app.router.routes[("GET", "/health")](None)).text)
assert health["ok"] is True and health["uptime"] >= 0
server = Wb.WebServer("127.0.0.1", 18080); run(server.start()); assert server.runner is not None
run(server.stop()); assert server.runner is None
print("WEB TESTS PASSED")
