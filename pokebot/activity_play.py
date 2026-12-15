"""Phase 3 of the Activity: battles. The Activity drives the bot's own battle screens (the very views Discord uses: wild
battles, legendaries, gym leaders, the world boss), so every rule, the AI, rewards, catching and
team preview are exactly the same.

How: a battle starts by running its command (`!explore`, `!gym brock`...) with stand-ins for Discord's channel,
messages and button presses. What the bot would have sent (text, the embed, the battle picture, buttons and menus) is
kept per player as a "screen"; the Activity shows it, and pressing a button there calls that same button's callback.
Private menus (the Pokemon list, the ball list) become a panel over the battle.

Exploring (`!explore <type>`) keeps going: when a battle ends without the player fleeing, the Activity
asks for the next one (`next_battle`) on the same type; only fleeing ends it (each battle starts with a healthy party,
so a blackout doesn't). A catch's Keep / Release comes first; closing it keeps the
Pokemon, like ignoring it in Discord.

Phase 5 (multiplayer): a player's "DMs" are their Activity screen (WebUser.create_dm), so trainer battles and ranked
battles (played in DMs) run unchanged, even against someone playing in Discord. A message can be shared by two
screens (Screen.mirror): a challenge or a trade both players see and answer.

A battle left alone in the Activity ends like an ignored Discord battle (the view's on_timeout) after IDLE_TIMEOUT.
Battles started here survive a restart and a closed app: battle_store saves them with their Activity players
(web_users) and brings them back on the player's screen (at the start, or ensure_resumed when they come back).
"""

from __future__ import annotations

import asyncio
import itertools
import re
import secrets
import time

import discord

from pokebot.bot import bot
from pokebot.checks import ACTIVE_BATTLES, TRADES
from pokebot.config import LOGGER
from pokebot.i18n import tr
from pokebot.webctx import mark as mark_activity

IDLE_TIMEOUT = 15 * 60
SCREENS = {}                            # user id -> Screen
_ids = itertools.count(1)

# what the Activity may start: command -> its arguments, in order
START_COMMANDS = {"battle": ("slot",), "explore": ("route_name", "slot"), "legendary": ("slot",),
                  "boss": ("slot",), "gym": ("leader", "slot"), "ranked": ("action",),
                  "devbattle": ("pokemon", "level"), "testgym": ("leader", "mode")}
DEV_ONLY = ("devbattle", "testgym")


def remember_route(user_id, key):
    """The last Explore route (user_settings "last_route"): the Explore page starts on it (/api/me "last_route")."""
    from pokebot.database import db
    from pokebot.wild import find_route
    route = find_route(key)
    if not route:
        return
    with db() as conn:
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, 'last_route', ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (user_id, route["key"]))                # the developer panel's test battle (activity_dev.py)


LOOPING = ("explore",)                 # starts again by itself until the player flees


# ---------------------------------------------------------------------------------------------- stand-ins for Discord
class WebMessage:
    def __init__(self, screen, kind):
        self.screen, self.kind, self.id = screen, kind, next(_ids)
        self.watchers = {screen}           # screens showing this message (two for a shared challenge / trade)
        self.edited = time.time()
        self.key = secrets.token_urlsafe(12)            # the picture's address carries it (an <img> sends no login)
        self.content, self.embed, self.view = None, None, None
        self.battle = None                  # the battle shown here (kept when the finished battle drops its buttons)
        self.image, self.image_ext, self.version, self.deleted = None, None, 0, False
        self.channel = screen.channel

    def apply(self, content=..., embed=..., view=..., file=None, attachments=..., **_):
        if content is not ...:
            self.content = content
        if embed is not ...:
            self.embed = embed
        if view is not ...:
            self.view = view
            if view is not None and hasattr(view, "over"):
                self.battle = view
            elif hasattr(getattr(view, "battle", None), "over"):      # a trainer battle's controls (SidePanel)
                self.battle = view.battle
        if self.battle is not None:                      # the Activity's battle log keeps every turn
            from pokebot.activity_scene import record_log
            record_log(self.battle)
        files = [file] if file is not None else (attachments if attachments is not ... else None)
        if files is not None:
            self.image = None
            for f in files:
                if isinstance(f, discord.File):
                    fp = f.fp
                    fp.seek(0)
                    self.image = fp.read()
                    self.image_ext = f.filename.rsplit(".", 1)[-1].lower()
        self.version += 1

    async def edit(self, **kw):
        self.apply(**kw)
        self.edited = time.time()
        for screen in self.watchers:
            screen.touch()
        return self

    async def delete(self):
        self.deleted = True
        for screen in self.watchers:
            if screen.panel is self:
                screen.panel = None

    def get_partial_message(self, *_):
        return self


