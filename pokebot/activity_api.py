"""The Discord Activity's API (served by web.py under /api): login through Discord, the trainer's profile, party,
Storage Box, a Pokemon's details, badges, shop and bag; actions (activity_actions.py), battles (activity_play.py),
versus (activity_versus.py), the Pokedex, moves and ranking.

Login: the Activity asks Discord for an OAuth2 code (Embedded App SDK `authorize`), sends it to POST /api/token, and this
module trades it for an access token with the bot's client secret (DISCORD_CLIENT_SECRET in .env), asks Discord who the
user is, and hands back a short session token for the other calls (Authorization: Bearer <session>). Sessions live in
memory: after a restart the Activity simply logs in again.

Sprites come from PokeAPI's GitHub; inside Discord an Activity can only reach its own address, so /api/sprite passes
them through (only that one source, cached).
"""

from __future__ import annotations

import json
import asyncio
import os
import re
import secrets
import time

from aiohttp import web

from pokebot.movedata import max_pp
from pokebot.api import get_pokemon_base, get_session, species_label
from pokebot.boxfilter import attach_needed, matches, parse_box_args, sort_rows
from pokebot.alerts import prefs as alert_prefs
from pokebot import quintetos as QT
from pokebot.builder import OWNED_COLS, apply_battle_level, as_shown, pokemon_from_row, shown_sprite, as_mega
from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET, DEV_IDS, DONATE_URL, LOGGER
from pokebot import playtime
from pokebot.battlepass import owned_cosmetics
from pokebot.point_zero import pending as point_zero_pending
from pokebot.schedule import hours as window_hours
from pokebot.shiny import odds as shiny_odds_of
from pokebot.database import db, exp_share_enabled
from pokebot.gyms import (GYMS, REGIONS, badges_of, current_region, elite_done, gym_keys, gym_level, history as badge_history,
                          is_rematch, locked_reason, open_keys, rematches_of, title_of, wild_ceiling)
from pokebot import activity_actions as actions
from pokebot import activity_play as play
from pokebot.engine.core import move_type_for, tera_shown
from pokebot.i18n import get_pref, tr
from pokebot.items import ITEM_CATEGORIES, ITEMS, get_inventory, is_built_in, item_icon_url, item_name

SESSION_TTL = 12 * 3600


class _Sessions(dict):
    """session token -> (user_id, expires_at, Discord name). Kept in memory and in web_sessions (by the token's hash,
    never the token itself), so a restart (!reload) doesn't sign everyone out: a token the memory doesn't know is
    looked up there."""

    @staticmethod
    def _key(token):
        import hashlib
        return hashlib.sha256(str(token).encode()).hexdigest()

    def __setitem__(self, token, entry):
        super().__setitem__(token, entry)
        try:
            with db() as conn:
                conn.execute("INSERT OR REPLACE INTO web_sessions (token_hash, user_id, expires_at, name) VALUES (?, ?, ?, ?)",
                             (self._key(token), int(entry[0]), float(entry[1]), entry[2] if len(entry) > 2 else None))
        except Exception:                                # noqa: BLE001 (it still works until the next restart)
            LOGGER.exception("session not saved")

    def get(self, token, default=None):
        if not token:
            return default
        if dict.__contains__(self, token):
            return dict.__getitem__(self, token)
        try:
            with db() as conn:
                row = conn.execute("SELECT user_id, expires_at, name FROM web_sessions WHERE token_hash = ?",
                                   (self._key(token),)).fetchone()
        except Exception:                                # noqa: BLE001
            row = None
        if not row or row[1] < time.time():
            return default
        entry = (int(row[0]), row[1], row[2])
        super().__setitem__(token, entry)
        return entry

    def pop(self, token, *default):
        try:
            with db() as conn:
                conn.execute("DELETE FROM web_sessions WHERE token_hash = ?", (self._key(token),))
        except Exception:                                # noqa: BLE001
            pass
        return super().pop(token, *default)


SESSIONS = _Sessions()
SPRITE_PREFIX = "https://raw.githubusercontent.com/PokeAPI/sprites/"
SPRITE_MAX_BYTES = 2 * 1024 * 1024
BOX_PAGE = 30
BOX_PAGE_MIN, BOX_PAGE_MAX = 12, 60      # the Activity asks for whole rows of its grid
DISCORD_API = "https://discord.com/api/v10"


def client_id():
    from pokebot.bot import bot
    return os.getenv("DISCORD_CLIENT_ID") or (str(bot.application_id) if getattr(bot, "application_id", None) else "")


def client_secret():
    return os.getenv("DISCORD_CLIENT_SECRET", "").strip()


def dev_login_enabled():
    return os.getenv("WEB_DEV_LOGIN", "0") == "1"


FORWARD_HEADERS = ("X-Forwarded-For", "Forwarded", "Tailscale-Funnel-Request", "X-Real-IP")


def is_local_request(request):
    """Straight from this computer: a loopback address and no proxy in between (Tailscale Funnel and Discord's proxy
    also connect from loopback, but they add forwarding headers)."""
    remote = getattr(request, "remote", "127.0.0.1")              # (the tests' stand-in requests have none)
    headers = getattr(request, "headers", {}) or {}
    return remote in ("127.0.0.1", "::1") and not any(h in headers for h in FORWARD_HEADERS)


def new_session(user_id, name=None):
    token = secrets.token_urlsafe(32)
    SESSIONS[token] = (int(user_id), time.time() + SESSION_TTL, name)
    return token


def purge_sessions(now=None):
    """Forgets expired sessions (one is opened every time someone opens the Activity; without this they would pile up
    in memory). Returns how many were removed."""
    now = now if now is not None else time.time()
    old = [token for token, entry in SESSIONS.items() if entry[1] < now]
    for token in old:
        SESSIONS.pop(token, None)
    try:
        with db() as conn:                               # (and those stored that no one used since the restart)
            conn.execute("DELETE FROM web_sessions WHERE expires_at < ?", (now,))
    except Exception:                                    # noqa: BLE001
        pass
    for uid in [uid for uid, lock in USER_LOCKS.items() if not lock.locked()]:      # (made again on the next request)
        USER_LOCKS.pop(uid, None)
    return len(old)


def session_name(request):
    """The Discord name the session was opened with (for !register), or None."""
    auth = request.headers.get("Authorization", "")
    entry = SESSIONS.get(auth[7:] if auth.startswith("Bearer ") else "")
    return entry[2] if entry and len(entry) > 2 else None


def session_user(request):
    """The user id behind the request's session, or None."""
    auth = request.headers.get("Authorization", "")
    token = auth[7:] if auth.startswith("Bearer ") else ""
    entry = SESSIONS.get(token)
    if not entry:
        return None
    user_id, expires = entry[0], entry[1]
    if expires < time.time():
        SESSIONS.pop(token, None)
        return None
    return user_id


LAST_SEEN = {}                       # user id -> the last request from their Activity (it polls while open)
SEEN_SAVE_EVERY = 60                 # trainers.last_seen is written at most this often per player (it survives restarts)
_SEEN_SAVED = {}


def mark_seen(user_id, now=None):
    now = now or time.time()
    LAST_SEEN[user_id] = now
    if now - _SEEN_SAVED.get(user_id, 0) >= SEEN_SAVE_EVERY:
        _SEEN_SAVED[user_id] = now
        try:
            with db() as conn:
                conn.execute("UPDATE trainers SET last_seen = ? WHERE user_id = ?", (int(now), user_id))
        except Exception:                                         # never let this break a request
            LOGGER.exception("last_seen not saved")


def last_seen(user_id, saved=None):
    """When a player last used the Activity: this run's memory, else what was saved before a restart. `saved` is the
    trainers.last_seen already read (saves a query)."""
    if user_id in LAST_SEEN:
        return LAST_SEEN[user_id]
    if saved is None:
        with db() as conn:
            row = conn.execute("SELECT last_seen FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
        saved = row["last_seen"] if row else None
    return saved or None
OPEN_CHANNELS = {}                   # channel id -> the last ping from an Activity running there (every 6 s)
# !reload reaches every open Activity through its lobby ping (every 6 s): BOOT changes with each start, so a page that
# sees a new one loads itself again (the new code); NOTICE warns everyone just before the restart
BOOT = str(int(time.time() * 1000))
NOTICE = {"key": None, "until": 0}
RESTART_NOTICE_WAIT = 7                # seconds !reload waits after the notice: every page pings once in between


def announce_restart(seconds=60):
    """Tells every open page that the bot is about to restart (the page shows a message, then reloads itself)."""
    NOTICE.update(key="restart", until=time.time() + seconds)
OPEN_FOR = 90                        # pinged this recently: someone is still inside


def channel_open(channel_id, now=None):
    return (now or time.time()) - OPEN_CHANNELS.get(int(channel_id or 0), 0) < OPEN_FOR


# One player's requests that change something run one at a time, whatever device or window sent them: two devices
# (or a double tap) can't interleave two actions halfway through each other. Chat and the assistant (which can wait on a
# language model) and the dev tools stay outside, so they never hold up a battle.
USER_LOCKS = {}
UNLOCKED_PATHS = ("/api/chat", "/api/assistant", "/api/dev", "/api/lobby", "/api/push/", "/api/played")


def user_lock(user_id):
    lock = USER_LOCKS.get(user_id)
    if lock is None:
        lock = USER_LOCKS[user_id] = asyncio.Lock()
    return lock


def serialized(request):
    path = str(getattr(request, "path", "") or "")
    return getattr(request, "method", "GET") == "POST" and not path.startswith(UNLOCKED_PATHS)


def need_user(handler):
    async def wrapped(request):
        user_id = session_user(request)
        if user_id is None:
            return web.json_response({"error": "login"}, status=401)
        mark_seen(user_id)
        if serialized(request):
            async with user_lock(user_id):
                return await handler(request, user_id)
        return await handler(request, user_id)
    return wrapped


def item_icon_src(url):
    """An item picture the Activity can load: PokeAPI's through /api/sprite, the bot's own drawings as they are."""
    return url if url and url.startswith("/") else sprite_url(url)


def user_setting(user_id, key):
    with db() as conn:
        row = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = ?", (user_id, key)).fetchone()
    return row["value"] if row else None


# ---- trainer sprites (Showdown's): the player picks one in Profile; gym leaders, the Elite Four and bosses have theirs
FEATURED_TRAINERS = ("red", "blue", "ethan", "kris", "lyra", "brendan", "may", "lucas", "dawn", "hilbert", "hilda", "nate", "rosa",
                   "calem", "serena", "elio", "selene", "victor", "gloria", "ash", "ash-alola", "ash-capbackward", "red-lgpe",
                   "leaf-gen3", "leaf-masters", "cynthia", "steven", "lance", "n", "lillie", "gladion", "hop", "marnie", "penny",
                   "giovanni", "brock", "misty", "erika", "sabrina", "blaine", "koga", "ltsurge", "youngster", "lass",
                   "bugcatcher", "acetrainer", "acetrainerf")
# every trainer sprite Showdown has (trainer_sprites.txt, one name per line: its sprites/trainers/ folder, ~1500)
try:
    with open(os.path.join(os.path.dirname(__file__), "trainer_sprites.txt"), encoding="utf-8") as _f:
        ALL_TRAINERS = tuple(dict.fromkeys(n.strip() for n in _f if n.strip()))
except OSError:
    ALL_TRAINERS = ()
TRAINER_SPRITES = tuple(dict.fromkeys(FEATURED_TRAINERS + ALL_TRAINERS))      # the well-known ones first
SHOWDOWN_TRAINERS = "https://play.pokemonshowdown.com/sprites/trainers/"
TRAINER_NAME = re.compile(r"^[a-z0-9-]{1,40}$")


def trainer_sprite(name):
    return f"/api/trainer/{name}.png" if name and TRAINER_NAME.match(name) else None


def avatar_of(user_id):
    return trainer_sprite(user_setting(user_id, "avatar"))


TRAINER_CACHE = {}                     # name -> png bytes, or b"" when Showdown says it doesn't exist (~1500 small files)
TRAINER_GATE = asyncio.Semaphore(6)    # the picker asks for 60 at once: a few at a time to Showdown, the rest wait
TRAINER_INFLIGHT = {}


async def _fetch_trainer(name):
    """The sprite's bytes; b"" when Showdown has no such file; None when it couldn't be reached (busy, timed out): that
    is never remembered, so the next request tries again (it used to stay broken until a restart)."""
    async with TRAINER_GATE:
        try:
            session = await get_session()
            async with session.get(f"{SHOWDOWN_TRAINERS}{name}.png") as r:
                if r.status == 404:
                    return b""
                if r.status != 200:
                    return None
                data = await r.read()
        except Exception:
            return None
    return data if len(data) <= SPRITE_MAX_BYTES else b""


async def trainer_png(request):
    """GET /api/trainer/{name}.png: a Showdown trainer sprite, through the bot (cached)."""
    name = request.match_info["name"]
    if not TRAINER_NAME.match(name):
        return web.Response(status=404)
    data = TRAINER_CACHE.get(name)
    if data is None:
        task = TRAINER_INFLIGHT.get(name)
        if task is None:
            task = TRAINER_INFLIGHT[name] = asyncio.ensure_future(_fetch_trainer(name))
            task.add_done_callback(lambda _t: TRAINER_INFLIGHT.pop(name, None))
        data = await asyncio.shield(task)
        if data is None:
            return web.Response(status=503, headers={"Cache-Control": "no-store", "Retry-After": "2"})
        TRAINER_CACHE[name] = data
    if not data:
        return web.Response(status=404)
    return web.Response(body=data, content_type="image/png",
                        headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff"})


async def music_mp3(request):
    """GET /api/music/{track}.mp3: one of Showdown's battle tracks, streamed through the bot (the Activity can only reach
    the bot), the way the sprites are."""
    from pokebot.music import SHOWDOWN_AUDIO, TRACKS
    name = request.match_info["name"]
    if name not in TRACKS:
        return web.Response(status=404)
    session = await get_session()
    try:
        async with session.get(f"{SHOWDOWN_AUDIO}{name}.mp3") as r:
            if r.status != 200:
                return web.Response(status=404)
            resp = web.StreamResponse(headers={"Content-Type": "audio/mpeg", "Cache-Control": "public, max-age=604800",
                                               "X-Content-Type-Options": "nosniff"})
            if r.content_length:
                resp.content_length = r.content_length
            await resp.prepare(request)
            async for chunk in r.content.iter_chunked(1 << 16):
                await resp.write(chunk)
            await resp.write_eof()
            return resp
    except Exception as e:
        LOGGER.warning("Music %s failed: %s", name, e)
        return web.Response(status=502)


@need_user
async def set_music(request, user_id):
    """POST /api/settings/music {"on": bool, "gen": "auto" | "1".."7"}: battle music, and the generation of the wild
    battles' theme."""
    body = await _body(request)
    with db() as conn:
        for key, value in (("music", "on" if body.get("on", True) else "off"),
                           ("music_gen", str(body.get("gen")) if str(body.get("gen")) in [str(n) for n in range(1, 8)] else None)):
            if value is None:
                conn.execute("DELETE FROM user_settings WHERE user_id = ? AND key = ?", (user_id, key))
            else:
                conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, ?, ?) "
                             "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (user_id, key, value))
    return web.json_response({"ok": True})


CRY_NAME = re.compile(r"^[a-z0-9-]{1,60}$")


async def cry_mp3(request):
    """GET /api/cry/{name}.mp3: a Pokemon's cry from Showdown (its ids: pikachu, charizard-megax...), cached."""
    name = request.match_info["name"]
    if not CRY_NAME.match(name):
        return web.Response(status=404)
    from pokebot import media_cache
    data = await media_cache.get("cry:" + name, lambda: _download(
        f"https://play.pokemonshowdown.com/audio/cries/{name}.mp3", SPRITE_MAX_BYTES * 4))
    if not data:
        return web.Response(status=404)
    return web.Response(body=data, content_type="audio/mpeg",
                        headers={"Cache-Control": "public, max-age=604800", "X-Content-Type-Options": "nosniff"})


async def trainers_list(request):
    return web.json_response({"trainers": list(TRAINER_SPRITES)}, headers={"Cache-Control": "public, max-age=86400"})


@need_user
async def set_avatar(request, user_id):
    """POST /api/settings/avatar {"name"}: the player's trainer sprite ("" takes it off)."""
    body = await _body(request)
    name = body.get("name") if body.get("name") in TRAINER_SPRITES else None
    with db() as conn:
        if name:
            conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, 'avatar', ?) "
                         "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (user_id, name))
        else:
            conn.execute("DELETE FROM user_settings WHERE user_id = ? AND key = 'avatar'", (user_id,))
    return web.json_response({"avatar": name})


@need_user
async def set_sprites(request, user_id):
    """POST /api/settings/sprites: kept for old clients; the style is Gen 5 for everyone now (nothing is saved)."""
    return web.json_response({"sprites": "gen5"})


# ---- Showdown's Gen 5 sprites: PokeAPI's picture -> Showdown's file of the same Pokemon (the default one when missing)
SHOWDOWN_GEN5 = "https://play.pokemonshowdown.com/sprites/"
SPRITE_PARTS = re.compile(r"/sprites/pokemon/(?:other/showdown/)?((?:back/)?)((?:shiny/)?)(\d+)\.(?:png|gif)$")
DEFAULT_FORMES = {"incarnate", "normal", "altered", "land", "ordinary", "aria", "standard", "shield", "red-striped", "midday",
                  "disguised", "amped", "single-strike", "full-belly", "baile", "50", "average", "plant", "zero",
                  "curly", "family-of-four", "two-segment", "green-plumage", "male", "solo", "red-meteor", "meteor"}
# default formes that are a real form of another species: only dropped for their own ("ice" is Eiscue's Ice Face, but
# Calyrex's Ice Rider has its own picture)
SPECIES_DEFAULT_FORMES = {"eiscue": "ice"}
FORME_RENAMES = {"female": "f", "dusk": "duskmane", "dawn": "dawnwings", "ultra": "ultra", "10-power-construct": "10",
                 "50-power-construct": "", "galar-standard": "galar", "galar-zen": "galarzen",
                 "paldea-combat-breed": "paldeacombat", "paldea-blaze-breed": "paldeablaze", "paldea-aqua-breed": "paldeaaqua"}


def showdown_id(species, name):
    """PokeAPI's species + form name -> Showdown's sprite id: 'mr-mime' -> 'mrmime', 'charizard-mega-x' -> 'charizard-megax',
    'necrozma-dusk' -> 'necrozma-duskmane', 'pikachu-kalos-cap' -> 'pikachu-kalos', 'landorus-incarnate' -> 'landorus'."""
    toid = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    species, name = (species or name or "").lower(), (name or "").lower()
    forme = name[len(species) + 1:] if name.startswith(species + "-") else ""
    for tail in ("-cap", "-mask"):                  # Pikachu's caps, Ogerpon's masks
        if forme.endswith(tail):
            forme = forme[:-len(tail)]
    forme = FORME_RENAMES.get(forme, forme)
    if forme in DEFAULT_FORMES or SPECIES_DEFAULT_FORMES.get(species) == forme:
        forme = ""
    return toid(species) + (f"-{toid(forme)}" if forme else "")


