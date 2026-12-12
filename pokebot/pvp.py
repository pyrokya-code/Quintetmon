"""Trainer battles (!challenge): PvPBattleView and the challenge flow."""

from __future__ import annotations

import asyncio
import io
import random
import re
import time

import discord
from discord.ext import commands

from pokebot.i18n import LocalizedView, use_user
from pokebot.battle_items import apply_on_entry_item
from pokebot.bot import bot
from pokebot.builder import OWNED_COLS, apply_battle_level, attach_forms, move_label, pokemon_from_row
from pokebot.battle_store import drop_battle, resumable, save_battle
from pokebot.checks import ACTIVE_BATTLES, TRADES, not_busy
from pokebot.config import LOGGER
from pokebot.database import db
from pokebot.engine.ai import describe_field, new_field, trim_log
from pokebot.engine.hints import gimmick_preview
from pokebot.engine.core import (
    announce_faints,
    FLEE_EVENTS,
    FORCE_EVENT,
    PASS_KEYS,
    PIVOT_EVENT,
    STRUGGLE,
    apply_on_entry_abilities,
    can_mega,
    can_tera,
    is_trapped,
    is_ultra_burst,
    mega_evolve,
    on_switch_out,
    refresh_gas,
    reset_volatile,
    side_key,
    terastallize,
)
from pokebot.engine.damage import effective_speed
from pokebot.engine.restrictions import LOCKED_TEXT, apply_hazards, is_locked_in, locked_move, usable_moves, z_base_moves
from pokebot.engine.status_moves import execute_move
from pokebot.engine.turn import begin_turn, continue_after_force, end_turn, play_turn, resume_turn
from pokebot.gamedata import TYPE_BUTTON_STYLES
from pokebot.i18n import tr
from pokebot.zmoves import can_z, z_label, z_move_for, z_options
from pokebot.rendering import ARENA_THEMES, load_sprite, render_battle_scene, render_team_preview, reveal_abilities


PVP_TURN_SECONDS = 120       # time each player gets to act every turn; whoever is idle forfeits


PVP_WIN_COINS = 0            # kept at 0 on purpose: with coin rewards two friends could farm each other


SIDES = ("player", "opp")    # "player" = the challenger, "opp" = the challenged trainer


CHALLENGES = {}              # challenger id -> ChallengeView while a challenge is waiting for an answer


def other_side(side_name):
    return "opp" if side_name == "player" else "player"


# ---- point of view ----------------------------------------------------------------------------------------
# Each trainer reads the battle from their own side, so names can't be fixed text: a Pokemon's label is stored with an
# invisible side mark, and pov_text() turns the log into "Gengar" for your own Pokemon and "Gengar (rival)" for the
# rival's, without the owner's name. Side names in texts ("Reflect wore off on ... side") work the same way.
_OPEN, _MID, _CLOSE, _SIDE = "⁠", "⁡", "⁢", "⁣"
_LABEL_RE = re.compile(f"{_OPEN}(player|opp){_MID}(.*?){_CLOSE}", re.S)
_SIDE_RE = re.compile(f"{_OPEN}(player|opp){_SIDE}")


def mark_label(side_name, label):
    """The label with its side mark (idempotent: an already marked label is re-marked for this side)."""
    return f"{_OPEN}{side_name}{_MID}{plain_text(label)}{_CLOSE}"


def side_mark(side_name):
    return f"{_OPEN}{side_name}{_SIDE}"


def pov_text(text, viewer):
    """`text` as `viewer` ("player" / "opp") reads it."""
    text = _LABEL_RE.sub(lambda m: m.group(2) if m.group(1) == viewer else f"{m.group(2)} (rival)", text)
    return _SIDE_RE.sub(lambda m: "your" if m.group(1) == viewer else "the rival's", text)


def plain_text(text):
    """`text` without marks (names only), e.g. for the battle image."""
    return _SIDE_RE.sub("the", _LABEL_RE.sub(lambda m: m.group(2), str(text)))


def new_field_pvp(party_a, party_b, tag_a=None, tag_b=None):
    field = new_field(party_a, party_b[0])
    field["parties"]["opp"] = party_b
    field["pvp"] = True
    field["names"] = {"player": side_mark("player"), "opp": side_mark("opp")}
    return field


def field_for(field, viewer):
    """The field as `viewer` sees it: their side is always "player" (bottom of the image, "Your side" in the text)."""
    names = {"player": "Your", "opp": "Rival's"}
    if viewer == "player":
        return {**field, "names": names, "pvp": False, "hide_foe": True}
    swap = lambda d: {"player": d["opp"], "opp": d["player"]}
    return {**field, "sides": swap(field["sides"]), "active": swap(field["active"]), "parties": swap(field["parties"]),
            "names": names, "pvp": False, "hide_foe": True}


class DMFailed(Exception):
    """A trainer's DMs are closed: the battle can't be sent to them."""

    def __init__(self, side_name):
        super().__init__(side_name)
        self.side = side_name


def single_move_turn(att, dfn, move, log, field):
    """One side attacks while the other one switched this turn (switches always go first)."""
    player, opp = (att, dfn) if side_key(att) == "player" else (dfn, att)
    begin_turn(player, opp, field)
    if att["current_hp"] > 0 and dfn["current_hp"] > 0:
        move = locked_move(att, move)
        att["chosen_move"] = move
        execute_move(att, dfn, move, log, field)
        if field["events"] & FLEE_EVENTS:
            return
        if field["events"] & set(FORCE_EVENT.values()):
            field["after_force"] = (None, None)             # the view drags the Pokemon out, then the turn ends
            return
        if PIVOT_EVENT[side_key(att)] in field["events"]:
            field["turn_open"], field["pending_move"], field["pending_side"] = True, None, None
            return
    end_turn(player, opp, log, field)


