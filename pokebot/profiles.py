"""Public profiles: what other trainers see when they open someone's profile (the friend list's "Profile" button).

Each trainer picks up to SHOWCASE_MAX of their Pokemon to show off (user_settings "showcase", a JSON list of pokedex
ids); the profile shows them as they are now (a released / traded one just drops out). Plus the trainer's title,
guild, numbers (Pokedex, badges, Elo, time played, catches...) and their latest lines in Home's feed.
"""

from __future__ import annotations

import json

from pokebot.database import db

SHOWCASE_MAX = 6
FEED_SHOWN = 6


class ProfileError(Exception):
    pass


def showcase_ids(user_id):
    with db() as conn:
        row = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = 'showcase'", (user_id,)).fetchone()
    try:
        ids = [int(i) for i in json.loads(row["value"])] if row else []
    except (TypeError, ValueError):
        ids = []
    return ids[:SHOWCASE_MAX]


def set_showcase(user_id, ids):
    """Up to SHOWCASE_MAX of the trainer's own Pokemon, in order. Returns the stored list."""
    try:
        ids = list(dict.fromkeys(int(i) for i in (ids or [])))
    except (TypeError, ValueError):
        raise ProfileError("That doesn't look right. Check the values and try again.")
    if len(ids) > SHOWCASE_MAX:
        raise ProfileError(f"You can show at most {SHOWCASE_MAX} Pokemon.")
    with db() as conn:
        if ids:
            marks = ",".join("?" * len(ids))
            mine = {r["id"] for r in conn.execute(f"SELECT id FROM pokedex WHERE user_id = ? AND id IN ({marks})",
                                                  (user_id, *ids))}
            if len(mine) != len(ids):
                raise ProfileError("That Pokemon isn't yours.")
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, 'showcase', ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (user_id, json.dumps(ids)))
    return ids


async def showcase(user_id):
    """[{id, ...summary}] of the shown Pokemon the trainer still owns, in their order."""
    from pokebot.activity_api import chat_mon
    out = []
    for mon_id in showcase_ids(user_id):
        try:
            snap = await chat_mon(user_id, mon_id)
        except Exception:
            snap = None
        if snap:
            out.append({"id": mon_id, **snap})
    return out


async def public(user_id, viewer=None, lang="en"):
    """Everything the profile page shows, or None for someone who isn't registered."""
    from pokebot import feed, playtime
    from pokebot.gyms import badges_of, elite_done, gym_keys
    from pokebot.ranked import get_rating, tier_of
    from pokebot.titles import badge as title_badge, owned as titles_owned, stats as title_stats
    with db() as conn:
        tr_row = conn.execute("SELECT name, pvp_wins, pvp_losses FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
        if not tr_row:
            return None
        av = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = 'avatar'", (user_id,)).fetchone()
        guild = None
        try:
            from pokebot.guilds import tables as guild_tables
            guild_tables(conn)
            g = conn.execute("SELECT g.id, g.name, g.tag, g.logo, m.role FROM guild_members m JOIN guilds g ON g.id = m.guild_id "
                             "WHERE m.user_id = ?", (user_id,)).fetchone()
            if g:
                guild = {"id": g["id"], "name": g["name"], "tag": g["tag"], "logo": g["logo"], "role": g["role"]}
        except Exception:
            guild = None
    st = title_stats(user_id)
    won = badges_of(user_id)
    rank = get_rating(user_id)
    try:
        from pokebot.battlepass import progress, level_of, season_at
        import time
        season = season_at(time.time())
        pass_level = level_of(progress(user_id, season["key"])[0]) if season else None
    except Exception:
        pass_level = None
    return {
        "id": str(user_id), "name": tr_row["name"], "me": viewer == user_id,
        "avatar": av["value"] if av else None, "title": title_badge(user_id), "guild": guild,
        "played": playtime.played(user_id),
        "numbers": {"species": st.get("species", 0), "shinies": st.get("shinies", 0),
                    "badges": len(won & set(gym_keys())), "badges_total": len(gym_keys()), "champion": elite_done(won),
                    "rating": rank["rating"], "tier": tier_of(rank["rating"]), "peak": rank["peak"],
                    "pvp_wins": tr_row["pvp_wins"] or 0, "pvp_losses": tr_row["pvp_losses"] or 0,
                    "catches": st.get("catch", 0), "wild_wins": st.get("wild_win", 0), "raids": st.get("raid", 0),
                    "hatched": st.get("hatch", 0), "titles": len(titles_owned(user_id)), "pass_level": pass_level},
        "feed": feed.recent(viewer, lang, FEED_SHOWN, user=user_id),
        "showcase": await showcase(user_id),
    }
