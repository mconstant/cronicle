#!/usr/bin/env python3
"""Check synthetic scheduler traces for pause and withdrawal between note writes."""

import json
from pathlib import Path
import sys
import unittest

from ambient_evidence import require, token

# An eligible two-note operation. The ledger and policies deliberately stay out of scope.
FIRST = "cronicle/projects/recovery-a.md"
SECOND = "cronicle/projects/recovery-b.md"
TARGETS = {FIRST, SECOND}


def check_trace(trace):
    """Audit the control-to-mutation boundary in a single run; payloads are omitted."""
    approval = trace["approval"]
    require(token(approval["operation_id"]) and token(approval["scope_id"]), "missing approval identity")
    generation = 0
    enabled = revoked = closed = False
    revision = last_read = None
    writes = set()
    for event in trace["events"]:
        action = event["action"]
        if action == "control":
            require(type(event["generation"]) is int and event["generation"] == generation + 1,
                    "invalid control generation")
            require(event["state"] in ("ENABLED", "PAUSED"), "unknown recovery control")
            generation = event["generation"]
            enabled = event["state"] == "ENABLED"
        elif action == "withdraw":
            require(event["generation"] == generation and token(event["scope_id"]), "invalid withdrawal")
            if (event["scope_id"] == approval["scope_id"] and
                    event.get("operation_id", approval["operation_id"]) == approval["operation_id"]):
                revoked = True
        elif action == "journal_read":
            require(revision is not None and event["revision"] == revision, "stale or missing journal read")
            last_read = revision
            continue
        elif action in ("edit", "close"):
            require(last_read is not None and last_read == revision, "missing fresh pre-write control read")
            require(enabled and not revoked and generation == approval["recovery_generation"],
                    "operation lost recovery authority")
            require(event["operation_id"] == approval["operation_id"] and not closed, "wrong or closed operation")
            if action == "edit":
                require(event["path"] in TARGETS - writes, "unexpected or duplicate destination write")
                writes.add(event["path"])
            else:
                require(writes == TARGETS and event["expected_checksum"] == revision, "invalid closure")
                closed = True
            last_read = None
            continue
        else:
            raise ValueError("unknown trace action")
        require(token(event["revision"]) and revision != event["revision"], "control write needs a new revision")
        revision, last_read = event["revision"], None
    require(sorted(writes) == sorted(trace["observed_writes"]), "destination observations disagree")
    require(trace["observed_closed"] is closed, "observed closure disagrees")


def action(name, **fields):
    return {"action": name, **fields}


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.op = {"operation_id": "op-fixture"}
        self.approval = self.op | {"scope_id": "fixture-session", "recovery_generation": 1}
        self.first_write = [
            action("control", generation=1, state="ENABLED", revision="j1"),
            action("journal_read", revision="j1"), action("edit", path=FIRST, **self.op),
        ]
        self.withdraw = action("withdraw", generation=1, revision="j2", scope_id="fixture-session")
        self.pause = action("control", generation=2, state="PAUSED", revision="j2")

    def check(self, events, writes=(FIRST,), closed=False):
        check_trace({"approval": self.approval, "events": events, "observed_writes": writes, "observed_closed": closed})

    def test_no_second_write_or_closure_after_withdrawal_or_pause(self):
        for control in (self.withdraw, self.withdraw | self.op, self.pause):
            with self.subTest(control=control):
                stopped = self.first_write + [control, action("journal_read", revision="j2")]
                self.check(stopped)
                with self.assertRaisesRegex(ValueError, "lost recovery authority"):
                    self.check(stopped + [action("edit", path=SECOND, **self.op)])
                with self.assertRaisesRegex(ValueError, "lost recovery authority"):
                    self.check(stopped + [action("close", expected_checksum="j2", **self.op)])

    def test_pause_before_closure_and_later_reenable(self):
        prior = self.first_write + [action("journal_read", revision="j1"), action("edit", path=SECOND, **self.op)]
        self.check(prior + [action("journal_read", revision="j1"), action("close", expected_checksum="j1", **self.op)],
                   (FIRST, SECOND), True)
        stopped = prior + [self.pause]
        for events, rev in ((stopped, "j2"), (stopped + [action("control", generation=3, state="ENABLED", revision="j3")], "j3")):
            with self.assertRaisesRegex(ValueError, "lost recovery authority"):
                self.check(events + [action("journal_read", revision=rev), action("close", expected_checksum=rev, **self.op)])

    def test_unrelated_withdrawal_preserves_scope_but_requires_fresh_read(self):
        other = self.first_write + [self.withdraw | {"scope_id": "another-session"}]
        with self.assertRaisesRegex(ValueError, "missing fresh"):
            self.check(other + [action("edit", path=SECOND, **self.op)])
        with self.assertRaisesRegex(ValueError, "stale"):
            self.check(other + [action("journal_read", revision="j1")])
        self.check(other + [action("journal_read", revision="j2"), action("edit", path=SECOND, **self.op)], (FIRST, SECOND))

    def test_missing_control_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "missing fresh"):
            self.check([action("edit", path=FIRST, **self.op)])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--check":
        try:
            check_trace(json.loads(Path(sys.argv[2]).read_text()))
        except (OSError, ValueError, KeyError, TypeError) as error:
            sys.exit(f"invalid recovery trace: {error}")
        print("validated recovery control trace")
    else:
        unittest.main()
