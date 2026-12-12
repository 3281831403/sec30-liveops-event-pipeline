"""Region boards and open window lookup.

Every accepted row is filed under its own region; an ``all`` row also answers
every player region, so each player board is the union of its own rows and the
every-region rows.  Each board is ordered once: phase first (finale over live
over preview), then the earlier window, then the event name.  A request then
walks one ordered board and stops as soon as its bound is filled, which keeps
an answer independent of the order the rows arrived in.

The payload is one compact JSON document with a format tag and the rows as
positional arrays; the boards are rebuilt from the rows on the way back in, so
the bytes carry no derived state and two dumps agree byte for byte.
"""

from __future__ import annotations

import json

from . import PHASE_RANK, REGIONS, Tally

_MAGIC = "LOP1"


def _order(record):
    return (-PHASE_RANK[record["phase"]], record["start"], record["event"])


def _board(records, region):
    """Ordered board of ids for one request region.

    The ``all`` board holds the every-region rows; a player board merges that
    board with the rows declared for the player's own region.
    """
    if region == "all":
        rows = [row for row in records if row["region"] == "all"]
    else:
        rows = [
            row
            for row in records
            if row["region"] == region or row["region"] == "all"
        ]
    rows.sort(key=_order)
    return [row["id"] for row in rows]


def build(records, tally=None):
    """File rows into one ordered board per region."""
    tally = tally if tally is not None else Tally()
    records = list(records)
    for _record in records:
        tally.add(1)
    boards = {}
    for region in REGIONS:
        boards[region] = _board(records, region)
        tally.add(len(boards[region]))
    return {
        "records": records,
        "boards": boards,
        "regions": [region for region in REGIONS if boards[region]],
        "phases": sorted({row["phase"] for row in records}),
    }


def encode(index):
    """Write the index out as compact, deterministic bytes."""
    payload = {
        "m": _MAGIC,
        "r": [
            [
                row["event"],
                row["start"],
                row["end"],
                row["min_level"],
                row["region"],
                row["phase"],
            ]
            for row in index["records"]
        ],
    }
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def decode(data):
    """Rebuild an index from :func:`encode` output; reject anything else."""
    try:
        payload = json.loads(bytes(data).decode("utf-8"))
    except (ValueError, UnicodeDecodeError, TypeError):
        raise ValueError("damaged payload")
    if not isinstance(payload, dict) or payload.get("m") != _MAGIC:
        raise ValueError("unknown payload")
    raw_rows = payload.get("r")
    if not isinstance(raw_rows, list):
        raise ValueError("unknown payload")
    records = []
    for pos, row in enumerate(raw_rows):
        if not isinstance(row, (list, tuple)) or len(row) != 6:
            raise ValueError("damaged payload")
        try:
            records.append(
                {
                    "id": pos,
                    "event": str(row[0]),
                    "start": int(row[1]),
                    "end": int(row[2]),
                    "min_level": int(row[3]),
                    "region": str(row[4]),
                    "phase": str(row[5]),
                }
            )
        except (TypeError, ValueError):
            raise ValueError("damaged payload")
    boards = {region: _board(records, region) for region in REGIONS}
    return {
        "records": records,
        "boards": boards,
        "regions": [region for region in REGIONS if boards[region]],
        "phases": sorted({row["phase"] for row in records}),
    }
