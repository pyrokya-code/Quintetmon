"""Slash command sync (slash.py): when Discord refuses the bulk update because the Activity's Entry Point command is
missing (error 50240), the commands are sent again together with that Entry Point command; other errors never stop
the bot from starting."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
import discord
from pokebot import slash as S

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)


class RefusedError(discord.HTTPException):
    def __init__(self, code): self.code = code


class Cmd:
    def __init__(self, name): self.name = name
    def to_dict(self, tree): return {"name": self.name, "type": 1}


class Tree:
    translator = None
    def __init__(self, error=None): self.error, self.sets = error, []
    async def set_translator(self, t): pass
    async def sync(self):
        if self.error: raise self.error
        return ["ok"]
    def _get_all_commands(self, guild=None): return [Cmd("party"), Cmd("explore")]


class Http:
    def __init__(self): self.sent = None
    async def get_global_commands(self, app_id):
        return [{"id": "1", "name": "party", "type": 1}, {"id": "9", "name": "launch", "type": 4, "handler": 2}]
    async def bulk_upsert_global_commands(self, app_id, payload):
        self.sent = payload; return payload


class Bot:
    application_id = 123
    def __init__(self, error=None): self.tree, self.http = Tree(error), Http()


S._signature = lambda bot: "sig"
S.disk_get = lambda key: (None, None)
saved = []
S.disk_set = lambda key, value: saved.append(value)

bot = Bot(RefusedError(50240))
run(S.sync_slash(bot))
names = [c["name"] for c in bot.http.sent]
assert names == ["party", "explore", "launch"] and bot.http.sent[-1]["id"] == "9" and saved == ["sig"], bot.http.sent

bot = Bot(RefusedError(50035)); saved.clear()
run(S.sync_slash(bot))                                  # any other refusal: logged, the bot starts anyway
assert bot.http.sent is None and saved == []

bot = Bot(); run(S.sync_slash(bot)); assert saved == ["sig"] and bot.http.sent is None
print("SLASH SYNC TESTS PASSED")
