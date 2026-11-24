"""Daily backup by DM and restore.db.gz."""
import asyncio, gzip, os, sqlite3, tempfile
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
from pokebot import backup as B
from pokebot.config import DB_NAME


def run(coro): return asyncio.new_event_loop().run_until_complete(coro)


with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 500)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, exp, moves, ivs, evs, nature, friendship, "
              "slot, shiny, ability, gender) VALUES (1, 1, 25, 'Pikachu', 5, 0, '[]', '{}', '{}', 'Hardy', 70, 1, 0, 'x', '-')")
    c.execute("INSERT OR REPLACE INTO api_cache (key, body) VALUES ('pokemon3:pikachu', ?)", ("x" * 200000,))

# ---- the backup has the players but not the PokeAPI cache ----
data, stats = B.make_backup()
assert stats == {"trainers": 1, "pokemon": 1}, stats
tmp = tempfile.mkdtemp(); path = os.path.join(tmp, "b.db")
open(path, "wb").write(gzip.decompress(data))
conn = sqlite3.connect(path)
assert conn.execute("SELECT name, coins FROM trainers").fetchall() == [("Ash", 500)]
assert conn.execute("SELECT COUNT(*) FROM api_cache").fetchone()[0] == 0
conn.close()
assert len(data) < 50000, len(data)                         # the 200 KB cache entry is not in it
print("backup ok")


# ---- it is sent by DM to the owner, in their language ----
class User:
    def __init__(self, uid, closed=False): self.id, self.closed, self.sent = uid, closed, []
    async def send(self, content=None, file=None, **kw):
        if self.closed:
            raise B.discord.HTTPException()
        self.sent.append((content, file))


class Bot:
    def __init__(self, users, owner=None): self.users = users
    def get_user(self, uid): return self.users.get(uid)
    async def fetch_user(self, uid): return self.users[uid]


B.DEV_IDS = frozenset({10})                                # the test's "developer"


owner = User(10)
assert run(B.send_backup(Bot({10: owner}, 10))) == 1
content, file = owner.sent[0]
assert content.startswith("Database backup: 1 trainers, 1 Pokemon") and file.filename.endswith(".db.gz"), content
from pokebot.i18n import tr                                # real DMs are translated on send (i18n hooks)
spanish = tr(content, "es")
assert spanish.startswith("Copia de seguridad de la base de datos: 1 entrenadores, 1 Pokémon") and "`restore.db.gz`" in spanish, spanish
assert tr("Sent you the backup by DM.", "es") == "Te mandé la copia de seguridad por mensaje directo."
closed = User(10, closed=True)
assert run(B.send_backup(Bot({10: closed}, 10))) == 0      # DMs closed: logged, no crash
a, b = User(10), User(11)
assert run(B.send_backup(Bot({10: a, 11: b}))) == 1 and b.sent == []      # only developers get it
old_limit, B.DM_FILE_LIMIT = B.DM_FILE_LIMIT, 10
big = User(10)
assert run(B.send_backup(Bot({10: big}, 10))) == 0 and "10 MB" in big.sent[0][0] and big.sent[0][1] is None
B.DM_FILE_LIMIT = old_limit
print("dm ok")

# ---- restore.db.gz becomes the database; the old one is kept; the file is never applied twice ----
with db() as c:
    c.execute("UPDATE trainers SET coins = 1 WHERE user_id = 1")           # "something went wrong" after the backup
open(B.restore_path(), "wb").write(data)
safety = B.restore_pending()
assert safety and os.path.exists(safety)
with db() as c:
    assert c.execute("SELECT coins FROM trainers WHERE user_id = 1").fetchone()["coins"] == 500
assert not os.path.exists(B.restore_path()) and B.restore_pending() is None
old = sqlite3.connect(safety); assert old.execute("SELECT coins FROM trainers").fetchone()[0] == 1; old.close()
init_db()                                                                     # the restored database works as usual
print("restore ok")

# ---- an uncompressed database named restore.db.gz (extracted from the .gz, kept the name) is restored too ----
with db() as c:
    c.execute("UPDATE trainers SET coins = 2 WHERE user_id = 1")
open(B.restore_path(), "wb").write(gzip.decompress(data))
assert B.restore_pending()
with db() as c:
    assert c.execute("SELECT coins FROM trainers WHERE user_id = 1").fetchone()["coins"] == 500
print("plain restore ok")

# ---- a file that is not a database is refused and nothing changes ----
open(B.restore_path(), "wb").write(gzip.compress(b"not a database"))
assert B.restore_pending() is None and not os.path.exists(B.restore_path())
with db() as c:
    assert c.execute("SELECT coins FROM trainers WHERE user_id = 1").fetchone()["coins"] == 500
folder = os.path.dirname(os.path.abspath(DB_NAME))
for name in os.listdir(folder):                                               # tidy up the test's files
    if name.startswith(("restore.db.gz", os.path.splitext(os.path.basename(DB_NAME))[0] + ".before-restore")):
        os.remove(os.path.join(folder, name))
print("BACKUP TESTS PASSED")
