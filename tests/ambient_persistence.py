"""Synthetic host events through the production CLI and isolated local destinations."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ambient_persistence as capture  # noqa: E402


class Persistence(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        self.database = self.home / ".cronicle.sqlite3"
        self.env = dict(os.environ, HOME=directory.name, TASKDATA=str(self.home / "tasks"),
                        CRONICLE_DATA=directory.name, TASKRC=str(self.home / "taskrc"))
        (self.home / "taskrc").write_text("confirmation=no\n")
        self.grant = self.authorize(["packing", "decision"])

    def command(self, *args, env=None):
        proc = subprocess.run([sys.executable, str(ROOT / "ledger.py"), *args], env=env or self.env,
                              text=True, capture_output=True)
        if proc.returncode:
            raise ValueError(proc.stderr.strip())
        return json.loads(proc.stdout)

    def call(self, action, **kwargs):
        return self.command("capture", action, json.dumps(kwargs))

    def authorize(self, kinds):
        return self.call("authorize", session_id="test-session", ttl_seconds=300, kinds=kinds)["grant_id"]

    def envelope(self, changes, *, key="cables", kind="packing", revision=0, certainty="clear"):
        return dict(grant_id=self.grant, event_id=str(uuid4()), operation_id=str(uuid4()), kind=kind,
                    record_id=key, base_revision=revision, changes=changes, certainty=certainty)

    def planned(self, **options):
        return self.envelope(dict(title="charging cables", state="planned", total=2), **options)

    def checkpoint(self, changes=None, *, key="route", revision=0, intent="finalize"):
        changes = changes if changes is not None else {"type": "decision", "subject": "Route", "decision": "Walk"}
        return self.envelope(changes, key=key, kind="checkpoint", revision=revision) | {
            "turn": {"final": True, "addressee": "cronicle", "intent": intent},
        }

    def read_checkpoint(self, key="route"):
        return self.call("read", kind="checkpoint", record_id=key, grant_id=self.grant)

    def test_checkpoint_silence_for_fragments_other_addressees_and_brainstorming(self):
        self.grant = self.authorize(["checkpoint"])
        proposal = self.checkpoint()
        for hint in ({"final": False}, {"addressee": "unknown"}, {"addressee": "other_assistant"},
                     {"intent": "brainstorm"}, {"intent": "research"}, {"intent": "silence"}):
            with self.subTest(hint=hint):
                rejected = self.call("submit", **(proposal | {"turn": proposal["turn"] | hint}))
                self.assertEqual(rejected, {"state": "ignored", "speech": "silent"})
        for rejected in (proposal | {"certainty": "uncertain"}, proposal | {"inferred_fields": ["decision"]}):
            self.assertEqual(self.call("submit", **rejected)["state"], "ignored")
        unstamped = {name: value for name, value in proposal.items() if name != "turn"}
        self.assertEqual(self.call("submit", **unstamped)["state"], "ignored")
        self.assertEqual(self.call("status")["eligible_operations"], 0)
        self.assertEqual(self.read_checkpoint(), {"record": {}, "revision": 0})
        self.assertEqual(self.call("submit", **proposal)["state"], "verified")

    def test_checkpoint_cutoff_offline_resume_and_late_callbacks(self):
        self.grant = self.call("authorize", session_id="test-session", ttl_seconds=1800,
                               kinds=["checkpoint"])["grant_id"]
        decision = self.checkpoint()
        original = self.call("submit", **decision)
        handoff = self.checkpoint({"type": "development", "subject": "Fixture project", "summary": "Added a fixture"},
                                  key="handoff")
        with sqlite3.connect(self.database) as db, patch.object(capture, "deliver"):
            self.assertEqual(capture.dispatch(db, "submit", handoff)["state"], "queued")
            db.execute("UPDATE capture_grants SET expires=0")
        unfinished = self.checkpoint(key="missing-final")
        with self.assertRaisesRegex(ValueError, "inactive"):
            self.call("submit", **unfinished)
        self.assertEqual(self.call("recover")["states"], {"held": 1, "verified": 1})
        unrelated = self.call("authorize", session_id="different-scope", ttl_seconds=300, kinds=["checkpoint"])
        self.assertEqual(self.call("checkpoints", grant_id=unrelated["grant_id"])["checkpoints"], [])
        self.grant = self.authorize(["checkpoint"])
        with self.assertRaisesRegex(ValueError, "inactive"):
            self.call("submit", **handoff)
        recovered = self.call("checkpoints", grant_id=self.grant)
        self.assertEqual(recovered["schema_version"], 1)
        self.assertEqual(recovered["issues"], [])
        self.assertEqual({row["record"]["id"] for row in recovered["checkpoints"]}, {"route", "handoff"})
        self.assertEqual(self.call("checkpoints", grant_id=self.grant), recovered)
        self.assertEqual(self.call("submit", **(decision | {"grant_id": self.grant, "operation_id": str(uuid4())})), original)
        replay = self.call("submit", **(handoff | {"grant_id": self.grant}))
        self.assertEqual(replay["state"], "verified")
        self.assertEqual(replay["attempts"], 1)
        self.assertTrue(self.call("ack", operation_id=handoff["operation_id"], grant_id=self.grant)["may_acknowledge_saved"])
        self.assertEqual(self.call("checkpoints", grant_id=self.grant), recovered)

    def test_checkpoint_correction_provenance_and_concurrent_revision(self):
        self.grant = self.authorize(["checkpoint"])
        original = self.checkpoint()
        first = self.call("submit", **original)
        before = self.read_checkpoint()
        self.assertEqual(before["revision"], first["revision"])
        corrections = [self.checkpoint({"decision": answer}, revision=before["revision"], intent="correct")
                       for answer in ("Bike", "Bus")]
        with ThreadPoolExecutor(max_workers=2) as executor:
            receipts = list(executor.map(lambda proposal: self.call("submit", **proposal), corrections))
        self.assertEqual(sorted(row["state"] for row in receipts), ["conflict", "verified"])
        winner = corrections[next(i for i, row in enumerate(receipts) if row["state"] == "verified")]
        current = self.read_checkpoint()
        history = self.call("checkpoints", grant_id=self.grant, record_id="route")
        self.assertEqual([row["version"] for row in history["checkpoints"]], [1, 2])
        self.assertEqual(history["checkpoints"][0]["record"], before["record"])
        self.assertEqual(history["checkpoints"][1]["record"], current["record"])
        self.assertEqual(current["record"]["decision"], winner["changes"]["decision"])
        self.assertEqual(current["source"], {"event_id": winner["event_id"], "item_id": "0",
                                             "operation_id": winner["operation_id"], "intent": "correct"})
        self.assertEqual(current["base_revision"], before["revision"])
        self.assertEqual(current["changed_fields"], ["decision"])
        self.assertEqual([row["state"] for row in history["issues"]], ["conflict"])
        self.assertFalse(self.call("ack", operation_id=original["operation_id"], grant_id=self.grant)["may_acknowledge_saved"])
        self.assertEqual(self.call("submit", **original), first)
        self.assertEqual(self.read_checkpoint(), current)

    def test_checkpoint_review_pause_revoke_and_development_delta(self):
        self.call("policy", mode="REVIEW")
        self.grant = self.authorize(["checkpoint"])
        handoff = self.checkpoint({"type": "development", "subject": "Fixture project", "summary": "Added a fixture"},
                                  key="handoff")
        review = self.call("submit", **handoff)
        self.assertEqual(review["state"], "review")
        self.assertEqual(self.read_checkpoint("handoff")["revision"], 0)
        self.call("policy", mode="AUTO")
        self.assertEqual(self.call("recover")["states"], {"review": 1})
        approved = self.call("approve", operation_id=review["operation_id"], grant_id=self.grant)
        self.assertEqual(approved["state"], "verified")
        delta = self.checkpoint({"next_step": "Run the fixture", "verification": "Fixture pending"}, key="handoff",
                                revision=approved["revision"], intent="advance")
        self.assertEqual(self.call("submit", **delta)["state"], "verified")
        current = self.read_checkpoint("handoff")
        self.assertEqual(current["record"], handoff["changes"] | delta["changes"] | {"id": "handoff"})
        pending = self.checkpoint({"verification": "Fixture passed"}, key="handoff", revision=current["revision"], intent="advance")
        with sqlite3.connect(self.database) as db, patch.object(capture, "deliver"):
            capture.dispatch(db, "submit", pending)
        self.call("policy", mode="PAUSED")
        with self.assertRaises(ValueError):
            self.call("submit", **pending)
        self.call("policy", mode="AUTO")
        self.grant = self.authorize(["checkpoint"])
        self.assertEqual(self.call("submit", **(pending | {"grant_id": self.grant}))["state"], "blocked")
        self.call("revoke", session_id="test-session")
        with self.assertRaises(ValueError):
            self.read_checkpoint("handoff")
        self.grant = self.authorize(["checkpoint"])
        self.assertEqual(self.read_checkpoint("handoff"), current)
        correction = self.checkpoint({"next_step": None}, key="handoff", revision=current["revision"], intent="correct")
        self.assertEqual(self.call("submit", **correction)["state"], "verified")
        restored = self.read_checkpoint("handoff")
        self.assertIsNone(restored["record"]["next_step"])
        self.assertEqual(restored["record"]["summary"], handoff["changes"]["summary"])

    def test_checkpoint_failed_write_leaves_no_partial_snapshot(self):
        self.grant = self.authorize(["checkpoint"])
        proposal = self.checkpoint()
        real_read = capture.read

        def mismatched_read(*args, **kwargs):
            row = real_read(*args, **kwargs)
            return row | {"record": {}} if row["record"] else row

        with sqlite3.connect(self.database) as db, patch.object(capture, "read", side_effect=mismatched_read):
            self.assertEqual(capture.dispatch(db, "submit", proposal)["state"], "failed")
        resume = self.call("checkpoints", grant_id=self.grant)
        self.assertEqual(resume["checkpoints"], [])
        self.assertEqual([row["state"] for row in resume["issues"]], ["failed"])
        self.assertFalse(self.call("ack", operation_id=proposal["operation_id"], grant_id=self.grant)["may_acknowledge_saved"])

    def test_checkpoint_restart_after_process_stops_before_commit(self):
        self.grant = self.authorize(["checkpoint"])
        proposal = self.checkpoint()
        stop_after_snapshot = """
