"""Ranked: Elo / tiers / seasons, matchmaking, species clause, level 100, a cross-server battle end to end, restart."""
import asyncio, json, time
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import i18n
from pokebot import ranked as R
from pokebot import battle_store as BS
from pokebot.bot import bot
from pokebot.checks import ACTIVE_BATTLES
from pokebot.cmds import ranked as RC
from pokebot.views.ranked_battle import RankedBattleView

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)


async def fake_render(self):
    self.img_no += 1; self.filename = f"ranked_{self.img_no}.png"; return b"png"
RankedBattleView.render_bytes = fake_render

# ---- Elo, tiers ----
assert R.rating_delta(1000, 1000, 1, 0) == 20 and R.rating_delta(1000, 1000, 1, 20) == 12      # placement K 40, then 24
assert R.rating_delta(1000, 1000, 0.5, 20) == 0
assert R.rating_delta(1000, 1400, 1, 20) > 20 > R.rating_delta(1400, 1000, 1, 20)               # upsets pay more
assert [R.tier_of(x) for x in (900, 1100, 1300, 1500)] == ["Poke Ball", "Great Ball", "Ultra Ball", "Master Ball"]
print("elo ok")

# ---- seasons: archive + soft reset, only forwards ----
nov = time.mktime((2026, 11, 20, 12, 0, 0, 0, 0, 0)); dec = time.mktime((2026, 12, 2, 12, 0, 0, 0, 0, 0))
assert R.ensure_season(nov) == "2026-11"
with db() as c:
    c.execute("INSERT INTO ranked (user_id, rating, wins, peak) VALUES (900, 1400, 5, 1420), (901, 1000, 0, 1000)")
assert R.ensure_season(dec) == "2026-12" and R.ensure_season(nov) == "2026-12"
with db() as c:
    assert dict(c.execute("SELECT rating, wins, peak FROM ranked WHERE user_id = 900").fetchone()) == {"rating": 1200, "wins": 0, "peak": 1200}
    hist = [tuple(r.values()) for r in c.execute("SELECT season, user_id, position, rating FROM ranked_history")]
    c.execute("DELETE FROM ranked"); c.execute("DELETE FROM ranked_meta")
assert hist == [("2026-11", 900, 1, 1400)], hist                  # only trainers who played are archived
print("seasons ok")

# ---- matchmaking ----
none = lambda a, b, n: False
q = [{"user_id": 1, "rating": 1000, "joined": 0}, {"user_id": 2, "rating": 1450, "joined": 0}, {"user_id": 3, "rating": 1040, "joined": 5}]
assert [(a["user_id"], b["user_id"]) for a, b in R.find_pairs(q, now=10, rematch=none)] == [(1, 3)]   # closest rating
assert R.find_pairs(q[:2], now=60, rematch=none) == []              # 450 apart: too far... for now
assert R.find_pairs(q[:2], now=150, rematch=none) != []             # ...the window widens while they wait
assert R.find_pairs(q[:2], now=1000, rematch=lambda a, b, n: True) == []   # no instant rematch
print("matchmaking ok")


# ---- two trainers, two servers, two languages ----
class Channel:
    def __init__(self, cid, guild): self.id, self.guild, self.sent = cid, guild, []
    async def send(self, content=None, **kw):
        msg = Message(self, content, kw, i18n.current_lang()); self.sent.append(msg); return msg
    def get_partial_message(self, mid): return Message(self, None, {}, None)


class Message:
    def __init__(self, channel, content, kw, lang): self.channel, self.content, self.kw, self.lang, self.edits = channel, content, kw, lang, []
    id = 1
    async def edit(self, **kw): self.edits.append((kw, i18n.current_lang()))


class Ctx:
    def __init__(self, user, channel): self.author, self.channel, self.guild, self.interaction, self.sent = user, channel, channel.guild, None, []
    async def send(self, content=None, **kw):
        msg = Message(self.channel, content, kw, i18n.current_lang()); self.sent.append(msg); return msg


