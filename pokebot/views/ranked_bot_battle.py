"""A ranked battle against a bot (ranked_bots.py): the world boss battle (Mega Evolution, Tera and a Z-Move once each)
against a named bot's Smogon sample team at level 100, but thinking with the ranked bots' brain (bot_brain.py): the
planning AI's long simulations, Smogon's matchup data, what this bot learned in its earlier battles and the scouting
report on this player. Every decision is remembered and learned when the battle ends (credited with the result), and
what the player did (lead, moves, switches) goes into their scouting report. No coins or items: the result moves both
ratings by the usual Elo, once."""

from __future__ import annotations

import asyncio

from pokebot.battle_store import resumable
from pokebot.config import LOGGER
from pokebot.views.boss_battle import BossBattleView

BRAIN_SAMPLES = 16          # simulations per option against a player (~2-3 s a turn: one battle, it can think long)


@resumable("rankedbot")
class RankedBotBattleView(BossBattleView):
    FOOTER_LABEL, SIDE_NAME = "Rival", "the rival's"
    TEAM_PREVIEW = True                              # both teams were shown before the lead pick (BotLeadPreview)
    PERSIST = BossBattleView.PERSIST + ("bot", "rated", "lead", "player_lead", "steps", "scout_prev", "_music")

    def __init__(self, owner, party, team, bot, route_name=None):
        self.bot, self.rated = bot, False            # bot: its index in ranked_bot_teams.json
        from pokebot.bot_brain import sp
        self.lead, self.player_lead = sp(team[0]), sp(party[0])
        self.steps = []                              # [[keys, position value before]] of each of its decisions
        self.scout_prev = None
        import random
        from pokebot.music import RIVALS
        self._music = random.choice(RIVALS)           # one rival theme for the whole battle, like a ranked one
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

    # ---- the brain ------------------------------------------------------------------------------------------------
    def scout(self, player_move):
        """What the player just did goes into their scouting report: the move they picked in this matchup, or the
        Pokemon they switched to (out of the one that was facing this bot's)."""
        from pokebot.bot_brain import scout_keys, sp
        from pokebot.ranked_bots import observe
        keys = []
        prev = self.__dict__.get("scout_prev")
        if player_move is not None:
            keys.append(f"mv:{scout_keys(self.player, self.opp)}|{player_move['slug']}")
        elif prev and prev[0] != sp(self.player):
            was = next((m for m in self.party if sp(m) == prev[0]), None)
            if was is not None and was["current_hp"] > 0:     # a switch, not a replacement after a faint
                keys.append(f"sw:{prev[0]}|{prev[1]}|{sp(self.player)}")
        self.scout_prev = [sp(self.player), sp(self.opp)]
        try:
            observe(self.owner.id, keys)
        except Exception:
            pass

    async def planner_action(self, player_move):
        """The bot's brain picks (it knows the player's move this turn, like every AI here); the decision is kept to
        be learned when the battle ends."""
        from pokebot import bot_brain
        from pokebot.ranked_bots import memory
        self.scout(player_move)
        opts = self.ai_options()
        try:
            mem = memory(self.bot)
            action, keys = await asyncio.to_thread(
                bot_brain.decide, self.field, "opp", mem, None, player_move, True, opts["allow_tera"], opts["allow_z"],
                BRAIN_SAMPLES, opts["turns"], False, bot_brain.random, opts["allow_switch"])
        except Exception as e:
            LOGGER.warning("Ranked bot brain failed, using the planner: %s", e)
            return await super().planner_action(player_move)
        if action is not None and keys:
            self.__dict__.setdefault("steps", []).append([list(keys), bot_brain.value_for(self.field, "opp")])
        return action

    def best_next(self):
        """After a faint: the brain's replacement (simulations, Smogon's counters, what it learned)."""
        alive = [p for p in self.team if p is not self.opp and p["current_hp"] > 0]
        if not alive:
            return None
        from pokebot import bot_brain
        from pokebot.engine.planner import BOSS_TURNS
        from pokebot.ranked_bots import memory
        try:
            idx, keys = bot_brain.replacement(self.field, "opp", memory(self.bot), 4, BOSS_TURNS)
        except Exception:
            return super().best_next()
        if idx is None:
            return alive[0]
        if keys:
            self.__dict__.setdefault("steps", []).append([list(keys), bot_brain.value_for(self.field, "opp")])
        return self.field["parties"]["opp"][idx]

    def rate(self, won, log):
        if self.rated:
            return
        self.rated = True
        from pokebot import bot_brain
        from pokebot.ranked import tier_of
        from pokebot.ranked_bots import learn, log_result, record_bot_result
        try:
            bot_won = not won
            steps = [(tuple(k), v) for k, v in self.__dict__.get("steps", [])]
            final = bot_brain.value_for(self.field, "opp") if getattr(self, "field", None) else 0.0
            lessons = bot_brain.lessons_from(steps, final, bot_won)
            result = 1.0 if bot_won else -1.0
            lessons += [(f"L:{self.lead}|{self.player_lead}", result), (f"L:{self.lead}", result)]
            learn(self.bot, lessons)                                          # what it learned this battle
            old, new = record_bot_result(self.owner.id, self.bot, won)
            log_result(self.bot, bot_won, opp_player=self.owner.id, turns=getattr(self, "turn", None), lead=self.lead,
                       opp_lead=self.player_lead)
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
            from pokebot.bot_brain import sp
            from pokebot.ranked_bots import observe
            observe(self.owner.id, [f"lead:{sp(party[0])}"])
        except Exception:
            pass
        try:
            view = RankedBotBattleView(self.owner, party, self.team, self.bot, route_name="Ranked")
            from pokebot.views.wild_battle import leads_enter
            leads_enter(view)                        # the leads' entry abilities and items (Intimidate, Born to Rule...)
            await view.send_initial(self.ctx)
        except Exception as e:
            ACTIVE_BATTLES.discard(self.owner.id)
            BUSY.discard(self.bot)
            LOGGER.error("Ranked bot battle start failed", exc_info=e)
            try:
                await self.ctx.send("Error starting the ranked battle. Please try again.")
            except Exception:
                pass
