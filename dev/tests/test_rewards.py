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

# ---- !daily: coins, Poke Balls and a training roulette spin (uncommon / rare), once per 24 hours ----
from pokebot import loot as L
from pokebot.items import ITEMS
daily = bot.get_command("daily").callback
ctx = Ctx(201); run(daily(ctx))
assert coins(201) == 10_000
text = ctx.sent[0][0]
assert text.startswith("Daily reward: **10,000 coins** and **20 Poke Balls**!\nTraining roulette: **") and "Daily streak: **1** days" in text, text
from pokebot.quintetos import balance as _qt
won = [s for s, q in get_inventory(201).items() if q and ITEMS[s]["category"] == "training"]
assert not won and _qt(201), (won, _qt(201))                               # Quintetos (no Tera Shards)
import random as _rd
picks = [D.daily_spin(_rd.Random(i)) for i in range(1500)]
picks += [D.daily_spin(_rd.Random(i)) for i in range(1500, 6000)]
share = lambda x: picks.count(x) / len(picks)
assert {L.RARITY.get(x) or L.PRIZE_RARITY.get(x) for x in picks} == {"rare", "epic", "legendary"}       # Quintetos 1 is rare since Dec 13
assert 0.13 < share("quintetos-3") < 0.21 and 0.003 < share("quintetos-5") < 0.02    # the 5: rare (Dec 17)
assert set(picks) == {"quintetos-1", "quintetos-3", "quintetos-5"}           # no 12 / 15 since Dec 16
assert 0.77 < share("quintetos-1") < 0.87                                    # the Mints' and the Tera Shards' slots
assert D.daily_row(201)["legend_id"] is None and "view" not in ctx.sent[0][1]
ctx = Ctx(201); run(daily(ctx))
assert coins(201) == 10_000 and ctx.sent[0][0].startswith("You already claimed your daily reward. Come back <t:")
with db() as c: c.execute("UPDATE daily_claims SET last_claim = last_claim - ? WHERE user_id = 201", (D.DAILY_COOLDOWN,))
ctx = Ctx(201); run(daily(ctx))                                   # 24 hours later: paid again
assert coins(201) == 20_000 and "Training roulette:" in ctx.sent[0][0]
ctx = Ctx(999); run(daily(ctx)); assert "not registered" in ctx.sent[0][0]
from pokebot.activity_actions import claim_daily_reward
with db() as c: c.execute("UPDATE daily_claims SET last_claim = last_claim - ? WHERE user_id = 201", (D.DAILY_COOLDOWN,))
status, lines = run(claim_daily_reward(201, "en"))
assert status == 200 and lines[0].startswith("Daily reward:") and lines[1].startswith("Training roulette:"), lines
# daily streak: a claim within 48 h keeps it; every 3rd day 2 vote-roulette spins, every 7th day 3
from pokebot.cmds import vote as _V
with db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins) VALUES (208, 'Daily', 0)")
    c.execute("DELETE FROM daily_claims WHERE user_id = 208")
T0 = 2_000_000_000
gots = [D.claim_daily(208, T0 + d * (D.DAILY_COOLDOWN + 3600)) for d in range(7)]
assert [g["streak"] for g in gots] == [1, 2, 3, 4, 5, 6, 7] and [len(g["pack"]) for g in gots] == [0, 0, 1, 0, 0, 1, 2]
assert all(x in dict(_V.ROULETTE) for g in gots for x in g["pack"])
late = D.claim_daily(208, T0 + 6 * (D.DAILY_COOLDOWN + 3600) + D.DAILY_STREAK_WINDOW + 10)   # more than 48 h later
assert late["streak"] == 1 and D.daily_streak_of(208, T0 + 10**6)["streak"] == 0
assert D.daily_streak_of(208, T0 + 6 * (D.DAILY_COOLDOWN + 3600) + D.DAILY_STREAK_WINDOW + 20)["best"] == 7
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
assert coins(202) == 0 and not get_inventory(202) and _qt(202) in (3, 5), (coins(202), get_inventory(202), _qt(202))
won = ["quintetos-%d" % _qt(202)]
def votes(uid):
    with db() as c:
        return c.execute("SELECT total FROM vote_claims WHERE user_id = ?", (uid,)).fetchone()["total"]