async def gen5_sprite(url, animated=False):
    """The Showdown Gen 5 picture for a PokeAPI sprite URL, as bytes (None: keep PokeAPI's). `animated`: its animated
    GIF (gen5ani) when Showdown has one (every Gen 1-5 Pokemon, many later ones), else the still picture."""
    m = SPRITE_PARTS.search(url)
    if not m:
        return None
    back, shiny, dex = bool(m.group(1)), bool(m.group(2)), int(m.group(3))
    if dex >= 90000:                                # custom Pokemon: their own pictures
        return b""
    base = await get_pokemon_base(dex)
    if not base:
        return None
    folder = "gen5" + ("-back" if back else "") + ("-shiny" if shiny else "")
    names = [showdown_id(base.get("species"), base.get("name"))]
    if names[0].split("-")[0] != names[0]:
        names.append(names[0].split("-")[0])           # a form Showdown has no Gen 5 picture of: the base species
    ani = folder.replace("gen5", "gen5ani", 1)
    tries = []
    for sid in names:                              # the form's own picture (animated, else still) before the base species'
        tries += ([f"{ani}/{sid}.gif"] if animated else []) + [f"{folder}/{sid}.png"]
    # all at once (a missing file answers fast, a big GIF can be slow), the first that exists in that order wins and the
    # rest are dropped
    tasks = [asyncio.ensure_future(_download(f"{SHOWDOWN_GEN5}{path}", SPRITE_MAX_BYTES)) for path in tries]
    try:
        for task in tasks:
            data = await task
            if data is None:                       # a try before it failed: unknown, don't settle for a worse one
                return None
            if data:
                return data
        return b""                                 # Showdown has none of them
    finally:
        for task in tasks:
            task.cancel()


# A download gives up only when it stalls (Showdown can send a big animated GIF slowly: a total limit cut those off every
# time, so they were never kept); once it's in, media_cache keeps it on disk
SPRITE_TIMEOUT = {"total": 120, "sock_connect": 10, "sock_read": 45}


async def _download(url, limit):
    """A file's bytes; b"" when the source answers it has none (or it is too big); None when the download failed."""
    import aiohttp
    session = await get_session()
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(**SPRITE_TIMEOUT)) as r:
            if r.status in (403, 404, 410):
                return b""
            if r.status != 200:
                return None
            data = bytearray()
            async for chunk in r.content.iter_chunked(1 << 16):
                data += chunk
                if len(data) > limit:                    # sprites are a few KB; anything this big isn't one
                    return b""
            return bytes(data)
    except Exception:                                    # noqa: BLE001 (timeout, connection: try again next time)
        return None


GEN5_WAIT = 3                                     # seconds a sprite request waits on Showdown before PokeAPI's picture


# PokeAPI numbers whose Showdown picture was looked up wrong once (kept in media_cache): a new revision makes a new key,
# so the right one is fetched again (10193 Calyrex Ice Rider came out as plain Calyrex: "ice" was dropped as a default)
SPRITE_REVISION = {10193: 2}


def _gen5_key(url, animated):
    m = SPRITE_PARTS.search(url)
    rev = SPRITE_REVISION.get(int(m.group(3))) if m else None
    return ("gen5ani:" if animated else "gen5:") + url + (f"#{rev}" if rev else "")


def _gen5_job(url, animated):
    """The Showdown picture for a PokeAPI sprite URL, through media_cache (a task: it goes on if nobody waits)."""
    from pokebot import media_cache
    return asyncio.ensure_future(media_cache.get(_gen5_key(url, animated), lambda: gen5_sprite(url, animated)))


def prewarm_sprites(urls):
    """Starts fetching battle sprites (Showdown's animated ones) in the background: a battle's whole teams as it opens,
    so a switch-in's picture is usually ready before it is needed. Needs the running event loop (does nothing without)."""
    from pokebot import media_cache
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return
    for url in dict.fromkeys(u for u in urls if u and u.startswith(SPRITE_PREFIX)):
        if _gen5_key(url, True) not in media_cache._mem:
            _gen5_job(url, True)


def sprite_url(url):
    return f"/api/sprite?u={url}" if url and url.startswith(SPRITE_PREFIX) else None


def dex_sprite(pokemon_id, shiny=False):
    from pokebot.custom.registry import CUSTOM_POKEMON
    if str(pokemon_id) in CUSTOM_POKEMON:             # a custom Pokemon (id 90000+): PokeAPI has no picture by that number,
        from pokebot.api import POKEMON_CACHE         # it uses the one of the Pokemon it is based on (warm_custom_sprites)
        base = POKEMON_CACHE.get(str(pokemon_id)) or {}
        return sprite_url((shiny and base.get("front_shiny")) or base.get("front"))
    path = f"sprites/pokemon/{'shiny/' if shiny else ''}{pokemon_id}.png"
    return sprite_url(SPRITE_PREFIX + "master/" + path)


async def warm_custom_sprites(app=None):
    """Loads the custom Pokemon once, so dex_sprite (not async) knows their pictures."""
    from pokebot.api import get_pokemon_base
    from pokebot.custom.registry import CUSTOM_POKEMON
    for key in [k for k in CUSTOM_POKEMON if k.isdigit()]:
        try:
            await get_pokemon_base(key)
        except Exception as e:
            LOGGER.warning("custom Pokemon %s: %s", key, e)


# ---------------------------------------------------------------------------------------------- login
async def config(request):
    return web.json_response({"client_id": client_id()})


async def token(request):
    """Trades the Activity's OAuth2 code for an access token, then opens a session for that Discord user."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    code = (body or {}).get("code")
    if not code or not client_secret() or not client_id():
        return web.json_response({"error": "not configured" if code else "no code"}, status=400)
    session = await get_session()
    form = {"client_id": client_id(), "client_secret": client_secret(), "grant_type": "authorization_code", "code": code}
    async with session.post(f"{DISCORD_API}/oauth2/token", data=form) as r:
        if r.status != 200:
            try:
                reason = (await r.json()).get("error") or "?"       # Discord's reason (never the secret itself)
            except Exception:
                reason = "?"
            hint = (" - DISCORD_CLIENT_SECRET in .env is wrong or was reset: copy a new one from the Developer Portal "
                    "(OAuth2 -> Client Secret)" if reason == "invalid_client" else "")
            LOGGER.warning("Activity login: Discord refused the code (HTTP %s, %s)%s", r.status, reason, hint)
            return web.json_response({"error": "discord"}, status=401)
        access = (await r.json()).get("access_token")
    async with session.get(f"{DISCORD_API}/users/@me", headers={"Authorization": f"Bearer {access}"}) as r:
        if r.status != 200:
            return web.json_response({"error": "discord"}, status=401)
        user = await r.json()
    name = user.get("global_name") or user.get("username")
    return web.json_response({"access_token": access, "session": new_session(user["id"], name),
                              "user": {"id": user["id"], "name": user.get("global_name") or user.get("username")}})


async def dev_login(request):
    """Tests and screenshots only (WEB_DEV_LOGIN=1): a session for any user id, no Discord involved."""
    if not dev_login_enabled() or not is_local_request(request):     # never from the internet, even if left on
        return web.json_response({"error": "disabled"}, status=404)
    return web.json_response({"session": new_session(request.query.get("user", "0"), request.query.get("name") or "Tester")})


# ---------------------------------------------------------------------------------------------- reading the game
def ot_name(row):
    """The Pokemon's original trainer as they are called now (their stored name if they are gone), or None."""
    keys = row.keys() if hasattr(row, "keys") else ()
    ot_id = row["ot_id"] if "ot_id" in keys else None
    if ot_id is not None:
        with db() as conn:
            found = conn.execute("SELECT name FROM trainers WHERE user_id = ?", (ot_id,)).fetchone()
        if found and found["name"]:
            return found["name"]
    return row["ot_name"] if "ot_name" in keys else None


def met_labels(met):
    from pokebot.met import label
    return {"en": label(met, "en"), "es": label(met, "es")} if label(met) else None


def pokemon_json(poke, row):
    from pokebot.activity_scene import skin_sprite
    stats = {k: poke.get(k) for k in ("max_hp", "attack", "defense", "special-attack", "special-defense", "speed")}
    return {
        "id": row["id"], "slot": row.get("slot"), "box_slot": row.get("box_slot"), "dex": poke["id"],
        "name": poke["name"], "species": poke.get("shown_label") or species_label(row["pokemon_name"]), "nickname": row.get("nickname"),
        "level": row["level"], "battle_level": poke["level"] if poke.get("true_level") else None,
        "types": poke["types"], "gender": poke.get("gender"), "shiny": bool(poke.get("shiny")), "nature": poke["nature"],
        "ability": poke.get("ability"), "hidden_ability": bool(poke.get("is_hidden_ability")),
        "item": item_name(poke["held_item"]) if poke.get("held_item") else None,
        "tera_type": poke.get("tera_type") if tera_shown(poke) else None,    # none for a Mega / Z-Crystal holder
        "item_built_in": is_built_in(poke.get("held_item")),   # Arceus' plate / Silvally's memory: no "Remove item"
        "item_icon": item_icon_src(item_icon_url(poke.get("held_item"))),
        "friendship": poke.get("friendship"), "stats": stats, "ivs": poke.get("ivs"), "evs": poke.get("evs"),
        "moves": [{"name": m["name"], "type": move_type_for(poke, m), "class": m["class"], "power": m.get("power") or None,
                   "accuracy": m.get("accuracy"), "pp": m.get("pp"), "desc": move_descs(m.get("slug") or "")}
                  for m in poke["moves"]],     # (Judgment + a plate...); its effect in both languages (snapshots are shared)
        "sprite": skin_sprite(poke["skin"]) if poke.get("skin") else sprite_url(poke.get("front_sprite")),
        "skin": poke.get("skin"), "aura": poke.get("aura"), "extra_moves": poke.get("extra_moves") or [],
        "form": row.get("form"), "forms": forms_of(row["pokemon_id"]),
        "legendary": row["pokemon_id"] in ALL_LEGENDARY_MYTHICAL_SET,
        "fav": bool(row.get("favorite")),
        "ot": ot_name(row),
        "met": met_labels(row.get("met")),                 # where it was met (met.py), in both languages
        "type_choice": type_choice(row),
        "pass_bound": bool(row.get("no_breed")),           # a 🎁 reward: never bred, traded, given, sold or released
    }


async def tera_choice(row, poke):
    """The summary's Tera Type picker: every type (free), or None when it is fixed (Ogerpon's masks, Terapagos) or the
    Pokemon can't Terastallize as it is (a Mega Stone / Z-Crystal holder: the summary shows no Tera Type then)."""
    if not tera_shown(poke):
        return None
    try:
        base, _ = await QT._species(row)
    except Exception:
        return None
    return {"types": QT.TERA_TYPES} if QT.tera_choosable(row, base) else None


def type_choice(row):
    from pokebot.type_items import choice
    try:
        return choice(row)
    except Exception:
        return None


def forms_of(pokemon_id):
    """The forms a species can switch between with !form (empty for most)."""
    from pokebot.formchange import FORMS
    for data in FORMS.values():
        if data["dex"] == pokemon_id:
            return [{"key": "normal", "label": "Normal"}] + [{"key": k, "label": f["label"]} for k, f in data["forms"].items()]
    return []


def _has_google(user_id):
    from pokebot.web_auth import has_google
    try:
        return has_google(user_id)
    except Exception:
        return False


def _google_only(user_id):
    from pokebot.web_auth import is_google_only
    return is_google_only(user_id)


@need_user
async def me(request, user_id):
    from pokebot.titles import badge as title_badge, check as check_titles, grant_beta, owned as titles_owned, shown
    try:
        grant_beta(user_id)                                # registered before point zero: Beta Tester
    except Exception:
        pass
    new_titles = check_titles(user_id)                     # titles whose task is done now
    try:
        from pokebot.missions import prepare
        prepare(user_id)                                   # today's missions get ready in the background
    except Exception:
        pass
    from pokebot.ranked import get_rating, tier_of
    with db() as conn:
        trainer = conn.execute("SELECT name, coins, pvp_wins, pvp_losses FROM trainers WHERE user_id = ?",
                               (user_id,)).fetchone()
        if not trainer:
            return web.json_response({"registered": False, "lang": get_pref(user_id)[0] or "es",
                                      "suggested_name": (session_name(request) or "")[:20]})
        party = conn.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = ? AND slot IS NOT NULL", (user_id,)).fetchone()[0]
        box = conn.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = ? AND box_slot IS NOT NULL", (user_id,)).fetchone()[0]
        from pokebot.dex_registry import caught_species
        species = caught_species(conn, user_id)
    rank = get_rating(user_id)
    won_all = badges_of(user_id)
    badges = won_all & set(gym_keys())                  # this season's region's
    lang = get_pref(user_id)[0] or "es"
    from pokebot.breeding import incubator_status
    from pokebot.autorelease import get as autorelease_settings
    return web.json_response({
        "registered": True, "name": trainer["name"], "coins": trainer["coins"], "lang": lang,
        "pvp": {"wins": trainer["pvp_wins"] or 0, "losses": trainer["pvp_losses"] or 0},
        "rank": {"rating": rank["rating"], "tier": tier_of(rank["rating"]), "wins": rank["wins"], "losses": rank["losses"],
                 "draws": rank["draws"], "peak": rank["peak"]},
        "counts": {"party": party, "box": box, "species": species},
        "badges": len(badges), "badges_total": len(gym_keys()), "wild_ceiling": wild_ceiling(len(badges), elite_done(won_all)),
        "champion": elite_done(won_all),
        "auras": sorted(k.split(":", 1)[1] for k in owned_cosmetics(user_id) if k.startswith("aura:")),
        "titles": [shown(k) for k in titles_owned(user_id)], "title": title_badge(user_id),
        "guild_tag": __import__("pokebot.guilds", fromlist=["tag_of"]).tag_of(user_id),
        "new_titles": [shown(k) for k in new_titles],
        "google_linked": _has_google(user_id), "google_only": _google_only(user_id),
        "rename_at": actions.rename_ready_at(user_id) or None,
        "window_hours": window_hours(),
        "donate_url": DONATE_URL or None,
        "reset_at": point_zero_pending(),
        "daily_next": actions.daily_status(user_id), "daily_streak": actions.daily_streak_status(user_id), "vote": actions.vote_status(user_id), "busy": actions.busy(user_id),
        "needs_starter": party + box == 0, "exp_share": exp_share_enabled(user_id),
        "lang_manual": bool(get_pref(user_id)[1]), "sprites": "gen5",              # everyone sees Showdown's Gen 5 sprites
        "avatar": user_setting(user_id, "avatar"),
        "music": user_setting(user_id, "music") != "off", "music_gen": user_setting(user_id, "music_gen") or "auto",
        "alerts": alert_prefs(user_id), "alerts_push": alert_prefs(user_id, "push"),     # each platform its own
        "quintetos": QT.balance(user_id), "quinteto_costs": QT.costs(),
        "dev": user_id in DEV_IDS,
        "played": playtime.played(user_id),
        "last_route": user_setting(user_id, "last_route"),   # Explore opens on the route used last
        "shiny_odds": shiny_odds_of(user_id),              # 1 in X (shiny.py: Champion / beta tester), shown on Explore
        "hunt": await hunt_json(user_id),                  # the hunted species (hunt.py), shown on Explore
        "incubator": incubator_status(user_id, lang),   # the eggs' progress, shown on Explore and in battles
        "autorelease": autorelease_settings(user_id),       # the Box's auto-release of new catches
        "site": site_url(),                          # the download page (the Home banner links there)
        "tickets": __import__("pokebot.tickets", fromlist=["is_open"]).is_open(),   # Home's "Contact the team" (tickets.py)
        "verify": __import__("pokebot.verify", fromlist=["status_json"]).status_json(user_id),  # Home's "Verify on Discord"
    })


@need_user
async def party(request, user_id):
    with db() as conn:
        rows = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6 ORDER BY slot",
                            (user_id,)).fetchall()
    out = []
    for row in rows:
        poke = await pokemon_from_row(row)
        if poke:
            j = pokemon_json(await as_shown(apply_battle_level(poke, row)), row)
            if not poke.get("skin"):
                j["sprite"] = sprite_url(await shown_sprite(poke)) or j["sprite"]     # a Mega Stone holder as its Mega
            out.append(j)
    return web.json_response({"party": out})


async def _box_sprites(user_id, rows):
    """{id: picture} for the Box cells the plain dex picture would get wrong: another form, a fusion, or a Mega Stone /
    Primal orb held (shown_sprite). Only those rows are built."""
    from pokebot.gamedata import MEGA_BY_MOVE, MEGA_STONES, PRIMAL_ORBS
    from pokebot.api import normalize_name
    stones = set(MEGA_STONES) | set(PRIMAL_ORBS)
    rows = [dict(r) for r in rows]
    def by_move(r):                                      # Rayquaza knowing Dragon Ascent: shown as its Mega
        need = MEGA_BY_MOVE.get(normalize_name(r.get("pokemon_name") or ""))
        return bool(need) and need[1] in str(r.get("moves") or "")
    ids = [r["id"] for r in rows if (r.get("form") or "") not in ("", "normal")
           or normalize_name(r.get("held_item") or "") in stones or by_move(r)]
    if not ids:
        return {}
    with db() as conn:
        full = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND id IN ({','.join('?' * len(ids))})",
                            (user_id, *ids)).fetchall()
    out = {}
    for row in full:
        try:
            poke = await pokemon_from_row(row)
            url = await shown_sprite(poke) if poke and not poke.get("skin") else None
            num = re.search(r"/(\d+)\.(?:gif|png)$", url or "")
            # the Box's other cells are the still dex pictures: the same kind for this form (its PokeAPI number)
            pic = dex_sprite(int(num.group(1)), bool(row["shiny"])) if num else sprite_url(url) if url else None
        except Exception:
            pic = None
        if pic:
            out[row["id"]] = pic
    return out


