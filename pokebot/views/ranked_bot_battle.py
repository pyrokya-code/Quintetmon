"""A ranked battle against a bot (ranked_bots.py): the world boss battle (planning AI that switches, Terastallizes,
Mega Evolves and uses a Z-Move once) against a named bot's Smogon sample team at level 100, led by the Pokemon it
learned works best. No coins or items: winning or losing moves both ratings at half the usual Elo, once, and the bot
remembers how its lead did."""

from __future__ import annotations

from pokebot.battle_store import resumable
from pokebot.config import LOGGER
from pokebot.views.boss_battle import BossBattleView


@resumable("rankedbot")
class RankedBotBattleView(BossBattleView):
    FOOTER_LABEL, SIDE_NAME = "Rival", "the rival's"
    PERSIST = BossBattleView.PERSIST + ("bot", "rated", "lead")

    def __init__(self, owner, party, team, bot, route_name=None):
        self.bot, self.rated = bot, False            # bot: its index in ranked_bot_teams.json
        self.lead = (team[0].get("species") or team[0].get("name") or "?").lower()
        super().__init__(owner, party, team, "rankedbot", None, route_name=route_name)

    @property
    def bot_entry(self):
        from pokebot.ranked_bots import teams
        return teams()[self.bot]

    @property
    def boss(self):                     # BossBattleView talks about "the boss": here, the bot trainer
        from pokebot.ranked_bots import bot_name
        return {"name": bot_name(self.bot_entry), "coins": 0}

    def author_text(self):                             # like a ranked battle against a trainer
        from pokebot.ranked import get_rating, tier_of
        from pokebot.ranked_bots import bot_id
        rating = get_rating(bot_id(self.bot))["rating"]
        return f"Ranked: vs {self.boss['name']} ({rating}, {tier_of(rating)})"

    def rate(self, won, log):
        if self.rated:
            return
        self.rated = True
        from pokebot.ranked import tier_of
        from pokebot.ranked_bots import learn, record_bot_result
        try:
            learn(self.bot, [(f"lead:{self.lead}", 0.0 if won else 1.0)])        # how its lead did, for next time
            old, new = record_bot_result(self.owner.id, self.bot, won)
            name = getattr(self.owner, "display_name", None) or getattr(self.owner, "name", "You")
            log.append(f"{name}'s rating: {old} -> {new} ({new - old:+d}, {tier_of(new)})")
        except Exception as e:
            LOGGER.error("Could not record a ranked bot result", exc_info=e)

    def pay_victory(self, log):
        self.over, self.won = True, True
        log.append(f"You defeated {self.boss['name']}!")
        self.rate(True, log)

    async def give_first_win(self, log):
        return

    async def refresh(self, interaction):
        if self.over and not self.rated:               # lost or gave up: the rating line shows with the last screen
            if not isinstance(self.log, list):
                self.log = list(self.log or [])
            self.rate(bool(self.won), self.log)
        await super().refresh(interaction)

    async def on_timeout(self):
        if not self.rated:                             # left it unplayed: a loss
            self.rate(False, [])
        await super().on_timeout()
