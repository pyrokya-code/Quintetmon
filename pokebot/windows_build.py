"""The Windows app (desktop-app/, Electron, ~100 MB) lives in its own branch of the repo (windows-build), not in
main: the bot's updates download main as a zip, and the app would make every !reload 100 MB heavier.

activity/downloads/windows.json (in main) says which build is current (version, size). The bot fetches that file
from the branch once - at startup, or when someone asks for /windows - with the same GitHub token as the updates
(GITHUB_TOKEN), keeps it as activity/downloads/Quintetmon-Portable.exe and serves it from then on. A new build:
push it to windows-build and update windows.json in main (its size tells the bot its copy is old).
"""

from __future__ import annotations

import asyncio
import json
import os

from pokebot.config import LOGGER

DOWNLOADS = os.path.join(os.path.dirname(__file__), "activity", "downloads")
LOCAL = os.path.join(DOWNLOADS, "Quintetmon-Portable.exe")
_TASK = {"task": None}


def wanted():
    try:
        with open(os.path.join(DOWNLOADS, "windows.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def ready():
    """The local copy, when it's the current build (by size); else None."""
    info = wanted()
    if info and os.path.exists(LOCAL) and os.path.getsize(LOCAL) == info.get("size"):
        return LOCAL
    return None


async def fetch():
    """Downloads the current build from its branch (no-op when the local copy is current). True when ready."""
    info = wanted()
    if not info or ready():
        return bool(ready())
    import aiohttp
    from pokebot.updater import UPDATE_REPO, _headers
    url = f"https://api.github.com/repos/{UPDATE_REPO}/contents/{info['path']}?ref={info['branch']}"
    tmp = LOCAL + ".part"
    try:
        timeout = aiohttp.ClientTimeout(total=1800, sock_connect=15, sock_read=120)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url, headers=_headers("application/vnd.github.raw")) as r:
                if r.status != 200:
                    LOGGER.warning("Windows app: GitHub answered %s for %s", r.status, info["path"])
                    return False
                with open(tmp, "wb") as f:
                    async for chunk in r.content.iter_chunked(1 << 20):
                        f.write(chunk)
        if os.path.getsize(tmp) != info.get("size"):
            LOGGER.warning("Windows app: the download was incomplete")
            os.remove(tmp)
            return False
        os.replace(tmp, LOCAL)
        LOGGER.info("Windows app %s ready to download (/windows)", info.get("version"))
        return True
    except Exception as e:
        LOGGER.warning("Windows app download failed: %s", e)
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


def fetch_in_background():
    """Starts fetch() unless it's running already (called at startup and by /windows while there's no copy)."""
    task = _TASK["task"]
    if task is None or task.done():
        try:
            _TASK["task"] = asyncio.get_running_loop().create_task(fetch())
        except RuntimeError:
            pass
