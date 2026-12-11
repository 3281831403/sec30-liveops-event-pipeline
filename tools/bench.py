"""Print the current value of every counted target next to its threshold.

Run from the repository root::

    python tools/bench.py

The calendar is generated here, so the numbers move only when the implementation
moves.  Each line is one target: current value, comparison, threshold, verdict.
The last line repeats the readings in machine readable form.
"""

from __future__ import annotations

import json
import random
import re
import sys
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from liveops import Tally, index, pipeline  # noqa: E402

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
QUERIES = 34
CAPACITY = 6
LARGE_CORPUS = 4000
LARGE_BAD = 160
LARGE_QUERIES = 340

THRESH = {'ACC_MIN': 0.95, 'SELECT_MAX': 2403, 'SELECT_ONE_MAX': 628, 'MISS_MAX': 120, 'WARM_MAX': 0.05, 'BYTES_MAX': 21092, 'INTAKE_MAX': 1727, 'LARGE_SELECT_MAX': 40083, 'LARGE_BYTES_MAX': 210834, 'LARGE_PEAK': 3020586}


def overlap(got, want):
    if got == want:
        return 1.0
    if not want:
        return 0.0 if got else 1.0
    common = sum(1 for left, right in zip(got, want) if left == right)
    return common / max(len(got), len(want))


def measure():
    rows = []
    lines = batch_with_rejects(41, CORPUS, BAD)
    records = parse_reference(lines)

    intake = Tally()
    state = pipeline.build(lines, capacity=CAPACITY, tally=intake)
    report = pipeline.summarize(state)
    rows.append(("intake units", intake.units, "<=", THRESH["INTAKE_MAX"]))
    rows.append(("accepted", report["accepted"], "==", CORPUS - BAD))
    rows.append(("rejected", report["rejected"], "==", BAD))
    rows.append(("payload bytes", len(index.encode(state["index"])), "<=", THRESH["BYTES_MAX"]))

    scored = pipeline.build(lines, capacity=CAPACITY)
    scores = [overlap(pipeline.active(scored, spec)["hits"],
                      reference_hits(records, spec))
              for spec in make_specs(101, QUERIES)]
    rows.append(("mean overlap", round(sum(scores) / len(scores), 4), ">=", THRESH["ACC_MIN"]))

    counted_lines = batch_with_rejects(21, CORPUS, BAD)
    counted = pipeline.build(counted_lines, capacity=CAPACITY)
    for spec in make_specs(31, QUERIES):
        pipeline.active(counted, spec)
    rows.append(("query units", counted["tally"].units, "<=", THRESH["SELECT_MAX"]))

    narrow = pipeline.build(counted_lines, capacity=CAPACITY)
    for spec in make_specs(31, QUERIES, take=1):
        pipeline.active(narrow, spec)
    rows.append(("take1 units", narrow["tally"].units, "<=", THRESH["SELECT_ONE_MAX"]))

    miss_state = pipeline.build(batch_with_rejects(60, CORPUS, BAD), capacity=CAPACITY)
    worst = 0
    for spec in make_specs(215, 40, take=1):
        before = miss_state["tally"].units
        pipeline.active(miss_state, spec)
        worst = max(worst, miss_state["tally"].units - before)
    rows.append(("worst miss", worst, "<=", THRESH["MISS_MAX"]))

    warm = pipeline.build(lines, capacity=CAPACITY)
    hot = [spec_at(BASE + 100 * step, 60, PLAYER_REGIONS[step % 4], 5)
           for step in range(5)]
    before = warm["tally"].units
    first = [pipeline.active(warm, spec)["hits"] for spec in hot]
    first_cost = warm["tally"].units - before
    before = warm["tally"].units
    second = [pipeline.active(warm, spec)["hits"] for spec in hot]
    second_cost = warm["tally"].units - before
    ratio = 0.0 if not first_cost else second_cost / first_cost
    rows.append(("warm ratio", round(ratio, 4), "<=", THRESH["WARM_MAX"]))
    rows.append(("warm identical", 1 if first == second else 0, "==", 1))

    big_lines = batch_with_rejects(71, LARGE_CORPUS, LARGE_BAD)
    big_records = parse_reference(big_lines)
    big = pipeline.build(big_lines, capacity=CAPACITY)
    big_scores = [overlap(pipeline.active(big, spec)["hits"],
                          reference_hits(big_records, spec))
                  for spec in make_specs(201, LARGE_QUERIES)]
    rows.append(("tenfold overlap", round(sum(big_scores) / len(big_scores), 4),
                 ">=", THRESH["ACC_MIN"]))
    rows.append(("tenfold units", big["tally"].units, "<=", THRESH["LARGE_SELECT_MAX"]))

    tracemalloc.start()
    heavy = pipeline.build(big_lines, capacity=CAPACITY)
    payload = index.encode(heavy["index"])
    for spec in make_specs(202, 120):
        pipeline.active(heavy, spec)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    rows.append(("tenfold payload", len(payload), "<=", THRESH["LARGE_BYTES_MAX"]))
    rows.append(("tenfold peak", peak, "<=", THRESH["LARGE_PEAK"]))

    faulty = pipeline.build(bad_rows(), capacity=CAPACITY)
    broken = pipeline.summarize(faulty)
    rows.append(("faulty refused", broken["rejected"], "==", 16))

    probe = pipeline.build(make_lines(22, 80), capacity=CAPACITY)
    leaked = 0
    for spec in BAD_SPECS[:12]:
        try:
            if pipeline.active(probe, spec).get("ok"):
                leaked += 1
        except Exception:
            leaked += 1
    rows.append(("invalid accepted", leaked, "==", 0))

    one = pipeline.build(lines, capacity=CAPACITY)
    two = pipeline.build(lines, capacity=CAPACITY)
    rows.append(("same payload", 1 if index.encode(one["index"]) == index.encode(two["index"]) else 0, "==", 1))
    rows.append(("same summary", 1 if pipeline.text(one) == pipeline.text(two) else 0, "==", 1))
    rows.append(("summary keys", len(pipeline.summarize(one)), "==", 11))
    return rows


def main():
    print("%-20s %14s   %-12s %s" % ("target", "value", "threshold", "verdict"))
    failures = 0
    try:
        measured = measure()
    except Exception as exc:  # pragma: no cover - the shipped build can raise
        print("measurement failed: %r" % (exc,))
        return 1
    metrics = {}
    for name, value, op, limit in measured:
        if op == "<=":
            ok = value <= limit
        elif op == ">=":
            ok = value >= limit
        else:
            ok = value == limit
        failures += 0 if ok else 1
        metrics[name] = value
        print("%-20s %14s   %-12s %s" % (name, value, op + " " + str(limit),
                                         "PASS" if ok else "FAIL"))
    print("\n%d/%d targets met" % (len(measured) - failures, len(measured)))
    print("METRICS " + json.dumps(metrics, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
