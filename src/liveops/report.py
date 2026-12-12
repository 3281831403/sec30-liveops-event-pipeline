"""Run summary (the fixed eleven-item footer).

The footer carries exactly the eleven frozen keys: what was accepted and
refused (with the refusal reasons), how many records and distinct events the
batch holds, the four request/answer/cache counters, the busiest regions and
the contract version.  It contains no clock-derived field, so two runs over
the same batch render byte-identical text.
"""

from __future__ import annotations

import json

from . import __version__

FIELDS = (
    "accepted",
    "rejected",
    "reject_reasons",
    "records",
    "events",
    "requests",
    "returned",
    "cache_hits",
    "cache_misses",
    "top_regions",
    "version",
)

TOP_N = 3


def _top_regions(records):
    """The three busiest exact regions, deterministic on ties."""
    counts = {}
    for row in records:
        region = row["region"]
        counts[region] = counts.get(region, 0) + 1
    return sorted(counts, key=lambda region: (-counts[region], region))[:TOP_N]


def digest(state):
    """Collect the counters for one run."""
    stats = state["stats"]
    records = state.get("records", [])
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": {
            code: int(count)
            for code, count in sorted(stats.get("reject_reasons", {}).items())
        },
        "records": len(records),
        "events": len({row["event"] for row in records}),
        "requests": int(stats.get("requests", 0)),
        "returned": int(stats.get("returned", 0)),
        "cache_hits": int(state["cache"].hits),
        "cache_misses": int(state["cache"].misses),
        "top_regions": _top_regions(records),
        "version": __version__,
    }


def render(report):
    """Render a summary as text."""
    return json.dumps(report, indent=1, sort_keys=True)
