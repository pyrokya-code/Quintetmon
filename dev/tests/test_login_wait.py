"""Login refused with HTTP 429 (Discord / Cloudflare rate limiting the host's IP): the bot waits and starts again by
itself (10 min, doubling, at most 60 even when Discord asks for longer) instead of crashing into the host's restart loop;
other errors still raise."""
import os
from fakes import *  # noqa: F401,F403
import discord
import pokebot.app as A


class Limited(discord.HTTPException):
    def __init__(self, status, retry_after=None):
        self.status = status
        self.response = type("R", (), {"headers": {"Retry-After": retry_after} if retry_after else {}})()


slept, execs = [], []
A.time.sleep = slept.append
A.os.execv = lambda *a: execs.append(a)
A.TOKEN = "x"

def refuse(error):
    def run(token): raise error
    A.bot.run = run

os.environ.pop(A.LOGIN_WAIT, None)
refuse(Limited(429)); A.run_bot()
assert slept == [600] and execs and os.environ[A.LOGIN_WAIT] == "1200"
A.run_bot(); assert slept[-1] == 1200 and os.environ[A.LOGIN_WAIT] == "2400"
os.environ[A.LOGIN_WAIT] = "3600"; A.run_bot(); assert slept[-1] == 3600 and os.environ[A.LOGIN_WAIT] == "3600"
os.environ.pop(A.LOGIN_WAIT); refuse(Limited(429, "86160")); A.run_bot()   # Discord saying 24 h: still an hour at most
assert slept[-1] == 600
refuse(Limited(401))
try:
    A.run_bot(); raise AssertionError("a 401 must not be retried")
except discord.HTTPException:
    pass
print("LOGIN WAIT TESTS PASSED")
