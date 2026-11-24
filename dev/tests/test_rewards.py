"""!daily (coins + a legendary that waits for you) and !vote (top.gg, coins + a random Mint)."""
import asyncio, time
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import i18n
from pokebot.bot import bot
from pokebot.checks import ACTIVE_BATTLES
from pokebot.cmds import daily as D
from pokebot.cmds import vote as V
from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET
from pokebot.items import ITEMS, get_inventory

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)


class Ctx:
    def __init__(self, uid): self.author = Obj(id=uid, name="t", display_name="t"); self.guild = None; self.interaction = None; self.sent = []
    async def send(self, content=None, **kw): self.sent.append((content, kw)); return Obj(id=1)
    def typing(self):
        class T:
            async def __aenter__(s): return s
            async def __aexit__(s, *a): return False
        return T()


def coins(uid):
    with db() as c:
        return c.execute("SELECT coins FROM trainers WHERE user_id = ?", (uid,)).fetchone()["coins"]


with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (201, 'Ana', 0), (202, 'Ben', 0)")


async def fake_embed(pokemon_id, header):
    e = discord.Embed(title=f"legend {pokemon_id}", description=header); return e
D.legend_embed = fake_embed
import discord

# ---- !daily: coins + a legendary, once per 24 hours ----
daily = bot.get_command("daily").callback
ctx = Ctx(201); run(daily(ctx))
assert coins(201) == 10_000
row = D.daily_row(201)
assert row["legend_id"] in ALL_LEGENDARY_MYTHICAL_SET and row["legend_status"] == "waiting"
e, view = ctx.sent[0][1]["embed"], ctx.sent[0][1]["view"]
assert e.description.startswith("Daily reward: **10,000 coins** and **") and view.children[0].label == "Fight!"
ctx = Ctx(201); run(daily(ctx))                                   # same day, legendary still waiting: shown again
assert coins(201) == 10_000 and ctx.sent[0][1]["embed"].description.startswith("Your daily legendary is still waiting")
ctx = Ctx(999); run(daily(ctx)); assert "not registered" in ctx.sent[0][0]
print("daily ok")


class Inter:
    def __init__(self, uid):
        self.user = Obj(id=uid, name="t", display_name="t", mention=f"<@{uid}>"); self.channel = Obj(id=5); self.guild = None
        self.response = self; self.said = []
    async def send_message(self, *a, **k): self.said.append(("send", a))
    async def edit_message(self, **k): self.said.append(("edit", k))


started = []
async def fake_start(ctx, route, slot, opp_factory=None, view_factory=None):
    started.append((ctx.author.id, route["name"], slot)); return started_ok[0]
D.start_wild_battle = fake_start
started_ok = [False]

other = Inter(202); run(view.fight(other))
assert other.said[0][0] == "send" and "belongs to someone else" in other.said[0][1][0] and not started
run(view.fight(Inter(201)))                                       # the battle could not start: the encounter waits again
assert started == [(201, "Legendary Encounter", None)] and D.daily_row(201)["legend_status"] == "waiting"
started_ok[0] = True
fresh = D.DailyLegendView(201, row["legend_id"], "2")
run(fresh.fight(Inter(201)))
assert started[-1] == (201, "Legendary Encounter", "2") and D.daily_row(201)["legend_status"] == "fought"
again = D.DailyLegendView(201, row["legend_id"])
inter = Inter(201); run(again.fight(inter))                       # one fight only
assert inter.said[0][1]["content"] == "This legendary is no longer waiting for you."
ctx = Ctx(201); run(daily(ctx))
assert ctx.sent[0][0].startswith("You already claimed your daily reward. Come back <t:")
with db() as c: c.execute("UPDATE daily_claims SET last_claim = last_claim - ? WHERE user_id = 201", (D.DAILY_COOLDOWN,))
ctx = Ctx(201); run(daily(ctx))                                   # 24 hours later: paid again, a new legendary waits
assert coins(201) == 20_000 and D.daily_row(201)["legend_status"] == "waiting"
print("daily legendary ok")

