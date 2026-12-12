"""Intake for event calendar rows.

One event is one pipe separated line::

    event|start|end|min_level|region|phase

The name is ``evt-`` and four digits, the two stamps are ten digit epoch
readings inside the documented window, the level floor sits between one and
sixty, the region comes from the documented set (``all`` is a valid declared
region and fans out to every player board) and the phase from the three run
stages.

A row is taken whole or refused under the code of the first rule it broke.  A
window whose end precedes its start is refused: it can never open.  The
checks here are the same reading the independent reference in
``tools/bench.py`` applies to a calendar.
"""

from __future__ import annotations

import re

from . import PHASES, REGIONS, Tally

STAMP_LO = 1600000000
STAMP_HI = 1900000000
LEVEL_MIN = 1
LEVEL_MAX = 60
FIELD_COUNT = 6

_EVENT = re.compile(r"evt-[0-9]{4}\Z")

# Reason codes in the order a row is judged; every code is part of the
# contract and the fixture rows exercise each of them.
REASON_CODES = (
    "bad_fields",
    "bad_event",
    "bad_stamp",
    "bad_window",
    "bad_level",
    "bad_region",
    "bad_phase",
)


def read(lines, tally=None):
    """Turn raw lines into accepted records; returns ``(records, reasons)``."""
    tally = tally if tally is not None else Tally()
    records = []
    reasons = {}
    for line in lines:
        tally.add(1)
        record, code = judge(line)
        if record is None:
            reasons[code] = reasons.get(code, 0) + 1
            continue
        tally.add(1)
        record["id"] = len(records)
        records.append(record)
    return records, reasons


def _strict_int(text):
    """Parse a decimal field the way the reference does: digits only."""
    if not isinstance(text, str) or not text.isdigit():
        return None
    return int(text)


def judge(line):
    """Read one line; ``(record, "")`` or ``(None, code)``.

    The first broken rule wins, so a row that violates several rules is
    counted under exactly one reason.
    """
    parts = str(line).strip().split("|")
    if len(parts) != FIELD_COUNT:
        return None, "bad_fields"
    event, start_text, end_text, level_text, region, phase = [p.strip() for p in parts]

    if not _EVENT.match(event):
        return None, "bad_event"

    if len(start_text) != 10 or not start_text.isdigit():
        return None, "bad_stamp"
    if len(end_text) != 10 or not end_text.isdigit():
        return None, "bad_stamp"
    start = int(start_text)
    end = int(end_text)
    if not STAMP_LO <= start <= STAMP_HI or not STAMP_LO <= end <= STAMP_HI:
        return None, "bad_stamp"

    if end < start:
        return None, "bad_window"

    level = _strict_int(level_text)
    if level is None or not LEVEL_MIN <= level <= LEVEL_MAX:
        return None, "bad_level"

    if region not in REGIONS:
        return None, "bad_region"

    if phase not in PHASES:
        return None, "bad_phase"

    return {
        "event": event,
        "start": start,
        "end": end,
        "min_level": level,
        "region": region,
        "phase": phase,
    }, ""
