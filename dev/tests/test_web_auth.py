"""Signing in outside Discord (the Android app, browsers): Discord or Google through the browser, app tokens that
survive restarts, Google accounts (new or linked to an existing trainer), and the routes' redirects."""
import asyncio, json, os, time
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import web_auth as WA, activity_api as AA
from aiohttp import web

LOOP = asyncio.new_event_loop()
def run(c): return LOOP.run_until_complete(c)

class Req:
    def __init__(self, provider="google", query=None, body=None, host="game.example.ts.net"):
        self.match_info, self.query, self._body = {"provider": provider}, query or {}, body
        self.headers, self.host, self.scheme = {"Tailscale-Funnel-Request": "1"}, host, "http"
    async def json(self): return self._body

def redirect(coro):
    try:
        run(coro)
    except web.HTTPFound as e:
        return e.location
    raise AssertionError("no redirect")

# ---- Google accounts: new ones far from Discord ids, linking, conflicts ----
uid, err = WA.google_user("sub-A")
assert err is None and uid == WA.GOOGLE_ID_BASE + 1 and WA.is_google_only(uid)
assert WA.google_user("sub-A") == (uid, None)                                   # the same person: the same account
assert WA.google_user("sub-B")[0] == WA.GOOGLE_ID_BASE + 2
discord_id = 348211542979903400
assert WA.google_user("sub-C", link_to=discord_id) == (discord_id, None) and WA.has_google(discord_id)
assert not WA.is_google_only(discord_id)
assert WA.google_user("sub-D", link_to=discord_id)[1] == "Your account already has a Google account linked."
assert WA.google_user("sub-A", link_to=discord_id)[1] == "That Google account is already linked to another trainer."
print("accounts ok")

# ---- app tokens: last APP_TOKEN_DAYS, stored hashed, survive a restart (they're in the database) ----
tok = WA.new_app_token(discord_id, "Pyro")
assert WA.app_token_user(tok) == (discord_id, "Pyro") and WA.app_token_user("nope") is None
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM app_tokens WHERE hash = ?", (tok,)).fetchone()[0] == 0   # never stored plain
assert WA.app_token_user(tok, now=time.time() + WA.APP_TOKEN_DAYS * 86400 + 5) is None
res = run(WA.app_session(Req(body={"token": tok})))
data = json.loads(res.text)
assert res.status == 200 and AA.SESSIONS[data["session"]][0] == discord_id and data["google_only"] is False
assert run(WA.app_session(Req(body={"token": "bad"}))).status == 401
run(WA.logout(Req(body={"token": tok})))
assert WA.app_token_user(tok) is None
print("tokens ok")

# ---- the routes: start -> provider, callback -> app link or the site, with a token ----
os.environ["GOOGLE_CLIENT_ID"], os.environ["GOOGLE_CLIENT_SECRET"] = "gid", "gsecret"
assert WA.configured("google") and json.loads(run(WA.providers(Req())).text)["google"] is True
url = redirect(WA.start(Req("google", {"app": "1"})))
assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?") and "redirect_uri=https%3A%2F%2Fgame.example.ts.net%2Fauth%2Fgoogle%2Fcallback" in url
state = url.split("state=")[1].split("&")[0]
async def fake_identify(request, provider, code): return ("sub-E", "Mia")
WA._identify = fake_identify
back = redirect(WA.callback(Req("google", {"state": state, "code": "x"})))
assert back.startswith("quintetmon://auth?token=")                              # back to the app
token = back.split("token=")[1].split("&")[0]
assert WA.app_token_user(token)[1] == "Mia" and WA.app_token_user(token)[0] == WA.GOOGLE_ID_BASE + 3
assert run(WA.callback(Req("google", {"state": state, "code": "x"}))).status == 400      # a state works once
# in a browser, linking Google to the logged-in trainer
sess = AA.new_session(555, "Leo")
url = redirect(WA.start(Req("google", {"link": sess})))
state = url.split("state=")[1].split("&")[0]
async def fake_identify2(request, provider, code): return ("sub-F", "Leo")
WA._identify = fake_identify2
back = redirect(WA.callback(Req("google", {"state": state, "code": "y"})))
assert back.startswith("/play?token=") and "linked=1" in back and WA.google_user("sub-F") == (555, None)
# Discord: the Discord account itself
url = redirect(WA.start(Req("discord", {"app": "1"}))) if WA.configured("discord") else None
os.environ.pop("GOOGLE_CLIENT_ID")
assert run(WA.start(Req("google"))).status == 404                               # not set up: no button, no route
# ---- the privacy policy (Google's consent screen asks for it) ----
import pokebot.web as W
srv = W.make_app()
assert ("GET", "/privacy") in srv.router.routes
page = run(W.privacy_page(Req()))
html = open(page.path, encoding="utf-8").read()
assert "Política de privacidad" in html and "Privacy policy" in html and "email" in html
# ---- the Android app, served by the bot at /app ----
assert ("GET", "/app") in srv.router.routes
apk = run(W.app_download(Req()))
assert apk.path.endswith("quintetmon.apk") and apk.headers["Content-Type"] == "application/vnd.android.package-archive"
# ---- / : the download page in a browser; the game for Discord, the Android app and the Windows app ----
class PageReq:
    def __init__(self, query=None, agent=""): self.query, self.headers = query or {}, {"User-Agent": agent}
CHROME = "Mozilla/5.0 (Linux; Android 12; moto g42) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36"
WEBVIEW = "Mozilla/5.0 (Linux; Android 12; moto g42 Build/S2RUB; wv) AppleWebKit/537.36 Version/4.0 Chrome/131.0 Mobile Safari/537.36"
ELECTRON = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Quintetmon/1.0.0 Chrome/140.0 Electron/45.4.1 Safari/537.36"
assert not W.wants_game(PageReq(agent=CHROME))                                    # a browser: downloads
assert W.wants_game(PageReq(agent=WEBVIEW)) and W.wants_game(PageReq(agent=ELECTRON))
assert W.wants_game(PageReq({"frame_id": "x", "instance_id": "y"}, CHROME))       # Discord's Activity
landing = run(W.activity_page(PageReq(agent=CHROME))).text
assert 'href="/app"' in landing and 'href="/windows"' in landing and "app.js" not in landing and "{android}" not in landing
assert "app.js" in run(W.activity_page(PageReq(agent=WEBVIEW))).text and "app.js" in run(W.play_page(PageReq())).text
assert ("GET", "/play") in srv.router.routes
# ---- /windows: the Electron build from the windows-build branch once the bot has its copy; the light launcher until then ----
from pokebot import windows_build as WB
info = WB.wanted()
assert info["branch"] == "windows-build" and info["size"] > 50_000_000
started = []
WB.fetch_in_background = lambda: started.append(1)
WB.LOCAL = os.path.join(os.path.dirname(os.environ.get("POKEMON_DB", "./x.db")) or ".", "QP.exe")
win = run(W.windows_download(Req()))                                             # no copy yet: the launcher, and it fetches
assert win.path.endswith("Quintetmon.exe") and os.path.getsize(win.path) < 1_000_000 and started
with open(WB.LOCAL, "wb") as f:                                                  # a partial copy doesn't count
    f.write(b"x" * 10)
assert WB.ready() is None
with open(WB.LOCAL, "wb") as f:
    f.truncate(info["size"])
assert WB.ready() == WB.LOCAL and run(W.windows_download(Req())).path == WB.LOCAL
os.remove(WB.LOCAL)
print("WEB AUTH TESTS PASSED")
