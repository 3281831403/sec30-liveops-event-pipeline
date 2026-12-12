"""Request checking and open event assembly.

A request is exactly ``{"at", "level", "region", "take"}``: an instant inside
the calendar epoch range, a player level between one and sixty, one of the
four player regions (``all`` is a declared *event* region, not a request
region), and a bound between one and forty.  Booleans are not integers even
though ``bool`` is a subclass of ``int``.

A refused request is not a query: :func:`check` is pure, and the pipeline
returns the refusal before touching a counter, the tally or the shelf.

Assembly walks the region board, already ordered by phase/window/name, keeps
every event whose closed window covers the instant and whose level floor the
player meets, and stops once the bound is filled.  Every answer is built from
fresh hit dictionaries and cache reads return copies, so caller mutation can
never reach the index or a stored list.
"""

from __future__ import annotations

from . import Tally
from .ingest import STAMP_HI, STAMP_LO

FIELDS = ("at", "level", "region", "take")
FIELD_SET = frozenset(FIELDS)
TAKE_MIN = 1
TAKE_MAX = 40
LEVEL_MIN = 1
LEVEL_MAX = 60
PLAYER_REGIONS = ("na", "eu", "apac", "sea")


def _is_int(value):
    """Strict integer check: rejects bool and any non-int type."""
    return type(value) is int


def check(spec):
    """Return ``(ok, reason)`` for a request; never touches any state."""
    if not isinstance(spec, dict):
        return False, "bad_spec"
    if frozenset(spec.keys()) != FIELD_SET:
        return False, "bad_spec"

    at = spec["at"]
    if not _is_int(at) or not STAMP_LO <= at <= STAMP_HI:
        return False, "bad_at"

    level = spec["level"]
    if not _is_int(level) or not LEVEL_MIN <= level <= LEVEL_MAX:
        return False, "bad_level"

    region = spec["region"]
    if region not in PLAYER_REGIONS:
        return False, "bad_region"

    take = spec["take"]
    if not _is_int(take) or not TAKE_MIN <= take <= TAKE_MAX:
        return False, "bad_take"

    return True, ""


def _hit(row):
    return {
        "event": row["event"],
        "phase": row["phase"],
        "start": row["start"],
        "end": row["end"],
        "min_level": row["min_level"],
    }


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
        return [dict(hit) for hit in cached]

    tally.add(1)
    hits = []
    records = index["records"]
    for rid in index["boards"].get(region, ()):
        tally.add(1)
        row = records[rid]
        # Both window ends are inclusive; the player must meet the floor.
        if not row["start"] <= at <= row["end"]:
            continue
        if level < row["min_level"]:
            continue
        hits.append(_hit(row))
        tally.add(1)
        if len(hits) >= take:
            break

    # The shelf keeps ``hits``; hand the caller independent copies.
    shelf.put(key, hits)
    return [dict(hit) for hit in hits]