# ---- !vote ----
vote = bot.get_command("vote").callback
V.TOPGG_TOKEN = ""
ctx = Ctx(202); run(vote(ctx)); assert ctx.sent[0][0] == "Voting isn't set up on this bot yet."
V.TOPGG_TOKEN = "secret"
answer = [False]
async def fake_voted(uid): return answer[0]
V.has_voted = fake_voted
ctx = Ctx(202); run(vote(ctx))                                    # hasn't voted: how to vote, with a link button
e, view = ctx.sent[0][1]["embed"], ctx.sent[0][1]["view"]
assert e.title == "Vote for the bot" and [b.label for b in view.children] == ["Vote on top.gg", "Claim reward"]
assert view.children[0].style == discord.ButtonStyle.link and view.children[0].url.endswith("/vote")
answer[0] = None
ctx = Ctx(202); run(vote(ctx)); assert ctx.sent[0][0].startswith("I couldn't reach top.gg")
answer[0] = True
ctx = Ctx(202); run(vote(ctx))
mints = [s for s, q in get_inventory(202).items() if q and ITEMS[s].get("kind") == "mint"]
assert coins(202) == 10_000 and len(mints) == 1, (coins(202), get_inventory(202))
assert ctx.sent[0][0] == f"Thanks for voting! You got **10,000 coins** and a **{ITEMS[mints[0]]['name']}**."
ctx = Ctx(202); run(vote(ctx))                                    # same vote: no second reward
assert ctx.sent[0][0].startswith("You already claimed your vote reward. You can vote again <t:") and coins(202) == 10_000
with db() as c: c.execute("UPDATE vote_claims SET last_claim = last_claim - ? WHERE user_id = 202", (V.VOTE_COOLDOWN,))
ctx = Ctx(202); run(vote(ctx)); assert coins(202) == 20_000      # 12 hours later and voted again
# two claims of the same vote at once (a double click, or the button and the Activity): only one reward
with db() as c: c.execute("UPDATE vote_claims SET last_claim = last_claim - ? WHERE user_id = 202", (V.VOTE_COOLDOWN,))
async def slow_voted(uid):
    await asyncio.sleep(0.05); return True                      # asking top.gg takes a moment
V.has_voted = slow_voted
before = coins(202)
async def both(): return await asyncio.gather(V.claim(202), V.claim(202))
results = asyncio.new_event_loop().run_until_complete(both())
assert coins(202) == before + 10_000, (before, coins(202))
assert sorted(r[0].startswith("Thanks for voting!") for r in results) == [False, True], results
V.has_voted = fake_voted
with db() as c: c.execute("UPDATE trainers SET coins = coins - 10000 WHERE user_id = 202")   # back to before, for what follows
print("vote ok")

# ---- the Claim button, and Spanish ----
answer[0] = False
with db() as c: c.execute("UPDATE vote_claims SET last_claim = 0 WHERE user_id = 202")
class FollowInter(Inter):
    def __init__(self, uid):
        super().__init__(uid); self.followup = self; self.sent = []
    async def defer(self, **k): pass
    async def send(self, content=None, **k): self.sent.append(content)
cv = V.VoteView(202)
fi = FollowInter(202); run(cv.claim(fi)); assert fi.sent[0].startswith("top.gg doesn't show your vote yet")
answer[0] = True
fi = FollowInter(202); run(cv.claim(fi)); assert fi.sent[0].startswith("Thanks for voting!") and coins(202) == 30_000
fi = FollowInter(201); run(V.VoteView(202).claim(fi)); assert fi.said[0][1][0] == "Use `!vote` to claim your own reward."
tr = i18n.tr
assert tr("Thanks for voting! You got **10,000 coins** and a **Adamant Mint**.", "es") == "¡Gracias por votar! Recibiste **10,000 monedas** y una **Adamant Mint**."
assert tr("Daily reward: **10,000 coins** and **7 Poke Balls**! And a legendary appeared just for you.", "es").startswith("¡Recompensa diaria:")
assert tr("Claim reward", "es") == "Reclamar recompensa" and tr("Rewards", "es") == "Recompensas"
# Poke Balls: a pack of 5-10 with every daily, 10 for a new trainer, and once for everyone who was already playing
from pokebot.items import STARTER_BALLS, grant_starter_balls_once
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (901, 'Ball', 0)")
assert D.claim_daily(901, now=10**9)
got = get_inventory(901)["poke-ball"]
assert 5 <= got <= 10 and got == D.last_daily_balls(901), got
assert grant_starter_balls_once() >= 1 and get_inventory(901)["poke-ball"] == got + STARTER_BALLS
assert grant_starter_balls_once() == 0 and get_inventory(901)["poke-ball"] == got + STARTER_BALLS      # only once
print("REWARDS TESTS PASSED")
