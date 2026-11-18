"""Updates the bot's code for `!reload`.

With a git copy of the repository (and git installed) it runs `git pull`. Many hosts (Altare included) hold the bot as
plain uploaded files instead, so otherwise it downloads the latest code from GitHub as a zip and writes it over the
bot's files. Only the code is written: .env, the database, its backups and anything else not in the repository stay
untouched. The installed version is remembered in `.version`.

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


async def git(*args):
    proc = await asyncio.create_subprocess_exec("git", *args, cwd=REPO_DIR, stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.STDOUT)
    out, _ = await proc.communicate()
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
        _, before = await git("rev-parse", "--short", "HEAD")
        code, out = await git("pull", "--ff-only")
        if code != 0:
            raise UpdateError(f"`git pull` failed, nothing restarted:\n```{out[-1500:]}```")
        _, after = await git("rev-parse", "--short", "HEAD")
        _, names = await git("diff", "--name-only", before, after) if before != after else (0, "")
        return before, after, names.split()
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=120)) as session:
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


async def install_requirements():
    proc = await asyncio.create_subprocess_exec(sys.executable, "-m", "pip", "install", "-q", "-r", "requirements.txt",
                                                cwd=REPO_DIR)
    await proc.wait()


def restart():
    os.execv(sys.executable, [sys.executable, "-m", "pokebot"])