ana = Obj(id=101, name="ana", display_name="Ana", mention="<@101>")
ben = Obj(id=102, name="ben", display_name="Ben", mention="<@102>")
ch_es, ch_en = Channel(1, Obj(id=11, preferred_locale="es-ES")), Channel(2, Obj(id=22, preferred_locale="en-US"))
i18n.set_pref(101, "es", True); i18n.set_pref(102, "en", True)
IVS = json.dumps({k: 31 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")})
with db() as c:
    for uid, name in ((101, "Ana"), (102, "Ben")):
        c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, ?, 0)", (uid, name))
    def mon(uid, rid, dex, name, slot, lvl):
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, exp, moves, ivs, evs, nature, friendship, "
                  "slot, shiny, ability, gender) VALUES (?, ?, ?, ?, ?, 0, '[\"tackle\"]', ?, '{}', 'Hardy', 70, ?, 0, 'Static', '-')",
                  (uid, rid, dex, name, lvl, IVS, slot))
    mon(101, 1, 25, "Pikachu", 1, 12); mon(101, 2, 25, "Pikachu", 2, 15)          # Ana: two Pikachu
    mon(102, 1, 297, "Hariyama", 1, 30)

_ranked = bot.get_command("ranked").callback
def ranked(ctx, **kw):                 # like a real command: the bot picks the player's language first (before_invoke)
    i18n.use_ctx(ctx)
    return _ranked(ctx, **kw)
ctx = Ctx(ana, ch_es); run(ranked(ctx))
assert "Species clause" in ctx.sent[0].content and 101 not in RC.QUEUE, ctx.sent[0].content
with db() as c: c.execute("UPDATE pokedex SET pokemon_id = 94, pokemon_name = 'Gengar' WHERE user_id = 101 AND id = 2")
ctx_a = Ctx(ana, ch_es); run(ranked(ctx_a))
assert 101 in RC.QUEUE and ctx_a.sent[0].content.startswith("Searching for a ranked opponent... Your rating: **1000** (Poke Ball)")
assert ctx_a.sent[0].lang == "es" and ctx_a.sent[0].kw["view"].children[0].label == "Leave queue"
ctx = Ctx(ana, ch_es); run(ranked(ctx)); assert "already in the ranked queue" in ctx.sent[0].content
ctx_b = Ctx(ben, ch_en); run(ranked(ctx_b))
assert set(RC.QUEUE) == {101, 102} and RC.matchmaker.is_running()
print("queue ok")

# the matchmaker pairs them: each one hears about it in their own language, the battle appears in BOTH channels
run(RC.matchmaker.fn())
assert RC.QUEUE == {} and {101, 102} <= ACTIVE_BATTLES
found_a, lang_a = ctx_a.sent[0].edits[0]
assert found_a["content"].startswith("Opponent found: **Ben** (1000, Poke Ball)") and lang_a == "es"
assert ctx_b.sent[0].edits[0][1] == "en"
battle_es, battle_en = ch_es.sent[0], ch_en.sent[0]
assert battle_es.content == "<@101> - ranked battle! Good luck!" and battle_es.lang == "es"
assert battle_en.content == "<@102> - ranked battle! Good luck!" and battle_en.lang == "en"     # only your own mention
view = battle_es.kw["view"]
assert battle_en.kw["view"] is view and isinstance(view, RankedBattleView)
assert view.make_embed().title == "Ranked: Ana (1000, Poke Ball) vs Ben (1000, Poke Ball)"
assert [p["level"] for p in view.parties["player"]] == [100, 100] and view.parties["opp"][0]["level"] == 100
with db() as c:                                                    # stored Pokemon keep their real level
    assert [r["level"] for r in c.execute("SELECT level FROM pokedex WHERE user_id = 101 ORDER BY id")] == [12, 15]
row = BS.saved_battles()[0]
assert row["kind"] == "ranked" and BS.decode(json.loads(row["data"]))["channel_ids"] == {"player": 1, "opp": 2}
print("match ok")

