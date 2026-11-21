"""In Discord only /play, the server admin command and !reload are left (gateway.py): any other command answers with
where it went (the Activity) and the Play button, its /slash version is gone, and the Activity's buttons still run the
commands (they never go through Discord's checks). In the Activity, battles don't draw their picture."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import gateway as G
from pokebot.bot import bot

def run(c): return asyncio.new_event_loop().run_until_complete(c)
class Ctx:
    def __init__(self, name):
        self.command = bot.get_command(name); self.sent = []; self.interaction = None
    async def send(self, content=None, **kw): self.sent.append((content, kw))
assert bot.get_command("legendchannel") is None                 # no channel announcements any more
for name in ("play", "reload"):
    assert run(G.only_activity(Ctx(name))) is True
for name in ("box", "battle", "ranked", "shop", "daily"):
    ctx = Ctx(name)
    try:
        run(G.only_activity(ctx)); raise AssertionError("should be refused")
    except G.MovedToActivity:
        pass
    assert "played in the **Activity**" in ctx.sent[0][0] and isinstance(ctx.sent[0][1]["view"], G.PlayButton)
ctx = Ctx("play"); run(G.play_cmd.callback(ctx))
assert isinstance(ctx.sent[0][1]["view"], G.PlayButton)

# the Activity runs commands directly: nothing stops it
from pokebot.activity_actions import run_action
assert run(run_action(5, "alerts", {"kind": "boss", "on": True}, "en"))[0] == 200

# battles in the Activity skip their picture
from pokebot.webctx import ACTIVITY
from pokebot.builder import build_pokemon
from pokebot.views import wild_battle as WB
class U: id, name, display_name, mention = 5, "A", "A", "<@5>"
me = run(build_pokemon("pikachu", level=50)); foe = run(build_pokemon("hariyama", level=50))
v = WB.BattleView(U(), [me], foe, route_name="x")
async def in_web():
    ACTIVITY.set(True)
    return await v.render_file()
assert run(in_web()) is None
print("GATEWAY TESTS PASSED")
