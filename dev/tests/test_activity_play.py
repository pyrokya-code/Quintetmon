"""Activity phase 3 (activity_play.py): a battle started from the Activity runs its command with stand-ins for Discord;
the screen keeps the main message, a private panel and notes; presses call the very component's callback; stale or
unknown buttons and menu values are refused; pictures need their message's secret key; idle battles time out."""
import asyncio, io, json
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
import discord
from pokebot import activity_play as P
from pokebot.checks import ACTIVE_BATTLES

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)


class FakeBattle(discord.ui.View):
    """A tiny battle: 'Hit' ends it, 'Pokemon' opens a private menu whose choice edits the battle."""
    def __init__(self):
        super().__init__()
        self.over, self.timed_out, self.hits = False, False, 0
        self.hit = discord.ui.Button(label="Hit", style=discord.ButtonStyle.primary, row=0)
        self.menu = discord.ui.Button(label="Pokemon", style=discord.ButtonStyle.secondary, row=1)
        self.hit.callback, self.menu.callback = self.on_hit, self.on_menu
        self.add_item(self.hit); self.add_item(self.menu)

    async def on_hit(self, inter):
        self.hits += 1
        if self.hits >= 2:
            self.over = True
            self.clear_items()
            await inter.response.edit_message(embed=discord.Embed(title="You win!"), view=self)
            await inter.followup.send("Earned 100 coins.")
        else:
            await inter.response.edit_message(embed=discord.Embed(title="Hit!"), view=self)

    async def on_menu(self, inter):
        pick = discord.ui.Select(placeholder="Choose", options=[discord.SelectOption("Pikachu", "1"),
                                                                 discord.SelectOption("Gengar", "2")])
        battle = inter.message
        async def chosen(i2):
            await battle.edit(embed=discord.Embed(title=f"Go, {i2.data['values'][0]}!"))
            await i2.response.edit_message(content="Switched.", view=None)
        pick.callback = chosen
        v = getattr(self, "menu_cls", discord.ui.View)(); v.add_item(pick)
        await inter.response.send_message("Pick one", view=v, ephemeral=True)

    async def on_timeout(self):
        self.timed_out = self.over = True


class FakeCommand:
    def __init__(self): self.calls = []
    async def callback(self, ctx, route_name=None, slot=None):
        self.calls.append((route_name, slot))
        await ctx.send("Searching...")
        view = FakeBattle()
        await ctx.send(embed=discord.Embed(title="Battle started"), view=view,
                       file=discord.File(io.BytesIO(b"\x89PNGfake"), filename="battle.png"))
        self.view = view


CMD = FakeCommand()
P.bot = type("B", (), {"get_command": staticmethod(lambda name: CMD if name == "explore" else None)})()

# what the Activity can start, with its arguments in order
assert "evtower" not in P.START_COMMANDS and P.START_COMMANDS["explore"] == ("route_name", "slot")

# unknown commands are refused
status, st = run(P.start(5, "Ari", "trade", {}, "en"))
assert status == 400

# start: the command's text becomes a note, its battle message the main screen, with the picture behind a key
status, st = run(P.start(5, "Ari", "explore", {"route_name": " fire ", "slot": ""}, "en"))
assert status == 200 and CMD.calls[-1] == ("fire", None), (status, CMD.calls)
from pokebot.activity_api import user_setting as _us
assert _us(5, "last_route") == "fire"                         # Explore opens on it next time (/api/me "last_route")
P.remember_route(5, "no-such-route")
assert _us(5, "last_route") == "fire"                         # nonsense is never kept
assert st["in_battle"] and st["notes"] == ["Searching..."] and st["main"]["embed"]["title"] == "Battle started"
main = st["main"]
labels = [c["label"] for c in main["components"]]
assert labels == ["Hit", "Pokemon"] and main["components"][0]["style"] == "primary", main["components"]
url = main["image"]
mid, key = int(url.split("/")[4]), url.split("?k=")[1]
assert P.image_of(mid, key)[0] == b"\x89PNGfake" and P.image_of(mid, key)[1] == "image/png"
assert P.image_of(mid, "wrong") == (None, None) and P.image_of(mid, "") == (None, None)

