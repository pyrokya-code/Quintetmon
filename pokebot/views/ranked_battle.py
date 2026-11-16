"""A ranked battle between trainers of (possibly) different servers.

It is the PvP battle (pvp.PvPBattleView: private move menus, turn timer, forfeit) shown in BOTH players' channels: one
message per channel, each one in the language of the player who reads it, both edited after every turn. Buttons work on
either message (the view knows who is who). When it ends, the Elo change is applied (ranked.record_result) and written
in the log. It is saved after every turn like every battle, with both channels, so it survives a restart.
"""

from __future__ import annotations

import asyncio
import io

import discord

from pokebot.battle_store import drop_battle, resumable, save_battle
from pokebot.config import LOGGER
from pokebot.i18n import use_user
from pokebot.pvp import SIDES, PvPBattleView
from pokebot.ranked import record_result, tier_of
from pokebot.rendering import load_sprite, render_battle_scene


@resumable("ranked")
class RankedBattleView(PvPBattleView):
    PERSIST = PvPBattleView.PERSIST + ("channel_ids", "ratings")

    def __init__(self, user_a, user_b, party_a, party_b, channel_ids, ratings):
        super().__init__(user_a, user_b, party_a, party_b)
        self.channel_ids = {"player": channel_ids[0], "opp": channel_ids[1]}
        self.ratings = {"player": ratings[0], "opp": ratings[1]}       # ratings when the battle started (shown on top)
        self.messages = {}                                              # side -> the message in that player's channel
        self.rated = False

    # ---- surviving a restart ----------------------------------------------------------------------------
    def persist_key(self):
        return f"ranked:{self.users['player'].id}:{self.users['opp'].id}"

    @classmethod
    def restore(cls, users, state):
        view = super().restore(users, state)
        view.messages, view.rated = {}, False
        return view

    async def send_resumed(self, channel):
        from pokebot.battle_store import _fetch_channel
        from pokebot.bot import bot
        channels = {}
        for side in SIDES:
            channels[side] = await _fetch_channel(bot, self.channel_ids[side])
        if not all(channels.values()):
            raise LookupError("a ranked channel is gone")
        await self.post(channels, "{mention}, the bot restarted: your ranked battle continues here!")
        self.arm_timer()

    # ---- one message per player's channel -------------------------------------------------------------------
    def targets(self):
        """(side, message) for every distinct message: both players may have queued in the same channel."""
        seen, out = set(), []
        for side in SIDES:
            msg = self.messages.get(side)
            if msg is not None and id(msg) not in seen:
                seen.add(id(msg))
                out.append((side, msg))
        return out

    async def render_bytes(self):
        self.img_no += 1
        p, o = self.mon("player"), self.mon("opp")
        p_sprite, o_sprite = await asyncio.gather(load_sprite(p["back_sprite"] or p["front_sprite"]), load_sprite(o["front_sprite"]))
        buf, ext = await asyncio.to_thread(render_battle_scene, p, o, p_sprite, o_sprite, self.theme, None, self.field)
        self.filename = f"ranked_{self.img_no}.{ext}"
        return buf.getvalue()

    def file(self, data):
        return discord.File(io.BytesIO(data), filename=self.filename)

    async def post(self, channels, text):
        """Posts the battle in each player's channel (once if both share it), in that player's language."""
        data = await self.render_bytes()
        by_channel = {}
        for side in SIDES:
            channel = channels[side]
            if channel.id in by_channel:                    # same channel: one message serves both players
                self.messages[side] = by_channel[channel.id]
                continue
            user = self.users[side]
            use_user(user.id, getattr(channel, "guild", None))
            same = [s for s in SIDES if channels[s].id == channel.id]
            mention = " ".join(self.users[s].mention for s in same)
            msg = await channel.send(content=text.format(mention=mention), embed=self.make_embed(), view=self, file=self.file(data))
            by_channel[channel.id] = self.messages[side] = msg
        self.message = self.messages["player"]               # battle_store keeps this one's ids

    async def send_initial(self, channels):
        await self.post(channels, "{mention} - ranked battle! Good luck!")
        self.arm_timer()
        save_battle(self)

    async def refresh(self):
        self.build_components()
        if self.over:
            drop_battle(self)
        else:
            save_battle(self)
        try:
            data = await self.render_bytes()
        except Exception as e:
            LOGGER.error("Ranked render failed", exc_info=e)
            data = None
        for side, msg in self.targets():
            use_user(self.users[side].id)
            kwargs = {"embed": self.make_embed(), "view": None if self.over else self}
            if data is not None:
                kwargs["attachments"] = [self.file(data)]
            try:
                await msg.edit(**kwargs)
            except discord.HTTPException as e:              # one server losing the message must not stop the other
                LOGGER.warning("Could not update a ranked battle message: %s", e)

    async def update_status(self):
        save_battle(self)
        for side, msg in self.targets():
            use_user(self.users[side].id)
            try:
                await msg.edit(embed=self.make_embed())
            except discord.HTTPException:
                pass

    # ---- what is different from a friendly battle ---------------------------------------------------------
    def make_embed(self):
        embed = super().make_embed()
        a, b = self.users["player"], self.users["opp"]
        ra, rb = self.ratings["player"], self.ratings["opp"]
        embed.title = f"Ranked: {a.display_name} ({ra}, {tier_of(ra)}) vs {b.display_name} ({rb}, {tier_of(rb)})"
        embed.color = discord.Color.gold()
        return embed

    async def conclude(self, winner, log):
        if not self.rated:
            self.rated = True
            winner_id = self.users[winner].id if winner is not None else None
            try:
                change = record_result(self.users["player"].id, self.users["opp"].id, winner_id)
                for side in SIDES:
                    user = self.users[side]
                    old, new = change[user.id]
                    log.append(f"{user.display_name}'s rating: {old} -> {new} ({new - old:+d}, {tier_of(new)})")
            except Exception as e:
                LOGGER.error("Could not record a ranked result", exc_info=e)
        await super().conclude(winner, log)
