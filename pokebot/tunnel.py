"""Cloudflare Tunnel, run by the bot itself: with CLOUDFLARE_TUNNEL_TOKEN in the .env file, the bot downloads Cloudflare's
official `cloudflared` program the first time (into ./bin), starts it, and starts it again if it stops. The tunnel
connects out to Cloudflare, so the web server (web.py) becomes reachable at the hostname set up in the Cloudflare
dashboard without opening any port on the host. Without the token nothing happens.

The token is passed to cloudflared through its TUNNEL_TOKEN environment variable, never on the command line (where
other processes could read it) and never in the logs.
"""

from __future__ import annotations

import asyncio
import os
import platform
import stat

from pokebot.api import get_session
from pokebot.config import CLOUDFLARE_TUNNEL_TOKEN, LOGGER

BIN_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bin")
WINDOWS = os.name == "nt"
BINARY = os.path.join(BIN_DIR, "cloudflared.exe" if WINDOWS else "cloudflared")
RELEASES = "https://github.com/cloudflare/cloudflared/releases/latest/download/"
ARCHES = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64", "armv7l": "arm", "i386": "386",
          "i686": "386"}
RESTART_DELAYS = (5, 15, 30, 60, 120)        # seconds before restarting cloudflared after it stops (then 120 each time)


def download_url(machine=None, windows=WINDOWS):
    arch = ARCHES.get((machine or platform.machine()).lower())
    if not arch:
        return None
    return f"{RELEASES}cloudflared-windows-{arch}.exe" if windows else f"{RELEASES}cloudflared-linux-{arch}"


def command():
    return [BINARY, "tunnel", "--no-autoupdate", "run"]


def child_env(token):
    return {**os.environ, "TUNNEL_TOKEN": token}


async def ensure_binary():
    """Downloads cloudflared once. Returns True when it is ready to run."""
    if os.path.exists(BINARY):
        return True
    url = download_url()
    if not url:
        LOGGER.warning("Cloudflare Tunnel: no cloudflared build for this machine (%s)", platform.machine())
        return False
    os.makedirs(BIN_DIR, exist_ok=True)
    tmp = BINARY + ".part"
    try:
        session = await get_session()
        async with session.get(url) as r:
            if r.status != 200:
                LOGGER.warning("Cloudflare Tunnel: download failed (HTTP %s)", r.status)
                return False
            with open(tmp, "wb") as f:
                async for chunk in r.content.iter_chunked(1 << 16):
                    f.write(chunk)
        os.chmod(tmp, os.stat(tmp).st_mode | stat.S_IXUSR | stat.S_IXGRP)
        os.replace(tmp, BINARY)
        LOGGER.info("Cloudflare Tunnel: cloudflared downloaded")
        return True
    except Exception as e:
        LOGGER.warning("Cloudflare Tunnel: could not download cloudflared: %s", e)
        return False


class Tunnel:
    def __init__(self, token=CLOUDFLARE_TUNNEL_TOKEN):
        self.token, self.proc, self.task, self.stopping = token, None, None, False

    @property
    def enabled(self):
        return bool(self.token)

    def start(self):
        if self.enabled and self.task is None:
            self.task = asyncio.create_task(self._run())

    async def _run(self):
        if not await ensure_binary():
            return
        failures = 0
        while not self.stopping:
            try:
                self.proc = await asyncio.create_subprocess_exec(*command(), env=child_env(self.token),
                                                                 stdout=asyncio.subprocess.DEVNULL,
                                                                 stderr=asyncio.subprocess.DEVNULL)
                LOGGER.info("Cloudflare Tunnel: started")
                code = await self.proc.wait()
            except Exception as e:
                LOGGER.warning("Cloudflare Tunnel: could not start cloudflared: %s", e)
                code = None
            if self.stopping:
                break
            delay = RESTART_DELAYS[min(failures, len(RESTART_DELAYS) - 1)]
            failures += 1
            LOGGER.warning("Cloudflare Tunnel: cloudflared stopped (exit %s), restarting in %ss", code, delay)
            await asyncio.sleep(delay)

    async def stop(self):
        self.stopping = True
        if self.proc is not None and self.proc.returncode is None:
            self.proc.terminate()
            try:
                await asyncio.wait_for(self.proc.wait(), 10)
            except asyncio.TimeoutError:
                self.proc.kill()
        if self.task is not None:
            self.task.cancel()
