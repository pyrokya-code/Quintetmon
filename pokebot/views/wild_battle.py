"""BattleView (the interactive wild battle) and start_wild_battle, shared by !battle, !explore and !legendary."""

from __future__ import annotations

import asyncio
import json
import random

import discord

from pokebot.i18n import LocalizedView
from pokebot.battle_items import apply_on_entry_item
from pokebot.builder import OWNED_COLS, apply_battle_level, attach_forms, move_label, moves_learned_between, pokemon_from_row
from pokebot.battle_store import drop_battle, resumable, save_battle
from pokebot.checks import ACTIVE_BATTLES
from pokebot.config import LOGGER, MAX_LEVEL, WILD_LEVEL_MARGIN
from pokebot.database import db, exp_share_enabled
from pokebot.engine.ai import (
    attempt_catch,
    choose_ai_move,
    describe_field,
    exp_progress,
    new_field,
    opponent_turn,
    trim_log,
)
from pokebot.engine.core import (
    raw_ab,
    announce_faints,
    FLEE_EVENTS,
    PASS_KEYS,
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
    restore_transform,
    terastallize,
)
from pokebot.engine import smogon_sets
from pokebot.engine.planner import PREDICT, best_action
from pokebot.engine.hints import gimmick_preview
from pokebot.gyms import progress, rarity_weights, wild_ceiling
from pokebot.zmoves import can_z, z_label, z_move_for, z_options
from pokebot.engine.restrictions import LOCKED_TEXT, apply_hazards, forced_move, is_locked_in, usable_moves, z_base_moves
from pokebot.engine.stats import apply_stats, calc_exp_yield, level_from_exp
from pokebot.engine.damage import effective_speed
from pokebot.engine.turn import continue_after_force, play_turn, resume_turn
from pokebot.expshare import share_exp
from pokebot.gamedata import STAT_KEYS, TYPE_BUTTON_STYLES
from pokebot import loot
from pokebot.items import ball_bonus, ball_choices, ball_info, catch_ball, last_ball, remember_ball, remove_item, add_item
from pokebot.ownership import add_pokemon, party_target
from pokebot.views.catch import CatchConfirmView, catch_confirm_embed
from pokebot.rendering import TYPE_THEME, load_sprite, render_battle_scene, reveal_abilities
from pokebot.wild import generate_wild


class MenuPanel(LocalizedView):
    """A temporary picker (party or more balls) posted under the battle. Everything in a wild battle is public; the
    panel removes itself when it times out unused."""

    def __init__(self, timeout=120):
        super().__init__(timeout=timeout)
        self.message = None

    async def on_timeout(self):
        if self.message is not None:
            try:
                await self.message.delete()
            except discord.HTTPException:
                pass


NO_DROP_ROUTES = ("Legendary Encounter", "Dev Battle")      # legendaries (and the developer's test battles) drop nothing


def mark_rivals(party, rivals):
    """A rival Pokemon named like one of the trainer's ("Calyrex" vs "Calyrex") is "Calyrex (rival)" in the log, so
    every line (and the battle screen, which follows the names) tells them apart, as PvP does."""
    mine = {p.get("label") for p in party}
    for r in rivals:
        if r.get("label") in mine and not str(r["label"]).endswith(" (rival)"):
            r["label"] = f"{r['label']} (rival)"