@need_user
async def box(request, user_id):
    flt = parse_box_args(request.query.get("q", ""))
    page = max(1, int(request.query.get("page", "1") or 1)) if str(request.query.get("page", "1")).isdigit() else 1
    per = str(request.query.get("per", ""))
    per = min(BOX_PAGE_MAX, max(BOX_PAGE_MIN, int(per))) if per.isdigit() else BOX_PAGE     # whole rows on the screen
    with db() as conn:
        rows = conn.execute("SELECT id, box_slot, pokemon_id, pokemon_name, nickname, level, nature, shiny, ability, "
                            "is_hidden_ability, gender, ivs, evs, held_item, favorite, no_breed, form, moves FROM pokedex WHERE user_id = ? AND box_slot IS NOT NULL "
                            "ORDER BY box_slot", (user_id,)).fetchall()
        from pokebot.teams import team_ids
        in_team = team_ids(conn, user_id)
    total = len(rows)
    rows = await attach_needed(rows, flt)
    if flt.active:
        rows = [r for r in rows if matches(r, flt)]
    rows = sort_rows(rows, flt)
    pages = max(1, -(-len(rows) // per))
    page = min(page, pages)
    chunk = rows[(page - 1) * per: page * per]
    special = await _box_sprites(user_id, chunk)
    return web.json_response({
        "total": total, "matching": len(rows), "page": page, "pages": pages,
        "items": [{"id": r["id"], "box_slot": r["box_slot"], "dex": r["pokemon_id"],
                   "name": r["nickname"] or species_label(r["pokemon_name"]), "level": r["level"], "shiny": bool(r["shiny"]),
                   "gender": r["gender"], "sprite": special.get(r["id"]) or dex_sprite(r["pokemon_id"], bool(r["shiny"])),
                   "fav": bool(r["favorite"]), "gift": bool(r["no_breed"]), "team": r["id"] in in_team, "item": item_name(r["held_item"]) if r["held_item"] else None,
                   "item_icon": item_icon_src(item_icon_url(r["held_item"]))} for r in chunk],
        # the Box's select mode: every match, for "select all" (favorites and saved-team ones can't be released)
        **({"all": [{"id": r["id"], "fav": bool(r["favorite"]), "gift": bool(r["no_breed"]), "team": r["id"] in in_team, "rare": bool(r["shiny"]) or r["pokemon_id"] in ALL_LEGENDARY_MYTHICAL_SET}
                    for r in rows]} if request.query.get("select") else {}),
    })


async def egg_groups_json(poke):
    """{"en": "Monster · Dragon", "es": "Monstruo · Dragón"} for the summary, or None when they can't be told."""
    from pokebot.route_data import EGG_GROUP_NAMES, egg_route_label
    from pokebot.views.wild_battle import species_egg_groups
    groups = [g for g in await species_egg_groups(poke) if g in EGG_GROUP_NAMES]
    return {lang: egg_route_label(groups, lang) for lang in ("en", "es")} if groups else None


@need_user
async def pokemon(request, user_id):
    try:
        mon_id = int(request.match_info["id"])
    except ValueError:
        return web.json_response({"error": "not found"}, status=404)
    with db() as conn:
        row = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND id = ?", (user_id, mon_id)).fetchone()
    poke = await pokemon_from_row(row) if row else None
    if not poke:
        return web.json_response({"error": "not found"}, status=404)
    data = pokemon_json(await as_shown(apply_battle_level(poke, row)), row)
    mega = None if poke.get("skin") else await as_mega(apply_battle_level(poke, row))
    if mega:                                         # a Mega Stone holder shows its Mega; "normal" has the plain form
        normal = {k: data[k] for k in ("name", "species", "sprite", "types", "ability", "hidden_ability", "stats", "tera_type")}
        data = {**data, **{k: v for k, v in pokemon_json(mega, row).items() if k in normal}, "normal": normal}
    data["egg_groups"] = await egg_groups_json(poke)
    data["tera_choice"] = await tera_choice(row, poke)
    from pokebot import item_fit                     # the equip picker hides items that do nothing on it
    data["fit"] = {"names": item_fit.names_of(poke, dict(row)), "evolves": bool(poke.get("not_fully_evolved"))}
    if poke.get("skin"):                             # a skin never Mega Evolves: its stone does nothing on it
        from pokebot.gamedata import MEGA_STONES
        data["fit"]["skip"] = sorted(MEGA_STONES)
    from pokebot.evolution import evolution_status
    try:
        data["evolution"] = await evolution_status(row["pokemon_id"], row["level"], row["gender"] or None)
    except Exception as e:                          # never a reason the page doesn't open
        LOGGER.warning("evolution status of %s: %s", mon_id, e)
        data["evolution"] = None
    return web.json_response(data)


@need_user
async def badges(request, user_id):
    won = badges_of(user_id)
    rematch = rematches_of(user_id)            # won badges: when the rematch is ready again (0 = now)
    lang = get_pref(user_id)[0] or "es"
    return web.json_response({"badges": [{"key": k, "leader": g["name"], "type": g["type"], "badge": g["badge"],
                                          "city": g["city"], "won": k in won, "level": gym_level(k, is_rematch(k, won)),
                                          "rematch_at": rematch.get(k), "title": title_of(k), "elite": bool(g.get("elite")),
                                          "locked": None if not locked_reason(user_id, k, won)
                                          else tr(locked_reason(user_id, k, won), lang)}
                                         for k, g in ((k, GYMS[k]) for k in open_keys())],
                              "wild_ceiling": wild_ceiling(len(won & set(gym_keys())), elite_done(won)),
                              "champion": elite_done(won),
                              # this season's region (its Pokedex rule) and the badges kept from earlier ones
                              "region": {"key": current_region(), "name": REGIONS[current_region()]["name"],
                                         "dex": list(REGIONS[current_region()]["dex"])},
                              "history": badge_history(user_id, won)})


async def sprite(request):
    url = request.query.get("u", "")
    # PokeAPI's sprites only: no way out of that folder (no "..", nor an encoded one, nor backslashes)
    if not url.startswith(SPRITE_PREFIX) or ".." in url or "%" in url or "\\" in url or "?" in url or "#" in url:
        return web.Response(status=404)
    from pokebot import media_cache
    # (kept by the browser for a month: a sprite's address never changes what it shows; ?v= bumps it when it must)
    headers = {"Cache-Control": "public, max-age=2592000, immutable", "X-Content-Type-Options": "nosniff"}
    if request.query.get("s") == "gen5":            # Showdown's Gen 5 sprites (the player's choice); PokeAPI's when missing
        animated = request.query.get("a") == "1"         # the animated one where Showdown has it (battles, party, Box)
        job = _gen5_job(url, animated)
        try:
            data = await asyncio.wait_for(asyncio.shield(job), GEN5_WAIT)
        except asyncio.TimeoutError:                 # Showdown is slow: PokeAPI's picture now, not kept by the browser;
            data = None                              # the download goes on, and the next look gets Showdown's from disk
            headers = {**headers, "Cache-Control": "no-store"}
        if data:
            return web.Response(body=data, content_type="image/gif" if data[:4] == b"GIF8" else "image/png",
                                headers=headers)
    data = await media_cache.get(url, lambda: _download(url, SPRITE_MAX_BYTES))
    if not data:
        return web.Response(status=404, headers={"Cache-Control": "no-store"})
    ctype = "image/gif" if url.endswith(".gif") else "image/png"
    return web.Response(body=data, content_type=ctype, headers=headers)


def lang_of(user_id):
    return get_pref(user_id)[0] or "es"


def item_json(slug, lang, owned=0):
    from pokebot.battle_items import HELD_ITEMS
    from pokebot.loot import PRIZE_RARITY, RARITY, RARITY_NAMES
    meta = ITEMS[slug]
    tier = RARITY.get(slug) or PRIZE_RARITY.get(slug)
    return {"slug": slug, "name": meta["name"], "category": meta["category"], "desc": tr(meta.get("desc", ""), lang),
            "owned": owned, "holdable": slug in HELD_ITEMS, "kind": meta.get("kind"), "icon": item_icon_src(item_icon_url(slug)),
            "rarity": tier, "rarity_name": tr(RARITY_NAMES[tier], lang) if tier else None,
            "sellable": tier is not None and meta["category"] != "currency" and not _quick_price(slug),
            "amount": meta.get("amount"),
            "quick_price": _quick_price(slug),
            **_fit_json(slug)}


def _quick_price(slug):
    from pokebot.market import QUICK_SELL
    return QUICK_SELL.get(slug)


def _fit_json(slug):
    """Which Pokemon a held item is for (item_fit): "only" species names, "evolving" for Eviolite; nothing for anyone."""
    from pokebot import item_fit
    out = {}
    if item_fit.only(slug):
        out["only"] = item_fit.only(slug)
    if slug in item_fit.EVOLVING_ONLY:
        out["evolving"] = True
    return out


# ---------------------------------------------------------------------------------------------- the market
def _trainer_names(ids):
    if not ids:
        return {}
    with db() as conn:
        rows = conn.execute(f"SELECT user_id, name FROM trainers WHERE user_id IN ({','.join('?' * len(ids))})",
                            list(ids)).fetchall()
    return {r["user_id"]: r["name"] for r in rows}


def _listing_json(row, lang, names):
    return {**item_json(row["item_slug"], lang), "id": row["id"], "quantity": row["quantity"], "price": row["price"],
            "seller": names.get(row["seller_id"], "?"), "expires_at": row["expires_at"]}


@need_user
async def market_view(request, user_id):
    from pokebot import market
    from pokebot.loot import RARITIES, RARITY_NAMES
    lang = lang_of(user_id)
    market.expire()
    rarity = request.query.get("rarity") or None
    found = market.listings(search=request.query.get("q"), rarity=rarity if rarity in RARITIES else None,
                            exclude_seller=user_id)
    mine = market.listings(seller_id=user_id)
    names = _trainer_names({r["seller_id"] for r in found})
    with db() as conn:
        row = conn.execute("SELECT coins FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    return web.json_response({
        "coins": row["coins"] if row else 0, "pool": market.pool(), "tax": market.TAX, "hours": market.LISTING_HOURS,
        "rarities": [{"key": t, "label": tr(RARITY_NAMES[t], lang)} for t in RARITIES],
        "listings": [_listing_json(r, lang, names) for r in found[:200]],
        "mine": [_listing_json(r, lang, {}) for r in mine],
        "last_prices": market.last_prices(),
        "pokemon": await _mon_listings(await _filter_mon_listings(market.pokemon_listings(exclude_seller=user_id),
                                                                  request.query.get("mq", "")), names),
        "my_pokemon": await _mon_listings(market.pokemon_listings(seller_id=user_id), {}),
        **_requests_json(user_id, lang),
    })


# ---------------------------------------------------------------------------------------------- market requests
def _request_json(r, lang, names, owned, mine_rows):
    """One request for the page: the item (with how many the viewer has) or the species and the traits asked for
    (with how many of the viewer's Pokemon fit)."""
    from pokebot import market_requests as MR
    out = {"id": r["id"], "kind": r["kind"], "reward": r["reward"], "quantity": r["quantity"], "filled": r["filled"],
           "requester": names.get(r["user_id"], "?"), "expires_at": r["expires_at"]}
    if r["kind"] == "item":
        return {**out, "item": item_json(r["item_slug"], lang, owned.get(r["item_slug"], 0))}
    return {**out, "pokemon_id": r["pokemon_id"], "name": species_label(r["pokemon_name"]),
            "sprite": dex_sprite(r["pokemon_id"]), "wants": r["wants"],
            "fits": sum(1 for m in mine_rows if MR.mon_matches(m, r))}


def _requests_json(user_id, lang):
    from pokebot import market, market_requests as MR
    MR.expire()
    others, mine = MR.requests(exclude_user=user_id), MR.requests(user_id=user_id)
    names = _trainer_names({r["user_id"] for r in others})
    with db() as conn:
        owned = {r["item_slug"]: r["quantity"] for r in conn.execute(
            "SELECT item_slug, quantity FROM items WHERE user_id = ?", (user_id,))}
        mine_rows = conn.execute("SELECT * FROM pokedex WHERE user_id = ?", (user_id,)).fetchall() \
            if any(r["kind"] == "pokemon" for r in others) else []
    return {
        "requests": [_request_json(r, lang, names, owned, mine_rows) for r in others[:200]],
        "my_requests": [_request_json(r, lang, {}, {}, []) for r in mine],
        "request_hours": MR.REQUEST_HOURS, "request_max": MR.MAX_OPEN,
        # every item a request can ask for (the market's sellable ones), for the new-request picker
        "request_items": sorted(({"slug": s, "name": ITEMS[s]["name"]} for s in ITEMS if market.sellable(s)),
                                key=lambda i: i["name"]),
    }


@need_user
async def market_species(request, user_id):
    """GET /api/market/species?q=: the species a Pokemon request would ask for, with its abilities (any species, seen
    or not: a request is how you look for one)."""
    from pokebot.api import get_pokemon_base
    query = (request.query.get("q") or "").strip()[:40]
    base = await get_pokemon_base(query) if query else None
    if not base or int(base.get("id") or 0) >= 90000:
        return web.json_response({"found": False})
    return web.json_response({"found": True, "id": base["id"], "name": species_label(base["name"]),
                              "types": base.get("types") or [], "sprite": dex_sprite(base["id"]),
                              "abilities": list(base.get("std_abilities") or []),
                              "hidden_abilities": list(base.get("hidden_abilities") or [])})


@need_user
async def market_fit(request, user_id):
    """GET /api/market/fit?request=: the viewer's Pokemon that fit a Pokemon request (each with why it can't go)."""
    from pokebot import market, market_requests as MR
    from pokebot.builder import pokemon_from_row
    lang = lang_of(user_id)
    try:
        found = MR.candidates(user_id, int(request.query.get("request") or -1))
    except (ValueError, market.MarketError) as e:
        msg = str(e) if isinstance(e, market.MarketError) else "Bad request."
        return web.json_response({"messages": [tr(msg, lang)]}, status=400)
    out = []
    for row, blocked in found[:40]:
        poke = await pokemon_from_row(row)
        if poke:
            out.append({**pokemon_json(poke, row), "mon_id": row["id"], "in_party": row["slot"] is not None,
                        "blocked": tr(blocked, lang) if blocked else None})
    return web.json_response({"mons": out})


async def _filter_mon_listings(listings, text):
    """The box's filters on the market's Pokemon (`!box` syntax: names, shiny, egg:field, 6iv, nature:, sort:iv...),
    except favorites and held items, which listed Pokemon don't have. Newest first unless a sort is asked for."""
    flt = parse_box_args(text)
    for f in (flt, *flt.nots):
        f.favorite, f.held, f.item = False, None, None
    flt.nots = [n for n in flt.nots if n.active]
    if not (flt.active or flt.sort):
        return listings
    rows = [{**l["data"], "box_slot": 0, "_listing": l} for l in listings]
    rows = await attach_needed(rows, flt)
    if flt.active:
        rows = [r for r in rows if matches(r, flt)]
    if flt.sort and flt.sort not in ("recent", "slot", "item"):
        rows = sort_rows(rows, flt)
    elif flt.sort == "recent" and flt.descending is False:
        rows.reverse()
    return [r["_listing"] for r in rows]


async def _mon_listings(rows, names):
    """Listed Pokemon with everything a buyer may want to know (moves, IVs, EVs, nature, ability...)."""
    from pokebot.builder import pokemon_from_row
    ids = {r["seller_id"] for r in rows} - set(names)
    names = {**names, **_trainer_names(ids)}
    out = []
    for r in rows[:60]:
        row = {**r["data"], "id": r["id"], "user_id": None, "slot": None, "box_slot": None, "held_item": None}
        poke = await pokemon_from_row(row)
        if not poke:
            continue
        out.append({**pokemon_json(poke, row), "listing": r["id"], "price": r["price"],
                    "seller": names.get(r["seller_id"], "?"), "expires_at": r["expires_at"]})
    return out


def _int_field(body, key, low=1, high=None):
    try:
        value = int(body.get(key))
    except (TypeError, ValueError):
        return None
    return value if value >= low and (high is None or value <= high) else None


@need_user
async def market_act(request, user_id):
    """POST /api/market/{sell,buy,cancel} for items, {sell,buy,cancel}_pokemon for Pokemon, and the requests:
    request_item / request_pokemon / cancel_request / fill_item / fill_pokemon (market_requests.py)."""
    from pokebot import market, market_requests as MR
    lang = lang_of(user_id)
    body = await _body(request)
    what = request.match_info["what"]
    try:
        if what == "sell":
            slug, qty, price = str(body.get("item") or ""), _int_field(body, "qty"), _int_field(body, "price")
            if qty is None or price is None:
                raise market.MarketError("Write a quantity and a price.")
            market.create_listing(user_id, slug, qty, price)
            text = f"Listed {qty}x {item_name(slug)} at {price:,} coins each for {market.LISTING_HOURS} hours."
        elif what == "quick":
            slug, qty = str(body.get("item") or ""), _int_field(body, "qty")
            coins = market.quick_sell(user_id, slug, qty)
            text = f"Sold {qty}x {item_name(slug)} to the shop for {coins:,} coins."
        elif what == "buy":
            listing, qty = _int_field(body, "listing"), _int_field(body, "qty")
            if listing is None or qty is None:
                raise market.MarketError("Write a quantity.")
            sale = market.buy(user_id, listing, qty)
            text = f"Bought {qty}x {item_name(sale['slug'])} for {sale['total']:,} coins."
            asyncio.get_running_loop().create_task(_tell_seller(sale, user_id))
        elif what == "cancel":
            listing = _int_field(body, "listing")
            slug, qty = market.cancel_listing(user_id, listing if listing is not None else -1)
            text = f"Listing cancelled: {qty}x {item_name(slug)} went back to your bag."
        elif what == "sell_pokemon":
            mon, price = _int_field(body, "id"), _int_field(body, "price")
            if mon is None or price is None:
                raise market.MarketError("Write a price.")
            market.list_pokemon(user_id, mon, price)
            text = (f"Your Pokemon is on the market at {price:,} coins for {market.LISTING_HOURS} hours "
                    "(its held item went back to your bag).")
        elif what == "buy_pokemon":
            listing = _int_field(body, "listing")
            sale = market.buy_pokemon(user_id, listing if listing is not None else -1)
            text = f"Bought {species_label(sale['name'])} for {sale['total']:,} coins: it's in your box."
            asyncio.get_running_loop().create_task(_tell_seller(
                {"quantity": 1, "slug": None, "name": species_label(sale["name"]), **sale}, user_id))
        elif what == "cancel_pokemon":
            listing = _int_field(body, "listing")
            name = market.cancel_pokemon(user_id, listing if listing is not None else -1)
            text = f"Listing cancelled: {species_label(name)} went back to your box."
        elif what == "request_item":
            slug, qty, reward = str(body.get("item") or ""), _int_field(body, "qty"), _int_field(body, "reward")
            if qty is None or reward is None:
                raise market.MarketError("Write a quantity and a reward.")
            MR.create_item_request(user_id, slug, qty, reward)
            text = (f"Request posted: {qty}x {item_name(slug)} at {reward:,} coins each for {MR.REQUEST_HOURS // 24} days "
                    f"({qty * reward:,} coins held until it's filled).")
        elif what == "request_pokemon":
            from pokebot.api import get_pokemon_base
            reward, query = _int_field(body, "reward"), str(body.get("species") or "").strip()[:40]
            if reward is None:
                raise market.MarketError("Write a reward.")
            base = await get_pokemon_base(query) if query else None
            if not base:
                raise market.MarketError("That Pokemon doesn't exist.")
            wants = body.get("wants") if isinstance(body.get("wants"), dict) else {}
            MR.create_pokemon_request(user_id, base, wants, reward)
            text = (f"Request posted: {species_label(base['name'])} for {reward:,} coins for {MR.REQUEST_HOURS // 24} days "
                    "(held until it's filled).")
        elif what == "cancel_request":
            req = _int_field(body, "request")
            back = MR.cancel(user_id, req if req is not None else -1)
            text = f"Request cancelled: {back:,} coins came back to you."
        elif what == "fill_item":
            req, qty = _int_field(body, "request"), _int_field(body, "qty")
            if req is None or qty is None:
                raise market.MarketError("Write a quantity.")
            done = MR.fill_item(user_id, req, qty)
            what_ = f"{qty}x {item_name(done['slug'])}"
            text = f"You delivered {what_} and got {done['total'] - done['tax']:,} coins (after the {done['tax']:,} coin tax)."
            asyncio.get_running_loop().create_task(_tell_requester(done, what_, user_id))
        elif what == "fill_pokemon":
            req, mon = _int_field(body, "request"), _int_field(body, "id")
            if req is None or mon is None:
                raise market.MarketError("Pick a Pokemon.")
            done = MR.fill_pokemon(user_id, req, mon)
            what_ = species_label(done["name"])
            text = (f"You delivered {what_} and got {done['total'] - done['tax']:,} coins (after the {done['tax']:,} coin "
                    "tax). Its held item stayed in your bag.")
            asyncio.get_running_loop().create_task(_tell_requester(done, what_, user_id))
        else:
            return web.json_response({"messages": ["Bad request."]}, status=404)
    except market.MarketError as e:
        return web.json_response({"messages": [tr(str(e), lang)]}, status=400)
    return web.json_response({"messages": [tr(text, lang)], "ok": True})


async def _tell_seller(sale, buyer_id=None):
    """A DM to the seller: who bought what, and what they got (after the tax)."""
    try:
        from pokebot.activity_actions import trainer_name
        from pokebot.alerts import send_alert
        got = sale["total"] - sale["tax"]
        what = f"{sale['quantity']}x {item_name(sale['slug'])}" if sale.get("slug") else sale["name"]
        buyer = trainer_name(buyer_id) if buyer_id is not None else None
        text = (f"{buyer} bought {what} from you for {got:,} coins (after the {sale['tax']:,} coin tax)." if buyer
                else f"You sold {what} for {got:,} coins (after the {sale['tax']:,} coin tax).")
        await send_alert(sale["seller_id"], "Market sale", text)
    except Exception as e:
        LOGGER.warning("Market sale DM failed: %s", e)


async def _tell_requester(done, what, giver_id):
    """A message to the requester: who delivered what to their request (it's in their bag / box)."""
    try:
        from pokebot.activity_actions import trainer_name
        from pokebot.alerts import send_alert
        await send_alert(done["requester_id"], "Market request",
                         f"{trainer_name(giver_id)} delivered {what} for your market request.")
    except Exception as e:
        LOGGER.warning("Market request DM failed: %s", e)


@need_user
async def missions_view(request, user_id):
    """The Missions tab: today's three dailies, this week's missions, the lottery (pool, my ticket, next draw, last
    winner)."""
    from pokebot import market, missions as MS
    from pokebot.api import get_pokemon_base
    lang = lang_of(user_id)
    daily, weekly = await MS.ensure(user_id)
    week = MS.week_key()
    off = MS.boost_off(user_id)

    async def row_json(r):
        info = json.loads(r["params"])
        sprite = None
        if r["kind"] in ("catch_line", "catch_legend"):
            base = await get_pokemon_base(info.get("dex") or info.get("base"))
            sprite = sprite_url((base or {}).get("front"))
        ball = MS.DAILY_BALLS.get(r["slot"]) if r["period"].startswith("d:") else None
        return {"text": tr(MS.mission_text(r), lang), "progress": min(r["progress"], r["goal"]), "goal": r["goal"],
                "reward": {"ball": tr(item_name(ball[0]), lang), "count": ball[1], "icon": item_icon_src(item_icon_url(ball[0]))} if ball else None,
                "done": bool(r["done"]), "kind": r["kind"], "sprite": sprite, "types": info.get("types") or [],
                "tier": info.get("tier"),
                "line": info.get("dex") if r["kind"] == "catch_line" else None,          # the boost switch (missions.set_boost)
                "boost": info.get("dex") not in off}
    last = MS.last_draw()
    winner = None
    if last and last.get("winner_id"):
        winner = _trainer_names({last["winner_id"]}).get(last["winner_id"], "?")
    return web.json_response({
        "daily": [await row_json(r) for r in daily], "weekly": [await row_json(r) for r in weekly],
        "daily_reward": {"coins": MS.DAILY_COINS},
        "streak": dict(zip(("days", "today"), MS.streak(user_id)), cycle=MS.STREAK_CYCLE, rewards=sorted(MS.STREAK_REWARDS)),
        "ticket": MS.has_ticket(user_id, week), "tickets": len(MS.tickets(week)), "pool": market.pool(),
        "draw_at": MS.next_draw(), "day_ends": MS.next_day(),
        "last": {"winner": winner, "amount": last["amount"], "tickets": last["tickets"], "at": last["drawn_at"],
                 "me": last.get("winner_id") == user_id} if last else None,
    })


@need_user
async def mission_boost(request, user_id):
    """POST /api/missions/boost {"line": first stage's dex, "on": bool}: switches that mission line's encounter boost
    (missions.set_boost)."""
    from pokebot import missions as MS
    body = await _body(request)
    try:
        off = MS.set_boost(user_id, int(body.get("line")), bool(body.get("on")))
    except (TypeError, ValueError):
        off = None
    if off is None:
        return web.json_response({"ok": False, "messages": [tr("That doesn't look right. Check the values and try again.", lang_of(user_id))]}, status=400)
    return web.json_response({"ok": True, "off": sorted(off)})


@need_user
async def raid_view(request, user_id):
    """The Raid panel: this window's raid (the final boss shown, the floors revealed as the group reaches them), the
    player's group, the invitations they got, and when the next raid opens."""
    from pokebot import raids as RD
    from pokebot.api import get_pokemon_base
    from pokebot.guild_weekly import BOSS_TURNS as GW_TURNS
    lang = lang_of(user_id)
    RD.cleanup()
    raid = await RD.current_raid()
    RD.queue_seen(user_id)
    try:
        await RD.match_queue()                            # the global queue forms its groups as players look
    except RD.RaidError:
        pass
    g = RD.group_of(user_id)
    if g and getattr(g, "_saved", None) is None:          # a group the queue just formed: kept for a restart
        RD.save_group(g)
    if g and (g.test or RD.is_guild(g)):                  # a test raid / the guild boss: its own floor
        raid = g.raid

    async def mon(dex):
        base = await get_pokemon_base(dex) or {}
        return {"name": species_label(base.get("species") or base.get("name") or str(dex)),
                "sprite": sprite_url(base.get("front"))}
    reached = (g.floor if g and g.state != "lobby" else -1)
    floors = []
    for i, f in enumerate(raid["floors"]):
        shown = i == len(raid["floors"]) - 1 or i <= reached
        floors.append({"tier": f["tier"], "tier_label": tr(RD.TIER_LABELS[f["tier"]], lang), "level": f["level"],
                       "tera": f["tera"] if shown else None, **(await mon(f["dex"]) if shown else {"name": "?", "sprite": None})})
    group = g.json(user_id) if g else None
    if group:
        group["drops"] = [tr(line, lang) for line in group["drops"]]
    if group:                                            # who brings what
        with db() as conn:
            for m in group["members"]:
                mid = g.picks.get(int(m["id"]))
                row = conn.execute("SELECT pokemon_id, pokemon_name, nickname, level, shiny FROM pokedex WHERE user_id = ? AND id = ?",
                                   (int(m["id"]), mid)).fetchone() if mid else None
                if row:
                    base = await get_pokemon_base(row["pokemon_id"]) or {}
                    m["mon"] = {"name": row["nickname"] or species_label(row["pokemon_name"]), "level": row["level"],
                                "shiny": bool(row["shiny"]),
                                "sprite": sprite_url(base.get("front_shiny" if row["shiny"] else "front") or base.get("front"))}
    last = None                                          # the Pokemon last brought (raids.last_pick): one tap to queue with it
    if not g:
        lid = RD.last_pick(user_id)
        with db() as conn:
            row = conn.execute("SELECT pokemon_id, pokemon_name, nickname, level, shiny FROM pokedex WHERE user_id = ? AND id = ?",
                               (user_id, lid)).fetchone() if lid else None
        if row:
            base = await get_pokemon_base(row["pokemon_id"]) or {}
            last = {"id": lid, "name": row["nickname"] or species_label(row["pokemon_name"]), "level": row["level"],
                    "shiny": bool(row["shiny"]),
                    "sprite": sprite_url(base.get("front_shiny" if row["shiny"] else "front") or base.get("front"))}
    guild_card = None                                    # the guild's weekly boss, fought from here too (guild_weekly.raid_card)
    if not g:
        from pokebot import guild_weekly as GW
        wk = GW.week_of()[0]
        guild_card = GW.raid_card(user_id, base=await GW.week_base(wk)) if wk >= 0 else None
        if guild_card:
            gbase = await get_pokemon_base(guild_card["dex"]) or {}
            guild_card.update(name=species_label(gbase.get("species") or gbase.get("name") or str(guild_card["dex"])),
                              sprite=sprite_url(gbase.get("front")), types=gbase.get("types") or [])
    if group and g.state == "cleared":
        group["floor_mon"] = await mon(g.floor_info["dex"])
    if group and RD.is_guild(g):                         # the guild boss: who can be invited, the attempt's result
        from pokebot import guild_weekly as GW
        from pokebot.guilds import member_ids
        group["guild_boss"] = {"result": getattr(g, "result", None), "turns": GW.BOSS_TURNS}
        if g.state == "lobby":
            with db() as conn:
                GW.tables(conn)
                mates = [uid for uid in member_ids(g.guild) if uid not in g.members]
                names = {r["user_id"]: r["name"] for r in conn.execute(
                    f"SELECT user_id, name FROM trainers WHERE user_id IN ({','.join('?' * len(mates)) or 'NULL'})", mates)}
                group["mates"] = [{"id": str(uid), "name": names.get(uid, "?"),
                                   "free": not GW.tried_today(conn, uid)} for uid in mates]
    if group and g.combat and g.state in ("floor", "cleared", "failed"):     # the floor's battle, everyone in it
        async with g.lock:
            if g.tick():
                RD.save_group(g)                         # a turn played (the timer ran out): kept for a restart
        since = request.query.get("since")
        group["battle"] = g.combat.state_json(user_id, lang, int(since) if since and since.lstrip("-").isdigit() else None)
        group["state"] = g.state
    return web.json_response({
        "stars": raid["stars"], "floors": floors, "ends": RD.window_end(raid["window"]),
        "open": RD.is_open(), "closes": RD.closes_at(), "opens": RD.opens_at(),
        "done": RD.ran_this_window(user_id, raid["window"]) and not g, "group": group,
        "invites": [{"id": i.id, "leader": i.names.get(i.leader, "?")} for i in RD.invites_for(user_id)],
        "guild_boss": bool(g and RD.is_guild(g)),
        "last": last,
        "guild": guild_card,
        "rules": {"turns": GW_TURNS if g and RD.is_guild(g) else RD.TURNS_PER_FLOOR, "cheers": RD.CHEERS, "tera": RD.TERA_CHARGES, "size": RD.GROUP_SIZE},
        "queue": {"count": RD.queue_count(), "me": user_id in RD.QUEUE,
                  "since": RD.QUEUE[user_id]["since"] if user_id in RD.QUEUE else None, "wait": RD.QUEUE_WAIT},
    })


@need_user
async def raid_act(request, user_id):
    """POST /api/raid/{create,invite,search,queue,unqueue,join,leave,pick,start,fight,move,cheer,throw,next}."""
    from pokebot import raids as RD
    from pokebot.activity_versus import LOBBY, find
    from pokebot.activity_actions import trainer_name
    lang = lang_of(user_id)
    body = await _body(request)
    what = request.match_info["what"]
    name = trainer_name(user_id)
    try:
        if what == "guild":                                    # the guild's weekly boss (guild_weekly.py)
            RD.queue_leave(user_id)
            await RD.create_guild_boss(user_id, name)
            text = "Guild boss group created! Invite guild mates or start alone (empty seats get bots)."
        elif what == "create":
            RD.queue_leave(user_id)
            await RD.create(user_id, name)
            text = "Raid group created! Invite your friends, pick your Pokemon and start (empty seats get bots)."
        elif what == "search":                                 # who to invite: online first, then by name
            online = [{"id": str(uid), "name": e["name"]} for uid, e in LOBBY.items() if uid != user_id]
            found = find(user_id, body.get("q") or "") if body.get("q") else []
            return web.json_response({"online": online[:20], "found": found})
        elif what == "invite":
            target = _int_field(body, "id")
            if target is None:
                raise RD.RaidError("Pick someone to invite.")
            RD.invite(user_id, target)
            from pokebot.alerts import _spawn, send_alert
            _spawn(send_alert(target, f"{name} invited you to a raid!",
                              "Open Quintetmon (Raid tab) to join their group."))
            text = f"Invitation sent to {trainer_name(target)}."
        elif what == "queue":
            RD.queue_join(user_id, name, _int_field(body, "id") or -1)
            text = "Looking for a raid group..."
        elif what == "unqueue":
            RD.queue_leave(user_id)
            text = "You left the queue."
        elif what == "join":
            RD.queue_leave(user_id)
            RD.join(user_id, name, _int_field(body, "group") or -1)
            text = "You joined the raid group! Pick your Pokemon."
        elif what == "leave":
            RD.leave(user_id)
            text = "You left the raid group."
        elif what == "pick":
            RD.pick(user_id, _int_field(body, "id") or -1)
            text = "Pokemon ready for the raid."
        elif what == "start":
            RD.start(user_id)
            text = "The raid begins! Fight the first floor."
        elif what == "fight":                                  # opens the floor's battle for the whole group
            g = RD.group_of(user_id)
            if not g:
                raise RD.RaidError("You're not in a raid group.")
            async with g.lock:
                if g.state == "ready":
                    await g.open_floor()
            return web.json_response({"messages": []})
        elif what in ("move", "cheer"):
            g = RD.group_of(user_id)
            if not g or g.state != "floor" or not g.combat:
                raise RD.RaidError("There's no battle right now.")
            async with g.lock:
                if what == "cheer":
                    g.combat.choose(user_id, cheer=str(body.get("kind") or ""))
                else:
                    g.combat.choose(user_id, str(body.get("move") or ""), body.get("target"), bool(body.get("tera")),
                                    mega=bool(body.get("mega")), z=bool(body.get("z")))
                g.tick()
            return web.json_response({"messages": []})
        elif what == "throw":
            caught, mon_name = await RD.throw(user_id)
            text = f"Gotcha! {mon_name} was caught!" if caught else f"Oh no! {mon_name} broke free from the raid ball."
            g = RD.group_of(user_id)
            new_id = g.last_caught.pop(user_id, None) if caught and g else None
            if new_id:                                 # a box of what was caught (IVs at 31, ability, nature...)
                snap = await chat_mon(user_id, new_id)
                return web.json_response({"messages": [tr(text, lang)], "pokemon_id": new_id, "mon": snap})
        elif what == "next":
            g = RD.advance(user_id)
            text = "Raid complete! Well done." if g.state == "done" else "On to the next floor!"
        else:
            return web.json_response({"messages": ["Bad request."]}, status=404)
    except RD.RaidError as e:
        return web.json_response({"messages": [tr(str(e), lang)]}, status=400)
    finally:
        _save_raids(RD, user_id, what)
    return web.json_response({"messages": [tr(text, lang)]})


def _save_raids(RD, user_id, what):
    """After a raid action: the player's group is stored (raids.save_group, so a restart doesn't end it) and stored
    groups that are gone are dropped."""
    if what == "search":
        return
    try:
        RD.sync([RD.group_of(user_id)])
    except Exception:                                    # noqa: BLE001 (a raid goes on even if it can't be saved)
        LOGGER.exception("raid save failed")


TRAINING_GROUPS = {}                                     # (no training items left: the Tera Shards are gone)
FIELD_ITEMS = {"damp-rock", "heat-rock", "icy-rock", "smooth-rock", "light-clay", "terrain-extender", "room-service"}
LEGEND_ITEMS = {"adamant-orb", "lustrous-orb", "griseous-orb", "adamant-crystal", "lustrous-globe", "griseous-core",
                "rusted-sword", "rusted-shield", "wellspring-mask", "hearthflame-mask", "cornerstone-mask", "red-orb", "blue-orb"}


def bag_group(slug, meta):
    """The Bag's second row of filters inside a category: training items by what they change, held items by use."""
    from pokebot.battle_items import TERRAIN_SEEDS, TYPE_BOOST_ITEMS
    if meta["category"] == "training":
        return TRAINING_GROUPS.get(meta.get("kind"), "other")
    if meta["category"] != "held":
        return None
    if slug.endswith("-plate") or slug in TYPE_BOOST_ITEMS or slug.endswith("-gem"):
        return "type"
    if slug in FIELD_ITEMS or slug in TERRAIN_SEEDS:
        return "field"
    if slug in LEGEND_ITEMS:
        return "legend"
    return "battle"


@need_user
async def bag(request, user_id):
    from pokebot.loot import RARITIES
    lang = lang_of(user_id)
    inv = get_inventory(user_id)
    items = [item_json(slug, lang, qty) for slug, qty in inv.items() if slug in ITEMS and qty > 0]
    for i in items:                                      # the bag shows the berries apart from the other held items
        i["group"] = bag_group(i["slug"], ITEMS[i["slug"]])
        if i["category"] == "held" and i["slug"].endswith("-berry"):
            i["category"], i["group"] = "berry", None
    cats = {}
    for k, label in ITEM_CATEGORIES.items():
        cats[k] = label
        if k == "held":
            cats["berry"] = "Berries"
    order = {k: i for i, k in enumerate(cats)}
    rank = {r: n for n, r in enumerate(RARITIES)}             # rarest first, then by name
    items.sort(key=lambda i: (order.get(i["category"], 99), -rank.get(i["rarity"], -1), i["name"]))
    return web.json_response({"items": items, "categories": [{"key": k, "label": tr(label, lang)} for k, label in cats.items()]})


@need_user
async def action(request, user_id):
    try:
        body = await request.json()
    except Exception:
        body = None
    if not isinstance(body, dict):
        return web.json_response({"messages": ["Bad request."]}, status=400)
    lang = lang_of(user_id)
    kind = body.get("action")
    if kind == "daily":
        status, messages = await actions.claim_daily_reward(user_id, lang)
        spins = actions.take_daily_spin(user_id)
        if spins:                                        # the Activity plays it on its roulette
            from pokebot.cmds.daily import daily_reel
            from pokebot.cmds.vote import ROULETTE
            return web.json_response({"messages": messages, "roulette": [item_json(x, lang) for x in spins],
                                      "reel": [item_json(x, lang) for x in daily_reel()],
                                      "pack_reel": [item_json(x, lang) for x, _ in ROULETTE]}, status=status)
    elif kind == "vote":
        status, messages = await actions.claim_vote_reward(user_id, lang)
        spins = actions.take_vote_spins(user_id)
        if spins:                                        # the Activity plays them on its roulette
            from pokebot.cmds.vote import ROULETTE
            reel = [item_json(x, lang) for x, _ in ROULETTE]
            return web.json_response({"messages": messages, "roulette": [item_json(x, lang) for x in spins], "reel": reel},
                                     status=status)
    elif kind == "register":
        status, messages = await actions.register(user_id, session_name(request), lang, body.get("name"))
    elif kind == "rename":
        status, messages = actions.rename(user_id, body.get("name"), lang)
    elif kind == "release":
        status, messages = await actions.release(user_id, body, lang)
    elif kind == "release_many":
        status, messages = actions.release_many(user_id, body, lang)
    elif kind == "alerts" and body.get("channel") == "push":    # the app's own switches (Discord DMs keep theirs)
        from pokebot.alerts import KINDS, set_pref
        which = body.get("kind")
        if which not in KINDS + ("all",):
            return web.json_response({"messages": ["Bad request."]}, status=400)
        for k in (KINDS if which == "all" else (which,)):
            set_pref(user_id, k, bool(body.get("on")), "push")
        status, messages = 200, [tr("Done!", lang)]
    elif kind == "language":
        status, messages = await actions.run_action(user_id, kind, body, "en")    # English, then in the NEW language
        messages = [tr(m, lang_of(user_id)) for m in messages]
    else:
        extra = {}
        status, messages = await actions.run_action(user_id, kind, body, lang, extra=extra)
        if extra.get("choices"):                       # e.g. the evolutions to pick from
            return web.json_response({"messages": messages, "choices": extra["choices"]}, status=status)
    return web.json_response({"messages": messages}, status=status)


# ---------------------------------------------------------------------------------------------- phase 5: versus
@need_user
async def lobby(request, user_id):
    """The Activity's ping: who else is here, an invitation waiting for this player, and whether a battle started."""
    from pokebot import activity_versus as versus
    body = await _body(request)
    await versus.expire()
    players = versus.ping(user_id, actions.trainer_name(user_id), body.get("instance"))
    if str(body.get("channel") or "").isdigit():               # the chat / call this Activity runs in
        OPEN_CHANNELS[int(body["channel"])] = time.time()
    if str(body.get("guild") or "").isdigit():                 # its server: friend suggestions (people you share one with)
        from pokebot.friends import saw_in_guild
        saw_in_guild(user_id, int(body["guild"]))
    await play.ensure_resumed(user_id)              # a battle left open comes back: the page offers to go to it
    screen = play.SCREENS.get(user_id)
    main = screen.main if screen is not None else None
    return web.json_response({
        "players": players, "invite": versus.pending_for(user_id), "in_battle": bool(screen and play.in_battle(screen)),
        "pvp": bool(screen and play.in_battle(screen) and type(main.battle).__name__ in ("PvPBattleView", "RankedBattleView")),
        "main": {"id": main.id, "version": main.version} if main is not None and not main.deleted else None,
        "busy": versus.busy(user_id),
        "chat": _chat_summary(user_id),
        "boot": BOOT, "notice": NOTICE["key"] if NOTICE["until"] > time.time() else None,
    })


def _chat_summary(user_id):
    from pokebot.chat import summary
    try:
        return summary(user_id)
    except Exception as e:                             # the chat button never breaks the ping
        LOGGER.warning("Chat summary failed: %s", e)
        return None


async def _versus(request, user_id, starter):
    body = await _body(request)
    try:
        target = int(body.get("target"))
    except (TypeError, ValueError):
        return web.json_response({"notes": ["Bad request."]}, status=400)
    from pokebot.friends import is_friend
    if not is_friend(user_id, target):                 # battles and trades with someone: from the Friends tab
        return web.json_response({"notes": [tr("Add them as a friend first (Friends tab).", lang_of(user_id))]}, status=403)
    status, data = await starter(user_id, actions.trainer_name(user_id), target, lang_of(user_id),
                                 remote=bool(body.get("remote")))
    return web.json_response(data, status=status)


@need_user
async def versus_find(request, user_id):
    """Trainers by name, to invite someone who isn't in this Activity."""
    from pokebot.activity_versus import find
    return web.json_response({"players": find(user_id, request.query.get("q", ""))})


@need_user
async def versus_challenge(request, user_id):
    from pokebot.activity_versus import challenge
    return await _versus(request, user_id, challenge)


@need_user
async def versus_trade(request, user_id):
    from pokebot.activity_versus import trade
    return await _versus(request, user_id, trade)


@need_user
async def fight_status(request, user_id):
    """The Fight tab's cooldowns: when this trainer's world boss can be fought again (None: now)."""
    from pokebot.cmds.boss import active_spawn, attempt_status, next_spawn_time
    from pokebot.bosses import BOSSES
    now = time.time()
    spawn = active_spawn(now)
    boss_next = (spawn["ends_at"] if attempt_status(spawn["id"], user_id) else None) if spawn else next_spawn_time(now)
    boss_name = BOSSES[spawn["boss_key"]]["name"] if spawn and spawn["boss_key"] in BOSSES else None
    return web.json_response({"boss": boss_next, "boss_name": boss_name, "now": now})


@need_user
async def teams_view(request, user_id):
    from pokebot import teams as T
    return web.json_response({"teams": [{**t, "members": [{**m, "id": str(m["id"]),
                                         "sprite": dex_sprite(m["pokemon_id"], m["shiny"]) if m["pokemon_id"] else None}
                                        for m in t["members"]]} for t in T.teams(user_id)], "max": T.MAX_TEAMS})


@need_user
async def teams_act(request, user_id):
    """POST /api/teams/{save,load,delete} {"name"}."""
    from pokebot import teams as T
    what, lang = request.match_info["what"], lang_of(user_id)
    body = await _body(request)
    try:
        if what == "save":
            text = tr("Team saved: {0}.", lang).format(T.save(user_id, body.get("name")))
        elif what == "load":
            came, gone, missing = T.load(user_id, str(body.get("name") or ""))
            text = tr("Team loaded.", lang) + (" " + tr("{0} of its Pokemon aren't yours anymore.", lang).format(gone) if gone else "")
            if missing:
                text += " " + tr("Items not found for it: {0}.", lang).format(", ".join(item_name(s) for s in missing))
        elif what == "delete":
            T.delete(user_id, str(body.get("name") or ""))
            text = tr("Team deleted.", lang)
        else:
            return web.json_response({"error": "unknown"}, status=404)
    except T.TeamError as e:
        return web.json_response({"messages": [tr(str(e), lang)]}, status=400)
    return web.json_response({"messages": [text]})


# ---------------------------------------------------------------------------------------------- breeding
async def _breed_species(row, lang):
    """What breeding needs to know about a species (its egg groups, its baby): None when it can never breed. Never
    raises: one species PokeAPI can't answer for leaves that Pokemon out instead of breaking the whole page."""
    from pokebot import breeding as BR
    from pokebot.api import get_egg_info, get_pokemon_base
    try:
        facts = await BR.egg_facts(row)
        if not facts or BR.NO_EGGS in facts["groups"]:
            return None
        baby, own = None, await get_pokemon_base(row["pokemon_id"])
        if facts["dex"] != BR.DITTO:
            egg_species, name = await BR.baby_form(row, facts)            # the mother's regional form passes
            base, info = await get_pokemon_base(name), await get_egg_info(egg_species)
            if base and info:
                from pokebot.evolution import evolution_label
                baby = {"species": name, "dex": base["id"], "name": tr(evolution_label(name), lang), "stats": base["stats"],
                        "gender_rate": info["gender_rate"], "hidden": bool(base.get("hidden_abilities")),
                        "hours": BR.hatch_hours(info["hatch_counter"]), "std": BR.baby_std(base),
                        "hidden_name": (base.get("hidden_abilities") or [None])[0]}
        return {"facts": facts, "baby": baby, "std": (own or {}).get("std_abilities") or []}
    except Exception as e:
        LOGGER.warning("Breeding: no data for %s (%s): %s", row["pokemon_name"], row["pokemon_id"], e)
        return None


def _breed_candidate(row, known, lang):
    """One of the trainer's Pokemon as the breeding page shows it, or None when it can never breed."""
    import json as _json
    if not known:
        return None
    from pokebot import breeding as BR
    facts, baby = known["facts"], known["baby"]
    if baby:            # with this one as the mother, the baby's ability (as breeding.start gives it; HIDDEN_CHANCE is 100%)
        hidden = bool(row["is_hidden_ability"]) and bool(baby.get("hidden_name")) and BR.HIDDEN_CHANCE >= 1
        name = baby["hidden_name"] if hidden else BR.inherit_ability(row["ability"], known.get("std") or [], baby.get("std") or [])
        baby = {**baby, "ability": name, "ability_hidden": hidden,
                "ability_options": [] if name else list(baby.get("std") or [])}   # can't be told: one of these at random
    return {"id": row["id"], "dex": row["pokemon_id"], "name": row["nickname"] or species_label(row["pokemon_name"]),
            "species": tr(species_label(facts["species"]), lang), "sprite": dex_sprite(row["pokemon_id"], bool(row["shiny"])),
            "level": row["level"], "gender": row["gender"] or "-", "nature": row["nature"], "ability": row["ability"],
            "hidden": bool(row["is_hidden_ability"]), "shiny": bool(row["shiny"]), "ivs": _json.loads(row["ivs"] or "{}"),
            "groups": facts["groups"], "fav": bool(row["favorite"]), "party": row["slot"] is not None, "baby": baby,
            "bred": "met" in row.keys() and row["met"] == "egg"}                # hatched: listed first, newest on top (brPick)


@need_user
async def breed_view(request, user_id):
    """GET /api/breed: the incubators, the Pokemon that can breed, the prices."""
    import time as _time
    from pokebot import breeding as BR
    lang = lang_of(user_id)
    with db() as conn:
        rows = conn.execute("SELECT * FROM pokedex WHERE user_id = ? ORDER BY slot IS NULL, slot, box_slot", (user_id,)).fetchall()
        coins = (conn.execute("SELECT coins FROM trainers WHERE user_id = ?", (user_id,)).fetchone() or {"coins": 0})["coins"]
    rows = [r for r in rows if not r["no_breed"]]          # the battle pass' Pokemon never breed (and not their species)
    # one lookup per species (not per Pokemon), a few at a time: a big collection on a cold cache stays quick
    gate, firsts = asyncio.Semaphore(8), {}
    for r in rows:
        if not r["fused_with"]:
            firsts.setdefault((r["pokemon_id"], r["pokemon_name"], r["form"] or ""), r)
    async def one(r):
        async with gate:
            return await _breed_species(r, lang)
    known = dict(zip(firsts, await asyncio.gather(*(one(r) for r in firsts.values()))))
    mons = [m for m in (_breed_candidate(r, None if r["fused_with"] else known.get((r["pokemon_id"], r["pokemon_name"], r["form"] or "")), lang) for r in rows) if m]
    now = int(_time.time())
    with db() as conn:                                     # what a battle won takes off now (Flame Body: twice)
        warm = BR.warm_party(conn, user_id)
        minutes, ranked_minutes = BR.battle_minutes(conn, user_id), BR.battle_minutes(conn, user_id, ranked=True)
    from pokebot.evolution import evolution_label
    eggs = [{**e, "name": tr(evolution_label(e["species"]), lang), "left": max(0, e["hatch_at"] - now),
             "sprite": dex_sprite(e["dex"])} for e in BR.eggs_of(user_id, now)]
    return web.json_response({"mons": mons, "eggs": eggs, "coins": coins, "incubators": BR.INCUBATORS,
                              "battle_minutes": minutes, "ranked_minutes": ranked_minutes, "warm": warm,
                              "costs": {"base": BR.BASE_COST, "lock": BR.LOCK_COST, "nature": BR.NATURE_COST,
                                        "gender": BR.GENDER_COST},
                              "direct": BR.DIRECT, "hidden_chance": BR.HIDDEN_CHANCE})


@need_user
async def breed_act(request, user_id):
    """POST /api/breed/start {"a", "b", "locks": {"a", "b"}, "nature", "gender"} -> the egg;
    POST /api/breed/hatch {"egg"} -> the baby."""
    from pokebot import breeding as BR
    what, lang = request.match_info["what"], lang_of(user_id)
    body = await _body(request)
    try:
        if what == "start":
            locks = body.get("locks") if isinstance(body.get("locks"), dict) else {}
            egg = await BR.breed(user_id, _int_field(body, "a"), _int_field(body, "b"),
                                 locks={k: locks.get(k) for k in ("a", "b")}, nature=body.get("nature") or None,
                                 gender=body.get("gender") or None, favorites_ok=body.get("favorites_ok") is True)
            return web.json_response({"egg": egg, "messages": [tr("The egg is in the incubator!", lang)]})
        if what == "hatch":
            baby = await BR.hatch(user_id, _int_field(body, "egg"))
            baby["sprite"] = dex_sprite(baby["dex"], baby["shiny"])
            baby["name"] = tr(baby["name"], lang)
            return web.json_response({"baby": baby})
    except BR.BreedError as e:
        return web.json_response({"messages": [tr(str(e), lang)]}, status=400)
    except ValueError:
        return web.json_response({"messages": [tr("That doesn't look right. Check the values and try again.", lang)]}, status=400)
    return web.json_response({"error": "unknown"}, status=404)


@need_user
async def quintetos_options(request, user_id):
    """GET /api/quintetos?id=: the editor's options for one Pokemon (quintetos.options)."""
    lang = lang_of(user_id)
    try:
        return web.json_response(await QT.options(user_id, int(request.query.get("id") or 0)))
    except QT.EditError as e:
        return web.json_response({"messages": [tr(str(e), lang)]}, status=400)
    except ValueError:
        return web.json_response({"messages": ["Bad request."]}, status=400)


@need_user
async def quintetos_edit(request, user_id):
    """POST /api/quintetos/edit {"id", "ivs": {stat: 0-31}, "nature", "ability", "gender", "tera"}: spends Quintetos
    (the Tera Type is free)."""
    lang = lang_of(user_id)
    body = await _body(request)
    mon = _int_field(body, "id")
    changes = {k: body.get(k) for k in ("nature", "ability", "gender", "tera") if body.get(k)}
    if isinstance(body.get("ivs"), dict):
        changes["ivs"] = body["ivs"]
    try:
        if mon is None:
            raise QT.EditError("That Pokemon isn't yours.")
        done = await QT.edit(user_id, mon, changes)
    except QT.EditError as e:
        return web.json_response({"messages": [tr(str(e), lang)]}, status=400)
    text = f"Done! It cost {done['cost']} Quintetos." if done["cost"] else "Done!"
    return web.json_response({**done, "messages": [tr(text, lang)]})


@need_user
async def favorite(request, user_id):
    """POST /api/favorite {"id", "on"}: marks (or unmarks) a Pokemon as a ★ favorite: it can't be released, sold or given."""
    body = await _body(request)
    mon = _int_field(body, "id")
    with db() as conn:
        cur = conn.execute("UPDATE pokedex SET favorite = ? WHERE user_id = ? AND id = ? AND no_breed = 0", (1 if body.get("on") else 0, user_id, mon))
    return web.json_response({"ok": bool(cur.rowcount)})


# ---------------------------------------------------------------------------------------------- the assistant
@need_user
async def assistant_view(request, user_id):
    from pokebot import assistant as AS
    return web.json_response({"enabled": AS.enabled(), "left": AS.questions_left(user_id), "history": AS.history(user_id)})


@need_user
async def assistant_ask(request, user_id):
    """POST /api/assistant {"message"} -> {"reply", "left"}; POST /api/assistant/reset forgets the conversation."""
    from pokebot import assistant as AS
    lang = lang_of(user_id)
    if request.match_info.get("what") == "reset":
        AS.reset(user_id)
        return web.json_response({"ok": True})
    body = await _body(request)
    try:
        reply = await AS.ask(user_id, body.get("message"), lang)
    except AS.AssistantError as e:
        return web.json_response({"error": tr(str(e), lang), "left": AS.questions_left(user_id)}, status=400)
    return web.json_response({"reply": reply, "left": AS.questions_left(user_id)})


# ---------------------------------------------------------------------------------------------- the battle pass
@need_user
async def pass_view(request, user_id):
    from pokebot import battlepass as BP
    lang = lang_of(user_id)
    st = BP.status(user_id)
    for group in ("daily", "weekly"):
        for m in st.get(group, []):
            m["text"] = tr(m["text"], lang)
    for r in st.get("rewards", []):
        r["text"] = tr(r["text"], lang)
        if r["kind"] == "item":
            r["icon"] = item_icon_src(item_icon_url(r["arg"]))
        elif r["kind"] == "pokemon" and BP.PASS_POKEMON[r["arg"]].get("skin"):     # the skin's own picture
            from pokebot.activity_scene import skin_sprite
            r["icon"] = skin_sprite(BP.PASS_POKEMON[r["arg"]]["skin"])
    if st.get("season"):
        st["season"]["name"] = tr(st["season"]["name"], lang)
    if st.get("next"):
        st["next"]["name"] = tr(st["next"]["name"], lang)
    return web.json_response(st)


@need_user
async def pass_claim(request, user_id):
    """POST /api/pass/claim {"level"}: a reached level's reward (items come back for the roulette)."""
    from pokebot import battlepass as BP
    lang = lang_of(user_id)
    body = await _body(request)
    try:
        ok, lines, won = await BP.claim(user_id, int(body.get("level") or 0))
    except ValueError as e:
        return web.json_response({"messages": [tr(str(e), lang)]}, status=400)
    out = {"messages": [tr(x, lang) for x in lines]}
    if won:
        from pokebot.cmds.daily import daily_reel
        out["roulette"] = [item_json(x, lang) for x in won]
        out["reel"] = [item_json(x, lang) for x in daily_reel()]
    return web.json_response(out, status=200 if ok else 400)


@need_user
async def set_aura(request, user_id):
    """POST /api/aura {"id", "aura"}: puts an earned aura on a Pokemon ("" takes it off)."""
    from pokebot import battlepass as BP
    body = await _body(request)
    err = BP.set_aura(user_id, _int_field(body, "id"), body.get("aura") or None)
    lang = lang_of(user_id)
    return web.json_response({"ok": not err, "messages": [tr(err, lang)] if err else []}, status=400 if err else 200)


@need_user
async def set_type_item(request, user_id):
    """POST /api/type_item {"id", "type"}: Arceus / Silvally take that type (type_items.set_type)."""
    from pokebot.type_items import TypeError_, set_type
    body = await _body(request)
    lang = lang_of(user_id)
    try:
        lines = set_type(user_id, _int_field(body, "id"), str(body.get("type") or ""))
    except TypeError_ as e:
        return web.json_response({"ok": False, "messages": [tr(str(e), lang)]}, status=400)
    return web.json_response({"ok": True, "messages": [tr(l, lang) for l in lines]})


@need_user
async def titles_view(request, user_id):
    """GET /api/titles: every title, owned or locked, with how to unlock it and the progress so far."""
    from pokebot.titles import CATEGORIES, catalog, check
    check(user_id)
    return web.json_response({"titles": catalog(user_id, lang_of(user_id)), "categories": list(CATEGORIES)})


@need_user
async def set_title(request, user_id):
    """POST /api/title {"title"}: shows an owned title next to the trainer's name ("" shows none)."""
    from pokebot.titles import choose
    body = await _body(request)
    err = choose(user_id, body.get("title") or None)
    lang = lang_of(user_id)
    return web.json_response({"ok": not err, "messages": [tr(err, lang)] if err else []}, status=400 if err else 200)


@need_user
async def hall_view(request, user_id):
    """GET /api/hall?season=<current | a past season>: the standings, the player's own places marked. "current" is live
    (this season); a past one is its final top 10 (point_zero.save_hall). Developers are on the boards like everyone."""
    from pokebot.point_zero import current_hall, hall, seasons
    past = seasons()
    season = str(request.query.get("season") or "current")
    if season != "current" and season not in past:
        season = "current"
    boards = current_hall() if season == "current" else hall(season)
    for rows in boards.values():
        for r in rows:
            r["me"] = r.pop("user_id") == user_id               # (ids stay on the server)
    return web.json_response({"season": season, "seasons": ["current", *past], "boards": boards})


@need_user
async def feed_view(request, user_id):
    """GET /api/feed: Home's global feed (feed.py), newest first, names in the player's language."""
    from pokebot import feed
    return web.json_response({"lines": feed.recent(user_id, lang_of(user_id))})


@need_user
async def profile_view(request, user_id):
    """GET /api/profile/<id>: a trainer's public profile (profiles.py); "me" for your own."""
    from pokebot import profiles
    raw = request.match_info["id"]
    try:
        target = user_id if raw == "me" else int(raw)
    except ValueError:
        return web.json_response({"error": "bad id"}, status=400)
    data = await profiles.public(target, user_id, lang_of(user_id))
    if data is None:
        return web.json_response({"error": "not found"}, status=404)
    return web.json_response(data)


@need_user
async def showcase_set(request, user_id):
    """POST /api/showcase {ids}: the Pokemon (up to 6, in order) your profile shows; {"look": {"id", "key"}}: one of
    them in a Mega / item form whose item you own ("key" empty = as it is; profiles.set_look)."""
    from pokebot import profiles
    from pokebot.i18n import tr
    body = await request.json() if request.can_read_body else {}
    try:
        if isinstance(body.get("look"), dict):
            await profiles.set_look(user_id, body["look"].get("id"), str(body["look"].get("key") or "")[:40])
            ids = profiles.showcase_ids(user_id)
        else:
            ids = profiles.set_showcase(user_id, body.get("ids") or [])
    except profiles.ProfileError as e:
        return web.json_response({"messages": [tr(str(e), lang_of(user_id))]}, status=400)
    return web.json_response({"ids": ids, "showcase": await profiles.showcase(user_id)})


@need_user
async def showcase_looks(request, user_id):
    """GET /api/showcase/looks?id=<pokemon id>: the Mega / item forms that shown Pokemon can wear (profiles.look_options)."""
    from pokebot import profiles
    try:
        looks = await profiles.look_options(user_id, _int_field(request.query, "id", low=1) or 0)
    except profiles.ProfileError as e:
        return web.json_response({"looks": [], "messages": [tr(str(e), lang_of(user_id))]}, status=400)
    mon_id = _int_field(request.query, "id", low=1) or 0
    return web.json_response({"looks": looks, "look": profiles.looks_of(user_id).get(mon_id),
                              "plain": await profiles.plain_sprite(user_id, mon_id)})


@need_user
async def ticket_send(request, user_id):
    """POST /api/ticket {"category", "text"}: a support ticket to the official Discord's ticket channel (tickets.py).
    Refusals answer {"error": code}: closed / category / short / limit (the page has the text)."""
    from pokebot import tickets as TK
    body = await _body(request)
    if not isinstance(body, dict):
        return web.json_response({"error": "category"}, status=400)
    try:
        number = TK.create(user_id, str(body.get("category") or ""), str(body.get("text") or "")[:TK.MAX_TEXT + 50])
    except TK.TicketError as e:
        return web.json_response({"error": str(e)}, status=400)
    return web.json_response({"ok": True, "id": number})


@need_user
async def verify_code(request, user_id):
    """POST /api/verify -> {"code", "ttl", ...status}: a one-time code for the official Discord's verification channel,
    made now and good for verify.CODE_TTL seconds (verify.py). Asked apart so it never sits in /api/me."""
    from pokebot import verify as V
    status = V.status_json(user_id)
    if status is None:
        return web.json_response({"error": "closed"}, status=400)
    with db() as conn:
        if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (user_id,)).fetchone():
            return web.json_response({"error": "unregistered"}, status=400)
    return web.json_response({**status, "code": V.code_for(user_id), "ttl": V.CODE_TTL})