# a second battle can't start while one is running
status, st = run(P.start(5, "Ari", "explore", {}, "en"))
assert status == 409 and st["main"]["id"] == main["id"]
ACTIVE_BATTLES.add(6) if isinstance(ACTIVE_BATTLES, set) else ACTIVE_BATTLES.__setitem__(6, True)
status, st = run(P.start(6, "Bo", "explore", {}, "en"))
assert status == 409 and st["main"] is None
(ACTIVE_BATTLES.discard(6) if isinstance(ACTIVE_BATTLES, set) else ACTIVE_BATTLES.pop(6, None))

# the menu button opens a private panel over the battle; a bad menu value is refused; a good one edits the battle
menu_id = main["components"][1]["id"]
status, st = run(P.press(5, "Ari", main["id"], menu_id, [], "en"))
assert status == 200 and st["panel"] and st["panel"]["content"] == "Pick one" and st["main"]["id"] == main["id"]
sel = st["panel"]["components"][0]
assert sel["type"] == "select" and [o["value"] for o in sel["options"]] == ["1", "2"]
status, _ = run(P.press(5, "Ari", st["panel"]["id"], sel["id"], ["99"], "en"))
assert status == 400
status, st = run(P.press(5, "Ari", st["panel"]["id"], sel["id"], ["2"], "en"))
assert status == 200 and st["main"]["embed"]["title"] == "Go, 2!" and st["panel"]["content"] == "Switched."
run(P.close_panel(5))
assert P.state_json(P.SCREENS[5], "en")["panel"] is None

# the switch row (Showdown's): the battle's "Pokemon" button is marked as the way to switch, with the party slots it
# takes; one press of "switch" opens the menu and picks at once, and the menu doesn't stay open
CMD.view.open_switch = CMD.view.on_menu
CMD.view.switch_options = lambda: [discord.SelectOption(label="Pikachu", value="1"), discord.SelectOption(label="Gengar", value="2")]
comp = next(c for c in P.state_json(P.SCREENS[5], "en")["main"]["components"] if c["label"] == "Pokemon")
assert comp["switch"] == ["1", "2"] and comp["forced"] is False, comp
status, st = run(P.press(5, "Ari", main["id"], "switch", ["1"], "en"))
assert status == 200 and st["main"]["embed"]["title"] == "Go, 1!" and st["panel"] is None, st
status, st = run(P.press(5, "Ari", main["id"], "switch", ["7"], "en"))     # not a slot the menu offers
assert status == 400 and st["panel"] is None and st["main"]["embed"]["title"] == "Go, 1!"
del CMD.view.open_switch
status, st = run(P.press(5, "Ari", main["id"], "switch", ["1"], "en"))     # no way to switch here
assert status == 409

# a team preview's whole order (only offered with an Illusion user): the first leads through the lead menu, the
# rest is kept for the battle's start; unknown / repeated values are dropped, missing ones follow in their own order
lead_sel = discord.ui.Select(placeholder="Choose your lead!", options=[discord.SelectOption(label=x, value=x) for x in "123"])
picked = []
async def _lead(i): picked.append(i.data["values"][0])
lead_sel.callback = _lead
CMD.view.add_item(lead_sel)
status, st = run(P.press(5, "Ari", main["id"], "order", ["3", "9", "3", "1"], "en"))
assert status == 200 and picked == ["3"] and CMD.view.order == [3, 1, 2], (status, picked, getattr(CMD.view, "order", None))
status, _ = run(P.press(5, "Ari", main["id"], "order", ["9"], "en"))
assert status == 400
CMD.view.children.remove(lead_sel)

# stale / unknown buttons
status, st = run(P.press(5, "Ari", 999999, "nope", [], "en"))
assert status == 409 and st["notes"] == ["That button is out of date."]
status, st = run(P.press(5, "Ari", main["id"], "nope", [], "en"))
assert status == 409

