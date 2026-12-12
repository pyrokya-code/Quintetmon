"""EV bookkeeping helpers."""

from __future__ import annotations

from pokebot.gamedata import MAX_EV_PER_STAT, MAX_EV_TOTAL, STAT_KEYS


def clean_evs(raw):
    """Normalizes a stored EV spread: all six stats present, 0-252 each, MAX_EV_TOTAL (508) total at most. A spread over it loses the extra from its smallest stats
    first (an old 252 / 252 / 6 becomes 252 / 252 / 4)."""
    evs = {k: 0 for k in STAT_KEYS}
    if isinstance(raw, dict):
        for k in STAT_KEYS:
            try:
                evs[k] = max(0, min(MAX_EV_PER_STAT, int(raw.get(k, 0))))
            except (TypeError, ValueError):
                pass
    over = sum(evs.values()) - MAX_EV_TOTAL
    for k in sorted(STAT_KEYS, key=lambda s: (evs[s] == 0, evs[s])):      # the smallest invested stats first
        if over <= 0:
            break
        cut = min(over, evs[k])
        evs[k] -= cut
        over -= cut
    return evs


def remove_evs(evs, stat, amount):
    """Removes up to `amount` EVs from one stat. Returns the points actually removed."""
    removed = max(0, min(amount, evs.get(stat, 0)))
    evs[stat] -= removed
    return removed
