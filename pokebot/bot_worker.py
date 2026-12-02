"""Bot-vs-bot battles in their own process, so their CPU work (each battle simulates thousands of turns) never slows
the bot down. The bot starts it once (`python -m pokebot.bot_worker`, at low priority) and talks to it line by line:
a job {"i", "j", "seed"} in, the battle's result (ranked_bots.play_job) out, as JSON. If it can't start or dies, the
battles run in a thread instead (run() returns None and ranked_bots falls back)."""

from __future__ import annotations

import asyncio
import json
import os
import sys

JOB_TIMEOUT = 180
_STATE = {"proc": None, "lock": None, "failed": 0}


async def _start():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    kwargs = {}
    if sys.platform == "win32":
        import subprocess
        kwargs["creationflags"] = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    else:
        kwargs["preexec_fn"] = lambda: os.nice(10)
    return await asyncio.create_subprocess_exec(sys.executable, "-m", "pokebot.bot_worker", cwd=root,
                                                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.DEVNULL, limit=1 << 24, **kwargs)


async def run(job):
    """The job's result from the worker process, or None (no worker: the caller plays it itself)."""
    from pokebot.config import LOGGER
    if _STATE["failed"] >= 3:                     # it keeps failing here: battles run in a thread from now on
        return None
    if _STATE["lock"] is None:
        _STATE["lock"] = asyncio.Lock()
    async with _STATE["lock"]:
        proc = _STATE["proc"]
        try:
            if proc is None or proc.returncode is not None:
                proc = _STATE["proc"] = await _start()
            proc.stdin.write((json.dumps(job) + "\n").encode())
            await proc.stdin.drain()
            line = await asyncio.wait_for(proc.stdout.readline(), JOB_TIMEOUT)
            if not line:
                raise RuntimeError("the worker stopped")
            _STATE["failed"] = 0
            return json.loads(line)
        except Exception as e:
            _STATE["failed"] += 1
            LOGGER.warning("Bot worker failed (%s): this battle runs in a thread", e)
            stop()
            return None


def stop():
    proc = _STATE["proc"]
    _STATE["proc"] = None
    if proc is not None and proc.returncode is None:
        try:
            proc.kill()
        except ProcessLookupError:
            pass


def main():
    out = sys.stdout
    sys.stdout = sys.stderr                       # nothing but results on the real stdout
    from pokebot.ranked_bots import play_job
    loop = asyncio.new_event_loop()
    for line in sys.stdin:
        try:
            job = json.loads(line)
            result = loop.run_until_complete(play_job(job["i"], job["j"], job["seed"])) or {"error": "no team"}
        except Exception as e:
            result = {"error": f"{type(e).__name__}: {e}"}
        out.write(json.dumps(result) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
