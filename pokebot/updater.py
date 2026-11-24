"""Updates the bot's code for `!reload`.

With a git copy of the repository (and git installed) it tries `git pull` first. Many hosts (Altare included) hold the
bot as plain uploaded files, or a git copy that can't pull (no login for a private repository): then it downloads the
latest code from GitHub as a zip and writes it over the bot's files. Nothing ever waits for an answer: git is never
allowed to ask for a username or password, and every step has a time limit. Only the code is written: .env, the database, its backups and anything else not in the repository stay
untouched. The installed version is remembered in `.version`.

It also runs at every start (update_at_startup), so restarting the bot from the host's panel updates it too;
AUTO_UPDATE=0 in .env turns that off.

A private repository needs GITHUB_TOKEN in .env: a fine-grained token with read-only "Contents" access to this one
repository (GitHub -> Settings -> Developer settings -> Fine-grained tokens). Never paste it in chat.
"""

from __future__ import annotations

import asyncio
import io
import os
import shutil
import sys
import zipfile

import aiohttp

from pokebot.config import LOGGER

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION_FILE = os.path.join(REPO_DIR, ".version")
UPDATE_REPO = os.getenv("UPDATE_REPO", "pyrokya-code/Quintetmon-Reload").strip()
UPDATE_BRANCH = os.getenv("UPDATE_BRANCH", "main").strip()
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
MAX_ZIP = 60 * 1024 * 1024
CODE_PATHS = ("pokebot/", "tools/", "dev/", "requirements.txt", "ROADMAP.md")      # what an update may write


class UpdateError(Exception):
    """A failed update, with a message meant for the developer."""


def uses_git():
    return os.path.isdir(os.path.join(REPO_DIR, ".git")) and shutil.which("git") is not None


GIT_TIMEOUT = 60
NO_PROMPTS = {"GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "true", "SSH_ASKPASS": "true", "GCM_INTERACTIVE": "never",
              "GIT_SSH_COMMAND": "ssh -o BatchMode=yes"}


async def git(*args, timeout=GIT_TIMEOUT):
    """Runs git without ever letting it ask for anything; (124, message) when it takes too long."""
    proc = await asyncio.create_subprocess_exec("git", *args, cwd=REPO_DIR, stdin=asyncio.subprocess.DEVNULL,
                                                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
                                                env={**os.environ, **NO_PROMPTS})
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        return 124, f"git {args[0]} took longer than {timeout}s"
    return proc.returncode, out.decode(errors="replace").strip()


def installed_version():
    try:
        with open(VERSION_FILE, encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def _headers(accept):
    headers = {"Accept": accept, "User-Agent": "quintetmon-updater", "X-GitHub-Api-Version": "2022-11-28"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return headers


def _explain(status):
    if status in (401, 403, 404):
        if GITHUB_TOKEN:
            return (f"GitHub refused the download ({status}). Check that GITHUB_TOKEN in .env is still valid and can read "
                    f"`{UPDATE_REPO}` (Contents: read-only).")
        return (f"GitHub refused the download ({status}). If the repository is private, add GITHUB_TOKEN to .env: a "
                f"fine-grained token with read-only Contents access to `{UPDATE_REPO}`.")
    return f"GitHub answered {status}. Try again in a minute."


async def latest_commit(session):
    url = f"https://api.github.com/repos/{UPDATE_REPO}/commits/{UPDATE_BRANCH}"
    async with session.get(url, headers=_headers("application/vnd.github.sha")) as r:
        if r.status != 200:
            raise UpdateError(_explain(r.status))
        sha = (await r.text()).strip()
    if not sha or len(sha) < 7:
        raise UpdateError("GitHub didn't say which version is the latest. Try again in a minute.")
    return sha


async def download(session, sha):
    url = f"https://api.github.com/repos/{UPDATE_REPO}/zipball/{sha}"
    async with session.get(url, headers=_headers("application/vnd.github+json")) as r:
        if r.status != 200:
            raise UpdateError(_explain(r.status))
        data = bytearray()
        async for chunk in r.content.iter_chunked(1 << 16):
            data += chunk
            if len(data) > MAX_ZIP:
                raise UpdateError("The download is unexpectedly large; nothing was changed.")
    return bytes(data)


def code_files(data):
    """The repository's code files in the zip, as (path inside the repository, bytes). Refuses anything odd."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise UpdateError("The download is damaged; nothing was changed.")
    out = []
    for info in archive.infolist():
        if info.is_dir():
            continue
        parts = info.filename.split("/", 1)                # GitHub puts everything in "<owner>-<repo>-<sha>/"
        if len(parts) != 2:
            continue
        path = parts[1]
        if (not path or path.startswith("/") or "\\" in path or any(p in ("", ".", "..") for p in path.split("/"))
                or not path.startswith(CODE_PATHS)):
            continue
        out.append((path, archive.read(info)))
    if not any(path == "pokebot/__main__.py" for path, _ in out):
        raise UpdateError("The download doesn't look like the bot's code; nothing was changed.")
    return out


def write_files(files):
    """Writes the files over the bot's own (each one swapped in whole). Returns the paths that changed."""
    changed = []
    for path, content in files:
        target = os.path.join(REPO_DIR, *path.split("/"))
        try:
            with open(target, "rb") as f:
                if f.read() == content:
                    continue
        except OSError:
            pass
        os.makedirs(os.path.dirname(target), exist_ok=True)
        temp = target + ".updating"
        with open(temp, "wb") as f:
            f.write(content)
        os.replace(temp, target)
        changed.append(path)
    return changed


async def update(force=False):
    """Brings the code up to date. Returns (before, after, changed paths); before == after means nothing new."""
    if uses_git():
        LOGGER.info("Update: trying git pull")
        _, before = await git("rev-parse", "--short", "HEAD")
        code, out = await git("pull", "--ff-only")
        if code == 0:
            _, after = await git("rev-parse", "--short", "HEAD")
            _, names = await git("diff", "--name-only", before, after) if before != after else (0, "")
            return before, after, names.split()
        LOGGER.warning("Update: git pull failed (%s), downloading from GitHub instead", out[-300:])
    LOGGER.info("Update: downloading the latest code from GitHub (%s, %s)", UPDATE_REPO, UPDATE_BRANCH)
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=120, sock_connect=15, sock_read=30)) as session:
            sha = await latest_commit(session)
            before = installed_version()
            if before == sha and not force:
                return before[:7], sha[:7], []
            files = code_files(await download(session, sha))
    except (aiohttp.ClientError, asyncio.TimeoutError) as e:
        raise UpdateError(f"Couldn't reach GitHub ({type(e).__name__}). Try again in a minute.")
    changed = write_files(files)
    with open(VERSION_FILE, "w", encoding="utf-8") as f:
        f.write(sha)
    LOGGER.info("Updated from GitHub to %s (%d files changed)", sha[:7], len(changed))
    return (before or "unknown")[:7], sha[:7], changed