class WebChannel:
    id = 0
    guild = None

    def __init__(self, screen):
        self.screen = screen

    async def send(self, content=None, embed=None, view=None, file=None, **kw):
        return self.screen.post(content=content, embed=embed, view=view, file=file)

    def typing(self):
        return _Typing()


class _Typing:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False


class WebUser:
    bot = False

    def __init__(self, user_id, name, screen=None):
        self.id, self.name, self.display_name, self.mention = user_id, name, name, f"<@{user_id}>"
        self.global_name, self.screen = name, screen

    async def create_dm(self):
        """The player's private messages: their Activity screen."""
        return self.screen.channel


class WebResponse:
    def __init__(self, inter):
        self.inter, self.done = inter, False

    def is_done(self):
        return self.done

    async def defer(self, **_):
        self.done = True

    async def send_message(self, content=None, embed=None, view=None, file=None, **_):
        self.done = True
        self.inter.original = self.inter.screen.post(content=content, embed=embed, view=view, file=file, private=True)

    async def edit_message(self, **kw):
        self.done = True
        await self.inter.message.edit(**kw)


class WebFollowup:
    def __init__(self, inter):
        self.inter = inter

    async def send(self, content=None, embed=None, view=None, file=None, **_):
        return self.inter.screen.post(content=content, embed=embed, view=view, file=file, private=True)


class WebInteraction:
    """A button press / menu choice made in the Activity."""

    def __init__(self, screen, message, values=None, custom_id=None):
        self.id = next(_ids)
        self.screen, self.message = screen, message
        self.user, self.channel, self.guild = screen.user, screen.channel, None
        self.data = {"values": list(values or []), "custom_id": custom_id}
        # Discord attaches the player's language to every button press and the bot remembers it; here, keep the one the
        # Activity already uses (no locale would read as English and switch the player's language)
        from pokebot.i18n import get_pref
        self.locale = {"es": "es-419", "en": "en-US"}[get_pref(screen.user.id)[0] or "es"]
        self.original = None
        self.response, self.followup = WebResponse(self), WebFollowup(self)

    async def original_response(self):
        return self.original or self.message

    async def edit_original_response(self, **kw):
        await (self.original or self.message).edit(**kw)

    async def delete_original_response(self):
        await (self.original or self.message).delete()


class WebCtx:
    """What a command needs from `ctx` when the Activity runs it."""

    def __init__(self, screen):
        self.screen, self.author, self.channel, self.guild, self.interaction = screen, screen.user, screen.channel, None, None
        self.message = type("M", (), {"mentions": ()})()

    async def send(self, content=None, embed=None, view=None, file=None, **kw):
        return self.screen.post(content=content, embed=embed, view=view, file=file)

    def typing(self):
        return _Typing()


# ---------------------------------------------------------------------------------------------- one player's screen
class Screen:
    def __init__(self, user_id, name):
        self.user = WebUser(user_id, name, self)
        self.channel = WebChannel(self)
        self.main, self.panel, self.notes = None, None, []
        self.hunt = None                    # {"command", "args"} while exploring: battles follow one another
        self.lock = asyncio.Lock()
        self.last = time.time()

    def touch(self):
        self.last = time.time()

    def post(self, content=None, embed=None, view=None, file=None, private=False):
        """A message the bot sends: one with a view becomes the main screen (or, from a menu button, the panel over it);
        plain text becomes a note."""
        self.touch()
        if view is None and embed is None and file is None:
            if content:
                self.notes.append(str(content))
            return WebMessage(self, "note")
        msg = WebMessage(self, "panel" if private and self.main is not None else "main")
        msg.apply(content=content, embed=embed, view=view, file=file)
        if msg.kind == "panel":
            self.panel = msg
        else:
            self.main, self.panel = msg, None
        return msg

    def mirror(self, msg):
        """Shows another player's message (a challenge, a trade) as this screen's main one."""
        msg.watchers.add(self)
        self.main, self.panel, self.hunt = msg, None, None
        self.touch()

    def find(self, message_id):
        for msg in (self.main, self.panel):
            if msg is not None and msg.id == message_id and not msg.deleted:
                return msg
        return None


