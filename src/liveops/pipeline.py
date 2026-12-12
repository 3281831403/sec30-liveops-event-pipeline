"""End to end wiring for one calendar sweep.

``build`` turns a batch of raw lines into the state every later call works
against; ``active`` answers one request; ``summarize`` and ``text`` expose the
run summary (the fixed eleven-entry footer).

A refused request is validated before the board stage: it returns a refusal
envelope, moves no request/returned counter, bills no tally unit and warms no
shelf entry, so rejected traffic leaves no trace in the footer or snapshot.
"""

from __future__ import annotations

from . import Tally
from . import cache as cache_mod
from . import index as index_mod
from . import ingest as ingest_mod
from . import query as query_mod
from . import report as report_mod

DEFAULT_CAPACITY = 6


def build(lines, capacity=DEFAULT_CAPACITY, tally=None):
    """Build the state for a batch of raw lines.

    ``capacity`` is the hot-list shelf cap (0 keeps nothing); the intake
    tally, when supplied, bills parsing and indexing work only.
    """
    tally = tally if tally is not None else Tally()
    records, reasons = ingest_mod.read(lines, tally)
    index_obj = index_mod.build(records, tally)
    cap = max(0, int(capacity))
    return {
        "capacity": cap,
        "records": records,
        "index": index_obj,
        "cache": cache_mod.Shelf(cap),
        "tally": Tally(),
        "stats": {
            "seen": len(lines),
            "accepted": len(records),
            "rejected": len(lines) - len(records),
            "reject_reasons": reasons,
            "requests": 0,
            "returned": 0,
        },
    }


def active(state, spec):
    """Answer one request.

    Returns ``{"ok": True, "reason": "", "hits": [...]}`` for a valid request
    and ``{"ok": False, "reason": <code>, "hits": []}`` for a malformed one.
    """
    ok, reason = query_mod.check(spec)
    if not ok:
        return {"ok": False, "reason": reason, "hits": []}

    hits = query_mod.select(state["index"], state["cache"], spec, state["tally"])
    state["stats"]["requests"] += 1
    state["stats"]["returned"] += len(hits)
    return {"ok": True, "reason": "", "hits": hits}


def summarize(state):
    """Return the run summary for a state (exactly the fixed eleven keys)."""
    return report_mod.digest(state)


def text(state):
    """Return the rendered run summary footer for a state."""
    return report_mod.render(report_mod.digest(state))
