"""Region boards and the deterministic snapshot codec.

Every accepted row is filed under its declared region and, for the four
player boards, under the every-region board as well: a query for ``na``
answers both ``na`` rows and ``all`` rows.  Each board is ordered once by
phase first (finale over live over preview), then the earlier window, then
the event name; ties keep intake (record id) order.  A request then walks one
ordered board and stops as soon as its bound is filled, which keeps an answer
independent of the order the rows arrived in and of cache placement.

The payload is one compact JSON document with a format tag and the rows as
positional arrays; the boards are rebuilt from the rows on the way back in, so
the bytes carry no derived state, no clock reading and two dumps of the same
batch are byte identical.
"""

from __future__ import annotations

import json

from . import PHASE_RANK, REGIONS, Tally

_MAGIC = "LOP1"
_ROW_FIELDS = ("event", "start", "end", "min_level", "region", "phase")


def _order_key(record):
    return (-PHASE_RANK[record["phase"]], record["start"], record["event"])


def board_ids(records, region):
    """Ordered record ids for one queried region.

    A player region sees its own rows plus the every-region (``all``) rows;
    the ``all`` board itself holds only declared-``all`` rows.
    """
    if region == "all":
        ids = [row["id"] for row in records if row["region"] == "all"]
    else:
        ids = [row["id"] for row in records
               if row["region"] == region or row["region"] == "all"]
    # Record ids are assigned in intake order and equal the list positions,
    # so the ordered key can look the row up directly.  Sort is stable, which
    # preserves intake order for fully tied keys.
    ids.sort(key=lambda rid: _order_key(records[rid]))
    return ids


def build(records, tally=None):
    """File rows into one ordered board per documented region."""
    tally = tally if tally is not None else Tally()
    for _record in records:
        tally.add(1)
    boards = {}
    for region in REGIONS:
        boards[region] = board_ids(records, region)
        tally.add(len(boards[region]))
    return {
        "records": list(records),
        "boards": boards,
        "regions": [region for region in REGIONS if boards[region]],
        "phases": sorted({row["phase"] for row in records}),
    }


def _row_array(row):
    return [row["event"], row["start"], row["end"],
            row["min_level"], row["region"], row["phase"]]


def encode(index):
    """Write the index out as deterministic compact bytes.

    Only accepted rows are serialized (never refusals or derived counters),
    there is no timestamp or other per-export field, and the row order is the
    canonical record order, so repeated exports and a rewrite after decode
    produce exactly the same bytes.  Rows are streamed into one bytearray so a
    large snapshot does not keep a parallel list of JSON chunks alive.
    """
    out = bytearray(b'{"m":')
    out.extend(json.dumps(_MAGIC, separators=(",", ":")).encode("ascii"))
    out.extend(b',"r":[')
    first = True
    for row in index["records"]:
        if not first:
            out.append(0x2C)  # ','
        first = False
        out.extend(json.dumps(_row_array(row), separators=(",", ":")).encode("ascii"))
    out.extend(b"]}")
    return bytes(out)


def decode(data):
    """Rebuild an index from :func:`encode` output; reject anything else."""
    try:
        payload = json.loads(bytes(data).decode("utf-8"))
    except Exception:
        raise ValueError("damaged payload")
    if not isinstance(payload, dict) or payload.get("m") != _MAGIC:
        raise ValueError("unknown payload")
    raw_rows = payload.get("r")
    if not isinstance(raw_rows, list):
        raise ValueError("unknown payload")
    records = []
    for pos, row in enumerate(raw_rows):
        if not isinstance(row, (list, tuple)) or len(row) != len(_ROW_FIELDS):
            raise ValueError("damaged row")
        event, start, end, level, region, phase = row
        records.append({
            "id": pos,
            "event": str(event),
            "start": int(start),
            "end": int(end),
            "min_level": int(level),
            "region": str(region),
            "phase": str(phase),
        })
    boards = {region: board_ids(records, region) for region in REGIONS}
    return {
        "records": records,
        "boards": boards,
        "regions": [region for region in REGIONS if boards[region]],
        "phases": sorted({row["phase"] for row in records}),
    }
