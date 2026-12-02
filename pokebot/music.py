"""Battle music for the Activity, the way Pokemon Showdown does it: the official tracks Showdown hosts
(play.pokemonshowdown.com/audio/), streamed through the bot (/api/music/<track>.mp3; nothing is stored in the repo).

Showdown has no theme per leader, so each kind of battle gets the closest one it has:
    gym leaders         bw2-kanto-gym-leader (Black 2 / White 2's Kanto Gym Leader theme)
    Elite Four          spl-elite4                Champion Blue: bw2-rival (he is your rival)
    world bosses        their own "music" (Ash: xy-rival), else bw-subway-trainer
    PvP / ranked        a rival theme, the same one for the whole battle
    wild / legendary    the trainer theme of a generation: the player's pick in Profile, or the wild Pokemon's own
"""

from __future__ import annotations

import random

SHOWDOWN_AUDIO = "https://play.pokemonshowdown.com/audio/"
TRACKS = ("bw-rival", "bw-subway-trainer", "bw-trainer", "bw2-homika-dogars", "bw2-kanto-gym-leader", "bw2-rival",
          "colosseum-miror-b", "dpp-rival", "dpp-trainer", "hgss-johto-trainer", "hgss-kanto-trainer", "oras-rival",
          "oras-trainer", "sm-rival", "sm-trainer", "spl-elite4", "xd-miror-b", "xy-rival", "xy-trainer")
RIVALS = ("bw-rival", "bw2-rival", "dpp-rival", "oras-rival", "sm-rival", "xy-rival")
GEN_TRACKS = {1: "hgss-kanto-trainer", 2: "hgss-johto-trainer", 3: "oras-trainer", 4: "dpp-trainer", 5: "bw-trainer",
              6: "xy-trainer", 7: "sm-trainer", 8: "sm-trainer", 9: "sm-trainer"}
GEN_ENDS = (151, 251, 386, 493, 649, 721, 809, 905, 1025)          # the last Pokedex number of each generation


def gen_of(dex):
    try:
        dex = int(dex)
    except (TypeError, ValueError):
        return None
    return next((n for n, end in enumerate(GEN_ENDS, start=1) if dex <= end), None)


def track_for(view, viewer_id):
    """The Showdown track this battle plays (a name of TRACKS), or None."""
    from pokebot.gyms import GYMS
    kind, key = type(view).__name__, getattr(view, "boss_key", None)
    if kind == "GymBattleView" and key:
        gym = GYMS.get(key, {})
        if gym.get("title") == "Champion":
            return "bw2-rival"
        return "spl-elite4" if gym.get("elite") else "bw2-kanto-gym-leader"
    if kind == "BossBattleView" and key:
        from pokebot.bosses import BOSSES
        return (BOSSES.get(key) or {}).get("music") or "bw-subway-trainer"
    if getattr(view, "users", None) is not None or kind == "RankedBotBattleView":
        # PvP / ranked (against a trainer or a bot alike): one random rival theme for the whole battle
        if not view.__dict__.get("_music"):
            view.__dict__["_music"] = random.choice(RIVALS)
        return view.__dict__["_music"]
    opp = getattr(view, "opp", None) or {}
    try:
        from pokebot.activity_api import user_setting
        pick = user_setting(viewer_id, "music_gen")
    except Exception:
        pick = None
    gen = int(pick) if pick and pick.isdigit() else gen_of(opp.get("id"))
    return GEN_TRACKS.get(gen or 5)


def music_url(view, viewer_id):
    name = track_for(view, viewer_id)
    return f"/api/music/{name}.mp3" if name in TRACKS else None
