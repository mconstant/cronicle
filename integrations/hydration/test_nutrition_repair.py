from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import UUID

from nutrition_repair import (
    DayReader, Job, RepairBlocked, VerificationError, apply, automatic_run,
    report, state_path, verify_day,
)
from nutrition_repair_plan import plan_repairs


DATE = "2025-02-03"
RECORD = "d3b10fbf-0147-4237-bccb-51c19a5545b2"
ENTRY = "4a7eb1b8-e8c3-472f-9407-e53d21cc5b7c"
FOOD = "7ecc9681-9598-424a-8782-55d04ca5f60c"


def day():
    return {
        "diary_date": DATE,
        "day_version": "before",
        "water_ml": 45,
        "unknown_water_entries": 0,
        "meal_slots": [{"id": "midday", "name": "Midday"}],
        "goal_ml": 1500,
        "totals": {
            "totals": {"energy": 12, "protein": 1, "sodium": 0, "magnesium": 20},
            "missing": {"iron": 1, "magnesium": 1},
            "flags": {},
            "count": 1,
        },
        "supplement_reconciliation": {
            "totals": {"totals": {"magnesium": 20}, "count": 1, "flags": {}, "missing": {}},
            "counted_intakes": 1,
            "excluded_intakes": 0,
            "possible_double_count": 0,
            "items": [{"intake_id": "intake", "counts_toward_totals": True}],
        },
        "items": [
            {
                "entry_id": ENTRY,
                "record_id": RECORD,
                "revision": 1,
                "name": "Synthetic green",
                "meal_slot": "midday",
                "amount": 50,
                "unit": "g",
                "basis": "g",
                "basis_factor": 0.5,
                "food_id": FOOD,
                "source": "usda",
                "source_id": "fdc:sample",
                "basis_nutrients": {"energy": 24, "protein": 2, "sodium": 0},
                "nutrients": {"energy": 12, "protein": 1, "sodium": 0},
                "nutrient_flags": {},
                "field_evidence": {},
                "water_ml": 45,
            }
        ],
    }


def candidate(**kwargs):
    return {
        "foodId": FOOD,
        "source": "usda",
        "sourceId": "fdc:sample",
        "name": "Synthetic green",
        "basisUnit": "g",
        "nutrients": {"energy": 24, "protein": 2, "sodium": 0, "iron": 4, "water": 99},
        "flags": {},
        **kwargs,
    }


def selection(source, value, **extra):
    return {
        "entry_id": ENTRY,
        "record_id": RECORD,
        "name": "Synthetic green",
        "amount": 50,
        "unit": "g",
        "entry_basis": "g",
        "source_basis": "serving",
        "source_units_per_entry_basis": 2,
        "basis_evidence": "Label: 50 g per serving",
        "source": source,
        "method": "matching package label",
        "confidence": "high",
        "nutrients": {"iron": {"amount": value, "state": "sourced", **extra}},
    }