def screen_for(user_id, name):
    screen = SCREENS.get(user_id)
    if screen is None:
        screen = SCREENS[user_id] = Screen(user_id, name)
    return screen


_RESUMING = {}                          # user id -> lock: one resume at a time per player


async def ensure_resumed(user_id):
    """A battle of this player that was put away (the app closed for a while, or the bot restarted) comes back on their
    screen. Returns True when one did."""
    screen = SCREENS.get(user_id)
    if screen is not None and in_battle(screen):
        return False
    lock = _RESUMING.setdefault(user_id, asyncio.Lock())
    async with lock:
        screen = SCREENS.get(user_id)
        if screen is not None and in_battle(screen):
            return False
        from pokebot.battle_store import resume_for
        try:
            return await resume_for(user_id) is not None
        except Exception as e:
            LOGGER.warning("Activity: bringing back the battle of %s failed: %s", user_id, e)
            return False


def in_battle(screen):
    battle = getattr(screen.main, "battle", None)
    return battle is not None and not battle.over


def panel_pending(screen):
    """A private screen still waiting for an answer (e.g. Keep / Release after a catch)."""
    panel = screen.panel
    view = getattr(panel, "view", None) if panel is not None and not panel.deleted else None
    if view is None or getattr(view, "done", False):
        return False
    return any(not getattr(c, "disabled", False) for c in getattr(view, "children", []))


def exploring(user_id):
    """The player is in the explore loop (the next battle starts by itself once one ends)."""
    screen = SCREENS.get(user_id)
    return bool(screen is not None and screen.hunt)


def hunt_ready(screen):
    """Exploring, and the last battle is over with nothing left to answer: time for the next one."""
    view = getattr(screen.main, "battle", None)
    return (screen.hunt is not None and view is not None and getattr(view, "over", False) and not panel_pending(screen))


# ---------------------------------------------------------------------------------------------- what the Activity sees
MENTION = re.compile(r"<@!?(\d+)>")


def names(text):
    """<@123> mentions as the trainer's name (the Activity has no mentions)."""
    if not text or "<@" not in text:
        return text
    from pokebot.activity_actions import trainer_name
    return MENTION.sub(lambda m: f"**{trainer_name(int(m.group(1)))}**", text)


VIEW_KINDS = {"TradeView": "trade", "ChallengeView": "challenge", "QueueView": "queue", "PvPBattleView": "pvp",
              "RankedBattleView": "pvp", "SidePanel": "pvp"}


def _embed_json(embed, lang):
    if embed is None:
        return None
    from pokebot.activity_scene import opposing
    t = lambda s: opposing(names(tr(s, lang)), lang) if s else s
    return {"title": t(embed.title), "description": t(embed.description),
            "author": t(getattr(embed.author, "name", None)), "footer": t(getattr(embed.footer, "text", None)),
            "fields": [{"name": t(f.name), "value": t(f.value)} for f in embed.fields],
            "color": embed.color.value if getattr(embed, "color", None) is not None and hasattr(embed.color, "value") else None}


