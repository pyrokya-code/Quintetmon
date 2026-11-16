"""A ranked battle between trainers of (possibly) different servers.

It is the PvP battle (pvp.PvPBattleView): played in each trainer's DMs, drawn from their own side, in their own language,
with private move menus, the turn timer and forfeit. On top of that it shows both ratings and, when it ends, applies the
Elo change once (ranked.record_result) and writes it in the log. It survives a restart like every battle.
"""

from __future__ import annotations

import discord

from pokebot.battle_store import resumable
from pokebot.config import LOGGER
from pokebot.pvp import SIDES, PvPBattleView, other_side
from pokebot.ranked import record_result, tier_of


@resumable("ranked")
class RankedBattleView(PvPBattleView):
    PERSIST = PvPBattleView.PERSIST + ("ratings",)

    def __init__(self, user_a, user_b, party_a, party_b, ratings):
        super().__init__(user_a, user_b, party_a, party_b)
        self.ratings = {"player": ratings[0], "opp": ratings[1]}       # ratings when the battle started (shown on top)
        self.rated = False

    def persist_key(self):
        return f"ranked:{self.users['player'].id}:{self.users['opp'].id}"

    @classmethod
    def restore(cls, users, state):
        view = super().restore(users, state)
        view.rated = False
        return view

    def intro_text(self, viewer, restarted=False):
        rival = self.users[other_side(viewer)].display_name
        if restarted:
            return f"The bot restarted: your ranked battle against **{rival}** continues here!"
        return f"Ranked battle against **{rival}**! Good luck!"

    def make_embed(self, viewer="player"):
        embed = super().make_embed(viewer)
        me, rival = self.users[viewer], self.users[other_side(viewer)]
        rm, rr = self.ratings[viewer], self.ratings[other_side(viewer)]
        embed.title = f"Ranked: {me.display_name} ({rm}, {tier_of(rm)}) vs {rival.display_name} ({rr}, {tier_of(rr)})"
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
