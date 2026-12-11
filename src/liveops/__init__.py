"""Active live-ops windows for one title's calendar.

The shapes below are the frozen contract:

    Record  = {"id": int, "event": str, "start": int, "end": int,
               "min_level": int, "region": str, "phase": str}
    Hit     = {"event": str, "phase": str, "start": int, "end": int,
               "min_level": int}
    Request = {"at": int, "level": int, "region": str, "take": int}

An event is open at an instant when the instant falls inside its window, both
ends included.  A request names a region; an event declared for that region and
an event declared for every region both answer, anything else does not.  A
player below the declared level never sees the event.

Open events are offered by phase first (finale over live over preview), then by
the earlier window, then by name.

Work is billed to the tally a caller passes; without one the stage bills a
throw-away tally.
"""

from __future__ import annotations

__all__ = ["Tally", "REGIONS", "PHASES", "PHASE_RANK", "__version__"]

__version__ = "6"

REGIONS = ("all", "na", "eu", "apac", "sea")
PHASES = ("preview", "live", "finale")
PHASE_RANK = {"preview": 1, "live": 2, "finale": 3}


class Tally:
    """Accumulates abstract work units for one call."""

    __slots__ = ("units",)

    def __init__(self):
        self.units = 0

    def add(self, amount=1):
        amount = int(amount)
        if amount > 0:
            self.units += amount

    def reset(self):
        self.units = 0

    def __repr__(self):  # pragma: no cover - debugging aid
        return "Tally(units=%d)" % self.units
