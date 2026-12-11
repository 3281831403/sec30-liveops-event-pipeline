"""Public checks for sec30-liveops-event-pipeline.

The calendar is generated here, so a failure is reproducible.  Nothing here
measures a budget; these checks pin the contract every counted target rests on:
what a batch reports about itself, what an open event looks like, that a list
agrees with an independent reading, that a broken row never reaches the boards,
and that the run summary carries every fixed entry.
"""

from __future__ import annotations

import json
import random
import re

from liveops import pipeline

REGIONS = ("all", "na", "eu", "apac", "sea")
PLAYER_REGIONS = ("na", "eu", "apac", "sea")
PHASES = ("preview", "live", "finale")
PHASE_RANK = {"preview": 1, "live": 2, "finale": 3}
BASE = 1706000000
BAD_CODES = ("bad_fields", "bad_fields", "bad_event", "bad_event", "bad_stamp",
             "bad_stamp", "bad_window", "bad_window", "bad_level", "bad_level",
             "bad_level", "bad_region", "bad_region", "bad_phase", "bad_phase",
             "bad_phase")

_EVENT = re.compile(r"evt-[0-9]{4}\Z")


def make_lines(seed, n):
    """Deterministic calendar snapshot."""
    rng = random.Random(seed)
    out = []
    for slot in range(n):
        event = "evt-%04d" % (slot + 1)
        start = BASE + rng.randint(-3000, 3000)
        end = start + rng.randint(600, 5400)
        region = PLAYER_REGIONS[slot % len(PLAYER_REGIONS)]
        if slot % 17 == 0:
            region = "all"
        out.append("%s|%d|%d|%d|%s|%s" % (
            event, start, end, rng.randint(1, 60), region,
            PHASES[slot % len(PHASES)]))
    return out


def bad_rows():
    """Sixteen broken rows across the six refusal codes."""
    b = "evt-0001"
    s = "1706000000"
    e = "1706003600"
    return [
        "no-pipes-here",
        "%s|%s|%s|5|na" % (b, s, e),
        "event-1|%s|%s|5|na|live" % (s, e),
        "evt-1|%s|%s|5|na|live" % (s, e),
        "%s|17060000|%s|5|na|live" % (b, e),
        "%s|%s|1950000000|5|na|live" % (b, s),
        "%s|%s|%s|5|na|live" % (b, e, s),
        "%s|1706007200|1706003600|5|na|live" % b,
        "%s|%s|%s|0|na|live" % (b, s, e),
        "%s|%s|%s|61|na|live" % (b, s, e),
        "%s|%s|%s|x|na|live" % (b, s, e),
        "%s|%s|%s|5|mars|live" % (b, s, e),
        "%s|%s|%s|5|NA|live" % (b, s, e),
        "%s|%s|%s|5|na|Live" % (b, s, e),
        "%s|%s|%s|5|na|after" % (b, s, e),
        "%s|%s|%s|5|na|" % (b, s, e),
    ]


