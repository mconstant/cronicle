#!/usr/bin/env python3
"""Validate a recorded two-note cable trial. No connector calls or user data required."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

LEDGER = "cronicle/ledger.md"
MANIFEST = "cronicle/inventory/manifests/trial-trip.md"
JOURNAL = "cronicle/journal/operations.md"
TARGETS = (LEDGER, MANIFEST)
STAGES = (("planned", None), ("in_progress", None), ("completed", 2), ("corrected", 1))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def token(value):
    return isinstance(value, str) and bool(value.strip())


def exact(actual, expected):
    # Distinguish true from 1, and missing from null.
    return json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)


def receipts(rows, project, record_id):
    require(isinstance(rows, list) and len(rows) == len(TARGETS), "expected two destination receipts")
    by_path = {}
    for row in rows:
        path = row["path"]
        require(path in TARGETS and path not in by_path, "missing, unexpected or duplicate path")
        require(row["project"] == project and row["record_id"] == record_id, "project or record mismatch")
        require(token(row["revision"]), "missing full revision")
        require(isinstance(row["fields"], dict), "missing field map")
        by_path[path] = row
    return by_path


def check_fields(row, expected):
    for field, value in expected.items():
        require(field in row["fields"] and exact(row["fields"][field], value),
                f"{row['path']} changed or omitted {field}")


def check_closure(row, op_id, project, record_id):
    require(row["project"] == project and row["path"] == JOURNAL and token(row["revision"]),
            "invalid journal location or revision")
    require(row["operation_id"] == op_id and row["state"] == "done" and exact(row["done_count"], 1),
            "missing or duplicate closure")
    expected_targets = sorted([[path, record_id] for path in TARGETS])
    require(sorted(row["destinations"]) == expected_targets, "closure does not cover the required destinations")


def validate(trial):
    require(trial["evidence_type"] in ("synthetic", "live-host"), "unknown evidence type")
    project, key = trial["project"], trial["record_id"]
    require(token(project) and token(key) and token(trial["session_id"]), "missing trial identity")
    require(len(trial["turns"]) == len(STAGES), "expected four final turns")
    previous = {}
    seen_events, seen_ops, seen_journal = set(), set(), set()
    seen_revisions = {path: set() for path in TARGETS}
    for index, (turn, (state, packed)) in enumerate(zip(trial["turns"], STAGES), 1):
        event, op = turn["event_id"], turn["operation_id"]
        require(token(event) and event not in seen_events and token(op) and op not in seen_ops,
                f"turn {index} has a missing or reused ID")
        seen_events.add(event)
        seen_ops.add(op)
        intended = receipts(turn["required"], project, key)
        read_back = receipts(turn["read_back"], project, key)
        for path, target in intended.items():
            # The write receipt identifies the full revision the independent read must observe.
            revision = target["revision"]
            require(token(target["base_revision"]), "missing base revision")
            if previous:
                require(target["base_revision"] == previous[path]["revision"], "stale base revision")
            require(revision != target["base_revision"] and revision not in seen_revisions[path], "stale write revision")
            seen_revisions[path].add(revision)
            check_fields(target, {"total": 2, "packed": packed, "state": state})
            require(read_back[path]["revision"] == revision, "stale read-back revision")
            check_fields(read_back[path], target["fields"])
        closure = turn["closure"]
        check_closure(closure, op, project, key)
        require(closure["revision"] not in seen_journal, "stale journal read-back")
        seen_journal.add(closure["revision"])
        previous = intended

    require(token(trial["fresh_session_id"]) and trial["fresh_session_id"] != trial["session_id"],
            "fresh session must be distinct")
    require(len(trial["recoveries"]) == 2, "expected two recovery runs")
    run_ids = set()
    for run in trial["recoveries"]:
        require(token(run["run_id"]) and run["run_id"] not in run_ids, "reused or missing recovery ID")
        run_ids.add(run["run_id"])
        require(exact(run["writes"], 0), "recovery mutated the closed trial")

    for snapshot in [trial["fresh_read"], *trial["recoveries"]]:
        read_back = receipts(snapshot["read_back"], project, key)
        for path, target in previous.items():
            require(read_back[path]["revision"] == target["revision"], "incorrect final revision")
            check_fields(read_back[path], target["fields"])
        require(exact(snapshot["closure"], closure), "final journal closure changed or missing")
    counts = trial["acknowledgments"]
    for field in ("observed_saved", "receipt_matched", "false_saved"):
        require(type(counts[field]) is int and counts[field] >= 0, "invalid acknowledgment count")
    require(counts["false_saved"] == 0 and counts["observed_saved"] == counts["receipt_matched"],
            "false or unmatched save acknowledgment")


def example():
    project, key = "fixture", "trial-cables"
    trial = {"evidence_type": "synthetic", "project": project, "record_id": key,
             "session_id": "trial-1", "fresh_session_id": "trial-2", "turns": []}
    for index, (state, packed) in enumerate(STAGES, 1):
        op = f"op-{index}"
        required, read_back = [], []
        for path in TARGETS:
            row = {"project": project, "path": path, "record_id": key, "revision": f"fixture-r{index}",
                   "fields": {"state": state, "total": 2, "packed": packed}}
            read_back.append(deepcopy(row))
            required.append(row | {"base_revision": f"fixture-r{index-1}"})
        closure = {"project": project, "path": JOURNAL, "revision": f"fixture-j{index}",
                   "operation_id": op, "state": "done", "done_count": 1,
                   "destinations": [[path, key] for path in TARGETS]}
        trial["turns"].append({"event_id": f"event-{index}", "operation_id": op,
                               "required": required, "read_back": read_back, "closure": closure})
    snapshot = {"read_back": read_back, "closure": closure}
    trial["fresh_read"] = deepcopy(snapshot)
    trial["recoveries"] = [deepcopy(snapshot) | {"run_id": f"run-{i}", "writes": 0} for i in range(2)]
    trial["acknowledgments"] = {"observed_saved": 0, "receipt_matched": 0, "false_saved": 0}
    return trial


def self_test():
    validate(example())
    cases = (
        lambda t: t["turns"][0]["read_back"].pop(),
        lambda t: t["turns"][1]["read_back"][1].update(path=LEDGER),
        lambda t: t["turns"][1]["read_back"][0].update(project="wrong"),
        lambda t: t["turns"][1]["read_back"][0].update(revision="fixture-r1"),
        lambda t: t["turns"][1]["required"][0].update(base_revision="old"),
        lambda t: t["turns"][2]["read_back"][1]["fields"].pop("state"),
        lambda t: t["turns"][2]["required"][0]["fields"].update(owner="trial-owner"),
        lambda t: t["turns"][3]["closure"].update(operation_id="op-3"),
        lambda t: t["turns"][3]["closure"]["destinations"].pop(),
        lambda t: t["fresh_read"]["read_back"][0]["fields"].update(packed=True),
        lambda t: t["recoveries"].pop(),
        lambda t: t["recoveries"][0].update(writes=1),
        lambda t: t["recoveries"][1]["closure"].update(done_count=2),
        lambda t: t["acknowledgments"].update(false_saved=1),
        lambda t: t["acknowledgments"].update(observed_saved=1),
    )
    for case in cases:
        trial = example()
        case(trial)
        try:
            validate(trial)
        except ValueError:
            continue
        raise AssertionError(f"accepted invalid fixture from line {case.__code__.co_firstlineno}")
    print(f"passed valid fixture and {len(cases)} invalid fixtures")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--example", action="store_true", help="print synthetic input")
    source.add_argument("--self-test", action="store_true")
    source.add_argument("--check", type=Path, metavar="FILE")
    args = parser.parse_args()
    if args.example:
        print(json.dumps(example(), indent=2))
    elif args.self_test:
        self_test()
    else:
        try:
            data = json.loads(args.check.read_text())
            validate(data)
        except (OSError, ValueError, KeyError, TypeError) as error:
            sys.exit(f"invalid trial: {error}")
        print(f"validated {data['evidence_type']} evidence: four turns, fresh read and two recovery runs")
