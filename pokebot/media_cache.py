"""Pictures and sounds the Activity loads through the bot (Showdown's sprites and cries, PokeAPI's pictures): kept in
memory (the most used, up to MEM_BUDGET bytes) and on disk next to the database, so a restart or a busy Box page never
sends a battle back to Showdown for a sprite it already had. Several players asking for the same file at once share one
download. A file the source says it doesn't have is remembered for MISSING_TTL; a download that only failed (timeout,
connection) is only remembered for FAIL_TTL in memory (meanwhile the page gets its fallback at once instead of waiting
on a source that is down), then tried again."""
from __future__ import annotations

import asyncio
import hashlib
import os
import time
from collections import OrderedDict

from pokebot.config import DB_NAME

MEM_BUDGET = 96 * 1024 * 1024
MISSING_TTL = 7 * 24 * 3600
FAIL_TTL = 120
DIR = os.path.join(os.path.dirname(os.path.abspath(DB_NAME)), "media_cache")

_mem: OrderedDict[str, bytes] = OrderedDict()
_mem_bytes = 0
_inflight: dict[str, asyncio.Future] = {}
_failed: dict[str, float] = {}


def _path(key):
    h = hashlib.sha1(key.encode("utf-8")).hexdigest()
    return os.path.join(DIR, h[:2], h)


def _remember(key, data):
    global _mem_bytes
    old = _mem.pop(key, None)
    if old is not None:
        _mem_bytes -= len(old)
    _mem[key] = data
    _mem_bytes += len(data)
    while _mem_bytes > MEM_BUDGET and len(_mem) > 1:
        _k, gone = _mem.popitem(last=False)
        _mem_bytes -= len(gone)


def _read_disk(key):
    """bytes (b"" = known missing), or None when the disk has nothing usable."""
    path = _path(key)
    try:
        if os.path.exists(path + ".none"):
            if time.time() - os.path.getmtime(path + ".none") < MISSING_TTL:
                return b""
            os.remove(path + ".none")
        with open(path, "rb") as f:
            return f.read() or None
    except OSError:
        return None


def _write_disk(key, data):
    path = _path(key)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        target = path if data else path + ".none"
        tmp = f"{target}.{os.getpid()}.tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, target)
    except OSError:
        pass


async def get(key, fetch):
    """The bytes kept under `key`, fetched with `await fetch()` the first time: it returns the bytes, b"" when the
    source doesn't have the file (remembered), or None when the download failed (not remembered). Returns b"" / None
    the same way."""
    data = _mem.get(key)
    if data is not None:
        _mem.move_to_end(key)
        return data
    if time.time() - _failed.get(key, 0) < FAIL_TTL:
        return None
    waiting = _inflight.get(key)
    if waiting is not None:
        return await asyncio.shield(waiting)
    fut = asyncio.get_running_loop().create_future()
    _inflight[key] = fut
    try:
        data = await asyncio.to_thread(_read_disk, key)
        if data is None:
            data = await fetch()
            if data is not None:
                await asyncio.to_thread(_write_disk, key, data)
        if data is not None:
            _remember(key, data)
            _failed.pop(key, None)
        else:
            _failed[key] = time.time()
            while len(_failed) > 2000:
                _failed.pop(next(iter(_failed)))
        fut.set_result(data)
        return data
    except BaseException as e:
        _failed[key] = time.time()
        if not fut.done():
            fut.set_result(None)
        if isinstance(e, Exception):
            return None
        raise
    finally:
        _inflight.pop(key, None)