@need_user
async def played_beat(request, user_id):
    """POST /api/played: the page's heartbeat while the player is really playing (playtime.py). Not held behind the
    player's other requests (a battle turn can take a while)."""
    return web.json_response({"added": playtime.beat(user_id), "played": playtime.played(user_id)})


@need_user
async def push_register(request, user_id):
    """POST /api/push/register {"token"}: the Android app's device token for push notifications (push.py)."""
    from pokebot import push
    body = await _body(request)
    platform = body.get("platform") if body.get("platform") in ("android", "desktop") else "android"
    return web.json_response({"ok": push.register(user_id, body.get("token"), platform)})


async def push_inbox(request):
    """GET /api/push/inbox?token=<the Windows app's id>[&after=<id>]: the alerts its Windows notifications show. Not
    need_user: an app sitting in the tray checks every minute, which must not count as the player being online."""
    from pokebot import push
    user_id = session_user(request)
    if user_id is None:
        return web.json_response({"error": "login"}, status=401)
    try:
        after = int(request.query["after"]) if request.query.get("after") not in (None, "") else None
    except ValueError:
        return web.json_response({"messages": ["Bad request."]}, status=400)
    return web.json_response(push.inbox(user_id, request.query.get("token"), after))


# ---------------------------------------------------------------------------------------------- friends
@need_user
async def friends_view(request, user_id):
    from pokebot import friends as F
    return web.json_response(F.overview(user_id))


