"""SQLite connection helper, schema creation and tiny settings helpers."""

from __future__ import annotations

import json
import sqlite3

from contextlib import contextmanager

from pokebot.config import DB_NAME


class DBRow(dict):
    """sqlite row that supports row["col"], row[0] AND row.get("col") (sqlite3.Row has no .get)."""
    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


def _row_factory(cursor, row):
    return DBRow((d[0], v) for d, v in zip(cursor.description, row))


@contextmanager
def db():
    """Short-lived SQLite connection manager with auto-commit / rollback."""
    conn = sqlite3.connect(DB_NAME, timeout=10)
    conn.execute("PRAGMA synchronous=NORMAL")      # with WAL: one disk flush per checkpoint, not per commit (much faster
    conn.row_factory = _row_factory                # on Windows); safe, a power cut can only lose the last commits
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


POKEDEX_SCHEMA = """
    CREATE TABLE IF NOT EXISTS pokedex (
        user_id INTEGER NOT NULL,
        id INTEGER NOT NULL,
        pokemon_id INTEGER NOT NULL,
        pokemon_name TEXT NOT NULL,
        level INTEGER DEFAULT 1,
        exp INTEGER DEFAULT 0,
        moves TEXT,
        ivs TEXT,
        evs TEXT,
        nature TEXT DEFAULT 'Hardy',
        friendship INTEGER DEFAULT 70,
        slot INTEGER,
        box_slot INTEGER,
        shiny INTEGER DEFAULT 0,
        ability TEXT,
        is_hidden_ability INTEGER DEFAULT 0,
        favorite INTEGER DEFAULT 0,
        ball TEXT,
        extra_moves TEXT,
        skin TEXT,
        aura TEXT,
        gender TEXT DEFAULT '-',
        held_item TEXT,
        capture_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        nickname TEXT,
        form TEXT,
        tera_type TEXT,
        battle_level INTEGER,
        no_breed INTEGER DEFAULT 0,
        met TEXT,
        PRIMARY KEY (user_id, id),
        UNIQUE (user_id, slot),
        UNIQUE (user_id, box_slot),
        CHECK ((slot IS NULL) <> (box_slot IS NULL)),
        CHECK (slot IS NULL OR slot BETWEEN 1 AND 6),
        CHECK (box_slot IS NULL OR box_slot >= 1),
        FOREIGN KEY (user_id) REFERENCES trainers (user_id)
    )"""
# Every trainer owns their own group of Pokemon: the key is (user_id, id) and `id` counts 1, 2, 3... per trainer (never
# reused, see trainers.next_poke_id). A Pokemon is in exactly one place: a party slot (`slot`, 1-6) or a box slot
# (`box_slot`, 1, 2, 3...). Box slots are stored, so releasing the Pokemon in slot 2 leaves slot 3 where it is.
# `form` is the alternate form picked with a form item (e.g. "heat" for Rotom), NULL for the normal form.

TRAINERS_SCHEMA = """
    CREATE TABLE IF NOT EXISTS trainers (
        user_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        coins INTEGER DEFAULT 100,
        registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        pvp_wins INTEGER DEFAULT 0,
        pvp_losses INTEGER DEFAULT 0,
        exp_share INTEGER DEFAULT 0,
        next_poke_id INTEGER DEFAULT 1
    )"""

