"""media_cache: sprites / cries kept in memory and on disk (a restart or a busy Box page doesn't send battles back to
Showdown), one download for several players at once, failed downloads tried again, missing files remembered."""
import asyncio, os, tempfile
from fakes import *  # noqa: F401,F403
from pokebot import media_cache as MC

MC.DIR = tempfile.mkdtemp()
calls = []


def fetcher(result, delay=0.05):
    async def fetch():
        calls.append(result)
        await asyncio.sleep(delay)
        return result
    return fetch


async def main():
    # several players at once: one download
    got = await asyncio.gather(*(MC.get("gen5ani:a", fetcher(b"GIF8a")) for _ in range(5)))
    assert got == [b"GIF8a"] * 5 and calls == [b"GIF8a"], (got, calls)
    # a restart (memory gone): from the disk, no download
    MC._mem.clear(); MC._mem_bytes = 0
    assert await MC.get("gen5ani:a", fetcher(b"other")) == b"GIF8a" and len(calls) == 1
    # a failed download: the fallback at once for FAIL_TTL (no new wait), then tried again
    assert await MC.get("gen5ani:b", fetcher(None)) is None
    assert await MC.get("gen5ani:b", fetcher(b"GIF8b")) is None and len(calls) == 2
    MC._failed["gen5ani:b"] -= MC.FAIL_TTL + 1
    assert await MC.get("gen5ani:b", fetcher(b"GIF8b")) == b"GIF8b" and len(calls) == 3
    # a file the source doesn't have is remembered (memory and disk)
    assert await MC.get("gen5ani:c", fetcher(b"")) == b""
    MC._mem.clear(); MC._mem_bytes = 0
    assert await MC.get("gen5ani:c", fetcher(b"late")) == b"" and len(calls) == 4
    # ... for MISSING_TTL only
    old = MC.MISSING_TTL; MC.MISSING_TTL = -1
    MC._mem.clear(); MC._mem_bytes = 0
    assert await MC.get("gen5ani:c", fetcher(b"GIF8c")) == b"GIF8c"
    MC.MISSING_TTL = old
    # a fetch that raises: None for everyone waiting, nothing kept
    async def boom():
        raise RuntimeError("x")
    assert await MC.get("gen5ani:d", boom) is None and "gen5ani:d" not in MC._mem and not MC._inflight
    # the memory keeps the most used within its budget
    MC._mem.clear(); MC._mem_bytes = 0
    budget = MC.MEM_BUDGET; MC.MEM_BUDGET = 10
    for k in ("x", "y", "z"):
        await MC.get(k, fetcher(b"1234"))
    assert list(MC._mem) == ["y", "z"] and MC._mem_bytes == 8
    MC.MEM_BUDGET = budget

asyncio.run(main())
print("MEDIA CACHE OK")