@need_user
async def friends_act(request, user_id):
    """POST /api/friends/{add,accept,decline,cancel,remove} {"id"}."""
    from pokebot import friends as F
    what, lang = request.match_info["what"], lang_of(user_id)
    body = await _body(request)
    target = _int_field(body, "id")
    try:
        if target is None:
            raise F.FriendError("Pick a trainer.")
        if what == "add":
            result = F.request(user_id, target)
            name = actions.trainer_name(user_id)
            from pokebot.alerts import _spawn, send_alert
            if result == "sent":
                _spawn(send_alert(target, f"{name} wants to be your friend!", "Open Quintetmon (Friends tab) to answer."))
                text = "Friend request sent."
            else:
                _spawn(send_alert(target, f"You and {name} are friends now!", "See them in Quintetmon (Friends tab)."))
                text = "You're friends now!"
        elif what == "accept":
            F.accept(user_id, target)
            text = "You're friends now!"
        elif what == "decline":
            F.decline(user_id, target)
            text = "Request declined."
        elif what == "cancel":
            F.cancel(user_id, target)
            text = "Request cancelled."
        elif what == "remove":
            F.remove(user_id, target)
            text = "Friend removed."
        elif what == "gift":
            mon = _int_field(body, "pokemon")
            if mon is None:
                raise F.FriendError("Pick a Pokemon.")
            given, where = F.gift(user_id, target, mon)
            from pokebot.alerts import _spawn, send_alert
            _spawn(send_alert(target, f"{actions.trainer_name(user_id)} gave you {species_label(given)}!",
                              "It's in your party." if where == "party" else "It's in your box."))
            text = f"You gave {species_label(given)} to {actions.trainer_name(target)}!"
        else:
            return web.json_response({"error": "unknown"}, status=404)
    except F.FriendError as e:
        return web.json_response({"messages": [tr(str(e), lang)], "failed": True, **F.overview(user_id)}, status=400)
    return web.json_response({"messages": [tr(text, lang)], **F.overview(user_id)})


