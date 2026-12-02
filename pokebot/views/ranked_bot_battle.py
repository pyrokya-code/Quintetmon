"""A ranked battle against a bot (ranked_bots.py): the world boss battle (planning AI that switches, Terastallizes,
Mega Evolves and uses a Z-Move once) against a named bot's Smogon sample team at level 100, led by the Pokemon it
learned works best; where the bot learned a clearly better move than the AI's pick, it uses that one. Each of its
moves is a lesson (damage dealt minus taken), learned when the battle ends with how its lead did. No coins or items:
the result moves both ratings by the usual Elo, once."""

from __future__ import annotations

from pokebot.battle_store import resumable
from pokebot.config import LOGGER
from pokebot.views.boss_battle import BossBattleView


@resumable("rankedbot")
class RankedBotBattleView(BossBattleView):
    FOOTER_LABEL, SIDE_NAME = "Rival", "the rival's"
    PERSIST = BossBattleView.PERSIST + ("bot", "rated", "lead", "lessons")

    def __init__(self, owner, party, team, bot, route_name=None):
        self.bot, self.rated = bot, False            # bot: its index in ranked_bot_teams.json
        self.lead = (team[0].get("species") or team[0].get("name") or "?").lower()
        self.lessons = []                            # [[move key, reward]] of this battle
        from pokebot.ranked_bots import BUSY
        BUSY.add(bot)                                # in a battle: no other match for it until this one ends
        super().__init__(owner, party, team, "rankedbot", None, route_name=route_name)

    @classmethod
    def restore(cls, users, state):
        view = super().restore(users, state)
        from pokebot.ranked_bots import BUSY
        BUSY.add(view.bot)                           # a battle resumed after a restart: the bot is busy again
        return view

    def finish(self):
        from pokebot.ranked_bots import BUSY
        BUSY.discard(self.bot)
        super().finish()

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

    async def plan_opponent(self, player_move):
        """The planning AI's pick, swapped for the move the bot learned is clearly better here."""
        action = await super().plan_opponent(player_move)
        if action and action.get("kind") == "move" and action.get("move") is not None:
            from pokebot.engine.restrictions import usable_moves
            from pokebot.ranked_bots import learned_choice
            try:
                better = learned_choice(self.bot, self.opp, self.player, usable_moves(self.opp), action["move"])
                if better is not action["move"]:
                    action = {**action, "move": better, "z": False}
            except Exception:
                pass
        return action

    def play_ai_turn(self, action, player_move, log):
        me, foe = self.opp, self.player
        hp_me, hp_foe = me["current_hp"] / max(1, me["max_hp"]), foe["current_hp"] / max(1, foe["max_hp"])
        super().play_ai_turn(action, player_move, log)
        if action and action.get("kind") == "move" and action.get("move") is not None:
            from pokebot.ranked_bots import move_key
            dealt = hp_foe - foe["current_hp"] / max(1, foe["max_hp"])
            taken = hp_me - me["current_hp"] / max(1, me["max_hp"])
            self.__dict__.setdefault("lessons", []).append(
                [move_key(me, foe, action["move"]), dealt - taken + (0.5 if foe["current_hp"] <= 0 else 0.0)])

    def rate(self, won, log):
        if self.rated:
            return
        self.rated = True
        from pokebot.ranked import tier_of
        from pokebot.ranked_bots import learn, record_bot_result
        try:
            learn(self.bot, [tuple(x) for x in self.__dict__.get("lessons", [])]      # what it learned this battle
                  + [(f"lead:{self.lead}", 0.0 if won else 1.0)])
            old, new = record_bot_result(self.owner.id, self.bot, won)
            from pokebot.ranked_bots import log_result
            log_result(self.bot, not won, opp_player=self.owner.id, turns=getattr(self, "turn", None), lead=self.lead,
                       opp_lead=(self.party[0].get("species") or self.party[0].get("name") or "?").lower()
                       if getattr(self, "party", None) else None)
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
        from pokebot.ranked_bots import BUSY
        BUSY.discard(self.bot)
        if not self.rated:                             # left it unplayed: a loss
            self.rate(False, [])
        await super().on_timeout()