def _move_facts(attacker, move, lang, foe=None, field=None):
    """What a move button shows besides its type (Showdown style): its name, category, power, accuracy and PP. The power
    is the one it would hit with right now (damage.shown_power: Gyro Ball's speeds, Low Kick's weight, Hex on a
    statused foe, Facade, Acrobatics, abilities like Technician, items, terrain...); "base" keeps the listed one. What
    the player can't see of the foe (its Speed stat, an unrevealed ability, an unseen item) makes it a range: "power"
    the lowest, "power_max" the highest (hints.power_range). Both count STAB in ("stab": the multiplier when not 1), so a
    move's number is what it is really worth on this Pokemon (Tera's 60 floor x Tera STAB...)."""
    from pokebot.movedata import max_pp, pp_left
    base = move.get("power") or None
    power = top = base
    if foe is not None and move.get("class") != "status" and foe.get("current_hp", 0) > 0:
        try:                                         # what the player can't know about the foe makes it a range
            from pokebot.engine.hints import power_range
            power, top = power_range(attacker, foe, move, field) or (base, base)
        except Exception as e:                       # a power that can't be worked out shows the listed one
            LOGGER.warning("Activity: shown power failed for %s (%s)", move.get("slug"), e)
    stab = 1.0
    if power and move.get("class") != "status":
        try:                                         # STAB counted in, as the damage formula does (x1.5, Tera, Adaptability)
            from pokebot.engine.core import move_type_for
            from pokebot.engine.damage import stab_of
            stab = stab_of(attacker, move_type_for(attacker, move, field or {}))[0]
        except Exception as e:                       # noqa: BLE001
            LOGGER.warning("Activity: STAB failed for %s (%s)", move.get("slug"), e)
    if stab != 1.0:
        power = round(power * stab)
        top = round(top * stab) if top else top
    return {"name": tr(move.get("name") or "", lang), "cls": move.get("class"), "power": power, "base": base,
            "stab": stab if stab != 1.0 else None,
            "power_max": top if top and top != power else None,
            "acc": move.get("accuracy"), "pp": pp_left(attacker, move), "max_pp": max_pp(move), "desc": _desc(move, lang)}


def _desc(move, lang):
    """The move's effect in a few words (the button's ⓘ tip), "" when it only deals damage."""
    try:
        from pokebot.activity_api import move_desc
        return move_desc(move.get("slug") or "", lang) if move.get("slug") else ""
    except Exception as e:                           # noqa: BLE001 - a tip never breaks the screen
        LOGGER.warning("Activity: move description failed for %s (%s)", move.get("slug"), e)
        return ""


GIMMICKS = ("Mega Evolve", "Ultra Burst", "Terastallize", "Z-Move")      # the battle's toggles (": ON" when armed)
SWITCH_PLACEHOLDERS = ("Switch Pokemon", "Choose your next Pokemon!")   # PvP's own switch menus (on the screen itself)


def switch_item(view, item):
    """Is this component how the player switches? (the battle's "Pokemon" button that opens the party menu, or PvP's
    switch menu): the Activity draws a row of the party under the moves instead (`switch` in press)."""
    if isinstance(item, discord.ui.Button):
        cb = getattr(view, "open_switch", None)
        return cb is not None and item.callback == cb
    return isinstance(item, discord.ui.Select) and (item.placeholder or "") in SWITCH_PLACEHOLDERS


def _components_json(view, lang):
    out = []
    for item in getattr(view, "children", []) if view is not None else []:
        if isinstance(item, discord.ui.Button):
            out.append({"id": item.custom_id, "type": "button", "label": tr(item.label or "", lang),
                        "style": item.style.name, "disabled": item.disabled, "row": item.row})
            if (item.label or "").startswith(GIMMICKS):      # Mega / Tera / Z: a small toggle next to the moves
                out[-1]["gimmick"] = True
            if switch_item(view, item):
                out[-1]["switch"] = [o.value for o in view.switch_options()] if not item.disabled else []
                out[-1]["forced"] = bool(getattr(view, "must_switch", False))
            hint = getattr(item, "hint", None)
            if hint:                                  # a move: its type now, its effectiveness, a known immunity
                try:
                    from pokebot.engine.hints import move_hint
                    out[-1]["move"] = {**move_hint(*hint), **_move_facts(hint[0], hint[2], lang, hint[1], hint[3])}
                except Exception as e:                # a hint never breaks the screen
                    LOGGER.warning("Activity: move hint failed (%s)", e)
        elif isinstance(item, discord.ui.Select):
            out.append({"id": item.custom_id, "type": "select", "placeholder": tr(item.placeholder or "", lang),
                        "disabled": item.disabled, "row": item.row,
                        "options": [{"label": tr(o.label, lang), "value": o.value,
                                     "description": tr(o.description, lang) if o.description else None, "default": o.default}
                                    for o in item.options]})
            if switch_item(view, item):
                out[-1]["switch"] = [] if item.disabled else [o.value for o in item.options]
                out[-1]["forced"] = item.placeholder == "Choose your next Pokemon!"
    return out


