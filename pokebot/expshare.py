"""Exp. Share: with `!expshare on`, every other party Pokemon that is still standing gets a share of the EXP after a win.

Rules (kept deliberately simple):
  * the Pokemon that lands the KO gets the full EXP *and* the EVs, exactly as before;
  * with the Exp. Share ON, each other non-fainted party member gets EXP_SHARE_RATE times (now 1: the same) the EXP
    it would have earned as the active Pokemon - and no EVs, like the games; Pokemon at level 100 are skipped;
  * level-ups from shared EXP learn new moves like normal ones (a full moveset just gets a note, use !learn).
"""

from __future__ import annotations

import json

from pokebot.builder import moves_learned_between
from pokebot.config import MAX_LEVEL
from pokebot.database import db
from pokebot.engine.stats import apply_stats, calc_exp_yield, level_from_exp


EXP_SHARE_RATE = 1


async def share_exp(owner_id, party, active, base_exp, foe_level, log):
    """Hands out the shared EXP and saves it. `party` is the list of battle dicts, `active` the one that already got
    the full reward. Returns the names that gained something."""
    gained_text, names = [], []
    for mon in party:
        if mon is active or mon["current_hp"] <= 0 or not mon.get("db_id") or mon.get("true_level"):
            continue                        # (a Pokemon fighting at a !set battle level gains no EXP)
        if mon["level"] >= MAX_LEVEL:
            continue                        # already at the top: nothing to gain, so it isn't listed either
        gain = max(1, int(calc_exp_yield(base_exp, foe_level, mon["level"], mon["growth"]) * EXP_SHARE_RATE))
        old = mon["level"]
        mon["exp"] += gain
        new = level_from_exp(mon["growth"], mon["exp"], old)
        names.append(mon["name"])
        gained_text.append(f"{mon['name']} +{gain}")
        if new > old:
            mon["level"] = new
            apply_stats(mon)
            log.append(f"{mon['name']} grew to Level {new}!")
            for mv in await moves_learned_between(mon, old, new):
                if any(m["slug"] == mv["slug"] for m in mon["moves"]):
                    continue
                if len(mon["moves"]) < 4:
                    mon["moves"].append(mv)
                    log.append(f"{mon['name']} learned {mv['name']}!")
                else:
                    log.append(f"{mon['name']} wants to learn {mv['name']}! Swap it in from its moves (Pokémon > Party).")
        with db() as conn:
            conn.execute("UPDATE pokedex SET level = ?, exp = ?, moves = ? WHERE id = ? AND user_id = ?",
                         (mon["level"], mon["exp"], json.dumps([m["slug"] for m in mon["moves"]]), mon["db_id"], owner_id))
    if gained_text:
        log.append("Exp. Share EXP: " + ", ".join(gained_text))
    return names
