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


import discord

# ---- !daily: coins, Poke Balls and an epic / legendary item, once per 24 hours (no legendary encounter any more) ----
from pokebot import loot as L
from pokebot.items import ITEMS
assert L.SOURCES["daily_claim"] == (1.0, {"epic": 80, "legendary": 20})
daily = bot.get_command("daily").callback
ctx = Ctx(201); run(daily(ctx))
assert coins(201) == 10_000
text = ctx.sent[0][0]
assert text.startswith("Daily reward: **10,000 coins** and **20 Poke Balls**!") and "Item found:" in text, text
assert "(Epic)" in text or "(Legendary)" in text, text
assert D.daily_row(201)["legend_id"] is None and "view" not in ctx.sent[0][1]
ctx = Ctx(201); run(daily(ctx))
assert coins(201) == 10_000 and ctx.sent[0][0].startswith("You already claimed your daily reward. Come back <t:")
with db() as c: c.execute("UPDATE daily_claims SET last_claim = last_claim - ? WHERE user_id = 201", (D.DAILY_COOLDOWN,))
ctx = Ctx(201); run(daily(ctx))                                   # 24 hours later: paid again
assert coins(201) == 20_000 and "Item found:" in ctx.sent[0][0]
ctx = Ctx(999); run(daily(ctx)); assert "not registered" in ctx.sent[0][0]
from pokebot.activity_actions import claim_daily_reward
with db() as c: c.execute("UPDATE daily_claims SET last_claim = last_claim - ? WHERE user_id = 201", (D.DAILY_COOLDOWN,))
status, lines = run(claim_daily_reward(201, "en"))
assert status == 200 and lines[0].startswith("Daily reward:") and lines[1].startswith("Item found:"), lines
print("daily ok")


class Inter:
    def __init__(self, uid):
        self.user = Obj(id=uid, name="t", display_name="t", mention=f"<@{uid}>"); self.channel = Obj(id=5); self.guild = None
        self.response = self; self.said = []
    async def send_message(self, *a, **k): self.said.append(("send", a))
    async def edit_message(self, **k): self.said.append(("edit", k))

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
assert ctx.sent[0][0].split("\n")[0] == f"Thanks for voting! You got **10,000 coins** and a **{ITEMS[mints[0]]['name']}**." and "Vote streak: **1** days" in ctx.sent[0][0]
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
# ---- vote streak: a day per UTC day with a vote; every 3rd day an epic training item, every 7th a legendary one ----
import random as _r
with db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins) VALUES (209, 'Streaker', 0)")
    c.execute("DELETE FROM vote_claims WHERE user_id = 209")
DAY = 86400; t0 = 1_000_000 * DAY + 3600
got = [V.grant_reward(209, t0 + d * DAY, rng=_r.Random(d)) for d in range(14)]
assert [g["streak"] for g in got] == list(range(1, 15)), [g["streak"] for g in got]
assert [i + 1 for i, g in enumerate(got) if g["bonus"]] == [3, 6, 7, 9, 12, 14], [g["bonus"] for g in got]
assert got[6]["bonus"] in V.STREAK_LEGENDARY and got[13]["bonus"] in V.STREAK_LEGENDARY
assert all(got[d - 1]["bonus"] in V.STREAK_EPIC + V.STREAK_LEGENDARY for d in (3, 6, 9, 12))
second = V.grant_reward(209, t0 + 13 * DAY + 13 * 3600)                # the day's second vote: same streak, no bonus
assert second["streak"] == 14 and second["bonus"] is None
assert V.streak_of(209, t0 + 14 * DAY)["streak"] == 14                  # tomorrow it still counts...
assert V.streak_of(209, t0 + 15 * DAY + 10)["streak"] == 0              # ...a whole day without a vote: gone
again = V.grant_reward(209, t0 + 16 * DAY)
assert again["streak"] == 1 and V.streak_of(209, t0 + 16 * DAY)["best"] == 14
assert V.next_bonus_day(0) == 3 and V.next_bonus_day(3) == 6 and V.next_bonus_day(6) == 7
print("vote streak ok")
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
assert tr("Daily reward: **10,000 coins** and **20 Poke Balls**!", "es") == "¡Recompensa diaria: **10,000 monedas** y **20 Poké Balls**!"
assert tr("Claim reward", "es") == "Reclamar recompensa" and tr("Rewards", "es") == "Recompensas"
# Poke Balls: a pack of 5-10 with every daily, 10 for a new trainer, and once for everyone who was already playing
from pokebot.items import STARTER_BALLS, grant_starter_balls_once
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (901, 'Ball', 0)")
assert D.claim_daily(901, now=10**9)
got = get_inventory(901)["poke-ball"]
assert got == 20 and got == D.last_daily_balls(901), got
assert grant_starter_balls_once() >= 1 and get_inventory(901)["poke-ball"] == got + STARTER_BALLS
assert grant_starter_balls_once() == 0 and get_inventory(901)["poke-ball"] == got + STARTER_BALLS      # only once
print("REWARDS TESTS PASSED")