def _message_json(msg, lang, viewer_id=None):
    if msg is None or msg.deleted:
        return None
    view = msg.view
    finished = view is None or (hasattr(view, "over") and view.over) or (view.is_finished() if hasattr(view, "is_finished") else False)
    kind = VIEW_KINDS.get(type(view).__name__) or VIEW_KINDS.get(type(msg.battle).__name__ if msg.battle else "")
    scene, embed = _scene(msg, viewer_id, lang), _embed_json(msg.embed, lang)
    if scene is not None and embed and kind != "pvp":
        embed["title"] = None     # "Pikachu vs Pidgey": the Pokemon out when the turn ENDED, named before its switch plays
    return {"id": msg.id, "version": msg.version, "content": names(tr(msg.content, lang)) if msg.content else None,
            "kind": kind, "shared": len(msg.watchers) > 1,
            "trade_open": kind == "trade" and view.session.accepted and not view.session.done,
            "embed": embed,
            "image": f"/api/play/image/{msg.id}/{msg.version}?k={msg.key}" if msg.image else None,
            "scene": scene, "preview": _preview(msg, viewer_id, lang),
            "components": [] if finished and view is not None and not view.children else _components_json(view, lang)}


def _scene(msg, viewer_id, lang):
    """The battle as data for the Activity to draw (activity_scene.py); never breaks the screen."""
    if msg.battle is None:
        return None
    try:
        from pokebot.activity_scene import scene_json
        return scene_json(msg, viewer_id, lang)
    except Exception as e:
        LOGGER.warning("Activity: battle scene failed (%s), showing the picture", e)
        return None


def _preview(msg, viewer_id, lang):
    """A team preview as data (activity_scene.preview_json); never breaks the screen (the picture stays)."""
    try:
        from pokebot.activity_scene import preview_json
        return preview_json(msg, viewer_id, lang)
    except Exception as e:
        LOGGER.warning("Activity: team preview failed (%s), showing the picture", e)
        return None


def collect_loot(screen, drops=False):
    """Exploring: the battle on screen counts as met; its drops join the session's list only once the next battle starts
    (drops=True), so the list never gives away a catch before its animation has played out."""
    view = getattr(screen.main, "battle", None)
    if screen.hunt is None or view is None or view.__dict__.get("_drops_counted"):
        return
    if not view.__dict__.get("_battle_counted"):               # each wild Pokemon met this session (and legendaries)
        view._battle_counted = True
        screen.hunt["battled"] = screen.hunt.get("battled", 0) + 1
        if (getattr(view, "opp", None) or {}).get("is_legendary"):
            screen.hunt["legends"] = screen.hunt.get("legends", 0) + 1
    if not drops or not getattr(view, "over", False):
        return
    view._drops_counted = True
    bag = screen.hunt.setdefault("loot", {})
    for slug, tier, *qty in view.__dict__.get("_drops", []):
        entry = bag.setdefault(slug, {"slug": slug, "tier": tier, "qty": 0})
        entry["qty"] += (qty[0] if qty else 1)


def loot_json(screen, lang):
    """The explore session's items, rarest first: [{"name", "tier", "tier_label", "qty"}]."""
    from pokebot.items import item_name
    from pokebot.loot import RARITIES, RARITY_NAMES
    bag = (screen.hunt or {}).get("loot") or {}
    rows = sorted(bag.values(), key=lambda e: (-RARITIES.index(e["tier"]) if e["tier"] in RARITIES else 0,
                                               item_name(e["slug"])))
    return [{"name": tr(item_name(e["slug"]), lang), "tier": e["tier"], "qty": e["qty"],
             "tier_label": tr(RARITY_NAMES.get(e["tier"], e["tier"]), lang)} for e in rows]


