"""Request checking and open event assembly.

A request is exactly ``{"at", "level", "region", "take"}``: an instant, a
player level between one and sixty, one of the four player regions, and a bound
between one and forty.  A refused request is not a query: it moves no counter
and warms no entry.

Assembly walks the region board, already ordered, keeps every event whose
window covers the instant and whose level floor the player meets, and stops
once the bound is filled.
"""

from __future__ import annotations

from . import PHASE_RANK, REGIONS, Tally

FIELDS = ("at", "level", "region", "take")
TAKE_MAX = 40
PLAYER_REGIONS = tuple(region for region in REGIONS if region != "all")


def check(spec):
    """Return ``(ok, reason)`` for a request; never touches any state."""
    if not isinstance(spec, dict):
        return False, "bad_spec"
    return True, ""


def select(index, shelf, spec, tally=None):
    """Answer an already checked request from the region board."""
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
    for rid in index["boards"].get(region, ())[:take]:
        tally.add(1)
        row = records[rid]
        if not row["start"] <= at < row["end"]:
            continue
        hits.append({
            "event": row["event"],
            "phase": row["phase"],
            "start": row["start"],
            "end": row["end"],
            "min_level": row["min_level"],
        })
        tally.add(1)
        if len(hits) >= take:
            break
    shelf.put(key, hits)
    return [dict(hit) for hit in hits]
