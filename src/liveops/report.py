"""Run summary (the fixed eleven-entry footer).

The key set is part of the contract and is asserted exactly by the public
checks.  The digest is fully deterministic: no clock reading, no set
iteration order, and region leaders are ranked by a fixed ``(-count, name)``
rule, so rendering the same batch twice yields byte-identical footer text.
"""

from __future__ import annotations

import json

FIELDS = ("accepted", "rejected", "reject_reasons", "records", "events",
          "requests", "returned", "cache_hits", "cache_misses", "top_regions",
          "version")

TOP_N = 3
VERSION = "6"


def _top_regions(records):
    counts = {}
    for row in records:
        region = row["region"]
        counts[region] = counts.get(region, 0) + 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [region for region, _count in ranked[:TOP_N]]


def digest(state):
    """Collect the counters for one run."""
    stats = state["stats"]
    reasons = stats.get("reject_reasons", {})
    records = state["records"]
    cache = state["cache"]
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": {
            code: int(reasons[code]) for code in sorted(reasons)
        },
        "records": len(records),
        "events": len({row["event"] for row in records}),
        "requests": int(stats.get("requests", 0)),
        "returned": int(stats.get("returned", 0)),
        "cache_hits": int(cache.hits),
        "cache_misses": int(cache.misses),
        "top_regions": _top_regions(records),
        "version": VERSION,
    }


def render(report):
    """Render a summary as deterministic footer text."""
    return json.dumps(report, indent=1, sort_keys=True)