class BotLeadPreview:
    """Team preview before a ranked battle against a bot, like the one against a trainer: both teams in a picture and
    the lead menu (the bot already picked its own). Nobody choosing within PVP_TURN_SECONDS leads with the first."""

    def __init__(self, owner, party, team, bot, ctx):
        self.owner, self.party, self.team, self.bot, self.ctx = owner, party, team, bot, ctx
        self.message, self.started = None, False
        from pokebot.ranked_bots import BUSY
        BUSY.add(bot)                                # matched: no other battle for it meanwhile

    def make_view(self):
        import discord
        from pokebot.i18n import LocalizedView
        from pokebot.pvp import PVP_TURN_SECONDS
        preview = self

        class _View(LocalizedView):
            async def on_timeout(self):
                await preview.begin(0)

        view = _View(timeout=PVP_TURN_SECONDS)
        options = [discord.SelectOption(label=f"{i + 1}. {p['name']} Lv.{p['level']}", value=str(i))
                   for i, p in enumerate(self.party) if p["current_hp"] > 0]
        select = discord.ui.Select(placeholder="Choose your lead!", options=options, row=0)

        async def chosen(interaction):
            if interaction.user.id != self.owner.id:
                await interaction.response.send_message("This isn't your battle.")
                return
            await interaction.response.defer()
            view.stop()
            await self.begin(int(interaction.data["values"][0]))

        select.callback = chosen
        view.add_item(select)
        return view

    async def send(self):
        import asyncio
        import discord
        from pokebot.i18n import tr
        from pokebot.ranked_bots import bot_name, teams
        from pokebot.rendering import load_sprite, render_team_preview
        from pokebot.pvp import plain_text
        rival = bot_name(teams()[self.bot])
        mine = [{**m, "label": plain_text(m.get("label") or m["name"])} for m in self.party]
        theirs = [{**m, "label": plain_text(m.get("label") or m["name"])} for m in self.team]
        sprites = await asyncio.gather(*(load_sprite(m["front_sprite"]) for m in mine + theirs))
        buf = await asyncio.to_thread(render_team_preview, mine, theirs, sprites[:len(mine)], sprites[len(mine):],
                                      0, tr("Your team"), tr(f"{rival}'s team"))
        name = getattr(self.owner, "display_name", None) or getattr(self.owner, "name", "You")
        embed = discord.Embed(title=f"{name} vs {rival}", color=discord.Color.red(),
                              description="Team preview: both teams are shown. Choose your lead below - your rival "
                                          "can't see it.")
        embed.set_author(name=f"{name} vs {rival}")
        embed.set_image(url="attachment://preview.png")
        self.message = await self.ctx.send(embed=embed, view=self.make_view(), file=discord.File(buf, "preview.png"))

    async def begin(self, lead):
        """Starts the battle with party[lead] out first."""
        if self.started:
            return
        self.started = True
        from pokebot.checks import ACTIVE_BATTLES
        from pokebot.ranked_bots import BUSY
        if self.message is not None:
            try:
                await self.message.edit(view=None)
            except Exception:
                pass
        if not 0 <= lead < len(self.party) or self.party[lead]["current_hp"] <= 0:
            lead = 0
        party = [self.party[lead]] + [p for i, p in enumerate(self.party) if i != lead]
        try:
            view = RankedBotBattleView(self.owner, party, self.team, self.bot, route_name="Ranked")
            await view.send_initial(self.ctx)
        except Exception as e:
            ACTIVE_BATTLES.discard(self.owner.id)
            BUSY.discard(self.bot)
            LOGGER.error("Ranked bot battle start failed", exc_info=e)
            try:
                await self.ctx.send("Error starting the ranked battle. Please try again.")
            except Exception:
                pass
