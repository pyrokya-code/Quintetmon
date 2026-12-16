"""The updates channel (updates.py, changelog.py): nothing without a channel, every entry posted once in order as
English + Spanish embeds, edits for changed text, nothing posted twice after a restart or a channel switch, and the
changelog itself within Discord's limits with no player commands or odds."""
import asyncio, re
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
import discord
from pokebot import announce as AN, updates as U, changelog as C

# ---- the changelog ----------------------------------------------------------------------------------------------------
assert not U.problems(), U.problems()
assert C.ENTRIES[0]["id"] == "welcome"
for e in C.ENTRIES:
    for lang in ("en", "es"):
        text = " ".join(e[lang])
        assert not re.search(r"(?<![\w!=<>])!([a-z][a-z-]*)", text), (e["id"], "no !commands")
        assert "%" not in text and not re.search(r"\b\d+\s*/\s*\d+\b", text), (e["id"], "no odds")
        assert not re.search(r"(?i)\bdev\b|panel de dev|dev panel|anti-?cheat", text), e["id"]
assert U.problems([{"id": "x", "en": ("t", "b"), "es": ("t", "x" * 5000)}])
assert U.problems([{"id": "x", "en": ("t", "b")}])
assert U.problems([{"id": "x", "en": ("t", "b"), "es": ("t", "b")}, {"id": "x", "en": ("t", "b"), "es": ("t", "b")}])
print("changelog ok")


class Channel:
    ids = 0
    def __init__(self, cid):
        self.id, self.messages, self.edits = cid, {}, []

    async def send(self, embeds=None, **kw):
        Channel.ids += 1
        self.messages[Channel.ids] = embeds
        return type("Msg", (), {"id": Channel.ids})()

    def get_partial_message(self, mid):
        channel = self
        class Partial:
            async def edit(self, embeds=None, **kw):
                if mid not in channel.messages:
                    raise discord.NotFound(type("R", (), {"status": 404, "reason": "gone"})(), "gone")
                channel.messages[mid] = embeds
                channel.edits.append(mid)
        return Partial()


CHANNELS = {555: Channel(555), 777: Channel(777)}


async def fake_channel(cid):
    return CHANNELS[cid]
AN._channel = fake_channel

LOG = [{"id": "a", "en": ("A", "• one"), "es": ("A es", "• uno")},
       {"id": "b", "en": ("B", "• two"), "es": ("B es", "• dos")}]
U.entries = lambda: LOG


async def main():
    ch = CHANNELS[555]
    assert await U.post_new() is None and not ch.messages                     # no channel: nothing
    AN.set_routes({"updates": "555"})
    assert "updates" in AN.KINDS and AN.KIND_LABELS["updates"]
    assert await U.post_new() == {"posted": 2, "edited": 0}
    first, second = list(ch.messages.values())
    assert [e.title for e in first] == ["A", "A es"] and first[1].description == "• uno"
    assert second[0].title == "B"
    assert await U.post_new() == {"posted": 0, "edited": 0}                  # a restart: nothing again
    print("post ok")

    LOG[0]["en"] = ("A", "• one, fixed")                                     # a typo fix edits the message
    LOG.append({"id": "c", "en": ("C", "• three"), "es": ("C es", "• tres")})
    assert await U.post_new() == {"posted": 1, "edited": 1}
    assert ch.messages[min(ch.messages)][0].description == "• one, fixed" and len(ch.messages) == 3
    print("edit ok")

    del ch.messages[max(ch.messages)]                                        # deleted by hand: stays deleted
    LOG[2]["es"] = ("C es", "• tres!")
    assert await U.post_new() == {"posted": 0, "edited": 0} and len(ch.messages) == 2
    assert await U.post_new() == {"posted": 0, "edited": 0}

    AN.set_routes({"updates": "777"})                                         # another channel: only new entries
    assert await U.post_new() == {"posted": 0, "edited": 0} and not CHANNELS[777].messages
    LOG.append({"id": "d", "en": ("D", "• four"), "es": ("D es", "• cuatro")})
    assert await U.post_new() == {"posted": 1, "edited": 0} and len(CHANNELS[777].messages) == 1
    print("channel switch ok")

    AN.set_routes({"updates": "555"})                                         # a failure stops, tried again later
    LOG.append({"id": "e", "en": ("E", "• five"), "es": ("E es", "• cinco")})
    real = ch.send
    async def broken(**kw):
        raise RuntimeError("discord down")
    ch.send = broken
    assert await U.post_new() == {"posted": 0, "edited": 0}
    ch.send = real
    assert await U.post_new() == {"posted": 1, "edited": 0}
    print("retry ok")


asyncio.run(main())
print("UPDATES OK")
