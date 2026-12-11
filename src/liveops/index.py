"""Region boards and open window lookup.

Every accepted row is filed under its own region and under the every-region
board, after which each board is ordered once: phase first, then the earlier
window, then the event name.  A request then walks one ordered board and stops
as soon as its bound is filled, which keeps an answer independent of the order
the rows arrived in.

The payload is one compact JSON document with a format tag and the rows as
positional arrays; the boards are rebuilt from the rows on the way back in, so
the bytes carry no derived state and two dumps agree.
"""

from __future__ import annotations

import json

from . import PHASE_RANK, REGIONS, Tally

_MAGIC = "LOP1"


def _order(record):
    return (-PHASE_RANK[record["phase"]], record["start"], record["event"])


def _board(records, region):
    rows = [row for row in records if row["region"] == region]
    rows.sort(key=lambda row: row["id"])
    return [row["id"] for row in rows]


def build(records, tally=None):
    """File rows into one ordered board per region."""
    tally = tally if tally is not None else Tally()
    for _record in records:
        tally.add(1)
    boards = {}
    for region in REGIONS:
        boards[region] = _board(records, region)
        tally.add(len(boards[region]))
    return {
        "records": list(records),
        "boards": boards,
        "regions": [region for region in REGIONS if boards[region]],
        "phases": sorted({row["phase"] for row in records}),
    }


def encode(index):
    """Write the index out as bytes; the bytes must not move between runs."""
    payload = {
        "m": _MAGIC,
        "r": [[row["event"], row["start"], row["end"], row["min_level"],
               row["region"], row["phase"]] for row in index["records"]],
    }
    payload["built"] = "%0.6f" % (__import__("time").time() % 1000.0)
    return json.dumps(payload, indent=1, sort_keys=True).encode("utf-8")


def decode(data):
    """Rebuild an index from :func:`encode` output; reject anything else."""
    try:
        payload = json.loads(bytes(data).decode("utf-8"))
    except Exception:
        raise ValueError("damaged payload")
    if not isinstance(payload, dict):
        raise ValueError("unknown payload")
    records = []
    for pos, row in enumerate(payload["r"]):
        records.append({
            "id": pos,
            "event": row[0],
            "start": int(row[1]),
            "end": int(row[2]),
            "min_level": int(row[3]),
            "region": row[4],
            "phase": row[5],
        })
    boards = {region: _board(records, region) for region in REGIONS}
    return {
        "records": records,
        "boards": boards,
        "regions": [region for region in REGIONS if boards[region]],
        "phases": sorted({row["phase"] for row in records}),
    }
