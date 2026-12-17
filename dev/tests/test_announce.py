"""Posts to the official Discord (announce.py): nothing without a channel, market listings / requests, feed lines,
world bosses and one post per raid window, each kind in its own picked channel, in the server's language; the dev
panel's route (channel list, save, test posts), developers only."""
import asyncio, json, time
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import announce as AN, market as M, market_requests as R, feed as F
from pokebot.items import add_item


class Guild:
    def __init__(self, locale):
        self.preferred_locale = locale
        self.me = object()


class Perms:
    send_messages = embed_links = True


import discord


class Channel:
    ids = 1000
    def __init__(self, cid, locale="es-ES"):
        self.id, self.guild, self.sent, self.messages, self.edits = cid, Guild(locale), [], {}, []

    def permissions_for(self, me):
        return Perms()

    async def send(self, embed=None, embeds=None, **kw):
        self.sent.append(embed if embed is not None else embeds)
        Channel.ids += 1
        msg = type("Msg", (), {"id": Channel.ids})()
        self.messages[msg.id] = self.sent[-1]
        return msg

    async def history(self, limit=None):
        return
        yield

    def get_partial_message(self, mid):
        channel = self
        class Partial:
            async def edit(self, embeds=None, **kw):
                if mid not in channel.messages:
                    raise discord.NotFound("gone")
                channel.messages[mid] = embeds
                channel.edits.append(mid)
        return Partial()


CHANNELS = {555: Channel(555), 777: Channel(777, "en-US")}


async def fake_channel(cid):
    if cid not in CHANNELS:
        raise LookupError("unknown channel")
    return CHANNELS[cid]
AN._channel = fake_channel

with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 100000), (2, 'Misty', 100000)")
    add_item(c, 1, "leftovers", 6)
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, box_slot, ivs, evs, moves, nature, "
              "ability, is_hidden_ability, shiny) VALUES (1, 50, 445, 'garchomp', 60, NULL, 1, ?, '{}', '[\"tackle\"]', "
              "'Jolly', 'rough-skin', 1, 1)",
              (json.dumps({"hp": 31, "attack": 31, "defense": 31, "special-attack": 0, "special-defense": 31, "speed": 31}),))
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) "
              "VALUES (1, 51, 25, 'pikachu', 10, 1, '{}', '{}', '[\"tackle\"]')")


async def settle():
    await asyncio.sleep(0)
    pending = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
    if pending:
        await asyncio.gather(*pending)


