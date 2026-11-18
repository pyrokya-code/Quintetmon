"""!reload's updater (updater.py) on hosts without git: the latest code is downloaded from GitHub as a zip and written
over the bot's code only (.env, the database and anything outside the code paths stay untouched, odd paths are refused),
the version is remembered, an unchanged version isn't downloaded again, and GitHub refusals explain GITHUB_TOKEN."""
import asyncio, io, os, tempfile, zipfile
from fakes import *  # noqa: F401,F403
from pokebot import updater as U

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)


def make_zip(files, top="pyrokya-code-Quintetmon-Reload-abc1234/"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for path, data in files.items():
            z.writestr(top + path if not path.startswith("!") else path[1:], data)
    return buf.getvalue()


root = tempfile.mkdtemp()
U.REPO_DIR, U.VERSION_FILE = root, os.path.join(root, ".version")
U.uses_git = lambda: False
os.makedirs(os.path.join(root, "pokebot"))
for name, text in {".env": "SECRET=1", "pokemon_bot.db": "db", "pokebot/old.py": "keep", "pokebot/same.py": "same"}.items():
    with open(os.path.join(root, name), "w") as f: f.write(text)

ZIP = make_zip({"pokebot/__main__.py": "main", "pokebot/same.py": "same", "pokebot/activity/app.js": "js",
                "requirements.txt": "discord.py", ".env": "HACKED", "pokemon_bot.db": "HACKED", "README.md": "x",
                "pokebot/../../evil.py": "x", "!evil-top.py": "x"})

# what the zip may write: code paths only, nothing outside the bot's folder
files = dict(U.code_files(ZIP))
assert set(files) == {"pokebot/__main__.py", "pokebot/same.py", "pokebot/activity/app.js", "requirements.txt"}, set(files)
try:
    U.code_files(make_zip({"README.md": "x"})); raise AssertionError("accepted a zip without the bot")
except U.UpdateError as e: assert "doesn't look like the bot" in str(e)
try:
    U.code_files(b"not a zip"); raise AssertionError
except U.UpdateError as e: assert "damaged" in str(e)

# a full update: new files written, unchanged ones skipped, secrets and data untouched, version remembered
calls = []
async def latest(session): calls.append("sha"); return "abc1234def5678"
async def download(session, sha): calls.append(("zip", sha)); return ZIP
U.latest_commit, U.download = latest, download
before, after, changed = run(U.update())
assert (before, after) == ("unknown", "abc1234") and set(changed) == {"pokebot/__main__.py", "pokebot/activity/app.js",
                                                                    "requirements.txt"}, (before, after, changed)
read = lambda p: open(os.path.join(root, p)).read()
assert read("pokebot/activity/app.js") == "js" and read(".env") == "SECRET=1" and read("pokemon_bot.db") == "db"
assert read("pokebot/old.py") == "keep" and not os.path.exists(os.path.join(os.path.dirname(root), "evil.py"))
assert U.installed_version() == "abc1234def5678" and not any(n.endswith(".updating") for n in os.listdir(os.path.join(root, "pokebot")))

# same version again: nothing downloaded; forced: downloaded, nothing changed
calls.clear()
assert run(U.update()) == ("abc1234", "abc1234", []) and calls == ["sha"]
calls.clear()
assert run(U.update(force=True))[2] == [] and ("zip", "abc1234def5678") in calls

# GitHub refusing: the message explains the token
U.GITHUB_TOKEN = ""
assert "add GITHUB_TOKEN" in U._explain(404)
U.GITHUB_TOKEN = "x"
assert "still valid" in U._explain(401) and "Authorization" in U._headers("a")
U.GITHUB_TOKEN = ""
assert "Authorization" not in U._headers("a")
# a git copy that can't pull (no login for a private repository...) falls back to the download
U.uses_git = lambda: True
async def git_fails(*args, **k):
    return (128, "fatal: could not read Username") if args[0] == "pull" else (0, "abc1234")
U.git = git_fails
calls.clear()
before, after, changed = run(U.update(force=True))
assert after == "abc1234" and ("zip", "abc1234def5678") in calls
U.uses_git = lambda: False

# at every start: new code -> restart into it (once); nothing new, an error or AUTO_UPDATE=0 -> just start
U.update = None
async def new_code(force=False): return "aaa", "bbb", ["pokebot/x.py"]
async def same_code(force=False): return "bbb", "bbb", []
async def broken(force=False): raise RuntimeError("GitHub down")
restarts = []
U.restart = lambda: restarts.append(1)
os.environ.pop(U.JUST_UPDATED, None)
U.update = new_code; U.update_at_startup()
assert restarts == [1] and os.environ.get(U.JUST_UPDATED) == "1"
U.update_at_startup()                                   # the restart itself doesn't update again
assert restarts == [1] and U.JUST_UPDATED not in os.environ
for fn in (same_code, broken):
    U.update = fn; U.update_at_startup(); assert restarts == [1]
os.environ["AUTO_UPDATE"] = "0"; U.update = new_code; U.update_at_startup(); assert restarts == [1]
del os.environ["AUTO_UPDATE"]
print("UPDATER TESTS PASSED")