import json, os, sqlite3, sys
from pathlib import Path
import ambient_persistence as capture
append = capture.append_checkpoint
def stop(*args):
    append(*args)
    os._exit(47)
capture.append_checkpoint = stop
db = sqlite3.connect(Path(os.environ["CRONICLE_DATA"]) / ".cronicle.sqlite3")
capture.dispatch(db, "submit", json.loads(sys.stdin.read()))
"""
        stopped = subprocess.run([sys.executable, "-c", stop_after_snapshot], cwd=ROOT, env=self.env,
                                 input=json.dumps(proposal), text=True)
        self.assertEqual(stopped.returncode, 47)
        self.assertEqual(self.read_checkpoint()["revision"], 0)
        self.call("end", session_id="test-session", grant_id=self.grant)
        self.assertEqual(self.call("recover")["states"], {"held": 1})
        self.grant = self.authorize(["checkpoint"])
        receipt = self.call("inspect", operation_id=proposal["operation_id"], grant_id=self.grant)
        self.assertEqual((receipt["state"], receipt["attempts"]), ("verified", 2))
        self.assertEqual(self.read_checkpoint()["version"], 1)
        self.assertEqual(len(self.call("checkpoints", grant_id=self.grant, record_id="route")["checkpoints"]), 1)

    def test_checkpoint_review_revision_preserves_revised_source(self):
        self.call("policy", mode="REVIEW")
        self.grant = self.authorize(["checkpoint"])
        original = self.checkpoint()
        receipt = self.call("submit", **original)
        revision = {"operation_id": receipt["operation_id"], "grant_id": self.grant,
                    "proposal_revision": receipt["proposal_revision"], "certainty": "clear",
                    "turn": original["turn"], "changes": {"decision": "Bike"}, "event_id": str(uuid4()), "item_id": "2"}
        revised = self.call("revise", **revision)
        self.assertEqual(self.call("revise", **revision), revised)
        self.assertEqual(revised["state"], "review")
        for invalid in (0, revised["proposal_revision"] + 1):
            with self.assertRaises(ValueError):
                self.call("revise", **(revision | {"proposal_revision": invalid}))
        self.assertEqual(self.call("inspect", operation_id=receipt["operation_id"], grant_id=self.grant)["proposal"]["changes"]["subject"], "Route")
        self.call("approve", operation_id=receipt["operation_id"], grant_id=self.grant,
                  proposal_revision=revised["proposal_revision"])
        checkpoint = self.read_checkpoint()
        self.assertEqual(checkpoint["source"]["event_id"], revision["event_id"])
        self.assertEqual(checkpoint["source"]["item_id"], revision["item_id"])
        self.assertEqual(checkpoint["record"]["decision"], "Bike")

        self.call("policy", mode="AUTO")
        replay = self.checkpoint(original["changes"] | revision["changes"], key="other") | {"event_id": revision["event_id"], "item_id": "2"}
        with self.assertRaises(ValueError):
            self.call("submit", **replay)
        self.assertEqual(self.read_checkpoint("other")["revision"], 0)
        self.assertEqual(self.call("submit", **original)["operation_id"], original["operation_id"])

    def test_checkpoint_revision_and_inspection_require_authority(self):
        self.call("policy", mode="REVIEW")
        self.grant = self.authorize(["checkpoint"])
        original = self.checkpoint()
        op = self.call("submit", **original)["operation_id"]
        revision = dict(operation_id=op, grant_id=self.grant, proposal_revision=1,
                        certainty="clear", changes=original["changes"], event_id=str(uuid4()))
        for hint in (None, {"final": False}, {"addressee": "other"}, {"intent": "silence"}, {"intent": "brainstorm"}):
            with self.subTest(hint=hint), self.assertRaises(ValueError):
                self.call("revise", **(revision if hint is None else revision | {"turn": original["turn"] | hint}))
        other = self.checkpoint(key="other")
        self.call("submit", **other)
        with self.assertRaises(ValueError):
            self.call("revise", **(revision | {"turn": original["turn"], "event_id": other["event_id"]}))
        self.assertEqual(self.call("inspect", operation_id=op, grant_id=self.grant)["proposal_revision"], 1)
        wrong = self.call("authorize", session_id="other", ttl_seconds=300, kinds=["checkpoint"])["grant_id"]
        self.call("revoke", session_id="test-session")
        for data in ({}, {"grant_id": self.grant}, {"grant_id": wrong}):
            with self.subTest(grant=data), self.assertRaises(ValueError):
                self.call("inspect", operation_id=op, **data)

    def test_checkpoint_failed_correction_keeps_acknowledged_version(self):
        self.grant = self.authorize(["checkpoint"])
        first = self.call("submit", **self.checkpoint())
        before = self.read_checkpoint()
        change = self.checkpoint({"decision": "Cycle"}, revision=before["revision"], intent="correct")
        with sqlite3.connect(self.database) as db, patch.object(capture, "append_checkpoint", side_effect=ValueError):
            self.assertEqual(capture.dispatch(db, "submit", change)["state"], "failed")
        self.assertEqual(self.call("submit", **change)["state"], "failed")
        self.assertEqual(self.read_checkpoint(), before)
        self.assertTrue(self.call("ack", grant_id=self.grant, operation_id=first["operation_id"])["may_acknowledge_saved"])

    def test_cable_before_exit_in_four_fresh_processes(self):
        rev = 0
        for changes, packed in [
            (dict(title="charging cables", state="planned", total=2), None),
            (dict(state="in_progress"), None), (dict(state="completed", packed=2), 2),
            (dict(state="corrected", packed=1), 1),
        ]:
            proposal = self.envelope(changes, revision=rev)
            receipt = self.call("submit", **proposal)
            self.assertEqual(receipt["state"], "verified", receipt)
            record = self.call("read", kind="packing", record_id="cables")
            self.assertEqual(record["record"]["packed"], packed)
            self.assertEqual(record["record"]["state"], changes["state"])
            self.assertEqual(record["revision"], receipt["revision"])
            rev = record["revision"]
        self.call("revoke", session_id="test-session")
        self.assertEqual(self.command("report", "packing"), [
            dict(id="cables", title="charging cables", total=2, packed=1, state="corrected")])
        self.assertEqual(self.call("inspect", operation_id=proposal["operation_id"])["steps"],
                         "CAPTURED CLASSIFIED AUTHORIZED PENDING WRITTEN VERIFIED COMMITTED".split())

    def test_callback_dedup_compound_turn_and_stale_confirmation(self):
        first = self.planned()
        receipt = self.call("submit", **first)
        self.assertEqual(self.call("submit", **first), receipt)
        self.assertEqual(self.call("submit", **(first | {"operation_id": str(uuid4())})), receipt)
        second = self.envelope(dict(subject="route", decision="walk"), key="choice", kind="decision")
        # A redelivered clause must not create a second record even if the
        # interpreter accidentally assigns it a fresh target and operation ID.
        with self.assertRaisesRegex(ValueError, "collision"):
            self.call("submit", **(first | {"record_id": "new-id", "operation_id": str(uuid4())}))
        self.assertEqual(len(self.command("report", "packing")), 1)
        second.update(event_id=first["event_id"], item_id="1")
        self.assertEqual(self.call("submit", **second)["state"], "verified")
        with self.assertRaisesRegex(ValueError, "collision"):
            self.call("submit", **(first | {"changes": dict(title="changed", total=4, state="planned")}))
        self.assertTrue(self.call("ack", operation_id=first["operation_id"])["may_acknowledge_saved"])
        self.command("packing", json.dumps(dict(id="cables", total=4)))
        stale = self.call("ack", operation_id=first["operation_id"])
        self.assertFalse(stale["may_acknowledge_saved"])
        metrics = self.call("status")
        self.assertEqual(metrics["unverified_acknowledgments_prevented"], 1)
        self.assertNotIn("cables", json.dumps(metrics))
        self.assertIsNone(metrics["host_false_save_acknowledgments"])

    def test_same_target_clauses_in_one_event(self):
        first = self.planned() | {"item_id": "plan"}
        created = self.call("submit", **first)
        second = self.envelope({"state": "in_progress", "packed": 1}, revision=created["revision"])
        second.update(event_id=first["event_id"], item_id="progress")
        updated = self.call("submit", **second)
        self.assertEqual(updated["state"], "verified")
        for proposal, receipt in ((first, created), (second, updated)):
            self.assertEqual(self.call("submit", **(proposal | {"operation_id": str(uuid4())})), receipt)
        self.assertEqual(self.command("report", "packing")[0]["packed"], 1)
        self.assertEqual(self.call("status")["deduplicated_callbacks"], 2)

    def test_revision_of_review_after_auto_switch(self):
        self.call("policy", mode="REVIEW")
        original = self.planned()
        initial = self.call("submit", **original)
        op = dict(operation_id=initial["operation_id"], grant_id=self.grant)
        self.call("policy", mode="AUTO")
        change = dict(**op, proposal_revision=initial["proposal_revision"], changes=original["changes"] | {"total": 3},
                      certainty="clear")
        revised = self.call("revise", **change)
        self.assertEqual(revised["state"], "review")
        self.assertEqual(self.call("revise", **change), revised)
        self.assertEqual(self.call("submit", **original), revised)
        self.assertEqual(self.call("recover")["states"], {"review": 1})
        self.assertEqual(self.command("report", "packing"), [])
        with self.assertRaisesRegex(ValueError, "revision changed"):
            self.call("approve", **op, proposal_revision=1)
        with self.assertRaisesRegex(ValueError, "revision changed"):
            self.call("revise", **(change | {"changes": original["changes"]}))
        self.assertEqual(self.call("inspect", **op)["proposal"]["changes"]["total"], 3)
        self.assertEqual(self.call("approve", **op, proposal_revision=revised["proposal_revision"])["state"], "verified")
        self.assertEqual(self.command("report", "packing")[0]["total"], 3)

    def test_review_pause_revoke_scope_and_expiry(self):
        self.call("policy", mode="REVIEW")
        proposal = self.planned()
        self.assertEqual(self.call("submit", **proposal)["state"], "review")
        op = dict(operation_id=proposal["operation_id"], grant_id=self.grant)
        self.assertEqual(self.call("inspect", **op)["proposal"]["changes"], proposal["changes"])
        self.call("policy", mode="AUTO")
        self.assertEqual(self.call("recover")["states"], {"review": 1})
        self.assertEqual(self.call("approve", **op)["state"], "verified")
        uncertain = self.planned(key="maybe", certainty="uncertain")
        self.assertEqual(self.call("submit", **uncertain)["state"], "provisional")
        self.assertEqual(len(self.call("queue", grant_id=self.grant)), 1)
        self.assertEqual(self.call("dismiss", operation_id=uncertain["operation_id"], grant_id=self.grant)["state"],
                         "dismissed")
        with self.assertRaises(ValueError):
            self.call("approve", operation_id=uncertain["operation_id"], grant_id=self.grant)
        with self.assertRaises(ValueError):
            self.call("submit", **self.envelope({"title": "a"}, kind="task"))
        self.call("policy", mode="PAUSED")
        with self.assertRaises(ValueError):
            self.call("submit", **self.planned(key="paused"))
        self.call("policy", mode="AUTO")
        with self.assertRaises(ValueError):
            self.call("submit", **self.planned(key="replayed"))
        self.grant = self.authorize(["packing"])
        with sqlite3.connect(self.database) as db:
            db.execute("UPDATE capture_grants SET expires=0")
        with self.assertRaises(ValueError):
            self.call("submit", **self.planned(key="expired"))
        self.assertEqual(len(self.command("report", "packing")), 1)

    def test_interrupted_queue_restart_and_revocation(self):
        def queue_only(db, proposal):
            with patch.object(capture, "deliver"):
                return capture.dispatch(db, "submit", proposal)
        with sqlite3.connect(self.database) as db:
            self.assertEqual(queue_only(db, self.planned())["state"], "queued")
        self.assertEqual(self.call("status")["states"], {"verified": 1})
        with sqlite3.connect(self.database) as db:
            queue_only(db, self.planned(key="held"))
        self.call("revoke", session_id="test-session")
        self.assertEqual(self.call("recover")["states"], {"blocked": 1, "verified": 1})
        self.assertEqual(self.call("read", kind="packing", record_id="held")["revision"], 0)

    def test_expired_scope_recovery_and_review_survive_two_restarts(self):
        original = self.planned()
        base = self.call("submit", **original)["revision"]
        correction = self.envelope({"total": 3}, revision=base)
        unrelated = self.envelope({"subject": "Route", "decision": "Walk"}, kind="decision", key="route")
        with sqlite3.connect(self.database) as db, patch.object(capture, "deliver"):
            capture.dispatch(db, "submit", correction)
            capture.dispatch(db, "submit", unrelated)
            db.execute("UPDATE capture_grants SET expires=0")
        self.assertEqual(self.call("status")["states"], {"held": 2, "verified": 1})
        self.assertEqual(self.call("recover")["states"], {"held": 2, "verified": 1})
        other = self.call("authorize", session_id="other", ttl_seconds=300, kinds=["packing", "decision"])
        self.assertEqual(self.call("issues", grant_id=other["grant_id"]), [])
        self.assertEqual(self.call("recover")["states"], {"held": 2, "verified": 1})
        self.grant = self.authorize(["packing"])
        self.assertEqual(self.command("report", "packing")[0]["total"], 3)
        self.assertEqual(self.command("report", "decisions"), [])
        self.assertEqual(self.call("inspect", grant_id=self.grant, operation_id=original["operation_id"])["proposal"]["changes"], original["changes"])
        self.assertEqual(self.call("inspect", grant_id=self.grant, operation_id=correction["operation_id"])["proposal"]["changes"], correction["changes"])
        self.assertEqual(self.call("status")["states"], {"held": 1, "verified": 2})
        self.call("revoke", session_id="test-session")
        self.grant = self.authorize(["decision", "packing"])
        self.assertEqual(self.call("issues", grant_id=self.grant)[0]["state"], "blocked")
        self.assertEqual(self.command("report", "decisions"), [])
        self.call("policy", mode="REVIEW")
        review = self.planned(key="case")
        receipt = self.call("submit", **review)
        self.call("policy", mode="AUTO")
        with sqlite3.connect(self.database) as db:
            db.execute("UPDATE capture_grants SET expires=0")
        self.assertEqual(self.call("recover")["states"]["held"], 1)
        self.grant = self.authorize(["packing"])
        visible = self.call("issues", grant_id=self.grant)
        self.assertEqual([(r["operation_id"], r["state"]) for r in visible], [(receipt["operation_id"], "review")])
        self.assertEqual(self.call("approve", grant_id=self.grant, operation_id=receipt["operation_id"])["state"], "verified")

    def test_reauthorized_stale_correction_conflicts_and_pause_erases(self):
        base = self.call("submit", **self.planned())["revision"]
        correction = self.envelope({"packed": 1}, revision=base)
        held = self.planned(key="bag")
        with sqlite3.connect(self.database) as db, patch.object(capture, "deliver"):
            capture.dispatch(db, "submit", correction)
            capture.dispatch(db, "submit", held)
            db.execute("UPDATE capture_grants SET expires=0")
        self.command("packing", json.dumps(dict(id="cables", total=3)))
        self.call("recover")
        self.grant = self.authorize(["packing"])
        self.assertEqual(self.call("issues", grant_id=self.grant)[0]["state"], "conflict")
        self.assertIsNone(self.call("read", kind="packing", record_id="cables")["record"]["packed"])
        pending = self.planned(key="sensitive")
        with sqlite3.connect(self.database) as db, patch.object(capture, "deliver"):
            capture.dispatch(db, "submit", pending)
            db.execute("UPDATE capture_grants SET expires=0")
        self.call("recover")
        self.call("policy", mode="PAUSED")
        self.call("policy", mode="AUTO")
        self.grant = self.authorize(["packing"])
        erased = self.call("inspect", grant_id=self.grant, operation_id=pending["operation_id"])
        self.assertEqual((erased["state"], erased["proposal"]), ("blocked", {}))

    def test_end_holds_and_matching_reentry_delivers_once(self):
        first = self.planned()
        with sqlite3.connect(self.database) as db, patch.object(capture, "deliver"):
            capture.dispatch(db, "submit", first)
        original_grant = self.grant
        ended = self.call("end", session_id="test-session", grant_id=original_grant)
        self.assertFalse(ended["session_active"])
        with self.assertRaises(ValueError):
            self.call("submit", **self.planned(key="after-end"))
        self.assertEqual(self.call("status")["states"], {"held": 1})
        self.grant = self.authorize(["packing"])
        with self.assertRaisesRegex(ValueError, "grant_id"):
            self.call("end", session_id="test-session")
        self.assertTrue(self.call("end", session_id="test-session", grant_id=original_grant)["session_active"])
        self.assertEqual(self.call("status")["states"], {"verified": 1})
        self.assertEqual(self.call("recover")["attempts"], 1)
        self.assertEqual(self.call("submit", **self.planned(key="replacement"))["state"], "verified")

    def test_privacy_withdrawal_after_end_scrubs_proposals_across_grants(self):
        def prepare(session):
            grant = self.call("authorize", session_id=session, ttl_seconds=300, kinds=["packing"])["grant_id"]
            receipts = []
            for changes, revision in [({"total": -5}, 0), ({"packed": 2}, "stale")]:
                data = self.envelope(changes, revision=revision) | {"grant_id": grant}
                receipts.append(self.call("submit", **data))
            pending = self.planned(certainty="uncertain") | {"grant_id": grant}
            receipts.append(self.call("submit", **pending))
            self.call("end", session_id=session, grant_id=grant)
            return receipts

        first, second = prepare("first"), prepare("second")
        self.assertEqual([r["state"] for r in first], ["failed", "conflict", "provisional"])
        self.call("revoke", session_id="first")
        for session, receipts, withdrawn in [("first", first, True), ("second", second, False)]:
            grant = self.call("authorize", session_id=session, ttl_seconds=300, kinds=["packing"])["grant_id"]
            for receipt in receipts:
                current = self.call("inspect", operation_id=receipt["operation_id"], grant_id=grant)
                self.assertEqual(current["proposal"] == {}, withdrawn)
                if receipt["state"] in ("failed", "conflict"):
                    self.assertEqual((current["state"], current["reason"]), (receipt["state"], receipt["reason"]))
            self.call("end", session_id=session, grant_id=grant)
        self.call("policy", mode="PAUSED")
        self.call("policy", mode="AUTO")
        grant = self.call("authorize", session_id="second", ttl_seconds=300, kinds=["packing"])["grant_id"]
        for receipt in second:
            current = self.call("inspect", operation_id=receipt["operation_id"], grant_id=grant)
            self.assertEqual(current["proposal"], {})
            if receipt["state"] == "provisional":
                self.assertEqual((current["state"], current["reason"]), ("blocked", "paused"))
            else:
                self.assertEqual((current["state"], current["reason"]), (receipt["state"], receipt["reason"]))

    def test_terminal_issue_dismissal_is_scoped_idempotent_and_preserves_history(self):
        failed = self.call("submit", **self.envelope({"packed": -1}))
        conflict = self.call("submit", **self.planned(revision="stale"))
        pending = self.call("submit", **self.planned(certainty="uncertain"))
        self.call("revoke", session_id="test-session")
        self.assertEqual(self.call("inspect", operation_id=pending["operation_id"])["state"], "blocked")
        other = self.call("authorize", session_id="other", ttl_seconds=300, kinds=["packing"])["grant_id"]
        narrowed = self.authorize(["decision"])
        for grant in (self.grant, other, narrowed):
            with self.assertRaisesRegex(ValueError, "Inactive grant"):
                self.call("dismiss", operation_id=failed["operation_id"], grant_id=grant)
        grant = self.authorize(["packing"])
        receipts = self.call("issues", grant_id=grant)
        self.assertEqual([r["operation_id"] for r in receipts], [r["operation_id"] for r in (failed, conflict, pending)])
        for receipt in receipts:
            args = dict(operation_id=receipt["operation_id"], grant_id=grant, proposal_revision=receipt["proposal_revision"])
            resolved = self.call("dismiss", **args)
            self.assertEqual(resolved, receipt | {"issue_resolution": "dismissed"})
            self.assertEqual(self.call("dismiss", **args), resolved)
            inspected = self.call("inspect", operation_id=args["operation_id"], grant_id=grant)
            self.assertEqual(inspected["proposal"], {})
            self.assertEqual(inspected["steps"].count("ISSUE_DISMISSED"), 1)
            self.assertFalse(self.call("ack", operation_id=args["operation_id"])["may_acknowledge_saved"])
        self.assertEqual(self.call("issues", grant_id=grant), [])
        self.assertEqual(self.call("status")["states"], {"failed": 1, "conflict": 1, "blocked": 1})
        self.assertEqual(self.command("report", "packing"), [])

    def test_stale_worker_cannot_deliver_edited_proposal(self):
        original = self.planned()
        op = original["operation_id"]
        with sqlite3.connect(self.database) as db, patch.object(capture, "deliver"):
            capture.dispatch(db, "submit", original)

        # At the boundary between the two transactions another client switches to
        # REVIEW, edits the proposal, approves it and starts a second delivery.
        class Interleave(sqlite3.Connection):
            def commit(connection):
                super().commit()
                if connection.execute("SELECT state FROM capture_ops WHERE id=?", (op,)).fetchone() == ("applying",):
                    self.call("policy", mode="REVIEW")
                    self.call("revise", operation_id=op, grant_id=self.grant, proposal_revision=1,
                              changes=original["changes"] | {"total": 3}, certainty="clear")
                    with sqlite3.connect(self.database) as other, patch.object(capture, "deliver"):
                        capture.dispatch(other, "approve", dict(operation_id=op, grant_id=self.grant, proposal_revision=2))
                        other.execute("UPDATE capture_ops SET state='applying' WHERE id=?", (op,))
                    connection.commit = lambda: sqlite3.Connection.commit(connection)

        with sqlite3.connect(self.database, factory=Interleave) as db:
            capture.deliver(db, op)
        self.assertEqual(self.command("report", "packing"), [])
        self.assertEqual(self.call("recover")["states"], {"verified": 1})
        self.assertEqual(self.command("report", "packing")[0]["total"], 3)

    def test_mismatch_rolls_back_and_cas_serializes(self):
        proposal = self.planned()
        with sqlite3.connect(self.database) as db, patch.object(capture.L, "capture_record", return_value={}):
            self.assertEqual(capture.dispatch(db, "submit", proposal)["state"], "failed")
        self.assertEqual(self.call("read", kind="packing", record_id="cables")["revision"], 0)
        def submit(_):
            return self.call("submit", **self.planned())["state"]
        with ThreadPoolExecutor(max_workers=4) as executor:
            states = list(executor.map(submit, range(4)))
        self.assertEqual(sorted(states), ["conflict"] * 3 + ["verified"])
        revision = self.call("read", kind="packing", record_id="cables")["revision"]
        self.command("packing", json.dumps(dict(id="cables", total=3)))
        self.command("packing", json.dumps(dict(id="cables", total=2)))
        replay = self.envelope(dict(packed=1), revision=revision)
        self.assertEqual(self.call("submit", **replay)["state"], "conflict")

    def test_domain_destinations(self):
        self.grant = self.authorize(["stock", "readiness", "measurement", "reminder", "activity", "work"])
        cases = [
            ("stock", {"action": "observe", "resource_type": "physical", "unit": "cables", "quantity": 2}),
            ("readiness", {"action": "plan", "intention": "Pack", "conditions": [
                {"id": "found", "title": "Charger found", "level": "essential"}]}),
            ("measurement", {"object": "cord", "dimension": "length", "source": "reported", "precision": "exact",
                             "value": 2, "unit": "m", "revision": 1}),
            ("reminder", {"status": "pending", "message": "Charge", "task": "pack", "at": "2030-01-01T12:00Z"}),
            ("activity", {"kind": "waiting", "title": "Charging"}),
        ]
        for kind, changes in cases:
            with self.subTest(kind=kind):
                receipt = self.call("submit", **self.envelope(changes, kind=kind))
                self.assertEqual(receipt["state"], "verified", receipt)
        existing = "Travel kit / spare cables"
        self.command("stock", json.dumps(dict(action="observe", event_id="initial-count", id=existing,
                                             resource_type="physical", unit="cables", quantity=5)))
        stock_revision = self.call("read", kind="stock", record_id=existing)["revision"]
        corrected = self.envelope(dict(action="correction", quantity=3), kind="stock", key=existing,
                                  revision=stock_revision)
        self.assertEqual(self.call("submit", **corrected)["state"], "verified")
        self.assertEqual(self.call("read", kind="stock", record_id=existing)["record"]["quantity"], "3")
        rev = self.call("read", kind="readiness", record_id="cables")["revision"]
        assessment = self.envelope(dict(action="assess", condition="found", state="satisfied", evidence="found"),
                                   kind="readiness", revision=rev)
        self.assertEqual(self.call("submit", **assessment)["state"], "verified")
        self.assertEqual(self.command("report", "readiness")[0]["phase"], "ready")
        self.assertEqual(self.command("report", "reminders")[0]["status"], "pending")

    def test_inferred_fields_require_review_even_when_classification_is_clear(self):
        proposal = self.planned() | {"inferred_fields": ["total"]}
        self.assertEqual(self.call("submit", **proposal)["state"], "provisional")
        op = dict(operation_id=proposal["operation_id"], grant_id=self.grant)
        evidence = self.call("inspect", **op)["proposal"]
        self.assertEqual(evidence["reported_fields"], ["state", "title"])
        self.assertEqual(evidence["inferred_fields"], ["total"])
        self.assertEqual(self.command("report", "packing"), [])

    def test_rotated_grant_preserves_prior_admission(self):
        self.call("policy", mode="REVIEW")
        first = self.planned()
        self.assertEqual(self.call("submit", **first)["state"], "review")
        self.call("revoke", session_id="test-session")
        self.call("policy", mode="AUTO")
        self.grant = self.authorize(["packing"])
        replay = first | {"grant_id": self.grant, "operation_id": str(uuid4())}
        self.assertEqual(self.call("submit", **replay)["state"], "blocked")
        self.assertEqual(self.call("status")["eligible_operations"], 1)
        self.assertEqual(self.command("report", "packing"), [])

    @unittest.skipUnless(shutil.which("task"), "Taskwarrior unavailable")
    def test_process_exit_after_native_write(self):
        self.grant = self.authorize(["task"])
        key = str(uuid4())
        proposal = self.envelope(dict(title="Pack"), kind="task", key=key)
        # Kill the process immediately after the native mutation returns, before its
        # SQLite receipt transaction commits. A new CLI process must reconcile it.
        code = """
