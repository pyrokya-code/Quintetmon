"""The Elite Four run (this season's region, gyms.current_region): Kanto's Lorelei, Bruno, Agatha, Lance and the Champion,
Blue (Johto's Will, Koga, Bruno, Karen and Lance), in one go, with a short rest in between.

    a run         starts with Lorelei; each win moves it on to the next member, and between the four members the party
                  carries over as it ended the battle before, after a rest (REST_HP): status cured, PP restored, half the
                  max HP back, and a fainted Pokemon revived with half its HP; held items come back (an eaten Berry or a
                  knocked-off item is held again). HP is kept as a share of max HP, since the level cap rises with each
                  member. The Champion is not part of the run: beating Lance leaves the run waiting on it (next = the
                  Champion, state emptied), a battle of its own: fully healed, any party (no party check), and losing it
                  doesn't end the run (is_champion).
                  Stored in elite_runs: it survives a restart.
    it ends       losing to one of the four, giving up or a timeout ends it, and so does changing the party in between (the next try starts
                  over with Lorelei). Beating the Champion completes it.
    first time    each member gives its win (gym_badges) and FIRST_WIN_COINS as it falls; the Champion also gives any
                  member's still missing (runs from before that rule) and takes the wild level cap to 100.
    rematch       once the Champion is beaten: each member and the Champion is a level 100 rematch of its own, like a
                  gym's (gyms.is_rematch): its own daily try, fully healed, any order, no run.
    Hall of Fame  the winning party, by DM, as a picture.
"""

from __future__ import annotations

import asyncio
import json
import time

from pokebot.config import LOGGER
from pokebot.database import db

STATE_KEYS = ("status", "status_turns", "tox_count", "pp")          # held items aren't carried: they come back
REST_HP = 0.5                       # between members: this share of the max HP back (a fainted one comes back with it)


def rest(state):
    """The rest between two members: status cured, PP restored, REST_HP of the HP back (fainted ones revived)."""
    for st in state.values():
        st["hp"] = min(1.0, (st.get("hp") or 0.0) + REST_HP)
        st["status"], st["status_turns"], st["tox_count"], st["pp"] = None, 0, 0, {}
    return state


def current(user_id):
    """The trainer's run, only when it is this season's region's (a run left from an earlier region is over: runs from
    before regions are Kanto's)."""
    from pokebot.gyms import current_region
    with db() as conn:
        row = conn.execute("SELECT data FROM elite_runs WHERE user_id = ?", (user_id,)).fetchone()
    run = json.loads(row["data"]) if row else None
    if run and run.get("region", "kanto") != current_region():
        end(user_id)
        return None
    return run


def save(user_id, run):
    with db() as conn:
        conn.execute("INSERT INTO elite_runs (user_id, data) VALUES (?, ?) ON CONFLICT(user_id) DO UPDATE SET data = excluded.data",
                     (user_id, json.dumps(run)))


def end(user_id):
    with db() as conn:
        conn.execute("DELETE FROM elite_runs WHERE user_id = ?", (user_id,))


def party_ids(user_id):
    with db() as conn:
        return sorted(r["id"] for r in conn.execute("SELECT id FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6",
                                                    (user_id,)))


def is_champion(key):
    """The Champion isn't part of the run: once the four are beaten it's a battle of its own (fresh, any party, retries)."""
    from pokebot.gyms import GYMS, elite_keys
    return key in GYMS and key == elite_keys(GYMS[key]["region"])[-1]


def next_key(user_id):
    """The member this trainer's run faces next (the first member, Lorelei / Will, when there's no run)."""
    from pokebot.gyms import elite_keys
    keys = elite_keys()
    run = current(user_id)
    return keys[run["next"]] if run else keys[0]


def start(user_id, rematch, party):
    from pokebot.gyms import current_region
    run = {"rematch": bool(rematch), "next": 0, "party": sorted(p["db_id"] for p in party if p.get("db_id")),
           "state": {}, "started": int(time.time()), "region": current_region()}
    save(user_id, run)
    return run


def snapshot(party):
    """How each Pokemon ended the battle: what the next one starts with."""
    out = {}
    for p in party:
        if p.get("db_id") is None:
            continue
        out[str(p["db_id"])] = {"hp": 0.0 if p["current_hp"] <= 0 else p["current_hp"] / max(1, p["max_hp"]),
                                **{k: p.get(k) for k in STATE_KEYS}}
    return out


def apply(party, run, reorder=True):
    """The party as the rest after the previous battle of the run left it. The lead is the first one still standing
    (reorder; the team preview keeps the party's order)."""
    for p in party:
        st = run["state"].get(str(p.get("db_id")))
        if not st:
            continue
        p["current_hp"] = 0 if st["hp"] <= 0 else max(1, round(st["hp"] * p["max_hp"]))
        for k in STATE_KEYS:
            if k in st:
                p[k] = dict(st[k]) if isinstance(st[k], dict) else st[k]
    alive = [p for p in party if p["current_hp"] > 0]
    if reorder and alive and party[0]["current_hp"] <= 0:
        party.remove(alive[0])
        party.insert(0, alive[0])
    return party


def won_member(user_id, key, party):
    """A member beaten: the run moves on. Returns the next member's key, or None when the Champion fell (run over)."""
    from pokebot.gyms import GYMS, elite_keys
    run = current(user_id)
    if run is None:
        return None
    ELITE_KEYS = elite_keys(GYMS[key]["region"])
    i = ELITE_KEYS.index(key)
    if i + 1 >= len(ELITE_KEYS):
        end(user_id)
        from pokebot import feed
        feed.champion(user_id, run.get("rematch"))                 # Home's feed
        return None
    champion = i + 2 >= len(ELITE_KEYS)                            # the last battle starts fresh
    run["next"], run["state"] = i + 1, {} if champion else rest(snapshot(party))
    save(user_id, run)
    return ELITE_KEYS[i + 1]


# ---- the Hall of Fame -------------------------------------------------------------------------------------------------
async def send_hall_of_fame(user_id, trainer_name, party, rematch=False, region="Kanto"):
    """The winning party, as a picture, by DM (region: the Elite Four's region's name)."""
    import discord
    from pokebot.bot import bot
    from pokebot.i18n import get_pref, tr, use_user
    from pokebot.rendering import load_sprite, render_hall_of_fame
    lang = get_pref(user_id)[0] or "en"
    try:
        sprites = await asyncio.gather(*(load_sprite(p.get("front_sprite")) for p in party))
        when = time.strftime("%Y-%m-%d")
        buf = await asyncio.to_thread(render_hall_of_fame, party, sprites, trainer_name, when)
        use_user(user_id)
        user = bot.get_user(user_id) or await bot.fetch_user(user_id)
        embed = discord.Embed(title=tr("Hall of Fame", lang), color=discord.Color.gold(),
                              description=tr("Congratulations! {0} and this team beat the {1} Elite Four and the Champion.",
                                             lang).format(trainer_name, region)
                              + ("" if not rematch else "\n" + tr("(Rematch at level 100.)", lang)))
        embed.set_image(url="attachment://hall_of_fame.png")
        await user.send(embed=embed, file=discord.File(buf, "hall_of_fame.png"))
        return True
    except Exception as e:                                # DMs closed, Discord down...: the win stays
        LOGGER.warning("Hall of Fame DM failed for %s: %s", user_id, e)
        return False