# fighting to the end: the main screen keeps the result, the follow-up text becomes a note, no buttons are left
hit_id = main["components"][0]["id"]
# a battle menu (MenuPanel: the ball list, the party) left open goes when the battle moves on from its main screen
# (Catch, the last ball, a move): it would come back over the next turn
from pokebot.views.wild_battle import MenuPanel
CMD.view.menu_cls = MenuPanel
status, st = run(P.press(5, "Ari", main["id"], menu_id, [], "en"))
assert st["panel"] and st["panel"]["content"] == "Pick one"
status, st = run(P.press(5, "Ari", main["id"], hit_id, [], "en"))
assert status == 200 and st["panel"] is None and st["main"]["embed"]["title"] == "Hit!", st
status, st = run(P.press(5, "Ari", main["id"], hit_id, [], "en"))
assert status == 200 and not st["in_battle"] and st["main"]["components"] == []
assert st["main"]["embed"]["title"] == "You win!" and st["notes"] == ["Earned 100 coins."], st
# ... and a new battle can start
status, st = run(P.start(5, "Ari", "explore", {}, "en"))
assert status == 200 and st["in_battle"] and st["main"]["id"] != main["id"]
old_key_image = P.image_of(mid, key)
assert old_key_image == (None, None)                      # the old battle's picture is gone with its screen

# a battle left alone ends like an ignored Discord battle, and the screen is forgotten
view = CMD.view
run(P.sweep(now=P.SCREENS[5].last + P.IDLE_TIMEOUT - 1))
assert 5 in P.SCREENS and not view.timed_out
run(P.sweep(now=P.SCREENS[5].last + P.IDLE_TIMEOUT + 1))
assert view.timed_out and 5 not in P.SCREENS

# a command crashing doesn't break the screen
async def boom(ctx, route_name=None, slot=None): raise RuntimeError("x")
CMD.callback = boom
status, st = run(P.start(5, "Ari", "explore", {}, "en"))
assert status == 200 and st["main"] is None and st["notes"] == ["Error starting battle. Please try again."]

# ---- exploring: battles follow one another until the player flees (a blackout doesn't stop it); a catch is answered first ----
class Catch(discord.ui.View):
    def __init__(self):
        super().__init__(); self.done, self.caught, self.kept = False, {"name": "Eevee"}, False
        keep = discord.ui.Button(label="Keep"); keep.callback = self.keep; self.add_item(keep)
    async def keep(self, inter):
        self.done, self.kept = True, True
        await inter.response.edit_message(content="Eevee joined your Party!", view=None)
    async def on_timeout(self):
        self.done, self.kept = True, True


class Hunt(discord.ui.View):
    def __init__(self):
        super().__init__()
        self.over, self.party = False, [{"current_hp": 50}]
        for label, cb in (("Win", self.win), ("Catch", self.catch), ("Faint", self.faint), ("Flee", self.flee_callback)):
            b = discord.ui.Button(label=label); b.callback = cb; self.add_item(b)
    async def win(self, inter):             # like the real battles: a finished battle drops its buttons
        self.over = True; await inter.response.edit_message(embed=discord.Embed(title="Won"), view=None)
    async def catch(self, inter):
        self.over = True; await inter.response.edit_message(embed=discord.Embed(title="Caught"), view=self)
        HUNT.catches.append(Catch()); await inter.followup.send("Keep it?", view=HUNT.catches[-1])
    async def faint(self, inter):
        self.over = True; self.party[0]["current_hp"] = 0
        await inter.response.edit_message(embed=discord.Embed(title="Blacked out"), view=self)
    async def flee_callback(self, inter):
        self.over = True; await inter.response.edit_message(embed=discord.Embed(title="Got away"), view=self)


class HuntCommand:
    def __init__(self): self.calls, self.catches = [], []
    async def callback(self, ctx, route_name=None, slot=None, stat=None):
        self.calls.append(route_name or stat)
        await ctx.send(embed=discord.Embed(title=f"Battle {len(self.calls)}"), view=Hunt())


HUNT = HuntCommand()
P.bot = type("B", (), {"get_command": staticmethod(lambda name: HUNT if name in ("explore", "battle") else None)})()
press = lambda st, label: run(P.press(7, "Cy", st["main"]["id"], next(c["id"] for c in st["main"]["components"]
                                                                       if c["label"] == label), [], "en"))[1]