async def install_requirements(timeout=300):
    proc = await asyncio.create_subprocess_exec(sys.executable, "-m", "pip", "install", "-q", "-r", "requirements.txt",
                                                cwd=REPO_DIR, stdin=asyncio.subprocess.DEVNULL)
    try:
        await asyncio.wait_for(proc.wait(), timeout)
    except asyncio.TimeoutError:
        proc.kill()
        LOGGER.warning("Update: pip install took longer than %ss, restarting anyway", timeout)


RESTART_EXIT_CODE = 3      # Windows: tools/run_windows.bat starts the bot again when it exits


def restart():
    """Starts the new code. Linux / macOS: the process replaces itself. Windows can't do that cleanly (os.execv starts a
    second process and the old one keeps the console), so the bot exits and tools/run_windows.bat starts it again."""
    if os.name == "nt":
        logging_flush()
        os._exit(RESTART_EXIT_CODE)
    os.execv(sys.executable, [sys.executable, "-m", "pokebot"])


def logging_flush():
    import logging
    for handler in logging.getLogger().handlers:
        try:
            handler.flush()
        except Exception:
            pass


STARTUP_LIMIT = 90
JUST_UPDATED = "QUINTETMON_JUST_UPDATED"


async def startup_update():
    """At every start (a restart from the host's panel included) the bot first gets the latest code, so restarting is
    enough to update. AUTO_UPDATE=0 in .env turns it off. Never stops the bot from starting: any problem is logged and
    the current code runs. Returns True when new code was written (the caller restarts into it)."""
    if os.getenv("AUTO_UPDATE", "1").strip() == "0":
        return False
    if os.environ.pop(JUST_UPDATED, None):                 # this start is the restart right after an update
        LOGGER.info("Update: running the new code (%s)", (installed_version() or "?")[:7])
        return False
    try:
        before, after, changed = await asyncio.wait_for(update(), STARTUP_LIMIT)
    except Exception as e:
        LOGGER.warning("Update at startup skipped (%s: %s); starting with the current code", type(e).__name__, e)
        return False
    if not changed:
        LOGGER.info("Update: already up to date (%s)", after)
        return False
    LOGGER.info("Update at startup: %s -> %s (%d files), restarting into it", before, after, len(changed))
    if "requirements.txt" in changed:
        await install_requirements()
    return True


def update_at_startup():
    """Runs startup_update before the bot's own event loop exists; restarts into the new code when there is some."""
    try:
        updated = asyncio.run(startup_update())
    except Exception as e:
        LOGGER.warning("Update at startup failed: %s", e)
        return
    if updated:
        os.environ[JUST_UPDATED] = "1"
        restart()