def hunt_missions(screen, lang):
    """Exploring a type: the unfinished missions whose line (or legendary) is of that type, with their progress."""
    if not screen.hunt:
        return []
    try:
        import json as _json
        from pokebot.api import species_label
        from pokebot.missions import current
        from pokebot.wild import find_route
        route = find_route((screen.hunt.get("params") or {}).get("route_name") or "") or {}
        types = set(route.get("types") or [])
        if not types:
            return []
        daily, weekly = current(screen.user.id)
        out = []
        for r in [*weekly, *daily]:
            info = _json.loads(r["params"])
            if r["done"] or not types & set(info.get("types") or []):
                continue
            out.append({"name": tr(species_label(info.get("base") or "?"), lang), "progress": r["progress"], "goal": r["goal"],
                        "legend": r["kind"] == "catch_legend", "weekly": r["period"].startswith("w:")})
        return out
    except Exception as e:                          # never breaks the screen
        LOGGER.warning("Activity: hunt missions failed (%s)", e)
        return []


def state_json(screen, lang):
    notes, screen.notes = screen.notes, []
    uid = screen.user.id
    collect_loot(screen)
    return {"main": _message_json(screen.main, lang, uid), "panel": _message_json(screen.panel, lang, uid),
            "notes": [names(tr(n, lang)) for n in notes], "in_battle": in_battle(screen),
            "hunt": screen.hunt["command"] if screen.hunt else None, "next": hunt_ready(screen),
            "loot": loot_json(screen, lang),
            "hunt_count": {"battled": (screen.hunt or {}).get("battled", 0), "legends": (screen.hunt or {}).get("legends", 0)},
            "hunt_missions": hunt_missions(screen, lang)}


# ---------------------------------------------------------------------------------------------- actions
async def start(user_id, name, command, args, lang):
    """Starts a battle through its command. Returns (status, state)."""
    mark_activity()
    if command not in START_COMMANDS:
        return 400, {"notes": ["Unknown command."]}
    if command in DEV_ONLY:
        from pokebot.config import DEV_IDS
        if user_id not in DEV_IDS:
            return 403, {"notes": ["Developers only."]}
    await ensure_resumed(user_id)                       # a battle left open comes first
    screen = screen_for(user_id, name)
    async with screen.lock:
        if in_battle(screen):
            return 409, {**state_json(screen, lang), "notes": [tr("You're already in a battle! Finish it (or wait for it "
                                                                   "to time out) first.", lang)]}
        if user_id in ACTIVE_BATTLES or user_id in TRADES:
            return 409, {"notes": [tr("Finish your current battle or trade first!", lang)], "main": None, "panel": None}
        await settle_panel(screen)
        params = {k: (str(args.get(k)).strip()[:40] if args.get(k) not in (None, "") else None)
                  for k in START_COMMANDS[command]}
        screen.hunt = {"command": command, "params": params} if command in LOOPING else None
        if command == "explore" and params.get("route_name"):     # Explore opens on this route next time (any device)
            remember_route(user_id, params["route_name"])
        await _run(screen, command, params)
        return 200, state_json(screen, lang)


async def _run(screen, command, params):
    screen.main, screen.panel = None, None
    try:
        if command in DEV_ONLY:                             # dev commands take plain words
            await bot.get_command(command).callback(WebCtx(screen), *[v for v in params.values() if v])
        else:
            await bot.get_command(command).callback(WebCtx(screen), **params)
    except TypeError:                                       # e.g. a required argument left empty
        screen.notes.append("That doesn't look right. Check the values and try again.")
    except Exception as e:
        LOGGER.error("Activity: %s failed", command, exc_info=e)
        screen.notes.append("Error starting battle. Please try again.")
    if not in_battle(screen):                              # it didn't start (bad type, no party...): stop exploring
        screen.hunt = None


async def next_battle(user_id, name, lang):
    """The next battle while exploring. Returns (status, state)."""
    mark_activity()
    screen = screen_for(user_id, name)
    async with screen.lock:
        if not hunt_ready(screen):
            return 409, state_json(screen, lang)
        if user_id in ACTIVE_BATTLES or user_id in TRADES:
            screen.hunt = None
            screen.notes.append("Finish your current battle or trade first!")
            return 409, state_json(screen, lang)
        panel = screen.panel
        if panel is not None and not panel.deleted and panel.content:      # e.g. "Pikachu joined your Party!"
            screen.notes.append(panel.content)
        note = getattr(getattr(screen.main, "battle", None), "catch_note", None)
        if note:                                                           # the last catch's IVs / nature: a toast
            screen.notes.append(note)
        collect_loot(screen, drops=True)
        screen.touch()
        await _run(screen, screen.hunt["command"], screen.hunt["params"])
        return 200, state_json(screen, lang)


