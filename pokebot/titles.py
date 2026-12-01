"""Trainer titles: a colored badge next to a trainer's name (profile, friends, raid groups). Owned titles are
cosmetics ("title:<key>"); the one shown is the user setting "title" (settings survive point zero).

  beta        every trainer registered before point zero (it survives the reset): pink, with a heart
  campeon   the Argentina battle pass (level 25): the Argentine flag's colours, with the Sun of May
Each battle pass gives one title. Developers own every title and aura (to try them out).
"""
from __future__ import annotations

import time

from pokebot.config import DEV_IDS
from pokebot.database import db

# tier: "legendary" (an animated badge: glow, a shine sweeping over it, a moving icon) for the big ones - Beta
# Tester, each battle pass's title; "normal" (a plain colored badge) for titles of simpler tasks, later on
TITLES = {
    "beta": {"name": "Beta Tester", "icon": "💗", "style": "beta", "tier": "legendary"},
    "campeon": {"name": "Campeón", "icon": "☀️", "style": "argentina", "tier": "legendary"},
}
KEPT_AT_RESET = ("title:beta",)


def owned(user_id):
    if user_id in DEV_IDS:
        return list(TITLES)
    with db() as conn:
        keys = {r["key"] for r in conn.execute("SELECT key FROM cosmetics WHERE user_id = ? AND key LIKE 'title:%'",
                                              (user_id,))}
    return [k for k in TITLES if f"title:{k}" in keys]


def active(user_id):
    with db() as conn:
        row = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = 'title'", (user_id,)).fetchone()
    key = row["value"] if row else None
    return key if key in TITLES and key in owned(user_id) else None


def choose(user_id, key):
    """Shows an owned title (None: no title). Returns an error text or None."""
    if key is not None and key not in owned(user_id):
        return "You don't have that title."
    with db() as conn:
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, 'title', ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (user_id, key or ""))
    return None


def badge(user_id):
    """The shown title as the screens draw it ({key, name, icon, style}) or None."""
    key = active(user_id)
    return {"key": key, **TITLES[key]} if key else None


def give(conn, user_id, key, show=True):
    """Gives a title; `show` puts it on when the trainer shows none yet."""
    conn.execute("INSERT OR IGNORE INTO cosmetics (user_id, key) VALUES (?, ?)", (user_id, f"title:{key}"))
    if show:
        conn.execute("INSERT OR IGNORE INTO user_settings (user_id, key, value) VALUES (?, 'title', ?)", (user_id, key))


def grant_beta(user_id=None, now=None):
    """Beta Tester for every trainer registered before point zero (one, or all of them). Nothing after it."""
    from pokebot import point_zero
    now = time.time() if now is None else now
    if now >= point_zero.RESET_AT or point_zero.done():
        return 0
    with db() as conn:
        ids = [user_id] if user_id is not None else [r["user_id"] for r in conn.execute("SELECT user_id FROM trainers")]
        if user_id is not None and not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (user_id,)).fetchone():
            return 0
        for uid in ids:
            give(conn, uid, "beta")
    return len(ids)
