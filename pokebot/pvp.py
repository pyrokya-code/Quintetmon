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
from pokebot.builder import OWNED_COLS, attach_forms, move_label, pokemon_from_row
from pokebot.battle_store import drop_battle, resumable, save_battle
from pokebot.checks import ACTIVE_BATTLES, TRADES, not_busy
from pokebot.config import LOGGER
from pokebot.database import db
from pokebot.engine.ai import describe_field, new_field, trim_log
from pokebot.engine.core import (
    FORCE_EVENT,
    PASS_KEYS,
    PIVOT_EVENT,
    STOP_EVENTS,
    STRUGGLE,
    apply_on_entry_abilities,
    can_mega,
    is_trapped,
    mega_evolve,
    on_switch_out,
    refresh_gas,
    reset_volatile,
    side_key,
)
from pokebot.engine.damage import effective_speed
from pokebot.engine.restrictions import apply_hazards, forced_move, usable_moves
from pokebot.engine.status_moves import execute_move
from pokebot.engine.turn import begin_turn, end_turn, play_turn, resume_turn
from pokebot.gamedata import TYPE_BUTTON_STYLES
from pokebot.rendering import ARENA_THEMES, load_sprite, render_battle_scene


PVP_TURN_SECONDS = 120       # time each player gets to act every turn; whoever is idle forfeits


PVP_WIN_COINS = 0            # kept at 0 on purpose: with coin rewards two friends could farm each other


SIDES = ("player", "opp")    # "player" = the challenger, "opp" = the challenged trainer


CHALLENGES = {}              # challenger id -> ChallengeView while a challenge is waiting for an answer


def other_side(side_name):
    return "opp" if side_name == "player" else "player"


def trainer_tag(user):
    return user.display_name[:10]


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
        return {**field, "names": names, "pvp": False}
    swap = lambda d: {"player": d["opp"], "opp": d["player"]}
    return {**field, "sides": swap(field["sides"]), "active": swap(field["active"]), "parties": swap(field["parties"]),
            "names": names, "pvp": False}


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
        move = forced_move(att) or move
        att["chosen_move"] = move
        execute_move(att, dfn, move, log, field)
        if not field["events"] & STOP_EVENTS:
            end_turn(player, opp, log, field)


async def load_pvp_party(user):
    """The trainer's party (slots 1-6) as battle-ready dicts. The battle view marks each label with its side."""
    with db() as conn:
        rows = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6 ORDER BY slot",
                            (user.id,)).fetchall()
    party = [p for p in await asyncio.gather(*(pokemon_from_row(r) for r in rows)) if p]
    await asyncio.gather(*(attach_forms(p) for p in party))
    for p in party:
        p["label"] = p.get("label") or p["name"]
    return party


