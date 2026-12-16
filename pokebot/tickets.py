"""Support tickets: a player writes one in the app (Home > "Contact the team"), it is kept in the `tickets` table and
posted to the official Discord's ticket channel (announce.py kind "ticket", picked in the dev panel). Only open while
that channel is picked. MAX_PER_DAY per trainer, so it can't flood the channel.
"""

from __future__ import annotations

import time

from pokebot.database import db

CATEGORIES = ("bug", "question", "report", "idea", "other")
MIN_TEXT, MAX_TEXT = 10, 1000
MAX_PER_DAY = 3


class TicketError(Exception):
    """A refused ticket: the message is a code the page turns into its own text (closed, category, short, limit)."""


def _table(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS tickets (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, "
                 "category TEXT NOT NULL, text TEXT NOT NULL, at REAL NOT NULL)")


def is_open():
    from pokebot.announce import wanted
    return wanted("ticket") is not None


def create(user_id, category, text, now=None):
    """Stores a ticket and posts it. Returns its number."""
    now = time.time() if now is None else now
    if not is_open():
        raise TicketError("closed")
    if category not in CATEGORIES:
        raise TicketError("category")
    text = str(text or "").strip()
    if len(text) < MIN_TEXT:
        raise TicketError("short")
    text = text[:MAX_TEXT]
    with db() as conn:
        _table(conn)
        recent = conn.execute("SELECT COUNT(*) FROM tickets WHERE user_id = ? AND at > ?", (user_id, now - 86400)).fetchone()[0]
        if recent >= MAX_PER_DAY:
            raise TicketError("limit")
        ticket_id = conn.execute("INSERT INTO tickets (user_id, category, text, at) VALUES (?, ?, ?, ?)",
                                 (user_id, category, text, now)).lastrowid
    from pokebot.announce import notify
    notify("ticket", user=user_id, id=ticket_id, category=category, text=text)
    return ticket_id