class PlanningTests(unittest.TestCase):
    def test_exact_source_fills_only_missing_supported_non_macro_fields(self):
        proposal = plan_repairs(day(), lambda *_: [candidate()])
        self.assertEqual(proposal.records[0]["changes"][0]["nutrients"], {"iron": 4})
        self.assertEqual(proposal.records[0]["expected_revision"], 1)
        evidence = proposal.records[0]["changes"][0]["field_evidence"]["iron"]
        self.assertEqual(evidence["state"], "sourced")

    def test_similar_name_or_changed_recipe_cannot_supply_basis(self):
        self.assertFalse(plan_repairs(day(), lambda *_: [candidate(foodId="wrong", sourceId="wrong")]).records)
        recipe = day()
        recipe["items"][0].update(food_id=None, recipe_id=FOOD, source="recipe", captured_from="old")
        changed = candidate(foodId=None, recipeId=FOOD, source="recipe", capturedFrom="new")
        self.assertFalse(plan_repairs(recipe, lambda *_: [changed]).records)

    def test_conversational_evidence_converts_basis_and_reports_source_conflicts(self):
        label = selection("verified label", 2, low=1.9, high=2.1)
        result = plan_repairs(day(), lambda *_: [], [label])
        change = result.records[0]["changes"][0]
        self.assertEqual(change["nutrients"], {"iron": 4})
        self.assertEqual(change["field_evidence"]["iron"]["high"], 4.2)
        conflicted = plan_repairs(day(), lambda *_: [], [label, selection("second label", 2.5)])
        self.assertFalse(conflicted.records)
        self.assertTrue(any(f["reason"] == "source_conflict" for f in conflicted.findings))

    def test_historical_caffeine_and_added_sugars_preserve_existing_classification(self):
        source = candidate(nutrients={"energy": 24, "caffeine": 45, "added_sugars": 2, "water": 9, "alcohol": 0})
        data = day()
        result = plan_repairs(data, lambda *_: [source])
        self.assertEqual(result.records[0]["changes"][0]["nutrients"], {"added_sugars": 2, "caffeine": 45})
        data["items"][0]["contains_caffeine"] = False
        result = plan_repairs(data, lambda *_: [source])
        self.assertEqual(result.records[0]["changes"][0]["nutrients"], {"added_sugars": 2})

    def test_prepared_generic_name_requires_exact_unbranded_basis_and_known_values(self):
        data = day()
        entry = data["items"][0]
        entry.update(food_id=None, source_id=None, source="cronicle", name="Synthetic greens, boiled")
        exact = candidate(name=entry["name"])
        result = plan_repairs(data, lambda *_: [exact])
        change = result.records[0]["changes"][0]
        self.assertEqual(change["field_evidence"]["iron"]["state"], "estimated")
        self.assertFalse(plan_repairs(data, lambda *_: [candidate(name="Synthetic greens, raw")]).records)
        self.assertFalse(plan_repairs(data, lambda *_: [{**exact, "brand": "Named brand"}]).records)
        self.assertFalse(plan_repairs(data, lambda *_: [exact, {**exact, "sourceId": "duplicate"}]).records)
        entry["name"] = "Greens"
        self.assertFalse(plan_repairs(data, lambda *_: [candidate(name="Greens")]).records)

    def test_zero_trace_partial_and_existing_unknown_evidence(self):
        data = day()
        data["items"][0]["field_evidence"]["zinc"] = {"state": "unknown"}
        data["items"][0]["field_evidence"]["selenium"] = {"state": "not_applicable"}
        result = plan_repairs(
            data, lambda *_: [candidate(nutrients={"sodium": 0, "iron": 0, "magnesium": 3, "zinc": 2, "selenium": 7},
                                         flags={"iron": "trace", "magnesium": "partial"})]
        )
        change = result.records[0]["changes"][0]
        self.assertEqual(change["nutrients"], {"iron": 0, "zinc": 2})
        self.assertEqual(change["field_evidence"]["iron"]["state"], "trace")
        self.assertTrue(any(f["reason"] == "existing_evidence" for f in result.findings))


class PagingTests(unittest.TestCase):
    def test_mixed_version_restarts_and_every_page_uses_fresh_uuid(self):
        page = day()
        page["next_offset"] = 2
        end = {**day(), "items": [], "next_offset": None, "day_version": "changed"}
        end["supplement_reconciliation"]["items"] = []
        page_new = {**page, "day_version": "changed"}
        queued = iter([page, end, page_new, end])
        ids = []
        fences = []

        def call(name, args):
            if name == "get_nutrition_day":
                ids.append(args["request_id"])
                if "expected_day_version" in args:
                    fences.append(args["expected_day_version"])
                return {"state": "queued", "request_id": args["request_id"], "operation": name}
            return {"state": "read_back_verified", "result": next(queued), "request_id": args["request_id"],
                    "operation": "get_nutrition_day"}

        result = DayReader(call, pause=lambda _: None).day(DATE)
        self.assertEqual(result["day_version"], "changed")
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(len(result["supplement_reconciliation"]["items"]), 1)
        self.assertEqual(len(set(ids)), 4)
        self.assertEqual(fences, ["before", "changed"])
        self.assertTrue(all(UUID(x).version == 4 for x in ids))


def applied(payload):
    data = day()
    change = payload["changes"][0]
    item = data["items"][0]
    item["revision"] = 2
    item["basis_nutrients"].update(change["nutrients"])
    item["nutrients"]["iron"] = 2
    item["field_evidence"].update(change["field_evidence"])
    item["field_evidence_version"] = "1"
    data["totals"]["totals"]["iron"] = 2
    data["totals"]["missing"].pop("iron")
    data["day_version"] = "after"
    return data