def batch_with_rejects(seed, total, bad):
    good = make_lines(seed, total - bad)
    half = len(good) // 2
    noisy = [row for row, _ in (list(zip(bad_rows(), BAD_CODES)) * (bad // 16 + 1))[:bad]]
    return good[:half] + noisy + good[half:]


def parse_reference(lines):
    """Independent reading of a calendar, used as ground truth."""
    records = []
    for line in lines:
        parts = line.strip().split("|")
        if len(parts) != 6:
            continue
        event, start_text, end_text, level_text, region, phase = [p.strip() for p in parts]
        if not _EVENT.match(event):
            continue
        if len(start_text) != 10 or not start_text.isdigit():
            continue
        if len(end_text) != 10 or not end_text.isdigit():
            continue
        start = int(start_text)
        end = int(end_text)
        if not 1600000000 <= start <= 1900000000:
            continue
        if not 1600000000 <= end <= 1900000000:
            continue
        if end < start:
            continue
        if not level_text.isdigit():
            continue
        level = int(level_text)
        if not 1 <= level <= 60:
            continue
        if region not in REGIONS:
            continue
        if phase not in PHASES:
            continue
        records.append({"id": len(records), "event": event, "start": start,
                        "end": end, "min_level": level, "region": region,
                        "phase": phase})
    return records


def reference_board(records, region):
    rows = [row for row in records
            if row["region"] == region or row["region"] == "all"]
    rows.sort(key=lambda row: (-PHASE_RANK[row["phase"]], row["start"], row["event"]))
    return rows


def reference_hits(records, spec):
    rows = reference_board(records, spec["region"])
    hits = []
    for row in rows:
        if not row["start"] <= spec["at"] <= row["end"]:
            continue
        if spec["level"] < row["min_level"]:
            continue
        hits.append({"event": row["event"], "phase": row["phase"],
                     "start": row["start"], "end": row["end"],
                     "min_level": row["min_level"]})
        if len(hits) >= spec["take"]:
            break
    return hits


def spec_at(at, level, region, take):
    return {"at": at, "level": level, "region": region, "take": take}


def make_specs(seed, n, take=8):
    rng = random.Random(seed)
    return [spec_at(BASE + rng.randint(-2500, 2500), rng.randint(1, 60),
                    rng.choice(PLAYER_REGIONS), take) for _ in range(n)]


def score(got, want):
    if got == want:
        return 1.0
    if not want:
        return 0.0 if got else 1.0
    common = 0
    for left, right in zip(got, want):
        if left == right:
            common += 1
    return common / max(len(got), len(want))


BAD_SPECS = [
    "not a request",
    None,
    17,
    {},
    {"at": BASE, "level": 10, "region": "na"},
    {"at": BASE, "level": 10, "region": "na", "take": 8, "extra": 1},
    {"at": 1500000000, "level": 10, "region": "na", "take": 8},
    {"at": 1900000001, "level": 10, "region": "na", "take": 8},
    {"at": True, "level": 10, "region": "na", "take": 8},
    {"at": BASE, "level": 0, "region": "na", "take": 8},
    {"at": BASE, "level": 61, "region": "na", "take": 8},
    {"at": BASE, "level": True, "region": "na", "take": 8},
    {"at": BASE, "level": 10, "region": "all", "take": 8},
    {"at": BASE, "level": 10, "region": "NA", "take": 8},
    {"at": BASE, "level": 10, "region": "na", "take": 0},
    {"at": BASE, "level": 10, "region": "na", "take": 41},
    {"at": BASE, "level": 10, "region": "na", "take": True},
]


CORPUS = 400
BAD = 16
CAPACITY = 6


def test_calendar_counts_clean_and_broken_rows():
    lines = make_lines(11, 46) + bad_rows()
    state = pipeline.build(lines)
    report = pipeline.summarize(state)
    assert report["accepted"] == 46
    assert report["rejected"] == 16
    assert report["records"] == 46
    assert sum(report["reject_reasons"].values()) == 16


def test_open_event_shape_and_order():
    lines = make_lines(12, 150)
    records = parse_reference(lines)
    state = pipeline.build(lines)
    spec = spec_at(BASE, 60, "na", 6)
    answer = pipeline.active(state, spec)
    assert answer["ok"] is True
    hits = answer["hits"]
    assert isinstance(hits, list) and hits
    for hit in hits:
        assert set(hit) == {"event", "phase", "start", "end", "min_level"}
        assert isinstance(hit["start"], int) and isinstance(hit["end"], int)
        assert isinstance(hit["min_level"], int)
    order = [(-PHASE_RANK[hit["phase"]], hit["start"], hit["event"]) for hit in hits]
    assert order == sorted(order)
    assert hits == reference_hits(records, spec)


def test_lists_follow_independent_reading():
    lines = make_lines(13, 220)
    records = parse_reference(lines)
    state = pipeline.build(lines)
    for spec in make_specs(13, 8):
        assert pipeline.active(state, spec)["hits"] == reference_hits(records, spec), spec


def test_broken_rows_stay_out_of_the_payload():
    good = make_lines(14, 24)
    poison = "evt-0001|1706000000|1706003600|5|na|zzzpoison"
    lines = good[:12] + [poison] + good[12:] + bad_rows()
    state = pipeline.build(lines)
    report = pipeline.summarize(state)
    assert report["accepted"] == 24
    assert report["rejected"] == 17
    assert report["records"] == 24
    from liveops import index
    assert "zzzpoison" not in index.encode(state["index"]).decode("utf-8", "replace")


def test_summary_column_set():
    lines = make_lines(15, 60)
    state = pipeline.build(lines)
    report = pipeline.summarize(state)
    assert set(report) == {
        "accepted", "rejected", "reject_reasons", "records", "events",
        "requests", "returned", "cache_hits", "cache_misses", "top_regions",
        "version",
    }
    assert report["version"] == "6"
    assert report["accepted"] == 60
    assert isinstance(report["top_regions"], list)
    assert len(report["top_regions"]) <= 3
    rendered = pipeline.text(state)
    assert json.loads(rendered)["accepted"] == 60
