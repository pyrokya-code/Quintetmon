"""Push notifications for the Android app: device tokens, alerts also go to the phone (in the player's language),
Google-only accounts get alerts only by push, gone tokens are forgotten; the app's version check."""
import asyncio, json, os
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import push as P, alerts as AL
from pokebot.web_auth import GOOGLE_ID_BASE

LOOP = asyncio.new_event_loop()
def run(c): return LOOP.run_until_complete(c)

# ---- tokens: one per phone, moving to whoever signs in there last ----
assert P.register(501, "tok-A") and P.register(501, "tok-B") and not P.register(501, "")
assert sorted(P.tokens_of(501)) == ["tok-A", "tok-B"]
P.register(502, "tok-B")
assert P.tokens_of(501) == ["tok-A"] and P.tokens_of(502) == ["tok-B"]
print("tokens ok")

# ---- sending through FCM (a stand-in session), a gone token is dropped ----
key = os.path.join(os.path.dirname(os.environ.get("POKEMON_DB", "./x.db")) or ".", "fcm.json")
open(key, "w").write("{}")
os.environ["FCM_CREDENTIALS"] = key
P._access_token = lambda: ("acc", "quintetmon-516512")
posted = []
class Resp:
    def __init__(self, status, text=""): self.status, self._t = status, text
    async def text(self): return self._t
    async def __aenter__(self): return self
    async def __aexit__(self, *a): return False
class Sess:
    def post(self, url, json=None, headers=None):
        posted.append((url, json, headers))
        return Resp(404, '{"error":{"status":"NOT_FOUND","details":[{"errorCode":"UNREGISTERED"}]}}') \
            if json["message"]["token"] == "dead" else Resp(200)
async def fake_session(): return Sess()
import pokebot.api as API
API.get_session = fake_session
P.register(501, "dead")
assert run(P.send(501, "A legendary appeared!", "Mewtwo is here")) == 1
assert posted[0][0] == "https://fcm.googleapis.com/v1/projects/quintetmon-516512/messages:send"
assert posted[0][2]["Authorization"] == "Bearer acc" and posted[0][1]["message"]["android"]["notification"]["channel_id"] == "alerts"
assert P.tokens_of(501) == ["tok-A"]                                            # "dead" forgotten
print("send ok")

# ---- alerts: Google-only players get them by push only (no Discord DM to try) ----
g = GOOGLE_ID_BASE + 42
P.register(g, "tok-G")
posted.clear()
assert run(AL.send_alert(g, "Your daily reward is ready!", "Open the game to claim it.")) is True
assert len(posted) == 1 and posted[0][1]["message"]["token"] == "tok-G"
with db() as c:
    c.execute("INSERT INTO user_lang (user_id, lang) VALUES (?, 'es') ON CONFLICT(user_id) DO UPDATE SET lang = 'es'", (g,)) \
        if c.execute("SELECT name FROM sqlite_master WHERE name = 'user_lang'").fetchone() else None
posted.clear()
os.environ.pop("FCM_CREDENTIALS")
assert run(AL.send_alert(g, "x", "y")) is False and posted == []               # push not set up: nothing sent
print("alerts ok")

# ---- the app's version check ----
import pokebot.web as W
srv = W.make_app()
assert ("GET", "/api/app-version") in srv.router.routes
v = json.loads(run(W.app_version(None)).text)
assert v["url"] == "/app" and isinstance(v["version_code"], int) and v["version_code"] >= 2
# ---- a DM's text as a notification: readable times, no markdown ----
now = 1_800_000_000
assert AL.plain_for_push("Ready again: **Brock**. It leaves <t:1800007200:R>.", "en", now) == "Ready again: Brock. It leaves in 2 h."
assert AL.plain_for_push("Cierra <t:1800000900:R> `/jugar`", "es", now) == "Cierra en 15 min /jugar"

# ---- the Windows app: alerts queued in an inbox it checks; no Firebase needed ----
assert P.register(601, "desk-1", "desktop")
assert P.tokens_of(601) == ["desk-1"] and P.tokens_of(601, "android") == []
assert P.inbox(601, "desk-1") == {"last": 0, "items": []}                      # the app starts: where to begin
posted.clear()
assert run(P.send(601, "Your legendary is here!", "Mewtwo, for 3 h")) == 1 and posted == []
box = P.inbox(601, "desk-1", 0)
assert [(i["title"], i["body"]) for i in box["items"]] == [("Your legendary is here!", "Mewtwo, for 3 h")]
assert P.inbox(601, "desk-1", box["last"])["items"] == []                      # shown once
assert P.inbox(601, "desk-1")["items"] == [] and P.inbox(601, "desk-1")["last"] == box["last"]   # a restart replays nothing
assert P.inbox(602, "desk-1", 0)["items"] == []                                # someone else's inbox: nothing
# old alerts don't pop up, and an app not seen for two weeks gets nothing queued
t0 = 1_900_000_000
P.queue(601, "old", "x", now=t0)
assert P.inbox(601, "desk-1", box["last"], now=t0 + P.INBOX_FRESH + 5)["items"] == []
assert P.tokens_of(601, now=t0 + P.INBOX_FRESH + 5 + P.DESKTOP_STALE + 1) == []
# through the alerts, with the app's switches, in the player's language
from pokebot.activity_api import push_inbox
AL.set_pref(601, "raid", True, "push")
before = P.inbox(601, "desk-1")["last"]
run(AL.send_alert(601, "A raid opened!", "Join it in the Activity.", kind="raid"))
assert [i["title"] for i in P.inbox(601, "desk-1", before)["items"]] == ["A raid opened!"]
# the route: needs a session; polling doesn't count as being online
import pokebot.activity_api as API2
class Req:
    def __init__(self, q): self.query = q
API2.session_user = lambda r: 601
seen = []
API2.mark_seen = lambda uid: seen.append(uid)
r = json.loads(run(push_inbox(Req({"token": "desk-1", "after": str(before)}))).text)
assert [i["title"] for i in r["items"]] == ["A raid opened!"] and seen == []
assert run(push_inbox(Req({"token": "desk-1", "after": "x"}))).status == 400
API2.session_user = lambda r: None
assert run(push_inbox(Req({}))).status == 401
assert ("GET", "/api/push/inbox") in W.make_app().router.routes
print("desktop ok")
print("PUSH TESTS PASSED")