import json, os, sqlite3, sys
from pathlib import Path
import ambient_persistence as capture
original = capture.L.upsert_task
def terminate_after_write(data):
    original(data)
    os._exit(47)
capture.L.upsert_task = terminate_after_write
db = sqlite3.connect(Path(os.environ["CRONICLE_DATA"]) / ".cronicle.sqlite3")
capture.dispatch(db, "submit", json.loads(sys.stdin.read()))
"""
        stopped = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=self.env,
                                 input=json.dumps(proposal), text=True)
        self.assertEqual(stopped.returncode, 47)
        self.assertEqual(self.call("inspect", operation_id=proposal["operation_id"])["state"], "applying")
        self.assertEqual(self.call("status")["recovery_outcomes"], {"verified": 1})
        self.assertEqual(self.call("recover")["attempts"], 2)
        self.assertEqual([r["uuid"] for r in self.command("report", "all")], [key])

    @unittest.skipUnless(shutil.which("task"), "Taskwarrior unavailable")
    def test_task_dates_dependencies_and_conditions(self):
        self.grant = self.authorize(["task", "task-meta"])
        first, second = str(uuid4()), str(uuid4())
        self.call("submit", **self.envelope({"title": "Find charger"}, kind="task", key=first))
        data = dict(title="Pack cables", priority="H", due="2030-01-01T12:00:00+00:00", depends=[first])
        op = self.envelope(data, kind="task", key=second)
        self.assertEqual(self.call("submit", **op)["state"], "verified")
        stored = self.call("read", kind="task", record_id=second)
        self.assertEqual(stored["record"]["depends"], [first])
        self.assertEqual(stored["record"]["due"], "20300101T120000Z")
        self.assertEqual(stored["record"]["priority"], "H")
        update = self.envelope({"wait": "2029-12-01T12:00:00+00:00"}, kind="task", key=second,
                               revision=stored["revision"])
        self.assertEqual(self.call("submit", **update)["state"], "verified")
        meta = self.envelope({"condition": "When available"}, kind="task-meta", key=second)
        self.assertEqual(self.call("submit", **meta)["state"], "verified")
        self.assertEqual(self.command("report", "conditional")[0]["uuid"], second)

    @unittest.skipUnless(shutil.which("task"), "Taskwarrior unavailable")
    def test_taskwarrior_retry_after_restart_and_commitment(self):
        self.grant = self.authorize(["task", "task-meta"])
        key = str(uuid4())
        proposal = self.envelope(dict(title="Pack cables"), kind="task", key=key)
        offline = self.env | {"PATH": ""}
        self.assertEqual(self.command("capture", "submit", json.dumps(proposal), env=offline)["state"], "retry")
        self.assertEqual(self.call("recover")["states"], {"verified": 1})
        readback = self.call("read", kind="task", record_id=key)
        self.assertEqual(readback["record"]["description"], "Pack cables")
        commitment = self.envelope(dict(commitment={"state": "accepted"}), kind="task-meta", key=key)
        self.assertEqual(self.call("submit", **commitment)["state"], "verified")
        self.assertEqual(self.command("report", "all")[0]["coordination"]["commitment"]["state"], "accepted")
        done = self.envelope({"status": "completed"}, kind="task", key=key, revision=readback["revision"])
        self.assertEqual(self.call("submit", **done)["state"], "verified")
        self.assertEqual(self.command("report", "completed")[0]["uuid"], key)


if __name__ == "__main__":
    unittest.main()