async def load_pvp_party(user):
    """The trainer's party (slots 1-6) as battle-ready dicts. The battle view marks each label with its side."""
    with db() as conn:
        rows = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6 ORDER BY slot",
                            (user.id,)).fetchall()
    loaded = await asyncio.gather(*(pokemon_from_row(r) for r in rows))
    party = [apply_battle_level(p, r) for r, p in zip(rows, loaded) if p]          # !set battle levels
    await asyncio.gather(*(attach_forms(p) for p in party))
    for p in party:
        p["label"] = p.get("label") or p["name"]
    return party


class SidePanel(LocalizedView):
    """One trainer's controls under their DM battle message: their moves (rows 0-1), Mega Evolve / Terastallize (row 2),
    switching (row 3) and Forfeit (row 4). What it shows depends on the turn: a replacement menu after a faint, nothing but
    Forfeit while waiting for the other trainer."""

    def __init__(self, battle, side_name):
        super().__init__(timeout=None)
        self.battle, self.side = battle, side_name

    def button(self, label, style, callback, row, disabled=False, hint=None):
        btn = discord.ui.Button(label=label[:80], style=style, row=row, disabled=disabled)
        btn.callback = callback
        btn.hint = hint                     # (attacker, foe, move, field): the Activity shows its type and effectiveness
        self.add_item(btn)

    def rebuild(self):
        b, s = self.battle, self.side
        self.clear_items()
        if b.over:
            return
        turn = b.turn
        if b.preview:                                   # team preview: pick the lead (hidden from the rival until both did)
            if s not in b.leads:
                options = [discord.SelectOption(label=f"{i + 1}. {x['name']} Lv.{x['level']}", value=str(i))
                           for i, x in enumerate(b.parties[s]) if x["current_hp"] > 0]
                select = discord.ui.Select(placeholder="Choose your lead!", options=options, row=0)
                select.callback = b.make_lead_callback(s, turn)
                self.add_item(select)
            self.button("Forfeit", discord.ButtonStyle.danger, b.make_forfeit_callback(s), 4)
            return
        if b.field["sides"][s].get("revive_pending"):          # Revival Blessing: pick who comes back first
            from pokebot.engine.extra_moves import fainted_allies
            options = [discord.SelectOption(label=f"{m['name']} Lv.{m['level']}", value=str(i))
                       for i, m in fainted_allies(b.field, s)]
            if options:
                select = discord.ui.Select(placeholder="Choose a Pokemon to revive!", options=options, row=0)
                select.callback = b.make_revive_callback(s, turn)
                self.add_item(select)
                self.button("Forfeit", discord.ButtonStyle.danger, b.make_forfeit_callback(s), 4)
                return
            b.field["sides"][s].pop("revive_pending", None)
        if b.awaiting:
            if s in b.awaiting and s not in b.pending_choice and b.switch_options(s):
                select = discord.ui.Select(placeholder="Choose your next Pokemon!", options=b.switch_options(s), row=0)
                select.callback = b.make_switch_callback(s, turn)
                self.add_item(select)
            self.button("Forfeit", discord.ButtonStyle.danger, b.make_forfeit_callback(s), 4)
            return
        if s not in b.actions:
            p, foe = b.mon(s), b.mon(other_side(s))
            usable = usable_moves(p)
            if usable[0] is STRUGGLE:
                self.button("Struggle (50 PWR)", discord.ButtonStyle.secondary, b.make_move_callback(s, STRUGGLE, turn), 0)
            else:
                allowed = {m["slug"] for m in usable}
                zs = z_options(p, z_base_moves(p)) if b.z_armed[s] and b.z_available(s) else None
                try:                            # Mega / Tera toggled on: the buttons show the moves as they'd hit
                    shown = gimmick_preview(p, foe, b.field, mega=b.mega_armed[s] and b.mega_available(s),
                                            tera=b.tera_armed[s] and b.tera_available(s))
                except Exception:               # noqa: BLE001 - a preview never breaks the buttons
                    shown = (p, foe, b.field)
                for i, move in enumerate(p["moves"]):
                    style = TYPE_BUTTON_STYLES.get(move["type"], discord.ButtonStyle.secondary)
                    if zs is not None:              # Z mode: each move shows its Z-Move; the others can't be picked
                        z = zs.get(move["slug"])
                        self.button(z_label(z) if z else move["name"], style, b.make_move_callback(s, move, turn),
                                    i // 2, disabled=z is None)
                        continue
                    self.button(move_label(move, p, foe, b.field), style, b.make_move_callback(s, move, turn), i // 2,
                                disabled=move["slug"] not in allowed, hint=(shown[0], shown[1], move, shown[2]))
            if b.mega_available(s):
                name = "Ultra Burst" if is_ultra_burst(p) else "Mega Evolve"
                self.button(f"{name}: ON" if b.mega_armed[s] else name,
                            discord.ButtonStyle.primary if b.mega_armed[s] else discord.ButtonStyle.secondary,
                            b.make_toggle_callback(s, turn, "mega"), 2)
            if b.tera_available(s):
                tera = p["tera_type"]
                self.button(f"Terastallize ({tera}): ON" if b.tera_armed[s] else f"Terastallize ({tera})",
                            discord.ButtonStyle.primary if b.tera_armed[s] else discord.ButtonStyle.secondary,
                            b.make_toggle_callback(s, turn, "tera"), 2)
            if b.z_available(s):
                self.button("Z-Move: ON" if b.z_armed[s] else "Z-Move",
                            discord.ButtonStyle.primary if b.z_armed[s] else discord.ButtonStyle.secondary,
                            b.make_toggle_callback(s, turn, "z"), 2)
            options = b.switch_options(s) if not is_locked_in(p) else []     # mid Fly / Dig / Outrage: no switching
            if options:
                select = discord.ui.Select(placeholder="Switch Pokemon", options=options, row=3)
                select.callback = b.make_switch_callback(s, turn)
                self.add_item(select)
        self.button("Forfeit", discord.ButtonStyle.danger, b.make_forfeit_callback(s), 4)


@resumable("pvp")
class PvPBattleView(LocalizedView):
    """Trainer-vs-trainer battle, played in each trainer's DMs: one message per trainer, drawn from their own side (their
    Pokemon at the bottom, "Gengar (rival)" for the other trainer's in the log) and in their own language, with their own
    controls right on it (SidePanel): nobody else sees that DM, so nothing needs hiding. The turn resolves as soon as both
    have locked in an action. One Mega Evolution and one Terastallization per trainer and battle.
    No items, EXP, EVs or coins are involved: it is a pure skill duel and HP never carries over."""

    PERSIST = ("parties", "field", "active", "log", "over", "turn", "actions", "pending_choice", "awaiting",
               "mega_used", "mega_armed", "tera_used", "tera_armed", "theme", "phase", "preview", "leads", "z_used",
               "z_armed")

    def __init__(self, user_a, user_b, party_a, party_b):
        super().__init__(timeout=None)
        self.users = {"player": user_a, "opp": user_b}
        self.parties = {"player": party_a, "opp": party_b}
        for key, party in self.parties.items():
            for p in party:
                p["side"] = key
                p["label"] = mark_label(key, p.get("label") or p["name"])
        self.messages = {}                  # side -> that trainer's DM message
        self.field = new_field_pvp(party_a, party_b)
        self.active = {"player": 0, "opp": 0}
        self.log = []
        self.over = False
        self.lock = asyncio.Lock()
        self.turn = 0                       # bumped after every resolution; private menus remember it
        self.actions = {}                   # side -> {"kind": "move"/"switch", ...} chosen this turn
        self.pending_choice = {}            # side -> party index chosen as replacement
        self.awaiting = set()               # sides that must send out a new Pokemon (fainted / pivoted)
        self.mega_used = {s: False for s in SIDES}
        self.mega_armed = {s: False for s in SIDES}
        self.tera_used = {s: False for s in SIDES}
        self.tera_armed = {s: False for s in SIDES}
        self.z_used = {s: False for s in SIDES}
        self.z_armed = {s: False for s in SIDES}
        self.panels = {}
        self.message = None
        self.img_no = 0
        self.filename = "pvp_0.gif"
        self.theme = random.randrange(len(ARENA_THEMES))
        self.timer = None
        self.phase = 0
        self.preview = True                 # team preview first: both trainers see both teams and pick their lead
        self.leads = {}                     # side -> party index chosen as lead
        self.deadline = time.time() + PVP_TURN_SECONDS
        self.build_components()

    # ---- surviving a restart ----------------------------------------------------------------------------
    def persist_key(self):
        return f"pvp:{self.users['player'].id}:{self.users['opp'].id}"

    def persist_users(self):
        return [self.users["player"].id, self.users["opp"].id]

    # A trainer battle lives in both trainers' DMs, so it comes back even when the channel it started in is gone, or
    # never was a real one (a battle started from the Activity: after a restart it continues in Discord DMs).
    RESUME_NEEDS_CHANNEL = False

    @classmethod
    def restore(cls, users, state):
        view = cls.__new__(cls)
        LocalizedView.__init__(view, timeout=None)
        view.__dict__.update(state)
        view.users = {"player": users[0], "opp": users[1]}
        view.lock, view.message, view.img_no, view.filename = asyncio.Lock(), None, 0, "pvp_0.gif"
        view.messages, view.panels = {}, {}
        for key in ("tera_used", "tera_armed", "z_used", "z_armed"):     # battles saved before Tera / Z-Moves existed
            view.__dict__.setdefault(key, {s: False for s in SIDES})
        view.__dict__.setdefault("preview", False)          # battles saved before team preview existed
        view.__dict__.setdefault("leads", {})
        view.timer, view.deadline = None, time.time() + PVP_TURN_SECONDS
        view.build_components()
        return view

    async def send_resumed(self, channel):
        """After a restart: the battle goes to both trainers' DMs again, wherever it was before."""
        await self.post_to_dms(restarted=True)
        self.arm_timer()                     # a full turn timer again: the restart was nobody's fault

    # ---- small helpers ---------------------------------------------------------------------------------
    def side_of(self, user_id):
        return next((s for s, u in self.users.items() if u.id == user_id), None)

    def mon(self, side_name):
        return self.parties[side_name][self.active[side_name]]

    def switch_options(self, side_name):
        return [discord.SelectOption(label=f"{x['name']} Lv.{x['level']} ({x['current_hp']}/{x['max_hp']} HP)", value=str(i))
                for i, x in enumerate(self.parties[side_name]) if i != self.active[side_name] and x["current_hp"] > 0]

    def mega_available(self, side_name):
        p = self.mon(side_name)                 # Ultra Burst is its own thing: it doesn't need (or use up) the Mega
        return (not self.mega_used[side_name] or is_ultra_burst(p)) and not self.awaiting and not self.preview \
            and can_mega(p) and not is_locked_in(p)

    def speed_order(self):
        speeds = {s: effective_speed(self.mon(s), self.field) for s in SIDES}
        order = list(SIDES)
        random.shuffle(order)                                   # speed ties are a coin flip
        return sorted(order, key=lambda s: speeds[s], reverse=self.field["trick_room"] <= 0)

    # ---- each trainer's controls: buttons right on their own DM message ------------------------------------
    # The battle is in DMs, so nothing has to be hidden: each trainer's message carries their moves, the Mega / Tera
    # toggles, a switch menu and Forfeit (SidePanel). Both panels are rebuilt after every change.
    def tera_available(self, side_name):
        return not self.tera_used[side_name] and not self.awaiting and not self.preview and can_tera(self.mon(side_name)) \
            and not is_locked_in(self.mon(side_name))

    def z_available(self, side_name):
        p = self.mon(side_name)
        return not self.z_used[side_name] and not self.awaiting and not self.preview and can_z(p, z_base_moves(p))

    def panel(self, side_name):
        panels = self.__dict__.setdefault("panels", {})
        if side_name not in panels:
            panels[side_name] = SidePanel(self, side_name)
        panels[side_name].rebuild()
        return panels[side_name]

    def build_components(self):
        """The battle view itself is never attached to a message any more (each DM has its SidePanel)."""
        self.clear_items()
        for side_name in list(self.__dict__.get("panels", {})):
            self.panel(side_name)

    async def refuse(self, interaction, side_name, turn=None):
        """Common checks for a panel button. Returns True (and answers) when the press can't be used."""
        if interaction.user.id != self.users[side_name].id:
            await interaction.response.send_message("This is not your battle!")
            return True
        if self.over:
            await interaction.response.send_message("This battle is over.")
            return True
        if turn is not None and turn != self.turn:
            await interaction.response.send_message("That button is out of date.")
            return True
        return False

    def make_toggle_callback(self, s, turn, kind):
        """Mega Evolve / Terastallize toggles: armed for the next move."""
        async def callback(interaction):
            if await self.refuse(interaction, s, turn):
                return
            async with self.lock:
                available = {"mega": self.mega_available, "tera": self.tera_available, "z": self.z_available}[kind](s)
                if s in self.actions or not available:
                    await interaction.response.send_message("That button is out of date.")
                    return
                armed = {"mega": self.mega_armed, "tera": self.tera_armed, "z": self.z_armed}[kind]
                armed[s] = not armed[s]
                await interaction.response.edit_message(view=self.panel(s))
        return callback

    def make_lead_callback(self, s, turn):
        """Team preview: the trainer's lead. The battle starts once both have chosen."""
        async def callback(interaction):
            if await self.refuse(interaction, s, turn):
                return
            async with self.lock:
                idx = int(interaction.data["values"][0])
                if not self.preview or s in self.leads or not 0 <= idx < len(self.parties[s]):
                    await interaction.response.send_message("That menu is out of date.")
                    return
                self.leads[s] = idx
                await interaction.response.defer()
                if len(self.leads) == len(SIDES):
                    await self.open_battle()
                else:
                    await self.update_status()
        return callback

    def apply_orders(self):
        """A whole order picked at team preview (only offered with an Illusion user, activity_play._order): the party
        is reordered (Zoroark looks like the last one) and the first leads."""
        for s, order in self.__dict__.pop("orders", {}).items():
            party = self.parties[s]
            new = [party[i] for i in order] + [m for i, m in enumerate(party) if i not in order]
            for lst in {id(party): party, id(self.field["parties"][s]): self.field["parties"][s]}.values():
                lst[:] = new
            self.leads[s] = 0

    async def open_battle(self):
        """After team preview: both leads come out (entry abilities and items, the faster one first) and turn 1 begins."""
        self.cancel_timer()
        log = []
        self.apply_orders()
        for s in SIDES:
            self.active[s] = self.leads.get(s, 0)
            self.field["active"][s] = self.mon(s)
        self.preview = False
        order = self.speed_order()
        for s in order:
            log.append(f"{self.users[s].display_name} sent out {self.mon(s)['name']}!")
        for s in order:
            apply_on_entry_abilities(self.mon(s), self.mon(other_side(s)), log, self.field)
        for s in order:
            apply_on_entry_item(self.mon(s), self.field, log)
        self.turn += 1
        self.log = log
        self.arm_timer()
        await self.refresh()

    def make_move_callback(self, s, move, turn):
        async def callback(interaction):
            if await self.refuse(interaction, s, turn):
                return
            async with self.lock:
                if s in self.actions or self.awaiting or self.preview:
                    await interaction.response.send_message("You can't choose a move right now.")
                    return
                mega = self.mega_armed[s] and self.mega_available(s)
                tera = self.tera_armed[s] and self.tera_available(s)
                z = z_move_for(self.mon(s), move) if self.z_armed[s] and self.z_available(s) else None
                if z is not None:                         # the Z-Move replaces the move; one per trainer and battle
                    self.z_used[s] = True
                self.mega_armed[s] = self.tera_armed[s] = self.z_armed[s] = False
                self.actions[s] = {"kind": "move", "move": z or move, "mega": mega, "tera": tera}
                await interaction.response.defer()
                await self.after_lock_in()
        return callback

    def make_revive_callback(self, s, turn):
        """Revival Blessing: the chosen fainted Pokemon comes back with half its HP."""
        async def callback(interaction):
            if await self.refuse(interaction, s, turn):
                return
            async with self.lock:
                from pokebot.engine.extra_moves import revive
                log = []
                if not self.field["sides"][s].get("revive_pending") \
                        or not revive(self.field, s, int(interaction.data["values"][0]), log):
                    await interaction.response.send_message("That Pokemon can't be revived.")
                    return
                self.log = list(self.log or []) + log
                await interaction.response.defer()
                await self.update_status()
        return callback

    def make_switch_callback(self, s, turn):
        async def callback(interaction):
            if await self.refuse(interaction, s, turn):
                return
            async with self.lock:
                idx = int(interaction.data["values"][0])
                target = self.parties[s][idx]
                if self.preview:
                    await interaction.response.send_message("That menu is out of date.")
                    return
                if idx == self.active[s] or target["current_hp"] <= 0:
                    await interaction.response.send_message("That Pokemon can't battle.")
                    return
                if s not in self.awaiting and is_locked_in(self.mon(s)):
                    await interaction.response.send_message(LOCKED_TEXT.format(self.mon(s)["name"]))
                    return
                if s in self.awaiting:                        # replacement after a faint / pivot
                    if s in self.pending_choice:
                        await interaction.response.send_message("You already chose your replacement.")
                        return
                    self.pending_choice[s] = idx
                    await interaction.response.defer()
                    if self.awaiting <= set(self.pending_choice):
                        await self.apply_replacements()
                    else:
                        await self.update_status()
                    return
                if self.awaiting or s in self.actions:
                    await interaction.response.send_message("You can't switch right now.")
                    return
                if is_trapped(self.mon(s), self.mon(other_side(s))):
                    await interaction.response.send_message("Your Pokemon is trapped and can't be switched out!")
                    return
                self.mega_armed[s] = self.tera_armed[s] = self.z_armed[s] = False
                self.actions[s] = {"kind": "switch", "idx": idx}
                await interaction.response.defer()
                await self.after_lock_in()
        return callback

    def make_forfeit_callback(self, s):
        async def callback(interaction):
            if await self.refuse(interaction, s):
                return
            panel = LocalizedView(timeout=60)
            btn = discord.ui.Button(label="Yes, forfeit", style=discord.ButtonStyle.danger)

            async def confirm(inter):
                async with self.lock:
                    if self.over:
                        await inter.response.edit_message(content="This battle is already over.", view=None)
                        return
                    await inter.response.edit_message(content="You forfeited the battle.", view=None)
                    await self.conclude(other_side(s), [f"{self.users[s].display_name} forfeited the battle!"])
            btn.callback = confirm
            panel.add_item(btn)
            await interaction.response.send_message("Really give up this battle? It counts as a loss.", view=panel)
        return callback

    # ---- timer ---------------------------------------------------------------------------------------
    def cancel_timer(self):
        if self.timer is not None and self.timer is not asyncio.current_task():
            self.timer.cancel()
        self.timer = None

    def arm_timer(self):
        self.cancel_timer()
        self.phase += 1
        self.deadline = time.time() + PVP_TURN_SECONDS
        self.timer = asyncio.create_task(self.expire(self.phase))

    async def expire(self, phase):
        try:
            await asyncio.sleep(PVP_TURN_SECONDS)
        except asyncio.CancelledError:
            return
        async with self.lock:
            if self.over or phase != self.phase:
                return
            if self.preview:                                # team preview: whoever didn't pick leads with their first Pokemon
                if not self.leads:
                    await self.conclude(None, ["Neither trainer chose a lead in time - the battle was called off."])
                else:
                    await self.open_battle()
                return
            if self.awaiting:
                idle = [s for s in self.awaiting if s not in self.pending_choice]
            else:
                idle = [s for s in SIDES if s not in self.actions]
            if len(idle) == 1:
                loser = idle[0]
                await self.conclude(other_side(loser), [f"{self.users[loser].display_name} ran out of time and forfeited!"])
            else:
                await self.conclude(None, ["Neither trainer acted in time - the battle was called off."])

    # ---- battle flow ---------------------------------------------------------------------------------
    async def after_lock_in(self):
        if len(self.actions) == len(SIDES):
            await self.run_turn()
        else:
            await self.update_status()

    def do_switch(self, s, idx, log, dragged=False, pass_stats=False, entry=True):
        """`entry=False`: its ability and item wait (two replacements at once: entry_effects, fastest first)."""
        old, target = self.mon(s), self.parties[s][idx]
        foe = self.mon(other_side(s))
        trainer = self.users[s].display_name
        carried = {k: old[k] for k in PASS_KEYS} if pass_stats else {}
        if old["current_hp"] > 0 and not dragged:
            log.append(f"{trainer} withdrew {old['name']}!")
        on_switch_out(old)
        reset_volatile(old)
        self.active[s] = idx
        self.mega_armed[s] = self.tera_armed[s] = self.z_armed[s] = False
        self.field["active"][s] = target
        reset_volatile(target)
        target.update(carried)
        target["fresh"] = old["current_hp"] > 0   # came in mid-turn (a switch, U-turn, Roar...), not to replace a fainted one
        log.append(f"{target['name']} was dragged out!" if dragged else f"{trainer} sent out {target['name']}!")
        refresh_gas(self.field)
        apply_hazards(target, self.field, log)
        if entry and target["current_hp"] > 0:
            apply_on_entry_abilities(target, foe, log, self.field)
            apply_on_entry_item(target, self.field, log)

    def entry_effects(self, sides, log):
        """Pokemon that came out together: abilities, then items, fastest first (a speed tie is a coin flip)."""
        order = [s for s in self.speed_order() if s in sides and self.mon(s)["current_hp"] > 0]
        for s in order:
            apply_on_entry_abilities(self.mon(s), self.mon(other_side(s)), log, self.field)
        for s in order:
            apply_on_entry_item(self.mon(s), self.field, log)

    async def run_turn(self):
        self.cancel_timer()
        acts, self.actions = self.actions, {}
        log, f = [], self.field
        order = self.speed_order()
        for s in order:                                         # switches go first, fastest first (as in the games)
            if acts[s]["kind"] == "switch":
                self.do_switch(s, acts[s]["idx"], log)
        order = self.speed_order()                              # (who is out now)
        for s in order:                                         # then Mega Evolution, for a Pokemon that is attacking
            if acts[s].get("mega") and acts[s]["kind"] == "move":
                m = self.mon(s)
                if not is_ultra_burst(m):
                    self.mega_used[s] = True
                if mega_evolve(m, self.mon(other_side(s)), f, log):
                    m["label"] = mark_label(s, m["label"])
        for s in order:                                         # then Terastallization, fastest first
            if acts[s].get("tera") and acts[s]["kind"] == "move":
                self.tera_used[s] = True
                terastallize(self.mon(s), log, f)
        p, o = self.mon("player"), self.mon("opp")
        movers = [s for s in SIDES if acts[s]["kind"] == "move"]
        if len(movers) == 2:
            play_turn(p, o, acts["player"]["move"], acts["opp"]["move"], log, f)
        elif len(movers) == 1:
            att, dfn = (p, o) if movers[0] == "player" else (o, p)
            single_move_turn(att, dfn, acts[movers[0]]["move"], log, f)
        else:
            begin_turn(p, o, f)
            end_turn(p, o, log, f)                          # both switched: the end of the turn still comes
        await self.after_action(log)

    def handle_forced(self, log):
        f = self.field
        for s in SIDES:
            ev = FORCE_EVENT[s]
            if ev in f["events"]:
                f["events"].discard(ev)
                others = [i for i, x in enumerate(self.parties[s]) if i != self.active[s] and x["current_hp"] > 0]
                if others and self.mon(s)["current_hp"] > 0 and self.mon(other_side(s))["current_hp"] > 0:
                    self.do_switch(s, random.choice(others), log, dragged=True)

    async def apply_replacements(self):
        log, f = [], self.field
        pass_stats = "pass_stats" in f["events"]
        order = [s for s in self.speed_order() if s in self.awaiting]
        together = len(order) > 1                    # both replaced at once: both are out before either ability acts
        for s in order:
            self.do_switch(s, self.pending_choice[s], log, pass_stats=pass_stats and PIVOT_EVENT[s] in f["events"],
                           entry=not together)
        if together:
            self.entry_effects(order, log)
        f["events"] -= set(PIVOT_EVENT.values()) | {"pass_stats"}
        self.awaiting, self.pending_choice = set(), {}
        if f["turn_open"]:
            resume_turn(self.mon("player"), self.mon("opp"), log, f)
        await self.after_action(log)

    async def after_action(self, log):
        f = self.field
        for _ in range(6):                                  # dragged out: switched, then the rest of the turn plays
            self.handle_forced(log)
            if "after_force" not in f:
                break
            continue_after_force(self.mon("player"), self.mon("opp"), log, f)
        announce_faints(log, *(self.mon(s) for s in SIDES))
        alive = {s: any(x["current_hp"] > 0 for x in self.parties[s]) for s in SIDES}
        self.turn += 1
        self.actions, self.pending_choice = {}, {}
        if not all(alive.values()):
            winner = next((s for s in SIDES if alive[s]), None)
            await self.conclude(winner, log)
            return
        self.awaiting = {s for s in SIDES if self.mon(s)["current_hp"] <= 0 or PIVOT_EVENT[s] in f["events"]}
        self.log = log
        if self.awaiting:
            log.append("Choose your next Pokemon!")
        self.arm_timer()
        await self.refresh()

    async def conclude(self, winner, log):
        self.over = True
        self.cancel_timer()
        self.phase += 1
        if winner is None:
            log.append("The battle ended in a draw!")
        else:
            loser = other_side(winner)
            log.append(f"{self.users[winner].display_name} wins the battle!")
            with db() as conn:
                conn.execute("UPDATE trainers SET pvp_wins = COALESCE(pvp_wins, 0) + 1, coins = coins + ? WHERE user_id = ?",
                             (PVP_WIN_COINS, self.users[winner].id))
                conn.execute("UPDATE trainers SET pvp_losses = COALESCE(pvp_losses, 0) + 1 WHERE user_id = ?",
                             (self.users[loser].id,))
        self.log = log
        for user in self.users.values():
            ACTIVE_BATTLES.discard(user.id)
        self.stop()
        for panel in self.__dict__.get("panels", {}).values():
            panel.stop()
        await self.refresh()

    # ---- rendering -----------------------------------------------------------------------------------
    def status_text(self):
        until = f"<t:{int(self.deadline)}:R>"
        if self.preview:
            waiting = [self.users[s].display_name for s in SIDES if s not in self.leads]
            return (f"Team preview: waiting for **{', '.join(waiting)}** to choose a lead (otherwise their first Pokemon leads {until})."
                    if waiting else "Starting the battle...")
        if self.awaiting:
            waiting = [self.users[s].display_name for s in self.awaiting if s not in self.pending_choice]
            return f"Waiting for **{', '.join(waiting)}** to send out a Pokemon (forfeit {until})." if waiting else "Resolving..."
        waiting = [self.users[s].display_name for s in SIDES if s not in self.actions]
        ready = [self.users[s].display_name for s in SIDES if s in self.actions]
        text = f"Waiting for **{', '.join(waiting)}** to choose (forfeit {until})." if waiting else "Resolving the turn..."
        return text + (f"\nLocked in: {', '.join(ready)}" if ready else "")

    def make_embed(self, viewer="player"):
        """The battle as `viewer` sees it: their trainer name first, their log ("Gengar (rival)" for the other side)."""
        rival_side = other_side(viewer)
        me, rival = self.users[viewer], self.users[rival_side]
        mine, theirs = self.mon(viewer), self.mon(rival_side)
        embed = discord.Embed(title=f"{me.display_name} vs {rival.display_name}", color=discord.Color.red())
        embed.set_author(name=f"{mine['name']} vs {theirs['name']}")
        embed.set_image(url=f"attachment://{self.filenames.get(viewer, self.filename)}")
        if self.preview:
            embed.description = "Team preview: both teams are shown. Choose your lead below - your rival can't see it."
            embed.set_author(name=f"{me.display_name} vs {rival.display_name}")
        elif self.log:
            embed.add_field(name="Battle Log", value=f"```{pov_text(trim_log(self.log), viewer)[-1000:]}```", inline=False)
        conditions = describe_field(field_for(self.field, viewer))
        if conditions:
            embed.add_field(name="Field", value=conditions, inline=False)
        if not self.over:
            embed.add_field(name="Turn", value=self.status_text(), inline=False)
        marks = lambda s: " ".join("O" if x["current_hp"] > 0 else "X" for x in self.parties[s])
        embed.set_footer(text=f"{me.display_name}: {marks(viewer)}   |   {rival.display_name}: {marks(rival_side)}")
        return embed

    @property
    def filenames(self):
        if "_filenames" not in self.__dict__:
            self._filenames = {}
        return self._filenames

    async def render_file(self, viewer="player"):
        """The battle image from `viewer`'s side: their Pokemon at the bottom (with its exact HP), the rival's on top."""
        self.img_no += 1
        if self.preview:
            return await self.render_preview(viewer)
        from pokebot.webctx import in_activity
        if in_activity():                          # the Activity draws the battle itself (activity_scene.py)
            return None
        mine, theirs = self.mon(viewer), self.mon(other_side(viewer))
        reveal_abilities([mine, theirs], self.log)
        mine_v, theirs_v = {**mine, "label": plain_text(mine["label"])}, {**theirs, "label": plain_text(theirs["label"])}
        m_sprite, t_sprite = await asyncio.gather(load_sprite(mine["back_sprite"] or mine["front_sprite"]),
                                                  load_sprite(theirs["front_sprite"]))
        buf, ext = await asyncio.to_thread(render_battle_scene, mine_v, theirs_v, m_sprite, t_sprite, self.theme, None,
                                           field_for(self.field, viewer))
        self.filename = self.filenames[viewer] = f"pvp_{self.img_no}.{ext}"
        return discord.File(io.BytesIO(buf.getvalue()), filename=self.filename)

    async def render_preview(self, viewer):
        """Team preview from `viewer`'s side: the rival's team on top, theirs below (their chosen lead outlined)."""
        rival_side = other_side(viewer)
        plain = lambda team: [{**m, "label": plain_text(m["label"])} for m in team]
        mine, theirs = plain(self.parties[viewer]), plain(self.parties[rival_side])
        sprites = await asyncio.gather(*(load_sprite(m["front_sprite"]) for m in mine + theirs))
        titles = (tr("Your team"), tr(f"{self.users[rival_side].display_name}'s team"))
        buf = await asyncio.to_thread(render_team_preview, mine, theirs, sprites[:len(mine)], sprites[len(mine):],
                                      self.theme, titles[0], titles[1], self.leads.get(viewer))
        self.filename = self.filenames[viewer] = f"preview_{self.img_no}.png"
        return discord.File(buf, filename=self.filename)

    def intro_text(self, viewer, restarted=False):
        rival = self.users[other_side(viewer)].display_name
        if restarted:
            return f"The bot restarted: your battle against **{rival}** continues here!"
        return f"Your battle against **{rival}** begins!"

    async def post_to_dms(self, restarted=False):
        """Sends the battle to each trainer's DMs, in their language and from their side. If a trainer's DMs are closed it
        raises DMFailed(side), after marking what was already sent as cancelled."""
        self.build_components()
        sent = {}
        for side in SIDES:
            user = self.users[side]
            use_user(user.id)
            try:
                channel = await user.create_dm()
                file = await self.render_file(side)
                sent[side] = await channel.send(content=self.intro_text(side, restarted), embed=self.make_embed(side),
                                                view=self.panel(side), file=file)
            except discord.HTTPException:
                for other, msg in sent.items():
                    use_user(self.users[other].id)
                    try:
                        await msg.edit(content="Battle cancelled: your opponent's DMs are closed.", embed=None, view=None,
                                       attachments=[])
                    except discord.HTTPException:
                        pass
                raise DMFailed(side)
        self.messages = sent
        self.message = sent["player"]          # battle_store keeps this one's ids

    async def send_initial(self):
        await self.post_to_dms()
        self.arm_timer()
        save_battle(self)

    async def refresh(self):
        self.build_components()
        if self.over:
            drop_battle(self)
        else:
            save_battle(self)
        for side, msg in self.messages.items():
            use_user(self.users[side].id)
            kwargs = {"view": None if self.over else self.panel(side)}
            try:
                kwargs["attachments"] = [await self.render_file(side)]
            except Exception as e:
                LOGGER.error("PvP render failed", exc_info=e)
            kwargs["embed"] = self.make_embed(side)
            try:
                await msg.edit(**kwargs)
            except discord.HTTPException as e:                 # one DM failing must not stop the other
                LOGGER.warning("Could not update a battle message: %s", e)

    async def update_status(self):
        save_battle(self)                    # an action was locked in
        for side, msg in self.messages.items():
            use_user(self.users[side].id)
            try:
                await msg.edit(embed=self.make_embed(side), view=self.panel(side))
            except discord.HTTPException:
                pass


class ChallengeView(LocalizedView):
    def __init__(self, channel, challenger, target):
        super().__init__(timeout=60)
        self.channel, self.challenger, self.target = channel, challenger, target
        self.message = None
        self.done = False
        accept = discord.ui.Button(label="Accept", style=discord.ButtonStyle.success)
        accept.callback = self.accept_callback
        decline = discord.ui.Button(label="Decline", style=discord.ButtonStyle.danger)
        decline.callback = self.decline_callback
        self.add_item(accept)
        self.add_item(decline)

    def finish(self):
        self.done = True
        if CHALLENGES.get(self.challenger.id) is self:
            CHALLENGES.pop(self.challenger.id, None)
        self.stop()

    async def accept_callback(self, interaction):
        if interaction.user.id != self.target.id:
            await interaction.response.send_message("Only the challenged trainer can accept.")
            return
        if self.done:
            await interaction.response.defer()
            return
        busy = [u for u in (self.challenger, self.target) if u.id in ACTIVE_BATTLES or u.id in TRADES]
        if busy:
            self.finish()
            await interaction.response.edit_message(
                content=f"**{busy[0].display_name}** got busy in the meantime. Challenge cancelled.", embed=None, view=None)
            return
        self.finish()
        ACTIVE_BATTLES.update({self.challenger.id, self.target.id})
        await interaction.response.edit_message(content=f"**{self.target.display_name}** accepted! Loading the battle...",
                                                embed=None, view=None)
        await start_pvp(self.channel, self.challenger, self.target)

    async def decline_callback(self, interaction):
        if interaction.user.id not in (self.challenger.id, self.target.id):
            await interaction.response.send_message("This isn't your challenge.")
            return
        if self.done:
            await interaction.response.defer()
            return
        self.finish()
        who = "withdrew the challenge" if interaction.user.id == self.challenger.id else "declined the challenge"
        await interaction.response.edit_message(content=f"**{interaction.user.display_name}** {who}.", embed=None, view=None)

    async def on_timeout(self):
        if self.done:
            return
        self.finish()
        if self.message:
            try:
                await self.message.edit(content=f"**{self.target.display_name}** didn't answer in time.", embed=None, view=None)
            except discord.HTTPException:
                pass


async def start_pvp(channel, user_a, user_b):
    """Both trainers must already be in ACTIVE_BATTLES (set by the accept button). The battle itself goes to their DMs;
    the challenge channel only says where it went (or why it couldn't start)."""
    try:
        async with channel.typing():
            party_a, party_b = await asyncio.gather(load_pvp_party(user_a), load_pvp_party(user_b))
        if not party_a or not party_b:
            raise RuntimeError("a party could not be loaded")
        view = PvPBattleView(user_a, user_b, party_a, party_b)
        await view.send_initial()                       # team preview first; the leads come out once both picked
    except DMFailed as e:
        for user in (user_a, user_b):
            ACTIVE_BATTLES.discard(user.id)
        closed = (user_a, user_b)[0 if e.side == "player" else 1]
        await channel.send(f"I can't send **{closed.display_name}** a DM, so the battle can't start. Allow DMs from this "
                           "server's members (server menu > Privacy Settings) and challenge again.")
        return
    except Exception as e:
        for user in (user_a, user_b):
            ACTIVE_BATTLES.discard(user.id)
        LOGGER.error("PvP setup failed", exc_info=e)
        await channel.send("Error starting the trainer battle. Please try again.")
        return
    await channel.send(f"{user_a.mention} {user_b.mention} - the battle continues in your DMs!")


@bot.hybrid_command(name="challenge", aliases=["duel", "pvp"])
@commands.guild_only()
@not_busy()
async def challenge(ctx, opponent: discord.Member = None):
    """Challenge another trainer to a 6v6 battle: `!challenge @friend`. Your moves stay private."""
    if opponent is None or opponent.bot or opponent.id == ctx.author.id:
        await ctx.send("Pick another trainer to challenge (not yourself or a bot).")
        return
    if ctx.author.id in CHALLENGES:
        await ctx.send("You already have an open challenge. Wait for an answer first.")
        return
    if opponent.id in ACTIVE_BATTLES or opponent.id in TRADES:
        await ctx.send(f"**{opponent.display_name}** is busy right now (battle or trade).")
        return
    with db() as conn:
        for user in (ctx.author, opponent):
            if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (user.id,)).fetchone():
                await ctx.send(f"**{user.display_name}** isn't registered yet.")
                return
            if not conn.execute("SELECT 1 FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6", (user.id,)).fetchone():
                await ctx.send(f"**{user.display_name}**'s party is empty.")
                return
    view = ChallengeView(ctx.channel, ctx.author, opponent)
    CHALLENGES[ctx.author.id] = view
    view.message = await ctx.send(
        f"{opponent.mention}, **{ctx.author.display_name}** challenges you to a trainer battle! "
        f"Full parties, no items, nothing is lost except bragging rights.", view=view)
