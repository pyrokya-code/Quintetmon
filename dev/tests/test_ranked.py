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


from pokebot.pvp import PvPBattleView


async def fake_render(self, viewer="player"):          # remembers whose point of view each image was drawn from
    self.img_no += 1
    self.filename = self.filenames[viewer] = f"pvp_{self.img_no}.png"
    return Obj(viewer=viewer, filename=self.filename)
PvPBattleView.render_file = fake_render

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
DMS = {}
def open_dm(uid):
    async def create_dm():
        if DMS.get(uid) == "closed":
            raise discord.HTTPException()
        return DMS.setdefault(uid, Channel(1000 + uid, None))
    return create_dm
ana.create_dm, ben.create_dm = open_dm(101), open_dm(102)
import discord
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

# the matchmaker pairs them: each one hears about it where they queued, and the battle goes to their DMs
run(RC.matchmaker.fn())
assert RC.QUEUE == {} and {101, 102} <= ACTIVE_BATTLES
found_a, lang_a = ctx_a.sent[0].edits[0]
assert found_a["content"] == "Opponent found: **Ben** (1000, Poke Ball)! The battle continues in your DMs." and lang_a == "es"
assert ctx_b.sent[0].edits[0][1] == "en"
assert ch_es.sent == [] and ch_en.sent == []                      # nothing of the battle in the servers' channels
dm_a, dm_b = DMS[101].sent[0], DMS[102].sent[0]
assert dm_a.content == "Ranked battle against **Ben**! Good luck!" and dm_a.lang == "es"
assert dm_b.content == "Ranked battle against **Ana**! Good luck!" and dm_b.lang == "en"
view = dm_a.kw["view"].battle                                  # each DM carries its own panel of buttons
assert dm_b.kw["view"].battle is view and isinstance(view, RankedBattleView)
assert (dm_a.kw["view"].side, dm_b.kw["view"].side) == ("player", "opp")
assert dm_a.kw["file"].viewer == "player" and dm_b.kw["file"].viewer == "opp"      # each image from its own side
assert dm_a.kw["embed"].title == "Ranked: Ana (1000, Poke Ball) vs Ben (1000, Poke Ball)"
assert dm_b.kw["embed"].title == "Ranked: Ben (1000, Poke Ball) vs Ana (1000, Poke Ball)"
assert [p["level"] for p in view.parties["player"]] == [100, 100] and view.parties["opp"][0]["level"] == 100
with db() as c:                                                    # stored Pokemon keep their real level
    assert [r["level"] for r in c.execute("SELECT level FROM pokedex WHERE user_id = 101 ORDER BY id")] == [12, 15]
assert BS.saved_battles()[0]["kind"] == "ranked"
print("match ok")

# ---- team preview: both DMs show both teams and a lead menu; leads stay hidden until both picked ----
assert view.preview and dm_a.kw["embed"].description.startswith("Team preview")
assert getattr(dm_a.kw["view"].children[0], "placeholder", None) == "Choose your lead!"
assert i18n.tr("Choose your lead!", "es") == "¡Elige a tu Pokémon inicial!" and i18n.tr("Ben's team", "es") == "Equipo de Ben"
view.leads["player"] = 0                                           # Ana picked; Ben hasn't
assert "Ana" not in view.status_text() and "Ben" in view.status_text()
view.leads["opp"] = 0
run(view.open_battle())
assert not view.preview and view.field["active"]["player"] is view.parties["player"][0]
assert view.log[:2] == [f"{n} sent out {m}!" for n, m in (("Ana", "Pikachu"), ("Ben", "Hariyama"))] or \
       sorted(view.log[:2]) == sorted(["Ana sent out Pikachu!", "Ben sent out Hariyama!"]), view.log
print("team preview ok")

# ---- each log from its own side: no owner names, the other trainer's Pokemon marked "(rival)" ----
view.log = [f"{view.mon('player')['label']} used Tackle!", f"It hurt {view.mon('opp')['label']}!",
            f"Reflect wore off on {view.field['names']['opp']} side."]
log_a, log_b = view.make_embed("player").fields[0].value, view.make_embed("opp").fields[0].value
assert log_a == "```Pikachu used Tackle!\nIt hurt Hariyama (rival)!\nReflect wore off on the rival's side.```", log_a
assert log_b == "```Pikachu (rival) used Tackle!\nIt hurt Hariyama!\nReflect wore off on your side.```", log_b
assert "Ana" not in log_a + log_b and "Ben" not in log_a + log_b
assert i18n.tr("Reflect wore off on your side.", "es") == "¡Reflect se acabó en tu lado!"
print("point of view ok")

