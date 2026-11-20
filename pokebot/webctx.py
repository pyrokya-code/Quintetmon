"""Whether the code running now is serving the Activity (set by activity_play for each request). Battles skip drawing
their picture there: the Activity draws the battle itself (activity_scene.py)."""

from __future__ import annotations

import contextvars

ACTIVITY = contextvars.ContextVar("serving_activity", default=False)


def in_activity():
    return ACTIVITY.get()


def mark():
    ACTIVITY.set(True)