def stop_hunt(user_id):
    screen = SCREENS.get(user_id)
    if screen is not None:
        screen.hunt = None


async def press(user_id, name, message_id, component_id, values, lang):
    """A button press / menu choice on the player's screen. Returns (status, state)."""
    mark_activity()
    screen = screen_for(user_id, name)
    async with screen.lock:
        msg = screen.find(message_id)
        if component_id == "switch":                        # the party row under the moves: one tap, one switch
            return await _switch(screen, msg, values, lang)
        if component_id == "order":                         # team preview with Illusion: the whole order, lead first
            return await _order(screen, msg, values, lang)
        item = next((c for c in getattr(getattr(msg, "view", None), "children", []) if c.custom_id == component_id), None)
        if msg is None or item is None or getattr(item, "disabled", False):
            screen.notes.append("That button is out of date.")
            return 409, state_json(screen, lang)
        if isinstance(item, discord.ui.Select):
            allowed = {o.value for o in item.options}
            values = [v for v in (values or []) if v in allowed][:max(1, item.max_values)]
            if not values:
                return 400, state_json(screen, lang)
        screen.touch()
        view = msg.view
        fled = getattr(view, "flee_callback", None) is not None and item.callback == view.flee_callback
        inter = WebInteraction(screen, msg, values, component_id)
        menu, version = screen.panel, getattr(screen.main, "version", None)
        try:
            await view.interaction_check(inter)
            await item.callback(inter)
        except Exception as e:
            LOGGER.error("Activity: a button failed", exc_info=e)
            screen.notes.append("Something went wrong. Please try again.")
        drop_stale_menu(screen, msg, menu, version)
        if fled:
            screen.hunt = None                              # only fleeing ends a loop (a blackout doesn't)
        return 200, state_json(screen, lang)


async def _switch(screen, msg, values, lang):
    """A Pokemon picked in the switch row: PvP's switch menu takes it as it is; elsewhere the "Pokemon" button opens the
    party menu and its choice is made at once (the same callbacks a Discord player goes through, the same checks)."""
    view = getattr(msg, "view", None)
    item = next((c for c in getattr(view, "children", []) if switch_item(view, c) and not c.disabled), None)
    value = str((values or [""])[0])
    if item is None:
        screen.notes.append("That button is out of date.")
        return 409, state_json(screen, lang)
    screen.touch()
    try:
        await view.interaction_check(WebInteraction(screen, msg, [], item.custom_id))
        if isinstance(item, discord.ui.Button):
            menu_before = screen.panel
            await item.callback(WebInteraction(screen, msg, [], item.custom_id))
            panel = screen.panel if screen.panel is not menu_before else None
            select = next((c for c in getattr(getattr(panel, "view", None), "children", [])
                           if isinstance(c, discord.ui.Select)), None)
            if select is None or value not in {o.value for o in select.options}:
                if panel is not None:
                    panel.deleted = True
                    screen.panel = None
                return 400, state_json(screen, lang)
            await select.callback(WebInteraction(screen, panel, [value], select.custom_id))
            if screen.panel is panel:                       # the menu is done with: it never stays open
                panel.deleted = True
                screen.panel = None
        else:
            if value not in {o.value for o in item.options}:
                return 400, state_json(screen, lang)
            await item.callback(WebInteraction(screen, msg, [value], item.custom_id))
    except Exception as e:
        LOGGER.error("Activity: a switch failed", exc_info=e)
        screen.notes.append("Something went wrong. Please try again.")
    return 200, state_json(screen, lang)