_, st = run(P.start(7, "Cy", "explore", {"route_name": "fairy"}, "en"))
assert st["hunt"] == "explore" and not st["next"] and HUNT.calls == ["fairy"]
assert run(P.next_battle(7, "Cy", "en"))[0] == 409                  # not while the battle is going on
st = press(st, "Win")
assert st["next"] and st["hunt"]
status, st = run(P.next_battle(7, "Cy", "en"))
assert status == 200 and st["main"]["embed"]["title"] == "Battle 2" and st["in_battle"] and HUNT.calls == ["fairy"] * 2
# a catch: the Keep / Release comes first, then the next battle (its answer shows up as a note)
st = press(st, "Catch")
assert st["panel"] and not st["next"] and run(P.next_battle(7, "Cy", "en"))[0] == 409
st = run(P.press(7, "Cy", st["panel"]["id"], st["panel"]["components"][0]["id"], [], "en"))[1]
assert st["next"] and HUNT.catches[-1].kept
status, st = run(P.next_battle(7, "Cy", "en"))
assert status == 200 and st["main"]["embed"]["title"] == "Battle 3" and "Eevee joined your Party!" in st["notes"], st
# a catch closed without answering keeps the Pokemon, and the exploring goes on
st = press(st, "Catch")
run(P.close_panel(7))
assert HUNT.catches[-1].kept and P.state_json(P.SCREENS[7], "en")["next"]
_, st = run(P.next_battle(7, "Cy", "en"))
# the real battles keep a catch at once while exploring (no Keep / Release): its IVs / nature come as a toast
assert P.exploring(7) and not P.exploring(12345)
st = press(st, "Win")
P.SCREENS[7].main.battle.catch_note = "Eevee: 2x31 IVs (100/186), Timid nature, Adaptability."
_, st = run(P.next_battle(7, "Cy", "en"))
assert "Eevee: 2x31 IVs (100/186), Timid nature, Adaptability." in st["notes"], st["notes"]
from pokebot.views.wild_battle import catch_summary
_ivs = {"hp": 31, "attack": 31, "defense": 0, "special-attack": 10, "special-defense": 20, "speed": 31}
assert catch_summary({"label": "Eevee", "ivs": _ivs, "nature": "Timid", "original_ability": "Anticipation",
                      "is_hidden_ability": True}) == "Eevee: 3x31 IVs (123/186), Timid nature, Anticipation (Hidden Ability)."
from pokebot.i18n import tr
assert tr("Eevee: 3x31 IVs (123/186), Timid nature, Anticipation.", "es") == \
    "Eevee: 3x31 en IVs (123/186), naturaleza Timid, Anticipation."
# fleeing ends it
st = press(st, "Flee")
assert not P.exploring(7)
assert not st["hunt"] and not st["next"] and run(P.next_battle(7, "Cy", "en"))[0] == 409
# blacking out doesn't end it: only fleeing does
_, st = run(P.start(7, "Cy", "explore", {"route_name": "fire"}, "en"))
st = press(st, "Faint")
assert st["hunt"] == "explore" and st["next"]
_, st = run(P.next_battle(7, "Cy", "en")); assert st["in_battle"]
st = press(st, "Flee"); assert not st["hunt"]
# the Stop button ends it after a win; a quick battle never chains
_, st = run(P.start(7, "Cy", "explore", {"route_name": "fire"}, "en"))
st = press(st, "Win"); assert st["next"]
P.stop_hunt(7); assert not P.state_json(P.SCREENS[7], "en")["next"]
_, st = run(P.start(7, "Cy", "battle", {}, "en"))
assert not st["hunt"]
st = press(st, "Win"); assert not st["next"]
print("test_activity_play OK")

# a battle drawn as a scene has no "Pikachu vs Pidgey" title: it names the Pokemon out at the END of the turn (a spoiler
# while a switch or faint still plays); PvP keeps its trainers' names
import pokebot.activity_play as _AP
_old = (_AP._scene, _AP._embed_json, _AP._preview)
_AP._scene, _AP._preview = (lambda m, v, l: {"turn": 1}), (lambda m, v, l: None)
_AP._embed_json = lambda e, l: {"title": "Pikachu vs Pidgey", "author": "Route"}
class _Msg:
    id, version, content, deleted, view, watchers, image, embed, key = 1, 1, None, False, None, [], None, object(), "k"
    battle = type("BattleView", (), {})()
j = _AP._message_json(_Msg(), "en")
assert j["embed"]["title"] is None and j["embed"]["author"] == "Route", j
_Msg.battle = type("PvPBattleView", (), {})()
assert _AP._message_json(_Msg(), "en")["embed"]["title"] == "Pikachu vs Pidgey"
_AP._scene, _AP._embed_json, _AP._preview = _old
print("scene title ok")
