"""Trainer sprites (/api/trainer/<name>.png): a failed fetch is never remembered, a missing file is, and many at once
share a few connections."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot import activity_api as A

calls, mode, busy, peak = [], {"x": "fail"}, [0], [0]


class Resp:
    def __init__(self, status, data=b"png"):
        self.status, self._data = status, data
    async def __aenter__(self):
        return self
    async def __aexit__(self, *a):
        return False
    async def read(self):
        busy[0] += 1; peak[0] = max(peak[0], busy[0])
        await asyncio.sleep(0.01)
        busy[0] -= 1
        return self._data


class Session:
    def get(self, url):
        name = url.rsplit("/", 1)[1][:-4]
        calls.append(name)
        if name == "gone":
            return Resp(404)
        if name == "x" and mode["x"] == "fail":
            raise asyncio.TimeoutError()
        if name == "x" and mode["x"] == "busy":
            return Resp(429)
        return Resp(200, b"PNG-" + name.encode())


async def _session():
    return Session()
A.get_session = _session


class Req:
    def __init__(self, name):
        self.match_info = {"name": name}


async def main():
    r = await A.trainer_png(Req("x"))
    assert r.status == 503 and r.headers["Cache-Control"] == "no-store"       # timed out: not remembered
    mode["x"] = "busy"
    assert (await A.trainer_png(Req("x"))).status == 503                      # 429: not remembered either
    mode["x"] = "ok"
    r = await A.trainer_png(Req("x"))
    assert r.status == 200 and r.body == b"PNG-x" and calls.count("x") == 3
    await A.trainer_png(Req("x")); assert calls.count("x") == 3              # now cached
    assert (await A.trainer_png(Req("gone"))).status == 404
    assert (await A.trainer_png(Req("gone"))).status == 404 and calls.count("gone") == 1   # a real 404 is remembered
    names = [f"t{i}" for i in range(60)] + ["t1", "t2"]                       # the picker's page, two asked twice
    res = await asyncio.gather(*(A.trainer_png(Req(n)) for n in names))
    assert all(x.status == 200 for x in res) and peak[0] <= 6
    assert calls.count("t1") == 1                                             # the same picture is fetched once
    assert (await A.trainer_png(Req("BAD!"))).status == 404
asyncio.run(main())
print("TRAINER SPRITE TESTS PASSED")