async def _order(screen, msg, values, lang):
    """A team preview's whole order (only offered with an Illusion user: Zoroark looks like the last one). The first is
    the lead, chosen through the lead menu as usual; the order is kept for the battle's start (PreviewFightView.order,
    PvP's `orders`, applied in open_battle)."""
    from pokebot.activity_scene import LEAD_PLACEHOLDER
    view = getattr(msg, "view", None)
    select = next((c for c in getattr(view, "children", []) if isinstance(c, discord.ui.Select)
                   and c.placeholder == LEAD_PLACEHOLDER and not c.disabled), None)
    allowed = [o.value for o in select.options] if select is not None else []
    picked = [v for i, v in enumerate(str(x) for x in values or []) if v in allowed and v not in values[:i]]
    if select is None or not picked:
        return (409 if select is None else 400), state_json(screen, lang)
    order = picked + [v for v in allowed if v not in picked]
    battle = getattr(view, "battle", None)
    if battle is not None and hasattr(view, "side"):
        if view.side in getattr(battle, "leads", {}):          # already chose: too late to reorder
            return 409, state_json(screen, lang)
        battle.__dict__.setdefault("orders", {})[view.side] = [int(v) for v in order]
    else:
        view.order = [int(v) for v in order]
    screen.touch()
    try:
        await view.interaction_check(WebInteraction(screen, msg, [], select.custom_id))
        await select.callback(WebInteraction(screen, msg, [order[0]], select.custom_id))
    except Exception as e:
        LOGGER.error("Activity: a team order failed", exc_info=e)
        screen.notes.append("Something went wrong. Please try again.")
    return 200, state_json(screen, lang)


def drop_stale_menu(screen, pressed, menu, version):
    """A battle's menu (the ball list, the party: a MenuPanel) left open while the battle moved on from its main screen
    (Catch, the last ball, a move...) is out of date: it goes, or it would show up again over the next turn."""
    from pokebot.views.wild_battle import MenuPanel
    if menu is None or pressed is menu or screen.panel is not menu or not isinstance(menu.view, MenuPanel):
        return
    if screen.main is not None and getattr(screen.main, "version", None) != version:
        menu.deleted = True
        screen.panel = None


async def settle_panel(screen):
    """A catch's Keep / Release closed without an answer keeps the Pokemon (like ignoring it in Discord): it is never
    lost."""
    view = getattr(screen.panel, "view", None)
    if view is not None and panel_pending(screen) and hasattr(view, "caught") and hasattr(view, "on_timeout"):
        try:
            await view.on_timeout()
        except Exception as e:
            LOGGER.warning("Activity: keeping a caught Pokemon failed: %s", e)


async def close_panel(user_id):
    mark_activity()
    screen = SCREENS.get(user_id)
    if screen is not None and screen.panel is not None:
        async with screen.lock:
            await settle_panel(screen)
            screen.panel = None


async def sweep(now=None):
    """Forgets screens left alone for IDLE_TIMEOUT. A battle on one isn't ended: it is put away, still saved
    (battle_store.park), and comes back when the player opens the game again (ensure_resumed). A trainer battle stays
    in memory: the other trainer and its turn timer go on."""
    mark_activity()
    now = now if now is not None else time.time()
    for user_id, screen in list(SCREENS.items()):
        if now - screen.last < IDLE_TIMEOUT:
            continue
        await settle_panel(screen)
        battle = getattr(screen.main, "battle", None)
        if in_battle(screen):
            if hasattr(battle, "users"):                    # a trainer battle: it decides by its own timer
                continue
            if hasattr(battle, "persist_key"):
                try:
                    from pokebot.battle_store import park
                    park(battle)
                except Exception as e:
                    LOGGER.warning("Activity: putting away an idle battle failed: %s", e)
            elif hasattr(battle, "on_timeout"):             # a battle that can't be saved ends like before
                try:
                    await battle.on_timeout()
                except Exception as e:
                    LOGGER.warning("Activity: closing an idle battle failed: %s", e)
        SCREENS.pop(user_id, None)


async def sweeper():
    while True:
        await asyncio.sleep(60)
        try:
            await sweep()
            from pokebot.activity_versus import expire
            await expire()
            from pokebot.activity_api import purge_sessions
            purge_sessions()
        except Exception as e:
            LOGGER.warning("Activity sweeper: %s", e)


def image_of(message_id, key):
    """A battle picture, found by its message id and that message's secret key."""
    for screen in SCREENS.values():
        msg = screen.find(message_id)
        if msg is not None and msg.image and secrets.compare_digest(msg.key, key or ""):
            return msg.image, ("image/gif" if msg.image_ext == "gif" else "image/png")
    return None, None