# ---------------------------------------------------------------------------------------------- chat
CHAT_MON_KEYS = ("dex", "name", "species", "nickname", "level", "types", "gender", "shiny", "nature", "ability",
                 "hidden_ability", "item", "item_icon", "tera_type", "stats", "ivs", "evs", "moves", "sprite", "ot", "form",
                 "friendship", "met", "egg_groups", "aura", "pass_bound", "battle_level")


async def chat_mon(user_id, mon_id, shown=None):
    """A snapshot of one of the player's Pokemon for the chat (what its summary shows), or None if it isn't theirs.
    `shown`: that Pokemon already built in another look (the showcase's Mega / item forms, profiles._looked)."""
    with db() as conn:
        row = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND id = ?", (user_id, mon_id)).fetchone()
    poke = await pokemon_from_row(row) if row else None
    if not poke:
        return None
    data = pokemon_json(shown or await as_shown(apply_battle_level(poke, row)), row)
    data["egg_groups"] = await _egg_groups_safe(poke)
    return {k: data.get(k) for k in CHAT_MON_KEYS}


async def _egg_groups_safe(poke):
    try:
        return await egg_groups_json(poke)
    except Exception:
        return None


async def battle_mon_snapshot(user_id, poke):
    """What a just-caught Pokemon's summary shows, before (or without) a pokedex row: Home's feed keeps it, so a tap
    shows the catch as it was. None if it can't be built (a feed line never fails a catch)."""
    try:
        row = {"id": 0, "level": poke["level"], "pokemon_id": poke["id"], "pokemon_name": poke["name"],
               "form": poke.get("form"), "slot": None, "box_slot": None, "favorite": 0, "met": poke.get("met"), "no_breed": 0,
               "nickname": None}
        data = pokemon_json(await as_shown(dict(poke)), row)
        data["egg_groups"] = await _egg_groups_safe(poke)
        snap = {k: data.get(k) for k in CHAT_MON_KEYS}
        from pokebot.activity_actions import trainer_name
        snap["ot"] = trainer_name(user_id)
        return snap
    except Exception as e:
        LOGGER.warning("feed snapshot for %s: %s", user_id, e)
        return None


@need_user
async def chat_view(request, user_id):
    """GET /api/chat?room=<global | battle | raid | f:<friend id>>&after=<id>: the room's newest lines (chat.py)."""
    from pokebot import chat
    try:
        data = chat.fetch(user_id, str(request.query.get("room", ""))[:40], _int_field(request.query, "after", low=0) or 0)
    except chat.ChatError as e:
        return web.json_response({"messages": [], "gone": True, "notes": [tr(str(e), lang_of(user_id))]}, status=403)
    return web.json_response(data)


@need_user
async def chat_who(request, user_id):
    """GET /api/chat/who?sid=<sender key>: the trainer behind a name tapped in the chat (chat.who)."""
    from pokebot import chat
    return web.json_response(chat.who(user_id, request.query.get("sid", "")))


@need_user
async def chat_send(request, user_id):
    """POST /api/chat {"room", "text"} / {"room", "quick"} / {"room", "mons": [pokemon ids], "text"?: with {m0} {m1}...
    where each one goes} (or "mon": one id, older clients) / {"room": "global",
    "delete": line id} (developers) / {"room": "global", "lang": "en" | "es"}: the player's global chat room."""
    from pokebot import chat
    body = await _body(request)
    room = str(body.get("room") or "")[:40]
    try:
        if body.get("delete") is not None and room == "global":       # a developer removes a line
            return web.json_response({"deleted": chat.delete_global(user_id, _int_field(body, "delete") or 0)})
        if body.get("lang") is not None and room == "global":         # the EN / ES switch
            return web.json_response({"lang": chat.set_chat_lang(user_id, str(body.get("lang")))})
        mon = None
        ids = body.get("mons") if isinstance(body.get("mons"), list) else \
            [body.get("mon")] if body.get("mon") is not None else []
        if ids:                                                          # the sender's Pokemon, shown to the room
            mon = []
            for raw in ids[:chat.MAX_MONS]:
                try:
                    snap = await chat_mon(user_id, int(raw))
                except (TypeError, ValueError):
                    snap = None
                if snap is None:
                    raise chat.ChatError("That Pokemon is not yours.")
                mon.append(snap)
        line = chat.send(user_id, actions.trainer_name(user_id), room,
                         text=body.get("text"), quick=str(body.get("quick") or "") or None, mon=mon)
    except chat.ChatError as e:
        return web.json_response({"notes": [tr(str(e), lang_of(user_id))]}, status=400)
    return web.json_response({"message": line})


# ---------------------------------------------------------------------------------------------- phase 4: lookups
@need_user
async def starters(request, user_id):
    """The starters !starter offers, by generation."""
    import asyncio
    from pokebot.api import get_pokemon_base
    from pokebot.config import STARTERS_BY_GEN
    names = [n for _, ns in STARTERS_BY_GEN for n in ns]
    bases = dict(zip(names, await asyncio.gather(*(get_pokemon_base(n) for n in names))))
    out = []
    for gen, ns in STARTERS_BY_GEN:
        out.append({"gen": tr(gen, lang_of(user_id)), "starters": [
            {"key": n, "name": species_label(n), "types": (bases[n] or {}).get("types", []),
             "sprite": dex_sprite(bases[n]["id"]) if bases[n] else None} for n in ns]})
    return web.json_response({"gens": out})


MOVE_ID_ALIASES = {"vicegrip": "visegrip"}          # PokeAPI's id -> Showdown's, where they differ


def site_url():
    """The public address, where a plain browser gets the download page (web.landing_html)."""
    import os
    from pokebot.backup import DEFAULT_PUBLIC_URL
    return (os.getenv("PUBLIC_URL", "").strip() or DEFAULT_PUBLIC_URL).rstrip("/") + "/"


def move_desc(slug, lang):
    """A move's effect in a few words ("Sleeps the target", "+1 priority"): a custom move's own text (desc / desc_es);
    a real one's from Showdown's short description (data/dexinfo.json) through move_short; "" when it only deals damage."""
    from pokebot.custom.registry import CUSTOM_MOVES
    from pokebot import move_short
    meta = CUSTOM_MOVES.get(slug)
    if meta:
        return (meta.get("desc_es") if lang == "es" else "") or meta.get("desc") or ""
    key = MOVE_ID_ALIASES.get(slug.replace("-", ""), slug.replace("-", ""))
    found = _dex_moves().get(key)
    if not found:
        return ""
    return move_short.short(found.get("desc") or "", found.get("prio") or 0, lang)


def move_descs(slug):
    """{en, es}: a move's effect in both languages (a summary snapshot is read by players of either)."""
    if not slug:
        return None
    try:
        out = {lang: move_desc(slug, lang) for lang in ("en", "es")}
    except Exception as e:                       # a description never breaks a summary
        LOGGER.warning("move description for %s: %s", slug, e)
        return None
    return out if out["en"] or out["es"] else None


_DEX_MOVES = None


def _dex_moves():
    global _DEX_MOVES
    if _DEX_MOVES is None:
        _DEX_MOVES = {m["id"]: m for m in dexinfo()["moves"]}
    return _DEX_MOVES


def move_json(m, level=None, lang="en"):
    return {"slug": m["slug"], "name": m["name"], "type": m["type"], "class": m["class"], "power": m.get("power") or None,
            "accuracy": m.get("accuracy"), "pp": max_pp(m), "level": level or None, "desc": move_desc(m["slug"], lang)}


@need_user
async def moves(request, user_id):
    """A party Pokemon's moves and every move it can learn now (what !moves lists); `/api/moves/box/<n>`: a boxed one's."""
    import asyncio
    from pokebot.api import get_move
    from pokebot.builder import build_move_entries, learnable_names
    try:
        slot = int(request.match_info["slot"])
    except ValueError:
        return web.json_response({"error": "slot"}, status=404)
    col = "box_slot" if request.match_info.get("box") else "slot"
    with db() as conn:
        row = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND {col} = ?", (user_id, slot)).fetchone()
    poke = await pokemon_from_row(row) if row else None
    if not poke:
        return web.json_response({"error": "slot"}, status=404)
    fetched = await asyncio.gather(*(get_move(n) for n in learnable_names(poke)))
    entries = build_move_entries(poke, fetched)
    lang = lang_of(user_id)
    def with_eff(m, level=None):
        return {**move_json(m, level, lang), "eff": effective_power(poke, m)}
    return web.json_response({"name": poke["name"], "level": poke["level"],
                              "current": [with_eff(m) for m in poke["moves"]],
                              "learnable": [with_eff(m, poke["levelup"].get(m["slug"])) for m in entries]})


def effective_power(poke, move):
    """What a move is worth on this Pokemon, for sorting the moves it can learn: the power it would hit with
    (`damage.shown_power`: its ability - Technician, Tough Claws, Aerilate... -, item, Gyro Ball...) times STAB
    (x1.5, Adaptability x2, on the type the move really is), against a plain target. None for a status move."""
    from pokebot.engine.core import ab, move_type_for
    from pokebot.engine.damage import shown_power
    if move.get("class") == "status":
        return None
    target = {**poke, "ability": None, "held_item": None, "types": ["Normal"], "stat_stages": {}, "status": None}
    try:
        power = shown_power(poke, target, move, {})
        if not power:
            return None
        stab = 1.5 if move_type_for(poke, move, {}) in poke["types"] else 1.0
        if stab > 1 and ab(poke) == "adaptability":
            stab = 2.0
        return round(power * stab)
    except Exception:                                    # noqa: BLE001 - an odd move only loses its place in the sort
        return move.get("power") or None


@need_user
async def dex(request, user_id):
    """The Pokedex page of one species: everything (types, base stats, abilities, capture rate, growth) once caught;
    only its name, picture and types when just seen; only its number when never seen."""
    from pokebot.api import get_pokemon_base, get_species
    from pokebot.wild import family_rarity
    query = (request.query.get("q") or "").strip()[:40]
    base = await get_pokemon_base(query) if query else None
    if not base:
        return web.json_response({"found": False})
    species = await get_species(base["species"]) or {}
    with db() as conn:
        owned = conn.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = ? AND pokemon_id = ?",
                             (user_id, base["id"])).fetchone()[0]
    from pokebot.dex_registry import dex_marks
    mark, shiny = dex_marks(user_id).get(base["id"], (None, False))
    if mark is None:                                     # never seen: nothing but its number
        return web.json_response({"found": True, "id": base["id"], "dex": None, "hidden": True})
    if not mark:                                         # seen, not caught: its name, picture and types
        return web.json_response({"found": True, "id": base["id"], "name": species_label(base["name"]),
                                  "types": base["types"], "sprite": sprite_url(base.get("front")), "dex": "seen"})
    return web.json_response({
        "found": True, "id": base["id"], "name": species_label(base["name"]), "types": base["types"],
        "stats": base["stats"], "total": sum(base["stats"].values()),
        "abilities": list(base.get("std_abilities") or []), "hidden_abilities": list(base.get("hidden_abilities") or []),
        "capture_rate": species.get("capture_rate"), "growth": (species.get("growth") or "").replace("-", " ").title(),
        "legendary": bool(species.get("legendary")), "sprite": sprite_url(base.get("front")), "owned": owned,
        "rarity": await family_rarity(base["id"], species),   # its family's Explore tier (wild.family_rarity)
        "dex": "caught" if mark else "seen" if mark is not None else None,
        "shiny": shiny, "sprite_shiny": sprite_url(base.get("front_shiny")) if shiny else None,
        "hunting": base["id"] in _hunt_of(user_id),
        "hunt_legend": base["id"] in ALL_LEGENDARY_MYTHICAL_SET,       # which hunt it takes (hunt.py: one of each)
        "forms": await _dex_forms(base, lang_of(user_id), shiny),     # its Megas / regional forms... (dex_forms.py)
        **await dex_extras(base, species, lang_of(user_id)),
    })