assert votes(202) == 1
assert ctx.sent[0][0].split("\n")[0] == f"Thanks for voting! Your training roulette spin: **{ITEMS[won[0]]['name']}**." and "Vote streak: **1** days" in ctx.sent[0][0]
ctx = Ctx(202); run(vote(ctx))                                    # same vote: no second reward
assert ctx.sent[0][0].startswith("You already claimed your vote reward. You can vote again <t:") and votes(202) == 1
with db() as c: c.execute("UPDATE vote_claims SET last_claim = last_claim - ? WHERE user_id = 202", (V.VOTE_COOLDOWN,))
ctx = Ctx(202); run(vote(ctx)); assert votes(202) == 2      # 12 hours later and voted again
# two claims of the same vote at once (a double click, or the button and the Activity): only one reward
with db() as c: c.execute("UPDATE vote_claims SET last_claim = last_claim - ? WHERE user_id = 202", (V.VOTE_COOLDOWN,))
async def slow_voted(uid):
    await asyncio.sleep(0.05); return True                      # asking top.gg takes a moment
V.has_voted = slow_voted
before = votes(202)
async def both(): return await asyncio.gather(V.claim(202), V.claim(202))
results = asyncio.new_event_loop().run_until_complete(both())
assert votes(202) == before + 1, (before, votes(202))
assert sorted(r[0].startswith("Thanks for voting!") for r in results) == [False, True], results
V.has_voted = fake_voted
# ---- vote streak: a day per UTC day with a vote; every 3rd day a pack of 2 roulette spins, every 7th a pack of 3 ----
import random as _r
with db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins) VALUES (209, 'Streaker', 0)")
    c.execute("DELETE FROM vote_claims WHERE user_id = 209")
DAY = 86400; t0 = 1_000_000 * DAY + 3600
got = [V.grant_reward(209, t0 + d * DAY, rng=_r.Random(d)) for d in range(14)]
assert [g["streak"] for g in got] == list(range(1, 15)), [g["streak"] for g in got]
assert [len(g["pack"]) for g in got] == [0, 0, 1, 0, 0, 1, 2, 0, 1, 0, 0, 1, 0, 2], [g["pack"] for g in got]
assert all(ITEMS[x]["category"] == "currency" for g in got for x in [g["spin"], *g["pack"]])
spins = [V.spin(_r.Random(i)) for i in range(2000)]
share = lambda pred: sum(map(pred, spins)) / len(spins)
assert set(spins) == {"quintetos-5", "quintetos-3"}                            # no 12 / 15 since Dec 16
assert 0.85 < share(lambda x: x == "quintetos-3") < 0.95 and 0.06 < share(lambda x: x == "quintetos-5") < 0.14   # the 5: rare (Dec 17)
second = V.grant_reward(209, t0 + 13 * DAY + 13 * 3600)                # the day's second vote: same streak, no pack
assert second["streak"] == 14 and second["pack"] == []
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
fi = FollowInter(202); run(cv.claim(fi)); assert fi.sent[0].startswith("Thanks for voting!") and votes(202) == 4
fi = FollowInter(201); run(V.VoteView(202).claim(fi)); assert fi.said[0][1][0] == "Vote yourself to claim your own reward."
tr = i18n.tr
assert tr("Thanks for voting! Your training roulette spin: **Adamant Mint**.", "es") == "¡Gracias por votar! Tu tirada de la ruleta de entrenamiento: **Adamant Mint**."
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

# wild drops: no Quintetos, no Master Ball (Dec 16); the boss still can
import random as _rw
from pokebot import loot as _L
for _t in _L.RARITIES:
    _got = {_L.pick_item(_t, _rw.Random(i), source="wild") for i in range(600)}
    assert not any(s.startswith("quintetos-") or s == "master-ball" for s in _got), (_t, _got)
assert "master-ball" in {_L.pick_item("legendary", _rw.Random(i), source="boss") for i in range(600)}
assert "quintetos-1" in {_L.pick_item("rare", _rw.Random(i), source="raid_rare") for i in range(600)}
print("wild drops ok")