@resumable("pvp")
class PvPBattleView(LocalizedView):
    """Trainer-vs-trainer battle, played in each trainer's DMs: one message per trainer, drawn from their own side (their
    Pokemon at the bottom, "Gengar (rival)" for the other trainer's in the log) and in their own language. Both trainers
    choose in private (ephemeral) menus - the ONLY hidden messages in the bot - so nobody ever sees the other's moveset.
    The turn resolves as soon as both have locked in an action.
    No items, EXP, EVs or coins are involved: it is a pure skill duel and HP never carries over."""

    PERSIST = ("parties", "field", "active", "log", "over", "turn", "actions", "pending_choice", "awaiting",
               "mega_used", "mega_armed", "theme", "phase")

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
        self.message = None
        self.img_no = 0
        self.filename = "pvp_0.gif"
        self.theme = random.randrange(len(ARENA_THEMES))
        self.timer = None
        self.phase = 0
        self.deadline = time.time() + PVP_TURN_SECONDS
        self.build_components()

    # ---- surviving a restart ----------------------------------------------------------------------------
    def persist_key(self):
        return f"pvp:{self.users['player'].id}:{self.users['opp'].id}"

    def persist_users(self):
        return [self.users["player"].id, self.users["opp"].id]

    @classmethod
    def restore(cls, users, state):
        view = cls.__new__(cls)
        LocalizedView.__init__(view, timeout=None)
        view.__dict__.update(state)
        view.users = {"player": users[0], "opp": users[1]}
        view.lock, view.message, view.img_no, view.filename = asyncio.Lock(), None, 0, "pvp_0.gif"
        view.messages = {}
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
        return not self.mega_used[side_name] and not self.awaiting and can_mega(self.mon(side_name))

    def speed_order(self):
        speeds = {s: effective_speed(self.mon(s), self.field) for s in SIDES}
        order = list(SIDES)
        random.shuffle(order)                                   # speed ties are a coin flip
        return sorted(order, key=lambda s: speeds[s], reverse=self.field["trick_room"] <= 0)

    # ---- components & private menus ------------------------------------------------------------------
    def public_button(self, label, style, callback, row):
        btn = discord.ui.Button(label=label, style=style, row=row)
        btn.callback = callback
        self.add_item(btn)

    def build_components(self):
        self.clear_items()
        if self.over:
            return
        if self.awaiting:
            self.public_button("Choose next Pokemon", discord.ButtonStyle.primary, self.open_switch, 0)
        else:
            self.public_button("Fight", discord.ButtonStyle.primary, self.open_fight, 0)
            self.public_button("Pokemon", discord.ButtonStyle.secondary, self.open_switch, 0)
        self.public_button("Forfeit", discord.ButtonStyle.danger, self.open_forfeit, 1)

    async def open_menu(self, interaction, builder):
        side_name = self.side_of(interaction.user.id)
        if side_name is None:
            await interaction.response.send_message("This is not your battle!")
            return
        if self.over:
            await interaction.response.send_message("This battle is over.")
            return
        content, panel = builder(side_name)
        kwargs = {"ephemeral": True}
        if panel is not None:
            kwargs["view"] = panel
        await interaction.response.send_message(content, **kwargs)

    async def open_fight(self, interaction):
        await self.open_menu(interaction, self.build_move_panel)

    async def open_switch(self, interaction):
        await self.open_menu(interaction, self.build_switch_panel)

    def build_move_panel(self, s):
        if self.awaiting:
            return "A replacement Pokemon has to be chosen first.", None
        if s in self.actions:
            return "You already locked in this turn. Waiting for your opponent.", None
        p, foe, turn = self.mon(s), self.mon(other_side(s)), self.turn
        panel = LocalizedView(timeout=PVP_TURN_SECONDS)
        usable = usable_moves(p)
        if usable[0] is STRUGGLE:
            btn = discord.ui.Button(label="Struggle (50 PWR)", style=discord.ButtonStyle.secondary, row=0)
            btn.callback = self.make_move_callback(s, STRUGGLE, turn)
            panel.add_item(btn)
        else:
            allowed = {m["slug"] for m in usable}
            for i, move in enumerate(p["moves"]):
                style = TYPE_BUTTON_STYLES.get(move["type"], discord.ButtonStyle.secondary)
                btn = discord.ui.Button(label=move_label(move, p, foe, self.field), style=style, row=i // 2,
                                        disabled=move["slug"] not in allowed)
                btn.callback = self.make_move_callback(s, move, turn)
                panel.add_item(btn)
        if self.mega_available(s):
            mega = discord.ui.Button(label="Mega Evolve: ON" if self.mega_armed[s] else "Mega Evolve", row=2,
                                     style=discord.ButtonStyle.primary if self.mega_armed[s] else discord.ButtonStyle.secondary)
            mega.callback = self.make_mega_callback(s, turn)
            panel.add_item(mega)
        return f"**{p['name']}** - choose a move (only you can see this):", panel

    def build_switch_panel(self, s):
        forced = s in self.awaiting
        if self.awaiting and not forced:
            return "Your opponent is choosing a replacement. Hold on!", None
        if not forced and s in self.actions:
            return "You already locked in this turn. Waiting for your opponent.", None
        if forced and s in self.pending_choice:
            return "You already chose your replacement.", None
        options = self.switch_options(s)
        if not options:
            return "You have no other Pokemon able to battle.", None
        panel = LocalizedView(timeout=PVP_TURN_SECONDS)
        select = discord.ui.Select(placeholder="Choose your replacement!" if forced else "Switch Pokemon", options=options)
        select.callback = self.make_switch_callback(s, self.turn)
        panel.add_item(select)
        return "Choose a Pokemon (only you can see this):", panel

    def make_mega_callback(self, s, turn):
        async def callback(interaction):
            if interaction.user.id != self.users[s].id:
                await interaction.response.send_message("This is not your battle!")
                return
            async with self.lock:
                if self.over or turn != self.turn or s in self.actions or not self.mega_available(s):
                    await interaction.response.edit_message(content="That menu is out of date - open Fight again.", view=None)
                    return
                self.mega_armed[s] = not self.mega_armed[s]
                content, panel = self.build_move_panel(s)
                await interaction.response.edit_message(content=content, view=panel)
        return callback

    def make_move_callback(self, s, move, turn):
        async def callback(interaction):
            if interaction.user.id != self.users[s].id:
                await interaction.response.send_message("This is not your battle!")
                return
            async with self.lock:
                if self.over or turn != self.turn or s in self.actions or self.awaiting:
                    await interaction.response.edit_message(content="That menu is out of date - open Fight again.", view=None)
                    return
                mega = self.mega_armed[s] and self.mega_available(s)
                self.mega_armed[s] = False
                self.actions[s] = {"kind": "move", "move": move, "mega": mega}
                await interaction.response.edit_message(
                    content=f"Locked in **{move['name']}**{' with Mega Evolution' if mega else ''}. Waiting for your opponent...",
                    view=None)
                await self.after_lock_in()
        return callback

    def make_switch_callback(self, s, turn):
        async def callback(interaction):
            if interaction.user.id != self.users[s].id:
                await interaction.response.send_message("This is not your battle!")
                return
            async with self.lock:
                if self.over or turn != self.turn:
                    await interaction.response.edit_message(content="That menu is out of date - open it again.", view=None)
                    return
                idx = int(interaction.data["values"][0])
                target = self.parties[s][idx]
                if idx == self.active[s] or target["current_hp"] <= 0:
                    await interaction.response.edit_message(content="That Pokemon can't battle.", view=None)
                    return
                if s in self.awaiting:                        # replacement after a faint / pivot
                    if s in self.pending_choice:
                        await interaction.response.edit_message(content="You already chose your replacement.", view=None)
                        return
                    self.pending_choice[s] = idx
                    await interaction.response.edit_message(content=f"You'll send out **{target['name']}**.", view=None)
                    if self.awaiting <= set(self.pending_choice):
                        await self.apply_replacements()
                    else:
                        await self.update_status()
                    return
                if self.awaiting or s in self.actions:
                    await interaction.response.edit_message(content="You can't switch right now.", view=None)
                    return
                if is_trapped(self.mon(s), self.mon(other_side(s))):
                    await interaction.response.edit_message(content="Your Pokemon is trapped and can't be switched out!", view=None)
                    return
                self.actions[s] = {"kind": "switch", "idx": idx}
                await interaction.response.edit_message(
                    content=f"Locked in: switching to **{target['name']}**. Waiting for your opponent...", view=None)
                await self.after_lock_in()
        return callback

    async def open_forfeit(self, interaction):
        side_name = self.side_of(interaction.user.id)
        if side_name is None:
            await interaction.response.send_message("This is not your battle!")
            return
        panel = LocalizedView(timeout=60)
        btn = discord.ui.Button(label="Yes, forfeit", style=discord.ButtonStyle.danger)

        async def confirm(inter):
            if inter.user.id != self.users[side_name].id:
                await inter.response.send_message("This is not your battle!")
                return
            async with self.lock:
                if self.over:
                    await inter.response.edit_message(content="This battle is already over.", view=None)
                    return
                await inter.response.edit_message(content="You forfeited the battle.", view=None)
                await self.conclude(other_side(side_name), [f"{self.users[side_name].display_name} forfeited the battle!"])
        btn.callback = confirm
        panel.add_item(btn)
        await interaction.response.send_message("Really give up this battle? It counts as a loss.", view=panel)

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

    def do_switch(self, s, idx, log, dragged=False, pass_stats=False):
        old, target = self.mon(s), self.parties[s][idx]
        foe = self.mon(other_side(s))
        trainer = self.users[s].display_name
        carried = {k: old[k] for k in PASS_KEYS} if pass_stats else {}
        if old["current_hp"] > 0 and not dragged:
            log.append(f"{trainer} withdrew {old['name']}!")
        on_switch_out(old)
        reset_volatile(old)
        self.active[s] = idx
        self.mega_armed[s] = False
        self.field["active"][s] = target
        reset_volatile(target)
        target.update(carried)
        log.append(f"{target['name']} was dragged out!" if dragged else f"{trainer} sent out {target['name']}!")
        refresh_gas(self.field)
        apply_hazards(target, self.field, log)
        if target["current_hp"] > 0:
            apply_on_entry_abilities(target, foe, log, self.field)
            apply_on_entry_item(target, self.field, log)

    async def run_turn(self):
        self.cancel_timer()
        acts, self.actions = self.actions, {}
        log, f = [], self.field
        order = self.speed_order()
        for s in order:                                         # Mega Evolution happens before anything else
            if acts[s].get("mega"):
                m = self.mon(s)
                self.mega_used[s] = True
                if mega_evolve(m, self.mon(other_side(s)), f, log):
                    m["label"] = mark_label(s, m["label"])
        for s in order:                                         # then switches, fastest first
            if acts[s]["kind"] == "switch":
                self.do_switch(s, acts[s]["idx"], log)
        p, o = self.mon("player"), self.mon("opp")
        movers = [s for s in SIDES if acts[s]["kind"] == "move"]
        if len(movers) == 2:
            play_turn(p, o, acts["player"]["move"], acts["opp"]["move"], log, f)
        elif len(movers) == 1:
            att, dfn = (p, o) if movers[0] == "player" else (o, p)
            single_move_turn(att, dfn, acts[movers[0]]["move"], log, f)
        else:
            begin_turn(p, o, f)
            if p["current_hp"] > 0 and o["current_hp"] > 0:
                end_turn(p, o, log, f)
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
        for s in order:
            self.do_switch(s, self.pending_choice[s], log, pass_stats=pass_stats and PIVOT_EVENT[s] in f["events"])
        f["events"] -= set(PIVOT_EVENT.values()) | {"pass_stats"}
        self.awaiting, self.pending_choice = set(), {}
        if f["turn_open"]:
            resume_turn(self.mon("player"), self.mon("opp"), log, f)
        await self.after_action(log)

    async def after_action(self, log):
        f = self.field
        self.handle_forced(log)
        for s in SIDES:
            m = self.mon(s)
            if m["current_hp"] <= 0 and not m.get("faint_logged"):
                m["faint_logged"] = True
                log.append(f"{m['label']} fainted!")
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
        await self.refresh()

    # ---- rendering -----------------------------------------------------------------------------------
    def status_text(self):
        until = f"<t:{int(self.deadline)}:R>"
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
        mine, theirs = self.mon(viewer), self.mon(other_side(viewer))
        mine_v, theirs_v = {**mine, "label": plain_text(mine["label"])}, {**theirs, "label": plain_text(theirs["label"])}
        m_sprite, t_sprite = await asyncio.gather(load_sprite(mine["back_sprite"] or mine["front_sprite"]),
                                                  load_sprite(theirs["front_sprite"]))
        buf, ext = await asyncio.to_thread(render_battle_scene, mine_v, theirs_v, m_sprite, t_sprite, self.theme, None,
                                           field_for(self.field, viewer))
        self.filename = self.filenames[viewer] = f"pvp_{self.img_no}.{ext}"
        return discord.File(io.BytesIO(buf.getvalue()), filename=self.filename)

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
                                                view=self, file=file)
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
            kwargs = {"view": None if self.over else self}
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
                await msg.edit(embed=self.make_embed(side))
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
        pa, pb = view.mon("player"), view.mon("opp")
        apply_on_entry_abilities(pa, pb, view.log, view.field)
        apply_on_entry_abilities(pb, pa, view.log, view.field)
        apply_on_entry_item(pa, view.field, view.log)
        apply_on_entry_item(pb, view.field, view.log)
        await view.send_initial()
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
        await ctx.send("Usage: `!challenge @someone` (another trainer, not yourself or a bot).")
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
                await ctx.send(f"**{user.display_name}** isn't registered yet (`!starter <name>`).")
                return
            if not conn.execute("SELECT 1 FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6", (user.id,)).fetchone():
                await ctx.send(f"**{user.display_name}**'s party is empty.")
                return
    view = ChallengeView(ctx.channel, ctx.author, opponent)
    CHALLENGES[ctx.author.id] = view
    view.message = await ctx.send(
        f"{opponent.mention}, **{ctx.author.display_name}** challenges you to a trainer battle! "
        f"Full parties, no items, nothing is lost except bragging rights.", view=view)