class DeploymentRunTests(unittest.TestCase):
    def test_two_runs_share_one_plan_and_persist_dry_run_before_first_write(self):
        original = day()
        current = original
        calls = []
        statuses = {}
        environment = {
            "owner_id": "synthetic",
            "diary_date": DATE,
            "timezone": "Etc/UTC",
            "site_origin": "https://fixture.invalid",
            "site_version": "1.17.0",
        }

        class Transport:
            def __init__(self, config):
                self.config = config

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def call(self, name, args):
                nonlocal current
                calls.append(name)
                if name == "capabilities":
                    return {
                        **environment, "version": "1",
                        "tools": ["get_nutrition_day", "search_foods", "get_nutrition_status", "enrich_nutrition_entry"],
                    }
                identifier = args["request_id"]
                if name == "get_nutrition_status":
                    return statuses[identifier]
                result = {"request_id": identifier, "operation": name, "state": "read_back_verified"}
                if name == "enrich_nutrition_entry":
                    self_outer.assertEqual(json.loads(path.with_suffix(".plan.json").read_text())["outcome"], "dry_run")
                    current = applied(args)
                    result.update(record_id=RECORD, revision=2)
                else:
                    data = {**deepcopy(current), "next_offset": None} if name == "get_nutrition_day" else {
                        "items": [candidate()]
                    }
                    result["result"] = data
                statuses[identifier] = result
                return {**result, "state": "queued"}

        self_outer = self
        with TemporaryDirectory() as tmp:
            config_file = Path(tmp) / "config.json"
            config_file.touch(mode=0o600)
            attestation = Path(tmp) / "activation.json"
            attestation.touch(mode=0o600)
            attestation.write_text(json.dumps({
                **environment, "owner_private": True, "owner_approval": "fixture approval",
                "deployment_id": "fixture deployment", "app_image_digest": "fixture image",
                "release_commit": "fixture commit", "activated_at": "2025-02-03T15:00:00Z",
                "automatic_repair_approved": True,
            }))
            proof = json.loads(attestation.read_text())
            config = {**environment, "deployment_attestation": str(attestation)}
            path = state_path(config, config_file)
            with Job(path) as job:
                with self.assertRaises(RepairBlocked):
                    automatic_run(job, config, transport=Transport, read_backup=lambda _: "fixture backup")
                self.assertEqual(calls, [])
                proof["verified"] = {
                    "diary_migration": "0024_nutrition_health_refresh", "site_migration": "0002_repair_jobs",
                    "private_health_ok": True, "compatible_worker": True, "scoped_owner_grant": True,
                }
                attestation.write_text(json.dumps(proof))
                def missing_backup(_):
                    raise RepairBlocked("Backup is pending.")
                with self.assertRaises(RepairBlocked):
                    automatic_run(job, config, transport=Transport, read_backup=missing_backup)
                self.assertEqual(calls, [])
                automatic_run(job, config, transport=Transport, read_backup=lambda _: "fixture backup")
                preview = json.loads(path.with_suffix(".plan.json").read_text())
                self.assertEqual(preview["summary"]["expected_nutrient_deltas"], {"iron": 2})
                self.assertEqual(preview["summary"]["expected_hydration_delta_ml"], 0)
                self.assertEqual(preview["summary"]["components_inspected"], 1)
                plan_id = job.plan_id
            with Job(path) as job:
                automatic_run(job, config, transport=Transport, read_backup=self.fail)
                self.assertEqual(job.plan_id, plan_id)
                self.assertEqual(job.get("verification")["rerun_proposals"], 0)
            self.assertEqual(calls.count("enrich_nutrition_entry"), 1)
            self.assertEqual(json.loads(path.with_suffix(".run.json").read_text())["outcome"], "already_verified")
            self.assertEqual(path.with_suffix(".plan.json").stat().st_mode & 0o777, 0o600)