# ---- a restart in the middle: the battle comes back in both channels ----
async def stop_timer(v): v.cancel_timer()
run(stop_timer(view)); ACTIVE_BATTLES.clear()
ch_es2, ch_en2 = Channel(1, ch_es.guild), Channel(2, ch_en.guild)
class FakeBot:
    def get_channel(self, cid): return {1: ch_es2, 2: ch_en2}.get(cid)
    def get_user(self, uid): return {101: ana, 102: ben}.get(uid)
    async def fetch_channel(self, cid): return self.get_channel(cid)
    async def fetch_user(self, uid): return self.get_user(uid)
import pokebot.bot as botmod
real_bot, botmod.bot = botmod.bot, FakeBot()
BS.RESUME_PAUSE = 0
assert run(BS.resume_battles(FakeBot())) == 1
botmod.bot = real_bot
assert ch_es2.sent[0].content == "<@101>, the bot restarted: your ranked battle continues here!" and ch_es2.sent[0].lang == "es"
assert ch_en2.sent[0].lang == "en"
view = ch_es2.sent[0].kw["view"]
assert view.ratings == {"player": 1000, "opp": 1000} and {101, 102} <= ACTIVE_BATTLES
print("restart ok")

# ---- the end: Ana wins, both ratings change, both messages show it ----
run(view.conclude("player", ["Ben forfeited the battle."]))
assert view.over and not ({101, 102} & ACTIVE_BATTLES) and BS.saved_battles() == []
assert dict(R.get_rating(101))["rating"] == 1020 and dict(R.get_rating(102))["rating"] == 980
assert "Ana's rating: 1000 -> 1020 (+20, Poke Ball)" in view.log and "Ben's rating: 1000 -> 980 (-20, Poke Ball)" in view.log
assert ch_es2.sent[0].edits[-1][1] == "es" and ch_en2.sent[0].edits[-1][1] == "en"
run(view.conclude("player", []))                                   # concluding twice never rates twice
assert dict(R.get_rating(101))["rating"] == 1020
assert i18n.tr("Ana's rating: 1000 -> 1020 (+20, Poke Ball)", "es") == "Puntuación de Ana: 1000 -> 1020 (+20, Poke Ball)"
print("result ok")

# ---- !rank and !leaderboard ----
ctx = Ctx(ana, ch_es); i18n.use_ctx(ctx); run(bot.get_command("rank").callback(ctx))
e = ctx.sent[0].kw["embed"]
assert e.title.startswith("Ana - ranked season") and e.fields[0].name == "Puntuación" and "**1020**" in e.fields[0].value
assert e.fields[2].value == "#1" and e.fields[3].value == "1W 0L 0D"
i18n.use_user(102)
ctx = Ctx(ben, ch_en); run(bot.get_command("leaderboard").callback(ctx))
e = ctx.sent[0].kw["embed"]
assert e.description.split("\n") == ["**1.** Ana - **1020** (Poke Ball) | 1W 0L 0D", "**2.** Ben - **980** (Poke Ball) | 0W 1L 0D"]
assert e.footer.text == "Your position: #2 (980)"
print("rank ok")

# ---- leaving, time-outs, rematch protection ----
ctx = Ctx(ana, ch_es); run(ranked(ctx))
ctx = Ctx(ana, ch_es); run(ranked(ctx, action="salir"))
assert 101 not in RC.QUEUE
ctx = Ctx(ana, ch_es); run(ranked(ctx, action="leave")); assert ctx.sent[0].content == "You're not in the ranked queue."
ctx_a = Ctx(ana, ch_es); run(ranked(ctx_a)); ctx_b = Ctx(ben, ch_en); run(ranked(ctx_b))
run(RC.matchmaker.fn())
assert set(RC.QUEUE) == {101, 102}, "they just played: no instant rematch"
RC.QUEUE[101]["joined"] -= R.QUEUE_TIMEOUT + 1
run(RC.matchmaker.fn())
assert 101 not in RC.QUEUE and ctx_a.sent[0].edits[-1][0]["content"].startswith("No opponent found")
RC.QUEUE.clear()
print("RANKED TESTS PASSED")
