"""Time windows of the legendaries and the raids.

Until SWITCH_AT (Thursday 2026-12-03 00:00 Argentina time, started ahead of point zero) both ran in 3-hour windows
(00:00, 03:00... UTC). From then on they are 12-hour windows at fixed Argentina times (UTC-3):
    legendaries   10:00 and 22:00   (13:00 / 01:00 UTC)
    raids         04:00 and 16:00   (07:00 / 19:00 UTC)
A window is an int; the new ones start at NEW_BASE so they never match an old one.
"""

from __future__ import annotations

import time

RESET_AT = 1796612400                  # point zero: 2026-12-07 00:00 Argentina time (03:00 UTC)
SWITCH_AT = 1796266800                 # the 12-hour windows: 2026-12-03 00:00 Argentina time (on a 3-hour boundary)
OLD_INTERVAL = 3 * 3600
NEW_INTERVAL = 12 * 3600
NEW_BASE = 10_000_000
ANCHORS = {"legend": 1 * 3600, "raid": 7 * 3600}     # a UTC time of day the 12 h windows start at


def _now(now):
    return time.time() if now is None else now


def window(kind, now=None):
    now = _now(now)
    if now < SWITCH_AT:
        return int(now // OLD_INTERVAL)
    return NEW_BASE + int((now - ANCHORS[kind]) // NEW_INTERVAL)


def start(kind, w):
    if w < NEW_BASE:
        return w * OLD_INTERVAL
    return ANCHORS[kind] + (w - NEW_BASE) * NEW_INTERVAL


def end(kind, w):
    """When the window closes. (SWITCH_AT is on a 3-hour boundary: the last old window ends exactly there.)"""
    return start(kind, w) + (OLD_INTERVAL if w < NEW_BASE else NEW_INTERVAL)


def length(kind, w):
    return end(kind, w) - start(kind, w)


def hours(now=None):
    """3 before SWITCH_AT, 12 after (the texts players read)."""
    return 3 if _now(now) < SWITCH_AT else 12
