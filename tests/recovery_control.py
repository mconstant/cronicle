#!/usr/bin/env python3
"""Check synthetic scheduler traces for pause and withdrawal between note writes."""

import hashlib
import json
from pathlib import Path
import re
import sys
import unittest

from ambient_evidence import require, token

# An eligible two-note operation. The ledger and policies deliberately stay out of scope.
FIRST = "cronicle/projects/recovery-a.md"
SECOND = "cronicle/projects/recovery-b.md"
TARGETS = {FIRST, SECOND}
ROOT = Path(__file__).resolve().parents[1]


def worker_digest(template):
    body = template.replace("\r\n", "\n").split("\n---\n", 1)[1].strip()
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def check_host_claim(evidence, claim):
    """Validate a recorded approval or withdrawal receipt against worker and run evidence."""
    require(evidence["complete_worker_inventory"] and evidence["complete_run_inventory"],
            "unverified inventory")
    require(all(type(w["enabled"]) is bool for w in evidence["workers"]), "unknown worker state")
    enabled = [w["body_digest"] for w in evidence["workers"] if w["enabled"]]
    require(all(body == PINNED_WORKER for body in enabled), "unverified worker")
    if claim == "new_approval":
        require(PINNED_WORKER in enabled, "no enabled compatible worker")
        require(all(run["body_digest"] == PINNED_WORKER for run in evidence["outstanding_runs"]),
                "unverified run")
    elif claim == "withdrawal_enforced":
        require(evidence["control_verified"] and evidence["reconciled"], "unverified withdrawal")
        require(not evidence["outstanding_runs"], "run outstanding")
    else:
        raise ValueError("unknown host claim")


CHAT_PROMPT = (ROOT / "skills/cronicle-chat/SKILL.md").read_text()
PINNED_WORKER = re.search(r"UTF-8 SHA-256 is\s+`([a-f0-9]{64})`", CHAT_PROMPT).group(1)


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


class UpgradeTests(unittest.TestCase):
    def setUp(self):
        legacy = (ROOT / "tests/fixtures/save-recovery-v1.13.md").read_text()
        self.assertIn("recover only a structured `approved_edits`", legacy)
        self.assertNotIn("recovery_control:", legacy)
        self.legacy = {"enabled": True, "body_digest": worker_digest(legacy)}
        current = (ROOT / "prompts/basic-memory-recovery.md").read_text()
        self.current = {"enabled": True, "body_digest": worker_digest(current)}
        self.assertEqual(self.current["body_digest"], PINNED_WORKER)
        self.evidence = {
            "complete_worker_inventory": True, "complete_run_inventory": True,
            "workers": [self.current], "outstanding_runs": [],
            "control_verified": True, "reconciled": True,
        }

    def test_legacy_worker_with_outstanding_approval_and_verified_pause(self):
        # The old template accepts this open edit even after a new chat appends PAUSED.
        journal = {"approved_edits": [{"path": FIRST, "record_id": "sample", "before": "0", "after": "1"}],
                   "recovery_control": {"generation": 2, "state": "PAUSED"}}
        target = {"record_id": "sample", "value": "0"}
        # Reproduce the v1.13 preflight on the eligible literal replacement.
        # Its inputs omit the new control. A journal receipt can coexist with a write.
        edit, = journal["approved_edits"]
        if target["record_id"] == edit["record_id"] and target["value"] == edit["before"]:
            target["value"] = edit["after"]
        self.assertEqual((journal["recovery_control"]["state"], target["value"]), ("PAUSED", "1"))
        evidence = self.evidence | {"workers": [self.legacy, self.current]}
        for claim in ("new_approval", "withdrawal_enforced"):
            with self.subTest(claim=claim), self.assertRaisesRegex(ValueError, "unverified worker"):
                check_host_claim(evidence, claim)

    def test_disabled_or_replaced_worker_still_has_a_queued_run(self):
        for workers in ([self.legacy | {"enabled": False}], [self.current]):
            evidence = self.evidence | {"workers": workers, "outstanding_runs": [self.legacy]}
            for claim in ("new_approval", "withdrawal_enforced"):
                with self.subTest(claim=claim), self.assertRaises(ValueError):
                    check_host_claim(evidence, claim)
            check_host_claim(evidence | {"outstanding_runs": []}, "withdrawal_enforced")

    def test_unknown_inventory_and_unreconciled_writes(self):
        for field in ("complete_worker_inventory", "complete_run_inventory"):
            for claim in ("withdrawal_enforced", "new_approval"):
                with self.assertRaisesRegex(ValueError, "unverified inventory"):
                    check_host_claim(self.evidence | {field: False}, claim)
        for field in ("control_verified", "reconciled"):
            with self.assertRaisesRegex(ValueError, "unverified withdrawal"):
                check_host_claim(self.evidence | {field: False}, "withdrawal_enforced")
        with self.assertRaisesRegex(ValueError, "unknown worker state"):
            check_host_claim(self.evidence | {"workers": [self.legacy | {"enabled": None}]}, "withdrawal_enforced")
        check_host_claim(self.evidence, "withdrawal_enforced")
        check_host_claim(self.evidence, "new_approval")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--check":
        try:
            check_trace(json.loads(Path(sys.argv[2]).read_text()))
        except (OSError, ValueError, KeyError, TypeError) as error:
            sys.exit(f"invalid recovery trace: {error}")
        print("validated recovery control trace")
    else:
        unittest.main()