class VerificationTests(unittest.TestCase):
    def test_repair_adds_a_newly_identified_caffeine_source_once(self):
        before = day()
        before["items"][0]["unresolved_caffeine"] = False
        before["coverage"] = {"caffeine": {"other_sourced_contribution": 0, "applicable": 0,
                                           "unresolved": 0, "contributors": 0}}
        source = candidate(nutrients={"energy": 24, "protein": 2, "sodium": 0, "caffeine": 8})
        payload = plan_repairs(before, lambda *_: [source]).records[0]
        after = deepcopy(before)
        row = after["items"][0]
        row.update(revision=2, field_evidence_version="1", caffeine_mg=4, contains_caffeine=True,
                   field_evidence=payload["changes"][0]["field_evidence"])
        row["basis_nutrients"]["caffeine"] = 8
        row["nutrients"]["caffeine"] = after["totals"]["totals"]["caffeine"] = 4
        after["coverage"]["caffeine"].update(contributors=1, applicable=1, other_sourced_contribution=4)
        verify_day(before, after, [payload])
        after["coverage"]["caffeine"]["unresolved"] = 1
        with self.assertRaises(VerificationError):
            verify_day(before, after, [payload])

    def test_interrupted_apply_reuses_saved_payload_and_real_replan_is_empty(self):
        original = day()
        proposal = plan_repairs(original, lambda *_: [candidate()])
        identity = {"owner_id": "synthetic"}
        current = original
        attempts = []
        source_reads = []
        accepted = None

        class Reader:
            def day(self, value):
                self_outer.assertEqual(value, DATE)
                return deepcopy(current)

            def search(self, name, source):
                source_reads.append((name, source))
                return [candidate()]

        self_outer = self

        def call(name, args):
            nonlocal current, accepted
            if name == "enrich_nutrition_entry":
                attempts.append(args["request_id"])
                self.assertEqual(job.writes()[0]["state"], "issued")
                self.assertEqual(job.writes()[0]["payload"], args)
                accepted = args
                current = applied(args)
                raise RepairBlocked("lost acknowledgement")
            self.assertEqual(name, "get_nutrition_status")
            self.assertEqual(args["request_id"], accepted["request_id"])
            return {
                "state": "read_back_verified", "operation": "enrich_nutrition_entry",
                "request_id": accepted["request_id"], "record_id": RECORD, "revision": 2,
            }

        with TemporaryDirectory() as tmp:
            state = Path(tmp) / "job.sqlite"
            with Job(state) as job:
                job.prepare(identity, original, proposal)
                with self.assertRaisesRegex(RepairBlocked, "lost acknowledgement"):
                    apply(job, identity, [], call, "verified backup", reader=Reader(), pause=lambda _: None)
            with Job(state) as job:
                apply(job, identity, [], call, "verified backup", reader=Reader(), pause=lambda _: None)
                summary, detail = report(job)
                self.assertEqual(detail["owner_mcp_rollback_drafts"], report(job)[1]["owner_mcp_rollback_drafts"])
                self.assertEqual(summary["rerun_proposals"], 0)
                self.assertEqual(summary["verified_receipts"], 1)
                self.assertTrue(summary["day_verified"])
            self.assertEqual(len(attempts), 1)
            self.assertGreaterEqual(len(source_reads), 3)

    def test_preserves_daily_baseline_and_rejects_changed_macro_or_supplement(self):
        original = day()
        payload = plan_repairs(original, lambda *_: [candidate()]).records[0]
        final = applied(payload)
        verify_day(original, final, [payload])
        for path in ("macros", "supplements", "ids", "water"):
            changed = deepcopy(final)
            if path == "macros":
                changed["totals"]["totals"]["energy"] += 1
            elif path == "supplements":
                changed["supplement_reconciliation"]["counted_intakes"] += 1
            elif path == "ids":
                changed["items"][0]["entry_id"] = FOOD
            else:
                changed["water_ml"] += 1
            with self.subTest(path=path), self.assertRaises(VerificationError):
                verify_day(original, changed, [payload])

    def test_issued_payload_is_durable_and_is_never_given_a_second_uuid(self):
        original = day()
        result = plan_repairs(original, lambda *_: [candidate()])
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "job.sqlite"
            with Job(path) as job:
                plan_id = job.prepare({"owner_id": "synthetic"}, original, result)
                payload = job.writes()[0]["payload"]
                job.mark_issued(payload["request_id"])
            with Job(path) as job:
                self.assertEqual(job.plan_id, plan_id)
                stored = job.writes()[0]
                self.assertEqual(stored["payload"], payload)
                self.assertEqual(stored["state"], "issued")
                job.receipt(payload["request_id"], {"state": "read_back_verified"})
            with Job(path) as job:
                self.assertEqual(job.writes()[0]["state"], "read_back_verified")
                with self.assertRaises(RepairBlocked):
                    job.prepare({"owner_id": "different"}, original, result)


if __name__ == "__main__":
    unittest.main()
