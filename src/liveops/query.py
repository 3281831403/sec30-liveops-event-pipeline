"""Request checking and open event assembly.

A request is exactly ``{"at", "level", "region", "take"}``: an instant inside
the calendar epoch span, a player level between one and sixty, one of the four
player regions, and a bound between one and forty.  The value types are exact
(``bool`` is not an ``int`` here).  A refused request is not a query: it moves
no counter and warms no entry.

Assembly walks the region board, already ordered by phase then window start
then event name, keeps every event whose closed window covers the instant and
whose level floor the player meets, and stops once the bound is filled.  Because
the walk is over the whole ordered board and only cuts after the bound is met,
a smaller ``take`` is always a prefix of a larger one for the same question.
"""

from __future__ import annotations

from . import REGIONS, Tally
from .ingest import STAMP_HI, STAMP_LO

FIELDS = ("at", "level", "region", "take")
TAKE_MAX = 40
LEVEL_MIN = 1
LEVEL_MAX = 60
PLAYER_REGIONS = tuple(region for region in REGIONS if region != "all")


def _whole_int(value):
    """A true integer: rejects bool and other int subclasses."""
    return type(value) is int


def check(spec):
    """Return ``(ok, reason)`` for a request; never touches any state."""
    if not isinstance(spec, dict):
        return False, "bad_spec"
    if set(spec.keys()) != set(FIELDS):
        return False, "bad_spec"
    at = spec["at"]
    if not _whole_int(at) or not STAMP_LO <= at <= STAMP_HI:
        return False, "bad_at"
    level = spec["level"]
    if not _whole_int(level) or not LEVEL_MIN <= level <= LEVEL_MAX:
        return False, "bad_level"
    region = spec["region"]
    if not isinstance(region, str) or region not in PLAYER_REGIONS:
        return False, "bad_region"
    take = spec["take"]
    if not _whole_int(take) or not 1 <= take <= TAKE_MAX:
        return False, "bad_take"
    return True, ""


def select(index, shelf, spec, tally=None):
    """Answer an already checked request from the ordered region board."""
    tally = tally if tally is not None else Tally()
    at = spec["at"]
    level = spec["level"]
    region = spec["region"]
    take = spec["take"]
    key = (at, level, region, take)
    cached = shelf.get(key)
    if cached is not None:
        # The shelf already hands out copies; copy once more so callers of
        # select can never alias the store's private answer.
        return [dict(hit) for hit in cached]
    tally.add(1)
    hits = []
    records = index["records"]
    for rid in index["boards"].get(region, ()):
        tally.add(1)
        row = records[rid]
        if not row["start"] <= at <= row["end"]:
            continue
        if level < row["min_level"]:
            continue
        hits.append(
            {
                "event": row["event"],
                "phase": row["phase"],
                "start": row["start"],
                "end": row["end"],
                "min_level": row["min_level"],
            }
        )
        tally.add(1)
        if len(hits) >= take:
            break
    shelf.put(key, hits)
    return [dict(hit) for hit in hits]
