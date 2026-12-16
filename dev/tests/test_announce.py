"""Posts to the official Discord (announce.py): nothing without a channel, market listings / requests, feed lines,
world bosses and one post per raid window, each kind in its own picked channel, in the server's language; the dev
panel's route (channel list, save, test posts), developers only."""
import asyncio, json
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


class Channel:
    def __init__(self, cid, locale="es-ES"):
        self.id, self.guild, self.sent = cid, Guild(locale), []

    def permissions_for(self, me):
        return Perms()

    async def send(self, embed=None, **kw):
        self.sent.append(embed)
        return object()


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
    AN.set_routes({k: "555" for k in AN.KINDS})
    assert AN.routes() == {k: 555 for k in AN.KINDS}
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
    print("feed / boss / raid ok")

    # ---- another channel (an English server) for one kind --------------------------------------------------------
    AN.set_routes({"champion": 777})
    en = CHANNELS[777]
    F.champion(1, rematch=True)
    await settle()
    assert not ch.sent and len(en.sent) == 1 and "Champion" in en.sent[0].title, en.sent
    assert "/play" in en.sent[0].footer.text
    print("english / split ok")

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


asyncio.run(main())
print("ANNOUNCE TESTS PASSED")