async def _dex_forms(base, lang, shiny):
    from pokebot.dex_forms import forms_json
    try:
        return await forms_json(base, lang, shiny)
    except Exception as e:                               # noqa: BLE001 - the page still shows the species without them
        LOGGER.warning("dex forms of %s: %s", base.get("name"), e)
        return []


def _gender_json(rate):
    """PokeAPI's gender_rate (female eighths, -1 genderless) as the page shows it."""
    if rate is None:
        return None
    if rate < 0:
        return {"genderless": True}
    return {"female": round(rate * 12.5, 1), "male": round(100 - rate * 12.5, 1)}


async def dex_extras(base, species, lang):
    """The caught species' breeding and finding facts: egg groups, gender ratio, its evolution line and the Explore
    routes it shows up on (not the egg routes' secret legends)."""
    from pokebot.api import get_egg_info, get_evolution_chain
    from pokebot.met import label as met_label
    from pokebot.route_data import EGG_GROUP_NAMES, EGG_ROUTES, REGION_ROUTES
    from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET, MAX_POKEDEX_ID as MAX_DEX
    from pokebot.wild import DITTO_ID
    es = lang == "es"
    try:
        egg = await get_egg_info(base["species"]) or {}
    except Exception:
        egg = {}
    groups = [g for g in (egg.get("egg_groups") or []) if g in EGG_GROUP_NAMES]
    out = {"egg_groups": [EGG_GROUP_NAMES[g][1 if es else 0] for g in groups],
           "gender": _gender_json(egg.get("gender_rate")) if egg else None}
    line = []
    try:
        chain = await get_evolution_chain(egg.get("chain"))
    except Exception:
        chain = None

    def walk(node, depth, req):
        url = node["species"]["url"].rstrip("/")
        sid = int(url.rsplit("/", 1)[-1])
        line.append({"id": sid, "name": tr(species_label(node["species"]["name"]), lang), "depth": depth,
                     "level": req, "sprite": dex_sprite(sid)})
        for evo in node.get("evolves_to", []):
            ds = evo.get("evolution_details", [])
            # only what our evolutions use (evolution.py): the level and the gender; stones, friendship, trades...
            # need nothing here, so they aren't shown
            lv = next((f"{'Nv.' if es else 'Lv.'} {d['min_level']}" for d in ds if d.get("min_level")), None)
            sex = next(({1: "♀", 2: "♂"}.get(d.get("gender")) for d in ds if d.get("gender")), None)
            how = " ".join(x for x in (lv, sex) if x) or None
            walk(evo, depth + 1, how)
    if chain and chain.get("species"):                   # get_evolution_chain gives the chain's root node
        walk(chain, 0, None)
    out["line"] = line if len(line) > 1 else []
    sid, legend = base["id"], base["id"] in ALL_LEGENDARY_MYTHICAL_SET or bool(species.get("legendary"))
    routes = []
    if sid <= MAX_DEX:
        routes.append(met_label("route:wild-area", lang))
        routes += [met_label(f"route:{t}", lang) for t in base["types"]]
        routes += [met_label(f"route:region-{k}", lang) for k, _n, lo, hi in REGION_ROUTES if lo <= sid <= hi]
        if not legend:
            routes += [met_label(f"route:egg-{k}", lang) for k, gs in EGG_ROUTES
                       if sid == DITTO_ID or any(g in groups for g in gs)]
    out["routes"] = routes
    return out


async def hunt_json(user_id):
    """The hunted species for the page: [{"id", "name", "sprite", "legend", "chain", "odds"}] (the normal one first; none,
    one or two; "chain" / "odds": the hunt's shiny chain and its shiny odds now, 1 in X)."""
    from pokebot.api import get_pokemon_base
    from pokebot.hunt import LEGEND_KEY, chain, hunts, odds_of
    out = []
    for slot, dex in sorted(hunts(user_id).items(), key=lambda kv: kv[0] == LEGEND_KEY):
        try:
            base = await get_pokemon_base(dex)
        except Exception:
            base = None
        name = tr(species_label(base["name"]), lang_of(user_id)) if base else f"#{dex}"
        n = chain(user_id, slot)
        try:
            odds = await odds_of(user_id, slot, dex, n)
        except Exception:
            odds = None
        out.append({"id": dex, "name": name, "sprite": dex_sprite(dex), "legend": slot == LEGEND_KEY, "chain": n, "odds": odds})
    return out


def _hunt_of(user_id):
    from pokebot.hunt import get
    return get(user_id)


@need_user
async def set_autorelease(request, user_id):
    """POST /api/autorelease {"on", "rules": ["0iv", "noha", "dup"], "query"}: what new catches go back at once."""
    from pokebot import autorelease
    body = await _body(request)
    lang = lang_of(user_id)
    rules = body.get("rules") if isinstance(body.get("rules"), list) else []
    cfg = autorelease.save(user_id, body.get("on"), rules, body.get("query"))
    if body.get("on") and not cfg["on"]:
        return web.json_response({"ok": False, "autorelease": cfg,
                                  "messages": [tr("Pick at least one condition first.", lang)]}, status=400)
    return web.json_response({"ok": True, "autorelease": cfg, "messages": [tr("Saved!", lang)]})


@need_user
async def set_hunt(request, user_id):
    """POST /api/hunt {"id"}: hunts that caught species while exploring (hunt.py: in its slot, normal or legendary);
    {"stop": id} stops that one; no id stops both."""
    from pokebot.hunt import HuntError, set_hunt as _set, stop as _stop
    body = await _body(request)
    lang = lang_of(user_id)
    raw = body.get("id")
    try:
        if body.get("stop") not in (None, "", 0, "0"):
            _stop(user_id, int(body["stop"]))
        else:
            _set(user_id, int(raw) if raw not in (None, "", 0, "0") else None)
    except (TypeError, ValueError):
        return web.json_response({"ok": False, "messages": [tr("That doesn't look right. Check the values and try again.", lang)]}, status=400)
    except HuntError as e:
        return web.json_response({"ok": False, "messages": [tr(str(e), lang)]}, status=400)
    return web.json_response({"ok": True, "hunt": await hunt_json(user_id)})


@need_user
async def dex_all(request, user_id):
    """The Pokedex tab: every species as [id, name (None when never seen), mark (2 caught, 1 seen, 0 not yet), shiny
    caught (1 / 0)], each type's species, the
    legendaries and the regions (the filters run in the page)."""
    from pokebot import dex_registry as D
    from pokebot.config import ALL_LEGENDARY_MYTHICAL_IDS
    names, types, _ = await asyncio.gather(D.national_dex(), D.type_lists(), D.resolve_forms(user_id))
    marks = D.dex_marks(user_id)
    # never seen: only its number (no name, no picture); its types and legend status aren't sent either
    entries = [[pid, species_label(name) if pid in marks else None, 2 if marks.get(pid, (0, 0))[0] else 1 if pid in marks else 0,
                int(marks.get(pid, (0, 0))[1])] for pid, name in names]
    types = {t: [i for i in ids if i in marks] for t, ids in types.items()}
    return web.json_response({
        "entries": entries, "types": types,
        "legendary": sorted(i for i in ALL_LEGENDARY_MYTHICAL_IDS if i <= 1025 and i in marks),
        "regions": [{"key": k, "name": n, "from": lo, "to": hi} for k, n, lo, hi in D.REGIONS],
        "sprite": dex_sprite(0).replace("/0.png", "/{id}.png"),
        "caught": sum(1 for c, _s in marks.values() if c), "seen": len(marks), "total": len(entries),
        "shiny": sum(1 for _c, sh in marks.values() if sh),
    })


@need_user
async def ability(request, user_id):
    """!ability: what an ability does, in the player's language."""
    from pokebot.api import ability_text, get_ability_info
    info = await get_ability_info((request.query.get("name") or "").strip()[:40])
    if not info:
        return web.json_response({"found": False})
    lang = lang_of(user_id)
    return web.json_response({"found": True, "name": info["name"], "custom": bool(info.get("custom")),
                              "text": ability_text(info, lang) or tr("No description yet.", lang)})


_DEXINFO = None
STAT_WORDS = {"atk": "Attack", "def": "Defense", "spa": "Sp. Atk", "spd": "Sp. Def", "spe": "Speed", "acc": "accuracy",
              "eva": "evasion"}
STATUS_WORDS = {"par": "paralyze", "brn": "burn", "psn": "poison", "tox": "badly poison", "slp": "put to sleep",
                "frz": "freeze", "conf": "confuse"}


def _auto_move_desc(m):
    """A plain description of a custom move that has none, from its options."""
    out = []
    if m.get("min_hits", 1) > 1 or m.get("max_hits", 1) > 1:
        lo, hi = m.get("min_hits", 1), m.get("max_hits", 1)
        out.append(f"Hits {lo} times." if lo == hi else f"Hits {lo} to {hi} times.")
    if m.get("priority"):
        out.append(f"Priority {m['priority']:+d}.")
    if (m.get("drain") or 0) > 0:
        out.append(f"Heals the user by {m['drain']}% of the damage dealt.")
    elif (m.get("drain") or 0) < 0:
        out.append(f"The user takes {-m['drain']}% of the damage dealt as recoil.")
    if m.get("status_effect"):
        out.append(f"{m.get('effect_chance') or 100}% chance to {STATUS_WORDS.get(m['status_effect'], m['status_effect'])} the target.")
    for c in m.get("stat_changes") or []:
        who = "the user's" if m.get("stat_target") == "user" else "the target's"
        verb = "Raises" if c["change"] > 0 else "Lowers"
        chance = m.get("stat_chance") or 100
        out.append(f"{'' if chance >= 100 else f'{chance}% chance: '}{verb} {who} {STAT_WORDS.get(c['stat'], c['stat'])} "
                   f"by {abs(c['change'])}.")
    if m.get("flinch_chance"):
        out.append(f"{m['flinch_chance']}% chance to make the target flinch.")
    if m.get("crit_rate"):
        out.append("Always a critical hit." if m["crit_rate"] >= 3 else "High critical-hit ratio.")
    return " ".join(out) or "No additional effect."


def dexinfo():
    """The Info tab's lists: every move and ability (Showdown's data, data/dexinfo.json) and the custom ones."""
    global _DEXINFO
    if _DEXINFO is None:
        import json as _json
        from pathlib import Path
        _DEXINFO = _json.loads((Path(__file__).parent / "data" / "dexinfo.json").read_text(encoding="utf-8"))
    return _DEXINFO


_LEARNERS = None


def learners():
    global _LEARNERS
    if _LEARNERS is None:
        import json as _json
        from pathlib import Path
        _LEARNERS = _json.loads((Path(__file__).parent / "data" / "learners.json").read_text(encoding="utf-8"))
    return _LEARNERS


def who_has(kind, entry_id):
    """[{"name", "hidden"}]: the Pokemon that can learn a move / have an ability (Showdown's data, plus this bot's custom
    Pokemon, patches and battle pass Pokemon)."""
    from pokebot.battlepass import PASS_POKEMON
    from pokebot.custom.registry import CUSTOM_POKEMON, POKEMON_PATCHES
    from pokebot.custom.registry import slugify
    d = learners()
    key = "".join(ch for ch in str(entry_id).lower() if ch.isalnum())
    out, seen = [], set()
    def add(name, hidden=False, note=None, species=None):
        if name not in seen:
            seen.add(name)
            out.append({"name": name, "hidden": hidden, "note": note, "species": species or name})
    if kind == "move":
        for i in d["moves"].get(key, []):
            add(d["species"][i])
        for species, patch in POKEMON_PATCHES.items():           # custom moves taught to real species
            if any("".join(ch for ch in m if ch.isalnum()) == key for m in list(patch.get("levelup") or {}) + list(patch.get("other") or [])):
                add(species.replace("-", " ").title(), note="custom")
        for spec in PASS_POKEMON.values():
            if any("".join(ch for ch in m if ch.isalnum()) == key for m in spec.get("extra_moves") or []):
                add(spec["label"], note="pass", species=spec["species"])
        from pokebot.custom.content import GIFTS                 # custom Pokemon given with a custom move
        for gift in GIFTS.values():
            if any("".join(ch for ch in str(m) if ch.isalnum()) == key for m in gift.get("moves") or []):
                add(str(gift["species"]), note="custom")
    else:
        for i, hidden in d["abilities"].get(key, []):
            add(d["species"][i], bool(hidden))
        for slug, recipe in CUSTOM_POKEMON.items():
            if slug.isdigit():
                continue
            data = recipe.get("data") or {}
            for hidden, names in ((False, data.get("std_abilities") or []), (True, data.get("hidden_abilities") or [])):
                if any("".join(ch for ch in slugify(n) if ch.isalnum()) == key for n in names):
                    add(slug.replace("-", " ").title(), hidden, note="custom")
        for spec in PASS_POKEMON.values():
            if "".join(ch for ch in spec["ability"].lower() if ch.isalnum()) == key:
                add(spec["label"], note="pass", species=spec["species"])
    return out


@need_user
async def info_who(request, user_id):
    """GET /api/info/who?kind=move|ability&id=...: who can learn the move / have the ability."""
    kind = request.query.get("kind")
    if kind not in ("move", "ability"):
        return web.json_response({"error": "kind"}, status=400)
    return web.json_response({"pokemon": who_has(kind, request.query.get("id", "")[:60])})


@need_user
async def info_lists(request, user_id):
    """Moves and abilities for the Info tab, the custom ones first-class (their own descriptions, in Spanish too)."""
    from pokebot.api import MOVE_CACHE
    from pokebot.custom.registry import ABILITIES, CUSTOM_MOVES
    lang = lang_of(user_id)
    d = dexinfo()
    flag_keys = {"is_punching": "punch", "is_biting": "bite", "is_slicing": "slicing", "is_bullet": "bullet",
                 "is_pulse": "pulse", "is_sound": "sound", "makes_contact": "contact"}
    moves = []
    for slug, meta in CUSTOM_MOVES.items():
        m = MOVE_CACHE.get(slug) or {}
        text = (meta.get("desc_es") if lang == "es" else "") or meta.get("desc") or _auto_move_desc(m)
        moves.append({"id": slug, "name": meta["name"], "type": m.get("type", "Normal"), "cat": m.get("class", "physical"),
                      "power": m.get("power") or 0, "acc": m.get("accuracy"), "pp": max_pp(m) if m else None,
                      "prio": m.get("priority") or 0, "desc": text, "custom": True,
                      "hits": [m.get("min_hits") or 1, m.get("max_hits") or 1],
                      "max_power": (m.get("power") or 0) * (m.get("max_hits") or 1),
                      "flags": [f for k, f in flag_keys.items() if m.get(k)], "z": False, "past": False})
    customs = {m["name"].lower() for m in moves}
    moves += [{**m, "desc": move_desc(m["id"], lang) or m["desc"], "pp": max_pp(m)}
              for m in d["moves"] if m["name"].lower() not in customs]
    abilities = [{"id": slug, "name": a["name"], "desc": ((a.get("desc_es") if lang == "es" else "") or a.get("desc")
                  or tr("No description yet.", lang)), "custom": True, "past": False} for slug, a in ABILITIES.items()]
    named = {a["name"].lower() for a in abilities}
    abilities += [a for a in d["abilities"] if a["name"].lower() not in named]
    items = []                                   # the held (battle) items of this game, with our own texts
    for slug, meta in ITEMS.items():
        if meta["category"] not in ("held", "mega", "z"):
            continue
        j = item_json(slug, lang)
        group = "berry" if slug.endswith("-berry") else meta["category"] if meta["category"] != "held" \
            else bag_group(slug, meta)
        items.append({"id": slug, "name": j["name"], "desc": j["desc"], "icon": j["icon"], "group": group,
                      "rarity": j["rarity"], "rarity_name": j["rarity_name"], "custom": bool(meta.get("custom"))})
    return web.json_response({"moves": moves, "abilities": abilities, "items": items})


@need_user
async def ranking(request, user_id):
    """!rank and !leaderboard: this season's top 10 and the player's own place."""
    from pokebot.ranked import ensure_season, get_rating, leaderboard, position_of, tier_of
    season = ensure_season()
    me = get_rating(user_id)
    return web.json_response({
        "season": season,
        "top": [{"name": r["name"], "rating": r["rating"], "tier": tier_of(r["rating"]), "wins": r["wins"],
                 "losses": r["losses"], "draws": r["draws"], "me": r["user_id"] == user_id} for r in leaderboard(10)],
        "me": {"rating": me["rating"], "tier": tier_of(me["rating"]), "peak": me["peak"], "position": position_of(user_id),
               "wins": me["wins"], "losses": me["losses"], "draws": me["draws"]},
    })


# ---------------------------------------------------------------------------------------------- battles (phase 3)
async def _body(request):
    try:
        body = await request.json()
    except Exception:
        body = None
    return body if isinstance(body, dict) else {}


@need_user
async def routes(request, user_id):
    """What !explore takes: everything (the Wild Area), a type, a region or an egg-group route (wild.REGION_ROUTES / EGG_ROUTES)."""
    from pokebot.gamedata import ALL_TYPE_NAMES
    from pokebot.locales.aliases_es import type_name
    from pokebot.wild import EGG_ROUTES, REGION_ROUTES, egg_route_label
    lang = lang_of(user_id)
    return web.json_response({"types": [{"key": t.lower(), "name": type_name(t, lang)} for t in ALL_TYPE_NAMES],
                              "regions": [{"key": f"region-{k}", "name": name, "dex": [lo, hi]} for k, name, lo, hi in REGION_ROUTES],
                              "eggs": [{"key": f"egg-{k}", "name": egg_route_label(groups, lang)} for k, groups in EGG_ROUTES],
                              "all": [{"key": "wild-area", "name": "Todos los Pokémon" if lang == "es" else "Every Pokémon"}]})