OTHER_SCHEMAS = (
    """CREATE TABLE IF NOT EXISTS items (
        user_id INTEGER NOT NULL, item_slug TEXT NOT NULL, quantity INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (user_id, item_slug))""",
    """CREATE TABLE IF NOT EXISTS legend_spawns (
        window INTEGER NOT NULL, user_id INTEGER NOT NULL, pokemon_id INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'assigned', PRIMARY KEY (window, user_id))""",
    """CREATE TABLE IF NOT EXISTS legend_channels (
        guild_id INTEGER PRIMARY KEY, channel_id INTEGER NOT NULL, last_window INTEGER DEFAULT 0)""",
    "CREATE TABLE IF NOT EXISTS api_cache (key TEXT PRIMARY KEY, body TEXT NOT NULL)",
    # language per Discord user: lang 'en'/'es'; manual = 1 when chosen with !language (auto-detection never overwrites it)
    "CREATE TABLE IF NOT EXISTS user_lang (user_id INTEGER PRIMARY KEY, lang TEXT NOT NULL, manual INTEGER DEFAULT 0)",
    # battles in progress, so they survive a restart (see battle_store.py)
    # the Activity's sign-in sessions (activity_api.SESSIONS), by the token's hash: they survive a restart
    """CREATE TABLE IF NOT EXISTS web_sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL,
        expires_at REAL NOT NULL, name TEXT)""",
    # raid groups in progress (raids.save_group): restored at startup so a restart doesn't end a raid
    """CREATE TABLE IF NOT EXISTS raid_groups (id INTEGER PRIMARY KEY, data TEXT NOT NULL, updated_at INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS open_battles (
        battle_key TEXT PRIMARY KEY, kind TEXT NOT NULL, channel_id INTEGER, message_id INTEGER,
        user_ids TEXT NOT NULL, data TEXT NOT NULL, updated_at INTEGER NOT NULL)""",
    # ranked battles (see ranked.py): this season's ratings, archived seasons, finished matches, the current season
    """CREATE TABLE IF NOT EXISTS ranked (
        user_id INTEGER PRIMARY KEY, rating INTEGER NOT NULL, wins INTEGER DEFAULT 0, losses INTEGER DEFAULT 0,
        draws INTEGER DEFAULT 0, peak INTEGER NOT NULL, last_played INTEGER DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS ranked_history (
        season TEXT NOT NULL, user_id INTEGER NOT NULL, position INTEGER, rating INTEGER, wins INTEGER, losses INTEGER,
        draws INTEGER, peak INTEGER, PRIMARY KEY (season, user_id))""",
    """CREATE TABLE IF NOT EXISTS ranked_matches (
        id INTEGER PRIMARY KEY AUTOINCREMENT, season TEXT NOT NULL, user_a INTEGER NOT NULL, user_b INTEGER NOT NULL,
        winner INTEGER, rating_a INTEGER, rating_b INTEGER, delta_a INTEGER, delta_b INTEGER, ended_at INTEGER NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS ranked_matches_recent ON ranked_matches (ended_at)",
    "CREATE TABLE IF NOT EXISTS ranked_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    # rewards: !vote (top.gg, every 12 h) and !daily (every 24 h, with a legendary that waits for the trainer)
    "CREATE TABLE IF NOT EXISTS vote_claims (user_id INTEGER PRIMARY KEY, last_claim INTEGER NOT NULL, total INTEGER DEFAULT 0)",
    # world bosses (see cmds/boss.py): each appearance, each trainer's one try, the next planned appearance
    """CREATE TABLE IF NOT EXISTS boss_spawns (
        id INTEGER PRIMARY KEY AUTOINCREMENT, boss_key TEXT NOT NULL, started_at INTEGER NOT NULL, ends_at INTEGER NOT NULL,
        announced INTEGER DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS boss_attempts (
        spawn_id INTEGER NOT NULL, user_id INTEGER NOT NULL, status TEXT NOT NULL, PRIMARY KEY (spawn_id, user_id))""",
    "CREATE TABLE IF NOT EXISTS boss_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    """CREATE TABLE IF NOT EXISTS gym_badges (
        user_id INTEGER NOT NULL, gym_key TEXT NOT NULL, earned_at INTEGER NOT NULL, PRIMARY KEY (user_id, gym_key))""",
    """CREATE TABLE IF NOT EXISTS gym_rematches (
        user_id INTEGER NOT NULL, gym_key TEXT NOT NULL, last_at INTEGER NOT NULL, alerted INTEGER DEFAULT 0,
        PRIMARY KEY (user_id, gym_key))""",
    """CREATE TABLE IF NOT EXISTS daily_claims (
        user_id INTEGER PRIMARY KEY, last_claim INTEGER NOT NULL, legend_id INTEGER, legend_status TEXT, total INTEGER DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS alerts (
        user_id INTEGER PRIMARY KEY, legendary INTEGER DEFAULT 0, boss INTEGER DEFAULT 0, daily INTEGER DEFAULT 0,
        daily_sent_for INTEGER DEFAULT 0, rematch INTEGER DEFAULT 0)""",
    "CREATE TABLE IF NOT EXISTS loot_pity (user_id INTEGER PRIMARY KEY, since_rare INTEGER DEFAULT 0, since_epic INTEGER DEFAULT 0)",
    """CREATE TABLE IF NOT EXISTS market_listings (
        id INTEGER PRIMARY KEY AUTOINCREMENT, seller_id INTEGER NOT NULL, item_slug TEXT NOT NULL, quantity INTEGER NOT NULL,
        price INTEGER NOT NULL, created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS market_sales (
        id INTEGER PRIMARY KEY AUTOINCREMENT, listing_id INTEGER, seller_id INTEGER NOT NULL, buyer_id INTEGER NOT NULL,
        item_slug TEXT NOT NULL, quantity INTEGER NOT NULL, price INTEGER NOT NULL, tax INTEGER NOT NULL, sold_at INTEGER NOT NULL)""",
    "CREATE TABLE IF NOT EXISTS market_meta (key TEXT PRIMARY KEY, value INTEGER NOT NULL)",
    "CREATE TABLE IF NOT EXISTS raid_windows (window INTEGER PRIMARY KEY, data TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS raid_runs (window INTEGER NOT NULL, user_id INTEGER NOT NULL, PRIMARY KEY (window, user_id))",
    """CREATE TABLE IF NOT EXISTS missions (
        user_id INTEGER NOT NULL, period TEXT NOT NULL, slot INTEGER NOT NULL, kind TEXT NOT NULL, params TEXT NOT NULL,
        goal INTEGER NOT NULL, progress INTEGER DEFAULT 0, done INTEGER DEFAULT 0, PRIMARY KEY (user_id, period, slot))""",
    "CREATE TABLE IF NOT EXISTS lottery_tickets (week INTEGER NOT NULL, user_id INTEGER NOT NULL, PRIMARY KEY (week, user_id))",
    """CREATE TABLE IF NOT EXISTS lottery_draws (
        week INTEGER PRIMARY KEY, winner_id INTEGER, amount INTEGER NOT NULL, tickets INTEGER NOT NULL, drawn_at INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS market_pokemon (
        id INTEGER PRIMARY KEY AUTOINCREMENT, seller_id INTEGER NOT NULL, data TEXT NOT NULL, pokemon_id INTEGER NOT NULL,
        pokemon_name TEXT NOT NULL, level INTEGER, shiny INTEGER DEFAULT 0, price INTEGER NOT NULL,
        created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL)""",
    # market requests (market_requests.py): an item or a Pokemon with given traits asked for, the reward held
    """CREATE TABLE IF NOT EXISTS market_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, kind TEXT NOT NULL, item_slug TEXT,
        quantity INTEGER NOT NULL DEFAULT 1, filled INTEGER NOT NULL DEFAULT 0, pokemon_id INTEGER, pokemon_name TEXT,
        wants TEXT, reward INTEGER NOT NULL, created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL)""",
    # the trainer's Pokedex: every species seen (caught = 0) or caught (1), kept after it is released or traded
    # the Elite Four run in progress (elite.py): who's next and how the party ended the last battle
    "CREATE TABLE IF NOT EXISTS elite_runs (user_id INTEGER PRIMARY KEY, data TEXT NOT NULL)",
    """CREATE TABLE IF NOT EXISTS dex_entries (
        user_id INTEGER NOT NULL, pokemon_id INTEGER NOT NULL, caught INTEGER DEFAULT 0, shiny INTEGER DEFAULT 0,
        PRIMARY KEY (user_id, pokemon_id))""",
    # friends (friends.py): (a, b, "pending") is a's request to b; accepted, both (a, b) and (b, a) are "friends"
    """CREATE TABLE IF NOT EXISTS friends (
        user_id INTEGER NOT NULL, friend_id INTEGER NOT NULL, status TEXT NOT NULL, since INTEGER NOT NULL,
        PRIMARY KEY (user_id, friend_id))""",
    # small per-trainer settings of the Activity (e.g. "sprites": "gen5")
    "CREATE TABLE IF NOT EXISTS user_settings (user_id INTEGER NOT NULL, key TEXT NOT NULL, value TEXT, PRIMARY KEY (user_id, key))",
    # saved parties (teams.py): a name and the Pokemon ids in party order
    "CREATE TABLE IF NOT EXISTS saved_teams (user_id INTEGER NOT NULL, name TEXT NOT NULL, ids TEXT NOT NULL, PRIMARY KEY (user_id, name))",
    # the Discord servers each trainer opened the Activity in (friends.py: suggestions of people you share a server with)
    "CREATE TABLE IF NOT EXISTS player_guilds (user_id INTEGER NOT NULL, guild_id INTEGER NOT NULL, seen INTEGER NOT NULL, PRIMARY KEY (user_id, guild_id))",
    # the battle pass (battlepass.py): each season's XP and claimed levels, its missions, and the cosmetics earned
    """CREATE TABLE IF NOT EXISTS pass_progress (user_id INTEGER NOT NULL, season TEXT NOT NULL, xp INTEGER NOT NULL DEFAULT 0,
        claimed TEXT NOT NULL DEFAULT '[]', PRIMARY KEY (user_id, season))""",
    """CREATE TABLE IF NOT EXISTS pass_missions (user_id INTEGER NOT NULL, period TEXT NOT NULL, slot INTEGER NOT NULL,
        kind TEXT NOT NULL, arg TEXT, goal INTEGER NOT NULL, progress INTEGER NOT NULL DEFAULT 0, done INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (user_id, period, slot))""",
    "CREATE TABLE IF NOT EXISTS cosmetics (user_id INTEGER NOT NULL, key TEXT NOT NULL, PRIMARY KEY (user_id, key))",
    # chat.py: private chats between friends (a < b) and how far each one has read
    """CREATE TABLE IF NOT EXISTS chat_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, a INTEGER NOT NULL, b INTEGER NOT NULL,
        sender INTEGER NOT NULL, at INTEGER NOT NULL, text TEXT, quick TEXT)""",
    "CREATE INDEX IF NOT EXISTS chat_messages_pair ON chat_messages (a, b, id)",
    # the global chat (chat.py "global"): everyone's, the last KEEP_GLOBAL lines; `mon` a shared Pokemon's snapshot
    """CREATE TABLE IF NOT EXISTS chat_global (id INTEGER PRIMARY KEY AUTOINCREMENT, sender INTEGER NOT NULL,
        at INTEGER NOT NULL, text TEXT, quick TEXT, mon TEXT)""",
    # chat_bridge.py: a global line and its message in the official Discord's chat channel (origin "game" / "discord")
    """CREATE TABLE IF NOT EXISTS chat_bridge (msg_id INTEGER PRIMARY KEY, discord_id INTEGER NOT NULL UNIQUE,
        channel_id INTEGER NOT NULL, origin TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS chat_bridge_guild (msg_id INTEGER PRIMARY KEY, discord_id INTEGER NOT NULL UNIQUE,
        channel_id INTEGER NOT NULL, origin TEXT NOT NULL)""",
    "CREATE TABLE IF NOT EXISTS chat_reads (user_id INTEGER NOT NULL, peer_id INTEGER NOT NULL, last_id INTEGER NOT NULL, PRIMARY KEY (user_id, peer_id))",
    # breeding.py: eggs waiting in a trainer's incubators (everything about the baby is already rolled, in data)
    """CREATE TABLE IF NOT EXISTS eggs (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, species TEXT NOT NULL,
        dex_id INTEGER NOT NULL, data TEXT NOT NULL, created_at INTEGER NOT NULL, hatch_at INTEGER NOT NULL)""",
    # security.py: gifts and odd trades, for the developers (!abuselog)
    """CREATE TABLE IF NOT EXISTS title_stats (user_id INTEGER NOT NULL, key TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0,
       PRIMARY KEY (user_id, key))""",
    """CREATE TABLE IF NOT EXISTS security_log (id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, kind TEXT NOT NULL,
        user_id INTEGER, other_id INTEGER, detail TEXT)""",
)

# Columns added after the tables above were first shipped: databases that already exist get them added on startup.
# Put a new column in the CREATE TABLE statement AND here; nothing else is needed.
ADDED_COLUMNS = {
    "pokedex": {"form": "TEXT", "tera_type": "TEXT", "battle_level": "INTEGER", "fused_with": "TEXT", "favorite": "INTEGER DEFAULT 0", "ball": "TEXT",
                "extra_moves": "TEXT", "skin": "TEXT", "aura": "TEXT",
                "ot_id": "INTEGER", "ot_name": "TEXT",        # the original trainer: who caught / hatched / got it first
                "no_breed": "INTEGER DEFAULT 0",              # 1: never breeds (battle pass Pokemon, battlepass.PASS_POKEMON)
                "met": "TEXT",                                # where it was met (met.py): a route key, "egg", "raid"...
                "lucky_shiny": "INTEGER DEFAULT 0"},          # 1: a shiny its OT found by luck (shiny_luck.py)
    "dex_entries": {"lucky_shiny": "INTEGER DEFAULT 0"},          # 1: registered shiny from a lucky one (shiny_luck.py)
    "alerts": {"rematch": "INTEGER DEFAULT 0", "raid": "INTEGER DEFAULT 0", "friends": "INTEGER DEFAULT 0",
               # the app's push switches (alerts.CHANNELS): NULL = the same as the Discord one, until it is changed
               **{f"push_{k}": "INTEGER" for k in ("legendary", "boss", "daily", "rematch", "raid", "friends")}},
    "gym_rematches": {"alerted": "INTEGER DEFAULT 0"},
    "daily_claims": {"streak": "INTEGER DEFAULT 0", "best_streak": "INTEGER DEFAULT 0"},
    "vote_claims": {"streak": "INTEGER DEFAULT 0", "streak_day": "INTEGER DEFAULT 0", "best_streak": "INTEGER DEFAULT 0"},
    # battle_store.py: who played in the Activity (their battle comes back on their screen, not in Discord) and the
    # Activity's explore loop
    "open_battles": {"web_users": "TEXT", "meta": "TEXT"},
    "chat_messages": {"mon": "TEXT"},
    "chat_global": {"lang": "TEXT"},                                        # its language room, "en" / "es" (chat.py)
    "saved_teams": {"items": "TEXT"},                                       # each member's held item (teams.py)                                       # a shared Pokemon (chat.py)
    "trainers": {"last_ball": "TEXT", "daily_streak": "INTEGER DEFAULT 0", "daily_streak_day": "TEXT",
                 "quintetos": "INTEGER DEFAULT 0",                           # the training currency (quintetos.py)
                 "last_seen": "INTEGER"},                                    # the last Activity request (activity_api.mark_seen)
}


def init_db():
    """Creates the tables (if missing) and adds the columns listed in ADDED_COLUMNS to an existing database."""
    with db() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(TRAINERS_SCHEMA)
        conn.execute(POKEDEX_SCHEMA)
        for statement in OTHER_SCHEMAS:
            conn.execute(statement)
        new_ot = False
        for table, columns in ADDED_COLUMNS.items():
            existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
            for column, definition in columns.items():
                if column not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
                    new_ot = new_ot or (table, column) == ("pokedex", "ot_id")
        # (once) global lines from before the language rooms: the room of their sender's game language
        conn.execute("UPDATE chat_global SET lang = COALESCE((SELECT CASE WHEN u.lang = 'en' THEN 'en' ELSE 'es' END "
                     "FROM user_lang u WHERE u.user_id = chat_global.sender), 'es') WHERE lang IS NULL")
        if new_ot:                                   # (once) Pokemon from before the OT: their trainer now
            conn.execute("UPDATE pokedex SET ot_id = user_id, ot_name = (SELECT name FROM trainers t "
                         "WHERE t.user_id = pokedex.user_id)")
        # Zygarde's Complete Forme was once a form to choose: it only comes from Power Construct in battle
        conn.execute("UPDATE pokedex SET form = NULL WHERE pokemon_id = 718 AND form = 'complete'")
        # ...and Crowned / Origin / Pirouette follow the held item (or Relic Song) now, like Ogerpon's masks
        conn.execute("UPDATE pokedex SET form = NULL WHERE (pokemon_id IN (888, 889) AND form = 'crowned') "
                     "OR (pokemon_id IN (483, 484, 487) AND form = 'origin') OR (pokemon_id = 648 AND form = 'pirouette')")
        if conn.execute("SELECT 1 FROM dex_entries LIMIT 1").fetchone() is None:
            # the Pokedex's first start: every species each trainer owns (party and box) goes in as caught, once
            conn.execute("INSERT INTO dex_entries (user_id, pokemon_id, caught, shiny) "
                         "SELECT user_id, pokemon_id, 1, MAX(COALESCE(shiny, 0)) FROM pokedex WHERE pokemon_id BETWEEN 1 AND 1025 "
                         "GROUP BY user_id, pokemon_id")


def exp_share_enabled(user_id):
    """True when the trainer switched the Exp. Share on (off by default)."""
    with db() as conn:
        row = conn.execute("SELECT exp_share FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    return bool(row and row["exp_share"])


def set_exp_share(user_id, value):
    with db() as conn:
        conn.execute("UPDATE trainers SET exp_share = ? WHERE user_id = ?", (int(bool(value)), user_id))


def disk_get(key):
    with db() as conn:
        row = conn.execute("SELECT body FROM api_cache WHERE key = ?", (key,)).fetchone()
    return (True, json.loads(row[0])) if row else (False, None)


def disk_set(key, value):
    with db() as conn:
        conn.execute("INSERT OR REPLACE INTO api_cache (key, body) VALUES (?, ?)", (key, json.dumps(value)))