async def main():
    ch = CHANNELS[555]
    # ---- no channel: nothing goes out (and nothing breaks) ----------------------------------------------------------
    assert AN.notify("market", user=1, item="leftovers", qty=1, price=10) is None
    M.create_listing(1, "leftovers", 1, 500)
    await settle()
    assert not ch.sent
    print("off ok")

    # ---- the panel picks a channel per kind ----------------------------------------------------------------------
    AN.set_routes({k: "555" for k in AN.KINDS if k not in AN.CHAT})        # (chat rooms: test_chat_bridge.py)
    assert AN.routes() == {k: 555 for k in AN.KINDS if k not in AN.CHAT}
    assert await AN.test_posts() == {"555": True}
    assert len(ch.sent) == 1 and "canal" in ch.sent[0].description            # the test post, in Spanish
    ch.sent.clear()
    print("routes ok")

    # ---- market: an item and a Pokemon listing; requests ----------------------------------------------------------
    M.create_listing(1, "leftovers", 2, 1500)
    M.list_pokemon(1, 50, 90000)
    R.create_item_request(2, "leftovers", 3, 2000)
    R.create_pokemon_request(2, {"id": 445, "name": "garchomp", "std_abilities": ["sand-veil"], "hidden_abilities": ["rough-skin"]},
                             {"ivs": {"speed": 31}, "nature": "jolly", "ability": "rough-skin", "shiny": True}, 50000)
    await settle()
    item, mon, req_item, req_mon = ch.sent
    assert "Ash" in item.description and "2×" in item.description and "1,500" in item.description, item.description
    assert item.title.startswith("🛒") and "mercado" in item.title
    assert "Garchomp" in mon.description and "★" in mon.description and "90,000" in mon.description, mon.description
    fields = {f.name: f.value for f in mon.fields}
    assert fields["IVs"] == "31/31/31/0/31/31 (5×31)" and "oculta" in fields["Habilidad"], fields
    assert "shiny/445.png" in mon.thumbnail
    assert "Misty" in req_item.description and "2,000" in req_item.description
    rf = {f.name: f.value for f in req_mon.fields}
    assert "Vel 31" in rf["IVs (mínimo)"] and "50,000" in req_mon.description, rf
    ch.sent.clear()
    print("market ok")

    # ---- a kind with no channel stays quiet ---------------------------------------------------------------------
    AN.set_routes({"market": ""})
    assert "market" not in AN.routes() and AN.routes()["request"] == 555
    M.create_listing(1, "leftovers", 1, 100)
    await settle()
    assert not ch.sent
    AN.set_routes({"market": "555"})
    print("kinds ok")

    # ---- feed lines, the boss, raids --------------------------------------------------------------------------------
    F.caught(1, {"species": "rayquaza", "shiny": True, "is_legendary": True}, 384, mon={"name": "Rayquaza"})
    F.caught(1, {"species": "rattata"}, 19)                                  # not feed-worthy: no post
    F.hatched(2, {"species": "eevee", "id": 133, "shiny": True})
    F.champion(2)
    F.titles(1, ["kanto-ace"])
    AN.notify("boss", name="Giovanni", level=70, ends=2000000000)
    await settle()
    catch, hatch, champ, title, boss = ch.sent
    assert "Rayquaza" in catch.description and "shiny" in catch.title.lower() and "shiny/384.png" in catch.thumbnail
    assert "Eevee" in hatch.description and "Misty" in champ.description and "Alto Mando" in champ.description
    assert "Kanto" in title.description and "Giovanni" in boss.description and "<t:2000000000:R>" in boss.description
    ch.sent.clear()

    from pokebot import raids as RD
    async def fake_raid(now=None):
        return {"window": RD.raid_window(now), "stars": 5, "floors": [{}, {}, {}, {}, {}]}
    RD.current_raid = fake_raid
    now = RD.window_start(RD.raid_window()) + 60
    await AN.check_raid(now)
    await AN.check_raid(now + 60)                                            # same window: once
    await settle()
    assert len(ch.sent) == 1 and "5★" in ch.sent[0].description and "5 pisos" in ch.sent[0].description, ch.sent
    ch.sent.clear()

    # the boss (the last floor's Pokemon) is named, with its picture and every floor listed
    names = {16: "pidgeotto", 150: "mewtwo"}
    async def fake_base(dex):
        return {"species": names[dex]} if dex in names else None
    import pokebot.api as API
    real_base, API.get_pokemon_base = API.get_pokemon_base, fake_base
    raid = {"window": RD.raid_window(now), "stars": 2, "floors": [{"dex": 16}, {"dex": 150}]}
    AN.notify("raid", **await AN.raid_post(raid, now))
    await settle()
    e = ch.sent[0]
    assert "Mewtwo" in e.title and "Jefe final: **Mewtwo**" in e.description and "/150.png" in e.thumbnail, e.description
    assert "Piso 1: Pidgeotto" in e.fields[0].value and "Piso 2: Mewtwo" in e.fields[0].value, e.fields
    en_embed = AN.embed_for("raid", {"stars": 2, "floors": 2, "ends": 1, "lineup": await AN.raid_lineup(raid)}, "en")
    assert "Final boss: **Mewtwo**" in en_embed.description and en_embed.fields[0].name == "Floors"
    raid["floors"].append({"dex": 99999})                                   # a floor whose data can't be read: no crash
    assert (await AN.raid_lineup(raid))[-1]["species"] is None
    AN.raid_spawned(raid, now)                                             # a dev's spawnraid posts the same way
    await settle(); await settle()
    assert len(ch.sent) == 2 and "Mewtwo" in ch.sent[1].title, ch.sent
    API.get_pokemon_base = real_base
    ch.sent.clear()
    print("feed / boss / raid ok")

    # ---- another channel (an English server) for one kind --------------------------------------------------------
    AN.set_routes({"champion": 777})
    en = CHANNELS[777]
    F.champion(1, rematch=True)
    await settle()
    assert not ch.sent and len(en.sent) == 1 and "Champion" in en.sent[0].title, en.sent
    assert "/play" in en.sent[0].footer.text
    print("english / split ok")

    # ---- legendary and shiny catches, each to its own channel -------------------------------------------------------
    ch.sent.clear(); en.sent.clear()
    AN.set_routes({"legend": 555, "shiny": 777})
    F.caught(1, {"species": "mewtwo", "is_legendary": True}, 150,
             mon={"ivs": {"hp": 31, "attack": 31, "defense": 31, "special-attack": 31, "special-defense": 31, "speed": 0},
                  "nature": "Timid", "ability": "Unnerve", "hidden_ability": True})
    F.caught(1, {"species": "pikachu", "shiny": True}, 25)
    F.caught(1, {"species": "lugia", "shiny": True, "is_legendary": True}, 249)       # both channels
    await settle()
    assert [e.description.split("**")[3] for e in ch.sent] == ["Mewtwo", "Lugia"], [e.description for e in ch.sent]
    assert [e.description.split("**")[3] for e in en.sent] == ["Pikachu", "Lugia"], [e.description for e in en.sent]
    mf = {f.name: f.value for f in ch.sent[0].fields}
    assert mf["IVs"] == "31/31/31/31/31/0 (5×31)" and "Unnerve" in mf["Habilidad"] and "oculta" in mf["Habilidad"], mf
    assert "Naturaleza" in mf and not ch.sent[1].fields                    # no summary: no fields
    AN.set_routes({"shiny": 555}); ch.sent.clear()
    F.caught(1, {"species": "lugia", "shiny": True, "is_legendary": True}, 249)       # same channel: once
    await settle()
    assert len(ch.sent) == 1
    with db() as c:                                                                   # the old combined route
        c.execute("DELETE FROM announce_settings WHERE key IN ('route:legend', 'route:shiny')")
        c.execute("INSERT INTO announce_settings (key, value) VALUES ('route:catch', '777')")
    assert AN.routes()["legend"] == 777 and AN.routes()["shiny"] == 777
    AN.set_routes({"legend": 555, "shiny": ""})
    assert AN.routes()["legend"] == 555 and "shiny" not in AN.routes()
    AN.set_routes({"legend": 555, "shiny": 555})
    print("legend / shiny ok")

    # ---- old legendary posts (no IVs / nature / ability) are edited once from the feed's summary ----------------------
    import datetime
    from pokebot.bot import bot
    old_ch = Channel(888)
    CHANNELS[888] = old_ch
    with db() as c:
        mew_at = c.execute("SELECT at FROM feed WHERE kind = 'catch' AND data LIKE '%mewtwo%' ORDER BY id DESC").fetchone()[0]
    class Msg:
        def __init__(self, embed, at, mine=True):
            self.embeds, self.edited = [embed], None
            self.created_at = datetime.datetime.fromtimestamp(at, datetime.timezone.utc)
            self.author = getattr(bot, "user", None) if mine else "someone"
        async def edit(self, embed=None, **kw):
            self.edited = embed
    def plain(species, dex):
        e = AN.embed_for("legend", {"user": 1, "species": species, "dex": dex, "legendary": True}, "es")
        e.thumbnail = type("T", (), {"url": e.thumbnail})()                      # (the real Embed's shape)
        return e
    old = [Msg(plain("mewtwo", 150), mew_at + 2), Msg(plain("mewtwo", 150), mew_at - 9999), Msg(plain("lugia", 249), mew_at)]
    async def history(limit=None):
        for m in old:
            yield m
    old_ch.history = history
    AN.set_routes({"legend": 888})
    assert await AN.backfill_once() == 1
    fixed = {f.name: f.value for f in old[0].edited.fields}
    assert "Unnerve" in fixed["Habilidad"] and fixed["IVs"].startswith("31/31") and "Mewtwo" in old[0].edited.description
    assert old[1].edited is None and old[2].edited is None                    # too far in time / no summary kept
    assert await AN.backfill_once() is None                                   # once
    AN.set_routes({"legend": 555})
    print("backfill ok")

    # ---- the dev panel's route: developers only ----------------------------------------------------------------------
    from pokebot import activity_api as A
    from pokebot.config import DEV_IDS
    class Req:
        def __init__(self, uid, method="GET", body=None):
            self.headers = {"Authorization": f"Bearer {A.new_session(uid, 'X')}"}
            self.query, self.match_info, self.method, self._body = {}, {}, method, body
        async def json(self):
            return self._body
        async def read(self):
            return json.dumps(self._body).encode()
        async def text(self):
            return json.dumps(self._body)
    assert (await A.dev_announce(Req(1))).status == 403
    dev = next(iter(DEV_IDS))
    r = json.loads((await A.dev_announce(Req(dev, "POST", {"routes": {"raid": ""}}))).text)
    assert "raid" not in r["routes"] and r["routes"]["market"] == "555" and len(r["kinds"]) == len(AN.KINDS)
    assert isinstance(r["servers"], list) and "invite" in r
    import os; os.environ["DISCORD_CLIENT_ID"] = "42"
    assert "client_id=42" in AN.invite_url() and "scope=bot" in AN.invite_url()
    print("panel ok")

    # ---- live boards: posted once, edited only when changed, posted again when deleted -------------------------------
    from pokebot import boards as BD, guilds as GU
    ch.sent.clear()
    AN.set_routes({k: "" for k in AN.KINDS})
    AN.set_routes({"guilds": "555", "leaders": "555", "calendar": "555", "ticket": "555"})
    for b in AN.LIVE:                                                        # (the panel test above already posted them)
        BD._store(b, None, None)
    BD._last.clear()
    res = await BD.refresh()
    assert res == {"guilds": "posted", "leaders": "posted", "calendar": "posted"}, res
    guilds_msg, leaders_msg, cal_msg = ch.sent
    assert "gremios" in guilds_msg[0].description.lower() or "gremio" in guilds_msg[0].description.lower()
    lf = {f.name: f.value for f in leaders_msg[0].fields}
    assert "Ash" in lf["💰 Monedas"] and "🥇" in lf["💰 Monedas"], lf
    cf = {f.name: f.value for f in cal_msg[0].fields}
    assert "<t:" in cf["🛡️ Incursión"] and "🎟️ Pase de batalla" in cf and "🏰 Semana de gremios" in cf, cf
    assert await BD.refresh() == {"guilds": "same", "leaders": "same", "calendar": "same"}
    GU.found(1, "Team Rocket", "TR")                                       # the directory changes
    BD._last["guilds"] = (BD._last["guilds"][0], 0)                         # (the edit wait has passed)
    res = await BD.refresh()
    assert res["guilds"] == "edited" and len(ch.sent) == 3
    gid = BD._stored("guilds")[1]
    assert any("Team Rocket" in f.name for f in ch.messages[gid][0].fields)
    del ch.messages[gid]                                                     # deleted by hand
    assert (await BD.refresh(force=True))["guilds"] == "posted" and len(ch.sent) == 4
    # the leaderboards are live: a change shows within EDIT_EVERY["leaders"] (15 s), not before
    assert BD.EDIT_EVERY["leaders"] <= 15 and BD.TICK <= 15
    with db() as c:
        c.execute("UPDATE trainers SET coins = coins + 999999 WHERE user_id = 2")
    assert (await BD.refresh())["leaders"] == "same"                         # just edited: waits
    BD._last["leaders"] = (BD._last["leaders"][0], time.time() - 16)
    assert (await BD.refresh())["leaders"] == "edited"
    lid = BD._stored("leaders")[1]
    coins = {f.name: f.value for f in ch.messages[lid][0].fields}["💰 Monedas"]
    assert coins.index("Misty") < coins.index("Ash"), coins
    print("boards ok")

    # ---- tickets --------------------------------------------------------------------------------------------------------
    from pokebot import tickets as TK
    ch.sent.clear()
    def refused(fn):
        try:
            fn()
        except TK.TicketError as e:
            return str(e)
    assert refused(lambda: TK.create(2, "bug", "short")) == "short"
    assert refused(lambda: TK.create(2, "nope", "a long enough text")) == "category"
    n = TK.create(2, "bug", "The raid froze on floor 3 <@&123>")
    await settle()
    tk = ch.sent[-1]
    assert f"#{n}" in tk.title and "Error" in tk.title and "floor 3" in tk.description
    assert "Misty" in tk.fields[0].value and "<@2>" in tk.fields[0].value
    TK.create(2, "idea", "More world bosses please"); TK.create(2, "other", "Thanks for the game!")
    assert refused(lambda: TK.create(2, "bug", "a fourth one today")) == "limit"
    r = json.loads((await A.ticket_send(Req(1, "POST", {"category": "question", "text": "How do I breed?"}))).text)
    assert r["ok"] and r["id"]
    AN.set_routes({"ticket": ""})
    assert refused(lambda: TK.create(1, "bug", "nobody reads this")) == "closed"
    print("tickets ok")


asyncio.run(main())
print("ANNOUNCE TESTS PASSED")