async def play_art(request):
    """The field's drawings for the Activity's battle scene (public, the same for everyone)."""
    from pokebot.activity_scene import art_png
    data = art_png(request.match_info["name"])
    if data is None:
        return web.Response(status=404)
    return web.Response(body=data, content_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


@need_user
async def play_state(request, user_id):
    await play.ensure_resumed(user_id)              # a battle left open comes back (closed app, a restart)
    screen = play.screen_for(user_id, actions.trainer_name(user_id))
    async with screen.lock:              # never halfway through a press / the next battle (no battle shown for an instant)
        return web.json_response(play.state_json(screen, lang_of(user_id)))


@need_user
async def play_start(request, user_id):
    body = await _body(request)
    status, data = await play.start(user_id, actions.trainer_name(user_id), body.get("command"), body.get("args") or {},
                                    lang_of(user_id))
    return web.json_response(data, status=status)


@need_user
async def play_press(request, user_id):
    body = await _body(request)
    try:
        message_id = int(body.get("message"))
    except (TypeError, ValueError):
        return web.json_response({"notes": ["Bad request."]}, status=400)
    values = body.get("values") if isinstance(body.get("values"), list) else []
    status, data = await play.press(user_id, actions.trainer_name(user_id), message_id, str(body.get("component") or ""),
                                    [str(v) for v in values], lang_of(user_id))
    return web.json_response(data, status=status)


@need_user
async def play_close_panel(request, user_id):
    await play.close_panel(user_id)
    screen = play.screen_for(user_id, actions.trainer_name(user_id))
    return web.json_response(play.state_json(screen, lang_of(user_id)))


@need_user
async def play_next(request, user_id):
    """Exploring: the next battle on the same type."""
    status, data = await play.next_battle(user_id, actions.trainer_name(user_id), lang_of(user_id))
    return web.json_response(data, status=status)


@need_user
async def play_stop(request, user_id):
    """Stop exploring (the current battle, if any, goes on)."""
    play.stop_hunt(user_id)
    screen = play.screen_for(user_id, actions.trainer_name(user_id))
    return web.json_response(play.state_json(screen, lang_of(user_id)))


async def play_image(request):
    """A battle picture: an <img> sends no login, so the address carries the message's secret key instead."""
    try:
        message_id = int(request.match_info["mid"])
    except ValueError:
        return web.Response(status=404)
    data, ctype = play.image_of(message_id, request.query.get("k", ""))
    if data is None:
        return web.Response(status=404)
    return web.Response(body=data, content_type=ctype, headers={"Cache-Control": "private, max-age=600"})


async def play_background(request):
    """An arena background for the Activity's battle scene (public: the same pictures for everyone)."""
    from pokebot.activity_scene import background_png
    try:
        data = background_png(int(request.match_info["n"]))
    except ValueError:
        data = None
    if data is None:
        return web.Response(status=404)
    return web.Response(body=data, content_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


@need_user
async def dev_panel(request, user_id):
    """The developer panel's commands (developers only)."""
    from pokebot import activity_dev as dev
    if not dev.is_dev(user_id):
        return web.json_response({"error": "forbidden"}, status=403)
    return web.json_response(dev.panel_data())


@need_user
async def dev_run(request, user_id):
    from pokebot import activity_dev as dev
    body = await _body(request)
    if not isinstance(body, dict):
        return web.json_response({"messages": ["Bad request."]}, status=400)
    status, messages = await dev.run(user_id, session_name(request), str(body.get("command") or ""),
                                     str(body.get("args") or "")[:200], str(body.get("player") or "")[:60], lang_of(user_id))
    return web.json_response({"messages": messages}, status=status)


@need_user
async def casino_view(request, user_id):
    """GET /api/casino: the odds, the player's coins and their open blackjack hand (the bank: developers only)."""
    from pokebot import casino as CA
    with db() as conn:
        row = conn.execute("SELECT coins FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    from pokebot.activity_dev import is_dev
    info = CA.bank_info()
    from pokebot import titles as TT
    mine = TT.stats(user_id)
    out = {"min_bet": info["min_bet"], "odds": CA.odds(), "coins": row["coins"] if row else 0,
           "hand": CA.blackjack_state(user_id), "poker": CA.poker_state(user_id), "wheel": list(CA.WHEEL),
           "red": sorted(CA.RED), "me": {k: mine.get(f"casino_{k}", 0) for k in ("game", "bet", "won")},
           "titles": [x for x in TT.catalog(user_id, lang_of(user_id)) if x["category"] == "casino"]}
    if is_dev(user_id):                       # the bank and its debt: developers only (players never see them)
        out["dev"] = {k: info[k] for k in ("bank", "debt", "repay_at", "repaid_at", "wagered", "paid", "games")}
    return web.json_response(out)


@need_user
async def casino_play(request, user_id):
    """POST /api/casino/roulette {"bets": [{"kind", "amount"}]}, /slots {"bet"}, /blackjack {"action", "bet"},
    /poker {"action": "deal" | "call" | "fold", "bet": the ante}."""
    from pokebot import casino as CA
    game, lang = request.match_info["game"], lang_of(user_id)
    body = await _body(request)
    if not isinstance(body, dict):
        body = {}
    try:
        if game == "roulette":
            out = CA.roulette(user_id, body.get("bets"))
        elif game == "slots":
            out = CA.slots(user_id, body.get("bet"))
        elif game == "blackjack":
            out = CA.blackjack(user_id, str(body.get("action") or ""), body.get("bet"))
        elif game == "poker":
            out = CA.poker(user_id, str(body.get("action") or ""), body.get("bet"))
        else:
            return web.json_response({"error": "unknown"}, status=404)
    except CA.CasinoError as e:
        return web.json_response({"messages": [tr(str(e), lang)]}, status=400)
    return web.json_response(out)


@need_user
async def guild_view(request, user_id):
    """GET /api/guild: the player's guild page (guilds.page); ?browse=<text> lists guilds to join instead."""
    from pokebot import guilds as G
    if "browse" in request.query:
        return web.json_response({"guilds": G.browse(request.query.get("browse") or "")})
    if "storage" in request.query:
        try:
            return web.json_response(G.storage(user_id, lang_of(user_id)))
        except G.GuildError as e:
            return web.json_response({"messages": [tr(str(e), lang_of(user_id))]}, status=400)
    return web.json_response(await guild_page(user_id))


async def guild_page(user_id):
    """guilds.page plus the week (guild_weekly.week_json: missions, the boss with its name and sprite)."""
    from pokebot import guilds as G
    from pokebot.api import get_pokemon_base
    from pokebot.guild_weekly import week_base, week_json, week_of
    page = G.page(user_id)
    if page.get("guild"):
        wk = week_of()[0]
        w = week_json(user_id, lang_of(user_id), base=await week_base(wk)) if wk >= 0 else None
        if w:
            base = await get_pokemon_base(w["boss"]["dex"]) or {}
            w["boss"]["name"] = species_label(base.get("species") or base.get("name") or str(w["boss"]["dex"]))
            w["boss"]["sprite"] = sprite_url(base.get("front"))
            w["boss"]["types"] = base.get("types") or []
        page["weekly"] = w
    return page


async def guild_logo(request):
    """GET /api/guild/logo/<id>: a guild's uploaded picture (PNG). Public: the page adds ?v=<version>, so it caches."""
    from pokebot import guilds as G
    try:
        data = G.logo_of(int(request.match_info["gid"]))
    except ValueError:
        data = None
    if not data:
        raise web.HTTPNotFound()
    return web.Response(body=data, content_type="image/png", headers={"Cache-Control": "public, max-age=31536000"})


@need_user
async def guild_act(request, user_id):
    """POST /api/guild {"action": found {name, tag, emblem} | request {guild} | cancel {guild} | answer {user, accept} |
    leave | kick {user} | role {user, role} | settings {open?, emblem?} | donate {amount}}: the page again, or
    {"messages"} on a refusal."""
    from pokebot import guilds as G
    body = await _body(request)
    if not isinstance(body, dict):
        body = {}
    lang, action = lang_of(user_id), str(body.get("action") or "")
    notes = []
    try:
        if action == "found":
            G.found(user_id, body.get("name"), body.get("tag"))
            notes.append("Your guild is ready!")
        elif action == "request":
            done = G.request(user_id, _int_field(body, "guild") or 0)
            notes.append("You joined the guild!" if done == "joined" else "Request sent: an officer has to accept it.")
        elif action == "cancel":
            G.cancel_request(user_id, _int_field(body, "guild") or 0)
        elif action == "answer":
            G.answer(user_id, _int_field(body, "user") or 0, bool(body.get("accept")))
        elif action == "leave":
            done = G.leave(user_id)
            notes.append("The guild was closed." if done == "closed" else "You left the guild.")
        elif action == "kick":
            G.kick(user_id, _int_field(body, "user") or 0)
        elif action == "role":
            G.set_role(user_id, _int_field(body, "user") or 0, str(body.get("role") or ""))
        elif action == "settings":
            G.settings(user_id, open_=body.get("open") if "open" in body else None)
        elif action == "rename":
            if G.rename(user_id, body.get("name"), body.get("tag")):
                notes.append("The guild's name changed.")
        elif action == "logo":                     # {"data": "data:image/...;base64,..."} (the page shrinks it first)
            import base64
            raw = str(body.get("data") or "")
            try:
                G.set_logo(user_id, base64.b64decode(raw.split(",", 1)[-1], validate=True))
            except ValueError:
                raise G.GuildError("That file isn't a picture.")
            notes.append("The guild's picture changed.")
        elif action == "donate":
            xp = G.donate(user_id, body.get("amount"))
            notes.append(f"Thanks! The guild got {xp:,} XP.")
        elif action in ("put_item", "take_item", "put_mon", "take_mon"):       # the storage: answers with it
            if action == "put_item":
                G.put_item(user_id, str(body.get("item") or ""), body.get("qty"))
            elif action == "take_item":
                G.take_item(user_id, str(body.get("item") or ""), body.get("qty"))
            elif action == "put_mon":
                mon = _int_field(body, "mon") or 0
                G.put_mon(user_id, mon, snap=await chat_mon(user_id, mon))
            else:
                G.take_mon(user_id, _int_field(body, "stored") or 0)
                notes.append("Sent to your box.")
            return web.json_response({"storage": G.storage(user_id, lang), "notes": [tr(n, lang) for n in notes]})
        else:
            return web.json_response({"messages": [tr("Bad request.", lang)]}, status=404)
    except G.GuildError as e:
        return web.json_response({"messages": [tr(str(e), lang)]}, status=400)
    return web.json_response({**await guild_page(user_id), "notes": [tr(n, lang) for n in notes]})


@need_user
async def dev_backup(request, user_id):
    """POST /api/dev/backup: a database backup right now (developers only), kept in backups/ with a private download
    link (backup.backup_with_link), so it never depends on Discord's 10 MB limit."""
    from pokebot import activity_dev as dev
    from pokebot.backup import backup_with_link, human_size
    from pokebot.web_auth import public_url
    if not dev.is_dev(user_id):
        return web.json_response({"error": "forbidden"}, status=403)
    url, size, stats = await backup_with_link(public_url(request))
    return web.json_response({"url": url, "size": human_size(size), **stats})


@need_user
async def dev_announce(request, user_id):
    """GET /api/dev/announce: the official Discord's pickers (announce.panel_json). POST {"routes": {kind: channel id
    or ""}} saves them, {"test": true} sends a test post to every picked channel. Developers only."""
    from pokebot import activity_dev as dev, announce as AN, verify as V
    if not dev.is_dev(user_id):
        return web.json_response({"error": "forbidden"}, status=403)
    if request.method == "POST":
        body = await _body(request)
        if not isinstance(body, dict):
            return web.json_response({"error": "bad request"}, status=400)
        if body.get("guild_category") is not None:                                # guild_channels.py
            from pokebot import guild_channels as GC
            GC.set_category(str(body["guild_category"])[:24])
            await GC.sync()
        if isinstance(body.get("routes"), dict):
            AN.set_routes({str(k): str(v or "")[:24] for k, v in body["routes"].items()})
            from pokebot.boards import refresh
            await refresh(force=True)                     # the live boards go up / move at once
        if body.get("test"):
            return web.json_response({**AN.panel_json(), "tested": await AN.test_posts()})
        if str(body.get("verify_setup") or "").isdigit():                      # verify.py: role, channel, permissions
            try:
                report = await V.setup_server(int(body["verify_setup"]), str(body.get("verify_channel") or "")[:24])
            except Exception as e:
                LOGGER.warning("verification setup failed: %s", e)
                report = {"ok": False, "error": "discord", "detail": str(e)[:200]}
            return web.json_response({**AN.panel_json(), "verify": V.panel_json(), "setup": report})
        if str(body.get("unverify") or "").isdigit():
            await V.unverify(int(body["unverify"]))
            return web.json_response({"links": V.links(), "verify": V.panel_json()})
    if request.query.get("links"):
        return web.json_response({"links": V.links()})
    return web.json_response({**AN.panel_json(), "verify": V.panel_json()})


async def backup_download(request):
    """GET /api/backup/<token>: a backup file by its private link (backup.share_link; expires, unguessable)."""
    import os
    from pokebot.backup import linked_file
    path = linked_file(request.match_info["token"])
    if path is None:
        return web.Response(status=404, text="This link expired. Make a new backup from the dev panel.")
    return web.FileResponse(path, headers={"Content-Disposition": f'attachment; filename="{os.path.basename(path)}"',
                                           "Cache-Control": "no-store"})


async def _start_warm(app):
    import asyncio
    app["warm_custom"] = asyncio.get_event_loop().create_task(warm_custom_sprites())   # in the background: no wait at boot


def add_routes(app):
    if dev_login_enabled():
        LOGGER.warning("WEB_DEV_LOGIN=1: the test login is on (only for requests made on this computer)")
    if hasattr(app, "on_startup"):                 # (the tests build the routes on a stand-in app)
        app.on_startup.append(_start_warm)
    app.router.add_get("/api/config", config)
    app.router.add_post("/api/token", token)
    app.router.add_get("/api/dev-login", dev_login)
    app.router.add_get("/api/me", me)
    app.router.add_get("/api/party", party)
    app.router.add_get("/api/box", box)
    app.router.add_get("/api/pokemon/{id}", pokemon)
    app.router.add_get("/api/badges", badges)
    app.router.add_get("/api/sprite", sprite)
    app.router.add_get("/api/market", market_view)
    app.router.add_get("/api/market/species", market_species)
    app.router.add_get("/api/market/fit", market_fit)
    app.router.add_post("/api/market/{what}", market_act)
    app.router.add_get("/api/missions", missions_view)
    app.router.add_post("/api/missions/boost", mission_boost)
    app.router.add_get("/api/raid", raid_view)
    app.router.add_post("/api/raid/{what}", raid_act)
    app.router.add_get("/api/bag", bag)
    app.router.add_post("/api/action", action)
    app.router.add_get("/api/routes", routes)
    app.router.add_get("/api/starters", starters)
    app.router.add_post("/api/lobby", lobby)
    app.router.add_post("/api/versus/challenge", versus_challenge)
    app.router.add_post("/api/versus/trade", versus_trade)
    app.router.add_get("/api/versus/find", versus_find)
    app.router.add_get("/api/friends", friends_view)
    app.router.add_post("/api/favorite", favorite)
    app.router.add_get("/api/breed", breed_view)
    app.router.add_post("/api/breed/{what}", breed_act)
    app.router.add_get("/api/quintetos", quintetos_options)
    app.router.add_post("/api/quintetos/edit", quintetos_edit)
    app.router.add_get("/api/pass", pass_view)
    app.router.add_get("/api/assistant", assistant_view)
    app.router.add_post("/api/assistant", assistant_ask)
    app.router.add_post("/api/assistant/{what}", assistant_ask)
    app.router.add_post("/api/pass/claim", pass_claim)
    app.router.add_post("/api/aura", set_aura)
    app.router.add_post("/api/type_item", set_type_item)
    app.router.add_post("/api/hunt", set_hunt)
    app.router.add_post("/api/autorelease", set_autorelease)
    app.router.add_post("/api/title", set_title)
    app.router.add_get("/api/titles", titles_view)
    app.router.add_post("/api/push/register", push_register)
    app.router.add_post("/api/played", played_beat)
    app.router.add_post("/api/ticket", ticket_send)
    app.router.add_post("/api/verify", verify_code)
    app.router.add_get("/api/hall", hall_view)
    app.router.add_get("/api/feed", feed_view)
    app.router.add_get("/api/profile/{id}", profile_view)
    app.router.add_post("/api/showcase", showcase_set)
    app.router.add_get("/api/showcase/looks", showcase_looks)
    app.router.add_get("/api/push/inbox", push_inbox)
    app.router.add_post("/api/settings/sprites", set_sprites)
    app.router.add_post("/api/settings/avatar", set_avatar)
    app.router.add_get("/api/trainer/{name}.png", trainer_png)
    app.router.add_get("/api/trainers", trainers_list)
    app.router.add_get("/api/music/{name}.mp3", music_mp3)
    app.router.add_get("/api/cry/{name}.mp3", cry_mp3)
    app.router.add_post("/api/settings/music", set_music)
    app.router.add_get("/api/teams", teams_view)
    app.router.add_get("/api/fight-status", fight_status)
    app.router.add_post("/api/teams/{what}", teams_act)
    app.router.add_post("/api/friends/{what}", friends_act)
    app.router.add_get("/api/chat", chat_view)
    app.router.add_get("/api/chat/who", chat_who)
    app.router.add_post("/api/chat", chat_send)
    app.router.add_get("/api/moves/{slot}", moves)
    app.router.add_get("/api/moves/{box:box}/{slot}", moves)
    app.router.add_get("/api/dex", dex)
    app.router.add_get("/api/dex/all", dex_all)
    app.router.add_get("/api/ability", ability)
    app.router.add_get("/api/info", info_lists)
    app.router.add_get("/api/info/who", info_who)
    app.router.add_get("/api/ranking", ranking)
    app.router.add_get("/api/play/state", play_state)
    app.router.add_post("/api/play/start", play_start)
    app.router.add_post("/api/play/press", play_press)
    app.router.add_post("/api/play/close-panel", play_close_panel)
    app.router.add_post("/api/play/next", play_next)
    app.router.add_post("/api/play/stop", play_stop)
    app.router.add_get("/api/play/image/{mid}/{ver}", play_image)
    app.router.add_get("/api/play/bg/{n}.png", play_background)
    app.router.add_get("/api/play/art/{name}.png", play_art)
    app.router.add_get("/api/dev", dev_panel)
    app.router.add_post("/api/dev", dev_run)
    app.router.add_post("/api/dev/backup", dev_backup)
    app.router.add_get("/api/dev/announce", dev_announce)
    app.router.add_post("/api/dev/announce", dev_announce)
    app.router.add_get("/api/guild", guild_view)
    app.router.add_post("/api/guild", guild_act)
    app.router.add_get("/api/guild/logo/{gid}", guild_logo)
    app.router.add_get("/api/casino", casino_view)
    app.router.add_post("/api/casino/{game}", casino_play)
    app.router.add_get("/api/backup/{token}", backup_download)