# ---- a restart in the middle: the battle comes back in both DMs ----
async def stop_timer(v): v.cancel_timer()
run(stop_timer(view)); ACTIVE_BATTLES.clear()
class FakeBot:
    def get_channel(self, cid): return None
    def get_user(self, uid): return {101: ana, 102: ben}.get(uid)
    async def fetch_channel(self, cid): return Channel(cid, None)
    async def fetch_user(self, uid): return self.get_user(uid)
BS.RESUME_PAUSE = 0
assert run(BS.resume_battles(FakeBot())) == 1
again_a, again_b = DMS[101].sent[-1], DMS[102].sent[-1]
assert again_a.content == "The bot restarted: your ranked battle against **Ben** continues here!" and again_a.lang == "es"
assert again_b.lang == "en"
view = again_a.kw["view"].battle
assert view.ratings == {"player": 1000, "opp": 1000} and {101, 102} <= ACTIVE_BATTLES
print("restart ok")

# ---- the end: Ana wins, both ratings change, both DMs show it ----
run(view.conclude("player", ["Ben forfeited the battle."]))
assert view.over and not ({101, 102} & ACTIVE_BATTLES) and BS.saved_battles() == []
assert dict(R.get_rating(101))["rating"] == 1020 and dict(R.get_rating(102))["rating"] == 980
assert "Ana's rating: 1000 -> 1020 (+20, Poke Ball)" in view.log and "Ben's rating: 1000 -> 980 (-20, Poke Ball)" in view.log
assert again_a.edits[-1][1] == "es" and again_b.edits[-1][1] == "en"
assert again_a.edits[-1][0]["attachments"][0].viewer == "player" and again_b.edits[-1][0]["attachments"][0].viewer == "opp"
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
assert R.rematch_cooldown(R.ANTI_FARM_FROM - 1) == 0 and R.rematch_cooldown(R.ANTI_FARM_FROM) == 900
assert not R.recently_matched(101, 102, now=R.ANTI_FARM_FROM - 60)            # before point zero: again right away
R.ANTI_FARM_FROM = 0                                                         # point zero reached
ctx_a = Ctx(ana, ch_es); run(ranked(ctx_a)); ctx_b = Ctx(ben, ch_en); run(ranked(ctx_b))
run(RC.matchmaker.fn())
assert set(RC.QUEUE) == {101, 102}, "they just played: no instant rematch"
RC.QUEUE[101]["joined"] -= R.QUEUE_TIMEOUT + 1
run(RC.matchmaker.fn())
assert 101 not in RC.QUEUE and ctx_a.sent[0].edits[-1][0]["content"].startswith("No opponent found")
RC.QUEUE.clear()
print("queue rules ok")

# ---- closed DMs: the battle can't start, the trainer is told why, the other one goes back to the queue ----
DMS[102] = "closed"
before_a = len(DMS[101].sent)
ctx_a = Ctx(ana, ch_es); ctx_b = Ctx(ben, ch_en)
a = {"user_id": 101, "user": ana, "channel": ch_es, "rating": 1020, "joined": time.time(), "message": Message(ch_es, "", {}, "es")}
b = {"user_id": 102, "user": ben, "channel": ch_en, "rating": 980, "joined": time.time(), "message": Message(ch_en, "", {}, "en")}
assert run(RC.start_ranked(a, b)) is False
assert not ({101, 102} & ACTIVE_BATTLES) and set(RC.QUEUE) == {101}                # Ana keeps her place
assert b["message"].edits[-1][0]["content"].startswith("Ranked battles are played in DMs and I can't send you one")
cancelled = DMS[101].sent[before_a]                                                  # Ana's DM had already gone out
assert cancelled.edits[-1][0]["content"] == "Battle cancelled: your opponent's DMs are closed."
RC.QUEUE.clear()

# ---- a friendly !challenge also goes to DMs; the challenge channel only says where ----
from pokebot import pvp as P
DMS[102] = Channel(1102, None)
class Typing:
    async def __aenter__(s): return s
    async def __aexit__(s, *a): return False
ch_es.typing = lambda: Typing()
ACTIVE_BATTLES.update({101, 102})
run(P.start_pvp(ch_es, ana, ben))
assert ch_es.sent[-1].content == "<@101> <@102> - the battle continues in your DMs!"
friendly = DMS[102].sent[-1]
assert friendly.content == "Your battle against **Ana** begins!" and type(friendly.kw["view"].battle) is P.PvPBattleView
async def stop(v): v.cancel_timer()
run(stop(friendly.kw["view"].battle)); ACTIVE_BATTLES.clear(); BS.drop_battle(friendly.kw["view"].battle)
DMS[101] = "closed"
ACTIVE_BATTLES.update({101, 102})
run(P.start_pvp(ch_es, ana, ben))
assert ch_es.sent[-1].content.startswith("I can't send **Ana** a DM, so the battle can't start.") and not ACTIVE_BATTLES
print("friendly ok")
print("RANKED TESTS PASSED")