@resumable("wild")
class BattleView(LocalizedView):
    """Public battle message. The four moves are buttons right on the message (with their PP), next to Pokemon / Catch /
    More Pokeballs / Flee. Catch throws a Poke Ball at once; More Pokeballs opens the list of every ball you own. The
    party and ball lists are long select menus, posted publicly under the battle. Hiding movesets is a PvP-only thing
    (see pvp.py)."""

    # what is saved after every turn so the battle survives a restart (battle_store.py)
    PERSIST = ("party", "opp", "field", "route_name", "active", "log", "over", "must_switch", "mega_used", "mega_armed",
               "tera_used", "tera_armed", "z_used", "z_armed", "turn", "theme")

    def __init__(self, owner, party, opp, route_name=None):
        super().__init__(timeout=300)
        self.owner, self.party, self.opp = owner, party, opp
        self.route_name = route_name
        for p in party:
            p["side"] = "player"
        opp["side"] = "opp"            # previously both sides were "player" and shared hazards/screens
        mark_rivals(party, [opp])
        self.field = new_field(party, opp)
        self.active = 0
        self.log = []
        self.over = False
        self.must_switch = False
        self.mega_used = False          # one Mega Evolution per battle
        self.mega_armed = False         # the Mega Evolve button was toggled on for the next move
        self.tera_used = False          # one Terastallization per battle
        self.tera_armed = False         # the Terastallize button was toggled on for the next move
        self.z_used = False             # one Z-Move per battle
        self.z_armed = False            # the Z-Move button was toggled on: the move buttons show the Z-Moves
        self.lock = asyncio.Lock()
        self.message = None
        self.img_no = 0
        self.turn = 0                   # bumped after every action; private menus remember it so old ones can't be used
        self.private_ids = set()        # interactions that came from a private menu (public message is edited instead)
        self.filename = "battle_0.gif"
        self.theme = TYPE_THEME.get(opp["types"][0], 0)
        self.build_components()

    # ---- surviving a restart ----------------------------------------------------------------------------
    def persist_key(self):
        return f"battle:{self.owner.id}"

    def persist_users(self):
        return [self.owner.id]

    @classmethod
    def restore(cls, users, state):
        """Rebuilds a saved battle (see battle_store.resume_battles) without running __init__ again."""
        view = cls.__new__(cls)
        LocalizedView.__init__(view, timeout=300)
        view.__dict__.update(state)
        view.owner = users[0]
        view.lock, view.message, view.img_no = asyncio.Lock(), None, 0
        view.private_ids, view.filename = set(), "battle_0.gif"
        view.__dict__.setdefault("tera_used", False)          # saved before Tera existed
        view.__dict__.setdefault("tera_armed", False)
        view.__dict__.setdefault("z_used", False)             # saved before Z-Moves existed
        view.__dict__.setdefault("z_armed", False)
        view.build_components()
        return view

    async def send_resumed(self, channel):
        self.build_components()
        file = await self.render_file()
        self.message = await channel.send(content=f"{self.owner.mention}, the bot restarted: your battle continues here!",
                                          embed=self.make_embed(), view=self, file=file)

    @property
    def player(self):
        return self.party[self.active]

    def mega_available(self):
        p = self.player                         # Ultra Burst is its own thing: it doesn't need (or use up) the Mega
        return (not self.mega_used or is_ultra_burst(p)) and not self.must_switch and can_mega(p) and not is_locked_in(p)

    def tera_available(self):
        return not self.tera_used and not self.must_switch and can_tera(self.player) and not is_locked_in(self.player)

    def z_available(self):
        return not self.z_used and not self.must_switch and can_z(self.player, z_base_moves(self.player))

    def switch_options(self):
        return [discord.SelectOption(label=f"{x['name']} Lv.{x['level']} ({x['current_hp']}/{x['max_hp']} HP)", value=str(i))
                for i, x in enumerate(self.party) if i != self.active and x["current_hp"] > 0]

    def public_button(self, label, style, callback, row):
        btn = discord.ui.Button(label=label, style=style, row=row)
        btn.callback = callback
        self.add_item(btn)

    def add_move_buttons(self):
        """The active Pokemon's moves as public buttons (rows 0-1), Mega Evolve on row 2."""
        p, turn = self.player, self.turn
        usable = usable_moves(p)
        allowed = {m["slug"] for m in usable}
        if usable[0] is STRUGGLE:               # nothing else can be picked: Struggle replaces the four moves
            self.add_button("Struggle (50 PWR)", discord.ButtonStyle.secondary, self.make_move_callback(STRUGGLE, turn), 0)
        else:
            zs = z_options(p, z_base_moves(p)) if self.z_armed and self.z_available() else None
            try:                                # Mega / Tera toggled on: the buttons show the moves as they'd hit
                shown = gimmick_preview(p, self.opp, self.field, mega=self.mega_armed and self.mega_available(),
                                        tera=self.tera_armed and self.tera_available())
            except Exception:                   # noqa: BLE001 - a preview never breaks the buttons
                shown = (p, self.opp, self.field)
            for i, move in enumerate(p["moves"]):
                style = TYPE_BUTTON_STYLES.get(move["type"], discord.ButtonStyle.secondary)
                if zs is not None:                  # Z mode: each move shows its Z-Move; the others can't be picked
                    z = zs.get(move["slug"])
                    self.add_button(z_label(z) if z else move["name"], style, self.make_move_callback(move, turn),
                                    i // 2, disabled=z is None)
                    continue
                self.add_button(move_label(move, p, self.opp, self.field)[:80], style,
                                self.make_move_callback(move, turn), i // 2, disabled=move["slug"] not in allowed,
                                hint=(shown[0], shown[1], move, shown[2]))
        if self.mega_available():
            name = "Ultra Burst" if is_ultra_burst(p) else "Mega Evolve"
            self.add_button(f"{name}: ON" if self.mega_armed else name,
                            discord.ButtonStyle.primary if self.mega_armed else discord.ButtonStyle.secondary,
                            self.make_mega_callback(turn), 2)
        if self.tera_available():
            tera = p["tera_type"]
            self.add_button(f"Terastallize ({tera}): ON" if self.tera_armed else f"Terastallize ({tera})",
                            discord.ButtonStyle.primary if self.tera_armed else discord.ButtonStyle.secondary,
                            self.make_tera_callback(turn), 2)
        if self.z_available():
            self.add_button("Z-Move: ON" if self.z_armed else "Z-Move",
                            discord.ButtonStyle.primary if self.z_armed else discord.ButtonStyle.secondary,
                            self.make_z_callback(turn), 2)

    def add_button(self, label, style, callback, row, disabled=False, hint=None):
        btn = discord.ui.Button(label=label, style=style, row=row, disabled=disabled)
        btn.callback = callback
        btn.hint = hint                     # (attacker, foe, move, field): the Activity shows its type and effectiveness
        self.add_item(btn)

    def revive_pending(self):
        return bool(self.field["sides"]["player"].get("revive_pending")) and not self.over

    def revive_options(self):
        from pokebot.engine.extra_moves import fainted_allies
        return [discord.SelectOption(label=f"{m['name']} Lv.{m['level']}", value=str(i))
                for i, m in fainted_allies(self.field, "player")]

    def add_revive_menu(self):
        """Revival Blessing: which fainted Pokemon comes back (before anything else)."""
        options = self.revive_options()
        if not options:                       # nobody left to revive (e.g. a resumed battle)
            self.field["sides"]["player"].pop("revive_pending", None)
            return False
        select = discord.ui.Select(placeholder="Choose a Pokemon to revive!", options=options, row=0)
        select.callback = self.make_revive_callback(self.turn)
        self.add_item(select)
        return True

    def make_revive_callback(self, turn):
        async def callback(interaction):
            if not await self.begin(interaction, turn):
                return
            async with self.lock:
                from pokebot.engine.extra_moves import revive
                log = []
                if not self.revive_pending() or not revive(self.field, "player", int(interaction.data["values"][0]), log):
                    await interaction.followup.send("That Pokemon can't be revived.")
                    return
                self.log = log
                await self.refresh(interaction)
        return callback

    def build_components(self):
        self.clear_items()
        if self.over:
            return
        if self.revive_pending() and self.add_revive_menu():
            return
        if self.must_switch:
            self.public_button("Choose next Pokemon", discord.ButtonStyle.primary, self.open_switch, 0)
            return
        self.add_move_buttons()
        locked = is_locked_in(self.player)          # 2nd turn of Fly / Dig..., Outrage: only that move (or fleeing)
        if self.switch_options() and not locked:
            self.public_button("Pokemon", discord.ButtonStyle.secondary, self.open_switch, 2)
        if not locked:
            self.public_button("Catch", discord.ButtonStyle.success, self.catch_callback, 3)
            self.public_button("More Pokeballs", discord.ButtonStyle.success, self.open_more_balls, 3)
            last = last_ball(self.owner.id)
            if last and last[0] != catch_ball(self.owner.id):      # the ball thrown last time, one tap away
                name = ball_info(last[0])["name"]
                self.public_button(f"{name} x{last[1]}", discord.ButtonStyle.success, self.last_ball_callback, 3)
        self.public_button("Flee", discord.ButtonStyle.danger, self.flee_callback, 3)

    # ---- menus: party, bag and ball lists (posted publicly under the battle) ------------------------------
    async def open_menu(self, interaction, build):
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message("This is not your battle!")
            return
        if self.over:
            await interaction.response.send_message("This battle is over.")
            return
        content, panel = build()
        if panel is None:
            await interaction.response.send_message(content)
            return
        await interaction.response.send_message(content, view=panel)
        panel.message = await interaction.original_response()

    async def open_switch(self, interaction):
        await self.open_menu(interaction, self.build_switch_panel)

    async def open_more_balls(self, interaction):
        await self.open_menu(interaction, self.build_ball_panel)

    def build_ball_panel(self):
        if self.must_switch:
            return "Choose your replacement Pokemon first.", None
        if is_locked_in(self.player):
            return LOCKED_TEXT.format(self.player["name"]), None
        options = []
        for slug, qty in ball_choices(self.owner.id):
            info = ball_info(slug)
            options.append(discord.SelectOption(label=f"{info['name']} x{qty}", value=slug, description=info["desc"][:100]))
        if not options:
            return ("You don't have any Poke Balls. They drop in battles, come with the daily reward and are sold on "
                    "the market."), None
        panel = MenuPanel()
        select = discord.ui.Select(placeholder="Choose a ball", options=options)
        select.callback = self.make_ball_callback(self.turn)
        panel.add_item(select)
        return "Which ball?", panel

    def build_switch_panel(self):
        options = self.switch_options()
        if not options:
            return "You have no other Pokemon able to battle.", None
        panel = MenuPanel()
        select = discord.ui.Select(
            placeholder="Choose your replacement!" if self.must_switch else "Switch Pokemon", options=options)
        select.callback = self.make_switch_callback(self.turn)
        panel.add_item(select)
        return "Choose a Pokemon:", panel

    def make_embed(self):
        p, o = self.player, self.opp
        embed = discord.Embed(title=f"{p['name']} vs {o['label']}", color=discord.Color.gold())
        if self.route_name:
            embed.set_author(name=self.route_name)
        embed.set_image(url=f"attachment://{self.filename}")
        embed.add_field(name="Battle Log", value=f"```{trim_log(self.log)[-1000:]}```", inline=False)
        conditions = describe_field(self.field)
        if conditions:
            embed.add_field(name="Field", value=conditions, inline=False)
        embed.set_footer(text="Party: " + " ".join("O" if x["current_hp"] > 0 else "X" for x in self.party))
        return embed

    def make_mega_callback(self, turn):
        async def callback(interaction):
            if interaction.user.id != self.owner.id:
                await interaction.response.send_message("This is not your battle!")
                return
            if self.over or turn != self.turn or not self.mega_available():
                await interaction.response.send_message("That button is out of date.")
                return
            self.mega_armed = not self.mega_armed
            self.build_components()
            await interaction.response.edit_message(view=self)
        return callback

    # ---- the opponent's brain (engine/planner.py) ----------------------------------------------------------
    def ai_options(self):
        """What the opponent may do besides attacking: wild Pokemon never switch or Terastallize (bosses do)."""
        return {"allow_switch": False, "allow_tera": False}

    async def plan_opponent(self, player_move):
        """The opponent's action this turn, chosen by simulating its options. `player_move`: PREDICT in battles (it never
        sees the player's choice and assumes their best move), else a move or None. Runs in a worker thread so the bot
        never stalls."""
        reveal_abilities(self.party, self.log)        # the player's abilities the last turn showed: the AI saw them
        await smogon_sets.warm(self.party)            # the moves its guesses use (engine/smogon_sets), loaded once
        scripted = self.opp.get("scripted_move") or forced_move(self.opp)       # scripted moves, Outrage locks...
        if scripted:
            return {"kind": "move", "move": scripted, "tera": False}
        try:
            action = await self.planner_action(player_move)
        except Exception as e:                                              # never lose a turn to the brain
            LOGGER.warning("AI planner failed, using the simple AI: %s", e)
            action = None
        return action or {"kind": "move", "move": choose_ai_move(self.opp, self.player, self.field), "tera": False}

    async def planner_action(self, player_move):
        """The planning AI's choice (with what the old ranked bots learned: ai_brain.py)."""
        return await asyncio.to_thread(best_action, self.field, player_move, **self.ai_options())

    def player_gimmicks(self, log):
        """The player's Mega Evolution, then Terastallization, picked with this turn's move (set by the move button)."""
        mega, tera = self.__dict__.pop("_gimmicks", (False, False))
        if mega and can_mega(self.player):
            if not is_ultra_burst(self.player):
                self.mega_used = True
            mega_evolve(self.player, self.opp, self.field, log)
        if tera and self.tera_available():
            self.tera_used = True
            terastallize(self.player, log, self.field)

    def play_ai_turn(self, action, player_move, log):
        """Plays the turn on the real battle: the opponent's planned action against the player's move (or alone)."""
        self.player_gimmicks(log)
        if action.get("tera"):
            terastallize(self.opp, log, self.field)
        if player_move is None:
            opponent_turn(self.player, self.opp, log, self.field, move=action["move"])
        else:
            play_turn(self.player, self.opp, player_move, action["move"], log, self.field)

    def make_z_callback(self, turn):
        async def callback(interaction):
            if interaction.user.id != self.owner.id:
                await interaction.response.send_message("This is not your battle!")
                return
            if self.over or turn != self.turn or not self.z_available():
                await interaction.response.send_message("That button is out of date.")
                return
            self.z_armed = not self.z_armed
            self.build_components()
            await interaction.response.edit_message(view=self)
        return callback

    def make_tera_callback(self, turn):
        async def callback(interaction):
            if interaction.user.id != self.owner.id:
                await interaction.response.send_message("This is not your battle!")
                return
            if self.over or turn != self.turn or not self.tera_available():
                await interaction.response.send_message("That button is out of date.")
                return
            self.tera_armed = not self.tera_armed
            self.build_components()
            await interaction.response.edit_message(view=self)
        return callback

    async def render_file(self):
        from pokebot.webctx import in_activity
        if in_activity():                          # the Activity draws the battle itself (activity_scene.py)
            return None
        self.img_no += 1
        p, o = self.player, self.opp
        reveal_abilities([o], self.log)
        p_sprite, o_sprite = await asyncio.gather(load_sprite(p["back_sprite"] or p["front_sprite"]), load_sprite(o["front_sprite"]))
        buf, ext = await asyncio.to_thread(render_battle_scene, p, o, p_sprite, o_sprite, self.theme,
                                           exp_progress(p), self.field)
        self.filename = f"battle_{self.img_no}.{ext}"
        return discord.File(buf, filename=self.filename)

    async def send_initial(self, ctx):
        self.build_components()                 # entry abilities / items may have changed what the move buttons show
        file = await self.render_file()
        self.message = await ctx.send(embed=self.make_embed(), view=self, file=file)
        save_battle(self)

    async def refresh(self, interaction):
        private = interaction.id in self.private_ids
        self.private_ids.discard(interaction.id)
        self.turn += 1
        self.build_components()
        file = await self.render_file()
        kwargs = {"embed": self.make_embed(), "view": None if self.over else self, "attachments": [file]}
        if private and self.message is not None:       # the click came from a menu panel: edit the battle, drop the panel
            await self.message.edit(**kwargs)
            try:
                await interaction.delete_original_response()
            except discord.HTTPException:
                pass
        else:
            await interaction.edit_original_response(**kwargs)
        if self.over:
            self.finish()
        else:
            save_battle(self)

    def finish(self):
        self.over = True
        ACTIVE_BATTLES.discard(self.owner.id)
        drop_battle(self)
        self.stop()

    async def on_timeout(self):
        self.over = True
        ACTIVE_BATTLES.discard(self.owner.id)
        drop_battle(self)
        if self.message:
            try:
                await self.message.edit(view=None)
            except discord.HTTPException:
                pass

    async def begin(self, interaction, turn=None, private=False):
        """Owner check + defer. `turn` is the turn a private menu was opened on: an older menu is refused."""
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message("This is not your battle!")
            return False
        await interaction.response.defer()
        if self.over:
            return False
        if turn is not None and turn != self.turn:
            await interaction.followup.send("That menu is out of date - open it again.")
            return False
        if private:
            self.private_ids.add(interaction.id)
        return True

    def do_switch(self, idx, log, dragged=False, pass_stats=False):
        old, target = self.player, self.party[idx]
        carried = {k: old[k] for k in PASS_KEYS} if pass_stats else {}
        if old["current_hp"] > 0 and not dragged:
            log.append(f"Come back, {old['name']}!")
        on_switch_out(old)
        reset_volatile(old)
        self.active = idx
        self.mega_armed = self.tera_armed = False
        self.field["active"]["player"] = target
        reset_volatile(target)
        target.update(carried)
        target["fresh"] = old["current_hp"] > 0   # came in mid-turn (a switch, U-turn, Roar...), not to replace a fainted one
        log.append(f"{target['name']} was dragged out!" if dragged else f"Go, {target['name']}!")
        refresh_gas(self.field)
        apply_hazards(target, self.field, log)
        if target["current_hp"] > 0:
            apply_on_entry_abilities(target, self.opp, log, self.field)
            apply_on_entry_item(target, self.field, log)

    def handle_events(self, log):
        """What the turn's moves left to do: a flight ends the battle (True); a Pokemon dragged out (Roar, Dragon Tail,
        Red Card, Eject Button) is switched, then the rest of the turn plays (continue_after_force) - and that can drag
        another one out, so it loops."""
        ev = self.field["events"]
        for _ in range(6):
            if ev & FLEE_EVENTS:
                log.append("You got away safely!" if "player_fled" in ev else f"The wild {self.opp['label']} fled!")
                return True
            self.handle_forced(log)
            if "after_force" not in self.field:
                break
            continue_after_force(self.player, self.opp, log, self.field)
        return False

    def handle_forced(self, log):
        ev = self.field["events"]
        if "force_player_switch" in ev and self.player["current_hp"] > 0 and self.opp["current_hp"] > 0:
            others = [i for i, x in enumerate(self.party) if i != self.active and x["current_hp"] > 0]
            if others:
                self.do_switch(random.choice(others), log, dragged=True)
        ev.discard("force_player_switch")

    async def end_without_result(self, interaction, log):
        self.log = log
        self.over = True
        await self.refresh(interaction)

    async def resolve(self, interaction, log):
        p, o = self.player, self.opp
        if o["current_hp"] <= 0:
            await self.handle_victory(log)
        elif p["current_hp"] <= 0:
            announce_faints(log, p)
            if any(x["current_hp"] > 0 for x in self.party):
                self.must_switch = True
                log.append("Choose your next Pokemon!")
            else:
                self.over = True
                log.append("You have no more Pokemon able to battle... you blacked out!")
        elif "pivot" in self.field["events"]:
            self.must_switch = True
            log.append("Choose the Pokemon to switch in!")
        self.log = log
        await self.refresh(interaction)

    async def grant_kill_rewards(self, log, friendship=5):
        """EXP, level-ups and new moves for the active Pokemon (saved to the database), plus the Exp. Share for the rest
        of the party when the trainer switched it on. Shared by wild battles and catches. Battles give no EVs: they are
        set in Training."""
        give_exp = True
        p, o = self.player, self.opp
        if p["current_hp"] > 0:
            restore_transform(p)             # never save a Transform / Imposter copy into the database
            old = new = p["level"]
            if give_exp and p.get("true_level"):       # fighting at a !set battle level: no EXP (its real level is kept)
                give_exp = False
            if give_exp and p["level"] < MAX_LEVEL:     # at level 100 there's nothing to gain (and nothing to say)
                gained = calc_exp_yield(o["base_exp"], o["level"], p["level"], p["growth"])
                p["exp"] += gained
                log.append(f"{p['name']} gained {gained} EXP!")
                new = level_from_exp(p["growth"], p["exp"], old)
                if new > old:
                    p["level"] = new
                    log.append(f"{p['name']} grew to Level {new}!")
            if new > old:
                apply_stats(p)
            if new > old:
                for mv in await moves_learned_between(p, old, new):
                    if any(m["slug"] == mv["slug"] for m in p["moves"]):
                        continue
                    if len(p["moves"]) < 4:
                        p["moves"].append(mv)
                        log.append(f"{p['name']} learned {mv['name']}!")
                    else:
                        log.append(f"{p['name']} wants to learn {mv['name']}! Swap it in from its moves (Pokémon > Party).")
            if p["db_id"]:
                with db() as conn:
                    conn.execute(
                        "UPDATE pokedex SET level = ?, exp = ?, moves = ?, "
                        "friendship = MIN(255, COALESCE(friendship, 70) + ?) WHERE id = ? AND user_id = ?",
                        (p.get("true_level") or p["level"], p["exp"], json.dumps([m["slug"] for m in p["moves"]]),
                         friendship, p["db_id"], self.owner.id))
        if give_exp and exp_share_enabled(self.owner.id):
            await share_exp(self.owner.id, self.party, p, o["base_exp"], o["level"], log)

    async def handle_victory(self, log):
        """A wild Pokemon beaten: EXP and maybe an item (wild battles pay no coins: the economy runs on the market)."""
        o = self.opp
        announce_faints(log, o)
        await self.grant_kill_rewards(log)
        await self.wild_drop(log)
        from pokebot import battlepass
        log.extend(battlepass.event(self.owner.id, "wild_win"))
        self.over = True

    async def wild_drop(self, log):
        """Beating or catching a wild Pokemon may drop an item (loot.py; wild battles and exploring only)."""
        if self.route_name in NO_DROP_ROUTES:
            return
        o = self.opp
        from pokebot.api import get_species
        from pokebot.wild import family_rarity
        sp = await get_species(o.get("species") or o["name"])
        # Pickup / Compound Eyes / Super Luck anywhere in the party: 35% (once: they don't add up)
        pickup = any(raw_ab({"ability": m.get("original_ability") or m.get("ability")}) in loot.PICKUP_ABILITIES
                     for m in self.party)
        drop = loot.roll(self.owner.id, "wild", species_tier=await family_rarity(o.get("id"), sp) if sp else None,
                         chance=loot.PICKUP_CHANCE if pickup else None)
        if drop:
            log.append(loot.drop_line(drop))
            self.__dict__.setdefault("_drops", []).append(list(drop))      # the Activity's explore session list

    def make_move_callback(self, move, turn):
        async def callback(interaction):
            if not await self.begin(interaction, turn):
                return
            async with self.lock:
                if self.must_switch:
                    await interaction.followup.send("Choose your replacement Pokemon first.")
                    return
                log = []
                # the opponent picks its action before the player's choice happens: it never sees it (it assumes the
                # player's best move: planner.PREDICT), nor this turn's Mega Evolution / Tera / Z-Move
                action = await self.plan_opponent(PREDICT)
                # the player's Mega Evolution / Tera happen after the turn's switches (play_ai_turn calls
                # player_gimmicks), as in the games: a Mega's Trace / Intimidate meets whoever the trainer sent in
                self._gimmicks = (self.mega_armed and self.mega_available(), self.tera_armed and self.tera_available())
                chosen = move
                if self.z_armed and self.z_available():
                    z = z_move_for(self.player, move)
                    if z is not None:                     # the Z-Move replaces the move; one per battle
                        self.z_used, chosen = True, z
                self.mega_armed = self.tera_armed = self.z_armed = False
                self.play_ai_turn(action, chosen, log)
                if self.handle_events(log):
                    await self.end_without_result(interaction, log)
                    return
                await self.resolve(interaction, log)
        return callback

    def make_ball_callback(self, turn):
        async def callback(interaction):
            if not await self.begin(interaction, turn, private=True):
                return
            await self.throw_ball(interaction, interaction.data["values"][0])
        return callback

    async def catch_callback(self, interaction):
        """The Catch button: throws a Poke Ball right away (or the next ball up when none are left)."""
        if not await self.begin(interaction):
            return
        ball = catch_ball(self.owner.id)
        if ball is None:
            await interaction.followup.send("You don't have any Poke Balls left (a Master Ball is only thrown from "
                                            "More Pokeballs). They drop in battles, come with the daily reward and "
                                            "are sold on the market.")
            return
        await self.throw_ball(interaction, ball)

    async def last_ball_callback(self, interaction):
        """The 'last ball' button: throws the same kind of ball as last time."""
        if not await self.begin(interaction):
            return
        last = last_ball(self.owner.id)
        if last is None:
            await interaction.followup.send("You don't have that ball any more.")
            return
        await self.throw_ball(interaction, last[0])

    async def throw_ball(self, interaction, ball_slug):
        """Throws the chosen ball; it is used up (checked first)."""
        async with self.lock:
            info = ball_info(ball_slug)
            if self.must_switch or info is None:
                self.private_ids.discard(interaction.id)
                await interaction.followup.send("Choose your replacement Pokemon first." if self.must_switch
                                                else "That's not a ball.")
                return
            if is_locked_in(self.player):           # no ball while it is up in the air / underground / rampaging
                self.private_ids.discard(interaction.id)
                await interaction.followup.send(LOCKED_TEXT.format(self.player["name"]))
                return
            with db() as conn:
                thrown = remove_item(conn, self.owner.id, ball_slug, 1)
            if not thrown:
                self.private_ids.discard(interaction.id)
                await interaction.followup.send(f"You don't have any {info['name']} left.")
                return
            o = self.opp
            remember_ball(self.owner.id, ball_slug)
            from pokebot.missions import MISSION_CATCH
            with db() as conn:
                from pokebot.dex_registry import caught_species
                species = caught_species(conn, self.owner.id)
            shakes, caught, *crit = attempt_catch(o["current_hp"], o["max_hp"], o["capture_rate"], o["status"],
                                                  ball_bonus(ball_slug, o) * (MISSION_CATCH if o.get("mission_target") or o.get("daily_target") else 1),
                                                  species_caught=species, legendary=bool(o.get("is_legendary")))
            caught_pokemon = None
            log = [f"{self.owner.name} threw a {info['name']}!"]
            if crit and crit[0]:                     # the ball glows: one shake decides it
                log.append("A critical capture!")
            if shakes == 0 and not caught:
                log.append("Oh no! The Pokemon broke free instantly!")
            for _ in range(shakes):                  # one line per shake: the log doesn't give the ending away
                log.append("Shake... ")
            if caught:
                restore_transform(o)         # a caught Ditto keeps its own moves, not the copied ones
                log.append(f"Gotcha! {o['label']} was caught!")
                from pokebot.dex_registry import dex_number, has_caught, mark_caught
                number = await dex_number(o)
                first_of_species = not has_caught(self.owner.id, number)        # (auto-release never takes the first one)
                from pokebot.shiny_luck import lucky_met                       # the Pokedex: caught (kept after a release)
                mark_caught(self.owner.id, number, o.get("shiny"), lucky=lucky_met(o.get("met")))
                from pokebot import feed
                if feed.worth(o):                                             # a legendary or a shiny: Home's feed
                    from pokebot.activity_api import battle_mon_snapshot
                    feed.caught(self.owner.id, o, number, mon=await battle_mon_snapshot(self.owner.id, o))
                from pokebot.missions import record_catch
                log.extend(await record_catch(self.owner.id, o.get("species") or o["name"], o.get("id")))
                from pokebot import battlepass
                log.extend(battlepass.event(self.owner.id, "catch", types=o.get("base_types") or o.get("types") or ()))
                await self.grant_kill_rewards(log, friendship=0)      # catching pays EXP, like defeating it
                await self.wild_drop(log)                             # ...and may drop an item the same way
                from pokebot.autorelease import should_release
                auto_release = await should_release(self.owner.id, o, first_of_species)
                o["caught_ball"] = ball_slug             # remembered: it comes out of this ball from now on
                from pokebot.autorelease import get as autorelease_cfg
                release_on = autorelease_cfg(self.owner.id)["on"]
                ask = not release_on and not self.exploring()        # auto-release off: the Keep / Release question
                if auto_release:
                    log.append(f"{o['label']} was auto-released (your auto-release filters).")
                elif ask:
                    log.append("Choose whether to keep it.")
                    caught_pokemon = o
                else:          # auto-release on, or exploring (the next one comes by itself): kept at once
                    if release_on:
                        from pokebot.autorelease import keep_reasons
                        log.extend(await keep_reasons(self.owner.id, o, first_of_species))     # ...saying why
                    with db() as conn:
                        _, slot, _box = add_pokemon(conn, self.owner.id, o, original_ability=o["original_ability"],
                                                      to_box=True)      # catches go to the box
                    log.append(f"{o['label']} joined your Party (Slot {slot}/6)!" if slot
                               else f"{o['label']} was sent to your Storage Box!")
                    self.catch_note = catch_summary(o)       # what the question used to show: in the log + a toast
                    log.append(self.catch_note)
                self.over = True
            else:
                log.append(f"Aww! {o['label']} broke free!")
                from pokebot.wild import party_ability
                fetcher = party_ability(self.party, "ball-fetch")      # Ball Fetch from any party slot (like Trace)
                if fetcher and not getattr(self, "ball_fetched", False):     # the first missed ball comes back
                    self.ball_fetched = True
                    with db() as conn:
                        add_item(conn, self.owner.id, ball_slug, 1)
                    log.append(f"{fetcher['label']} fetched the {info['name']}!")
                self.play_ai_turn(await self.plan_opponent(PREDICT), None, log)     # (it didn't see the ball)
                if self.handle_events(log):
                    await self.end_without_result(interaction, log)
                    return
            await self.resolve(interaction, log)
            if caught_pokemon is not None:
                confirm = CatchConfirmView(self.owner.id, caught_pokemon)
                try:
                    confirm.message = await interaction.followup.send(
                        embed=catch_confirm_embed(caught_pokemon), view=confirm, wait=True)
                except discord.HTTPException:
                    confirm.save()             # couldn't show the prompt: never lose the catch
                    confirm.stop()

    def exploring(self):
        """The Activity's explore loop: the next battle starts by itself, so a catch is kept without asking (it can be
        released from the Box later)."""
        try:
            from pokebot.activity_play import exploring
            return exploring(self.owner.id)
        except Exception:
            return False

    async def flee_callback(self, interaction):
        """Fleeing always works (even when trapped, whatever the speeds)."""
        if not await self.begin(interaction):
            return
        async with self.lock:
            self.over = True
            await self.resolve(interaction, ["You got away safely!"])

    def make_switch_callback(self, turn):
        async def callback(interaction):
            if not await self.begin(interaction, turn, private=True):
                return
            async with self.lock:
                idx = int(interaction.data["values"][0])
                target = self.party[idx]
                if idx == self.active or target["current_hp"] <= 0:
                    self.private_ids.discard(interaction.id)
                    await interaction.followup.send("That Pokemon can't battle.")
                    return
                free = self.must_switch
                if not free and is_locked_in(self.player):
                    self.private_ids.discard(interaction.id)
                    await interaction.followup.send(LOCKED_TEXT.format(self.player["name"]))
                    return
                if not free and is_trapped(self.player, self.opp):
                    self.private_ids.discard(interaction.id)
                    await interaction.followup.send("Your Pokemon is trapped and can't be switched out!")
                    return
                log = []
                # a voluntary switch: the opponent picks its action first, against the Pokemon going out (it doesn't
                # see the switch coming), then its move lands on whoever came in
                action = None if free or self.field["turn_open"] else await self.plan_opponent(PREDICT)
                self.do_switch(idx, log, pass_stats=free and "pass_stats" in self.field["events"])
                self.field["events"] -= {"pivot", "pass_stats"}
                self.must_switch = False
                if self.field["turn_open"]:
                    resume_turn(self.player, self.opp, log, self.field)
                elif not free:
                    self.play_ai_turn(action, None, log)
                if self.handle_events(log):
                    await self.end_without_result(interaction, log)
                    return
                await self.resolve(interaction, log)
        return callback


def catch_summary(o):
    """One line with what decides keeping a catch: perfect IVs, IV total, nature, ability (Hidden Ability marked)."""
    ivs = o.get("ivs") or {}
    perfect = sum(1 for k in STAT_KEYS if ivs.get(k) == 31)
    total = sum(ivs.get(k, 0) for k in STAT_KEYS)
    nature = str(o.get("nature") or "?").replace("-", " ").title()
    ability = str(o.get("original_ability") or o.get("ability") or "?").replace("-", " ").title()
    if o.get("is_hidden_ability"):
        return f"{o['label']}: {perfect}x31 IVs ({total}/186), {nature} nature, {ability} (Hidden Ability)."
    return f"{o['label']}: {perfect}x31 IVs ({total}/186), {nature} nature, {ability}."


def leads_enter(view):
    """Both leads come out at once: their abilities (then items) act fastest first, a speed tie is a coin flip."""
    pair = [(view.player, view.opp), (view.opp, view.player)]
    random.shuffle(pair)
    pair.sort(key=lambda mf: effective_speed(mf[0], view.field), reverse=True)
    for mon, foe in pair:
        apply_on_entry_abilities(mon, foe, view.log, view.field)
    for mon, _ in pair:
        apply_on_entry_item(mon, view.field, view.log)


def overworld_reveal(party, opp):
    """Wild encounters only (not raids, bosses, gyms or PvP): a Pokemon with Trace anywhere in the party shows the wild
    one's ability from the start. (Synchronize, also from any slot, works in wild.generate_wild: the nature.)"""
    from pokebot.wild import party_ability
    if party_ability(party, "trace"):
        opp["ability_revealed"] = True
        opp["traced"] = True                      # the battle screen's Trace box (activity_scene "trace")


async def species_egg_groups(poke):
    """The egg groups of a wild Pokemon's species (PokeAPI slugs, like boxfilter's); () when they can't be told."""
    from pokebot.api import get_egg_info, get_pokemon_base
    try:
        species = poke.get("species") or ((await get_pokemon_base(poke.get("id"))) or {}).get("species")
        info = await get_egg_info(species) if species else None
    except Exception:
        return []
    return list((info or {}).get("egg_groups") or []) or (["no-eggs"] if info else [])


async def start_wild_battle(ctx, route, slot=None, opp_factory=None, view_factory=None, order=None):
    """Shared by !battle, !explore and !legendary: loads the party, rolls a wild Pokemon for the route (or awaits
    `opp_factory()` when a specific opponent is wanted) and starts the fight. `view_factory` swaps in another BattleView
    subclass. Returns True once the battle is on."""
    if ctx.author.id in ACTIVE_BATTLES:
        await ctx.send("You're already in a battle! Finish it (or wait for it to time out) first.")
        return False
    with db() as conn:
        if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (ctx.author.id,)).fetchone():
            await ctx.send("You must first choose a starter.")
            return False
        party_rows = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6 ORDER BY slot",
                                  (ctx.author.id,)).fetchall()
    lead = None
    if slot:                                   # `!explore lake 3`: party slot 3 leads
        lead = await party_target(ctx, slot)
        if not lead:
            return False
    if order:                                  # a team preview's whole order (Illusion: who Zoroark looks like)
        rank = {int(s): i for i, s in enumerate(order)}
        party_rows = sorted(party_rows, key=lambda r: rank.get(r["slot"], len(rank) + r["slot"]))
    rows = (([lead] if lead else []) + [r for r in party_rows if not lead or r["id"] != lead["id"]])[:6]
    if not rows:
        await ctx.send("Your Party is empty. Move a Pokemon from your Box (Pokémon > Box) to lead!")
        return False

    ACTIVE_BATTLES.add(ctx.author.id)
    try:
        async with ctx.typing():
            loaded = await asyncio.gather(*(pokemon_from_row(r) for r in rows))
            party_pokes = [apply_battle_level(p, r) for r, p in zip(rows, loaded) if p]       # !set battle levels
            if not party_pokes:
                raise RuntimeError("could not load party")
            from pokebot.missions import weekly_legend_for
            legend = None if opp_factory else await weekly_legend_for(ctx.author.id, route)
            if opp_factory:
                opp = await opp_factory()
            elif legend:                 # exploring a trail of its type: the trainer's weekly-mission legendary
                from pokebot.legendary import build_legend
                from pokebot.config import WILD_HIDDEN_ODDS
                opp = await build_legend(legend, hidden_odds=WILD_HIDDEN_ODDS["legendary"])
            else:      # common wild Pokemon stay within WILD_LEVEL_MARGIN levels of the party's average level
                cap = round(sum(p["level"] for p in party_pokes) / len(party_pokes)) + WILD_LEVEL_MARGIN
                badges, elite = progress(ctx.author.id)       # gym badges (and the Elite Four): higher levels, rarer finds
                from pokebot.missions import mark_daily_target, mission_spawn
                from pokebot.hunt import get as hunt_of
                uid = ctx.author.id
                opp = await generate_wild(route, max_level=cap, ceiling=wild_ceiling(badges, elite), weights=rarity_weights(badges, elite),
                                          spawn=lambda pool: mission_spawn(uid, pool),    # mission lines show up more
                                          party=party_pokes,                          # Synchronize, Cute Charm
                                          hunt=hunt_of(uid))                          # the hunted species (hunt.py)
                await mark_daily_target(uid, opp)          # a mission's line: likelier shiny / HA (until replaced), easier to catch (until done)
                from pokebot.shiny_hunt import encounter as shiny_chain
                n = await shiny_chain(uid, route.get("key"), opp)   # staying on one route: a shiny chain (shiny_hunt.py)
                if n:                                      # shown on the battle screen (activity_scene "chain")
                    from pokebot.shiny_hunt import charm, odds
                    opp["shiny_chain"] = {"n": n, "odds": odds(n, charm(uid))}
                if route.get("egg_groups"):                # an egg-group route: its egg groups on the battle screen
                    opp["egg_groups"] = await species_egg_groups(opp)
            if not opp:
                raise RuntimeError("could not generate opponent")
            overworld_reveal(party_pokes, opp)
            from pokebot.met import of_route
            opp.setdefault("met", of_route(route))              # where it's met, if caught (met.py)
            if not view_factory:                                # a wild Pokemon's rarity tier, by its name on the HUD
                from pokebot.api import get_species
                from pokebot.wild import family_rarity
                sp = await get_species(opp.get("species") or opp["name"])
                opp["rarity"] = await family_rarity(opp.get("id"), sp) if sp else None
            from pokebot.dex_registry import mark_seen
            from pokebot.dex_registry import dex_number
            mark_seen(ctx.author.id, await dex_number(opp))         # the Pokedex: seen (a form by its species)
            await asyncio.gather(attach_forms(opp), *(attach_forms(p) for p in party_pokes))
        view = (view_factory or BattleView)(ctx.author, party_pokes, opp, route_name=route["name"])
        if opp.get("mission_target"):
            view.log.append("This Pokemon is on your missions! It's easier to catch.")
        leads_enter(view)
        await view.send_initial(ctx)
        return True
    except Exception as e:
        ACTIVE_BATTLES.discard(ctx.author.id)
        LOGGER.error("Battle setup failed", exc_info=e)
        await ctx.send("Error starting battle. Please try again.")
        return False
