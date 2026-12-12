"""Intake for event calendar rows.

One event is one pipe separated line::

    event|start|end|min_level|region|phase

The name is ``evt-`` and four digits, the two stamps are ten digit epoch
readings inside the documented window, the level floor sits between one and
sixty, the region comes from the documented set (``all`` is the every-region
board) and the phase from the three run stages.

A row is taken whole or refused under the code of the first rule it broke.  A
window whose end precedes its start is refused: it can never open.
"""

from __future__ import annotations

import re

from . import PHASES, REGIONS, Tally

STAMP_LO = 1600000000
STAMP_HI = 1900000000
LEVEL_MIN = 1
LEVEL_MAX = 60

_EVENT = re.compile(r"evt-[0-9]{4}\Z")
_DIGITS = re.compile(r"[0-9]+\Z")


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


def _ten_digits(text):
    return len(text) == 10 and bool(_DIGITS.match(text))


def judge(line):
    """Read one line; ``(record, "")`` or ``(None, code)``."""
    parts = line.strip().split("|")
    if len(parts) != 6:
        return None, "bad_fields"
    event, start_text, end_text, level_text, region, phase = [
        p.strip() for p in parts
    ]
    if not _EVENT.match(event):
        return None, "bad_event"
    if not _ten_digits(start_text):
        return None, "bad_stamp"
    if not _ten_digits(end_text):
        return None, "bad_stamp"
    start = int(start_text)
    end = int(end_text)
    if not STAMP_LO <= start <= STAMP_HI or not STAMP_LO <= end <= STAMP_HI:
        return None, "bad_stamp"
    if end < start:
        return None, "bad_window"
    if not _DIGITS.match(level_text):
        return None, "bad_level"
    level = int(level_text)
    if not LEVEL_MIN <= level <= LEVEL_MAX:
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
