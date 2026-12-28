import json
import os
from pathlib import Path
import subprocess
import shutil
import sqlite3
import tempfile
import unittest

CLI = Path(os.environ.get("CRONICLE_LEDGER", Path(__file__).resolve().parents[1] / "ledger.py"))


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.env = self.fresh_store()
        self.directory = Path(self.env["CRONICLE_DATA"])

    def fresh_store(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        location = Path(directory.name)
        (location / "tasks").mkdir()
        (location / "taskrc").write_text(f"data.location={location / 'tasks'}\n")
        (location / "timewarrior").mkdir()
        return dict(os.environ, CRONICLE_DATA=directory.name, CRONICLE_FEATURE_INDEPENDENT_WORK="on",
                    TIMEWARRIORDB=str(location / "timewarrior"), TASKRC=str(location / "taskrc"),
                    TASKDATA=str(location / "tasks"))

    def run_cli(self, *args, env=None, input=None):
        return subprocess.check_output(["python3", str(CLI), *args], env=env or self.env, text=True, input=input)

    def put(self, command, **data):
        return json.loads(self.run_cli(command, json.dumps(data)))

    def test_readiness_waiver_and_transition_leave_stock_intact(self):
        plan = {
            "action": "plan", "id": "hosting", "intention": "Welcome guests",
            "conditions": [
                {"id": "vacuum", "title": "Vacuum floor", "level": "blocking"},
                {"id": "mop", "title": "Mop floor", "level": "essential"},
                {"id": "polish", "title": "Polish fixtures", "level": "optional"},
            ],
        }
        vacuum_task = self.put("task-upsert", title="Vacuum floor")["uuid"]
        mop_task = self.put("task-upsert", title="Mop floor")["uuid"]
        stock = self.put("stock", id="mop-pads", event_id="count-1", action="observe",
                         resource_type="physical", unit="pads", quantity=4)
        self.assertEqual(self.put("readiness", **plan)["phase"], "preparing")
        with self.assertRaises(subprocess.CalledProcessError):
            self.put("readiness", action="begin", id="hosting")
        with self.assertRaises(subprocess.CalledProcessError):
            self.put("readiness", action="assess", id="hosting", condition="mop", state="waived")
        self.put("task-upsert", id=vacuum_task, status="completed")
        self.put("readiness", action="assess", id="hosting", condition="vacuum", state="satisfied")
        waiver = dict(action="assess", id="hosting", condition="mop", state="waived",
                      evidence="Floor is clean after vacuuming")
        ready = self.put("readiness", **waiver)
        self.assertEqual(ready["phase"], "ready")
        self.assertEqual(ready["remaining_required"], [])
        self.assertEqual(ready["conditions"][1]["state"], "waived")
        self.assertEqual(ready["conditions"][2]["state"], "pending")
        self.assertEqual(self.put("readiness", **waiver), ready)
        begun = self.put("readiness", action="begin", id="hosting")
        self.assertEqual(begun["phase"], "participating")
        self.assertEqual(self.put("readiness", action="begin", id="hosting"), begun)
        self.assertEqual(self.put("readiness", **plan), begun)
        self.assertEqual(json.loads(self.run_cli("report", "readiness")), [begun])
        self.assertEqual(json.loads(self.run_cli("report", "stock")), [stock])
        tasks = {task["uuid"]: task["status"] for task in json.loads(self.run_cli("report", "all"))}
        self.assertEqual(tasks[vacuum_task], "completed")
        self.assertEqual(tasks[mop_task], "pending")

    def test_stock_replays_and_absolute_observations(self):
        self.put("stock", id="cleaner", event_id="first-count", action="observe",
                 resource_type="physical", unit="litres", quantity="1.25")
        self.put("stock", id="cleaner", event_id="planned", action="plan", quantity="0.25")
        consumed = dict(id="cleaner", event_id="cleaning-1", action="consume", quantity="0.25")
        self.assertEqual(self.put("stock", **consumed)["quantity"], "1")
        self.assertEqual(self.put("stock", **(consumed | {"quantity": "0.250"}))["quantity"], "1")
        with self.assertRaises(subprocess.CalledProcessError):
            self.put("stock", **(consumed | {"quantity": "0.5"}))
        self.assertEqual(self.put("stock", id="cleaner", event_id="next-count",
                                 action="observe", quantity=1)["quantity"], "1")
        with self.assertRaises(subprocess.CalledProcessError):
            self.put("stock", **(consumed | {"event_id": "overdraw", "quantity": "2"}))
        events = json.loads(self.run_cli("report", "stock-events"))
        self.assertEqual(sum(event["action"] == "consume" for event in events), 1)
        self.assertEqual(len(events), 4)

    def test_digital_stock_uses_reported_balance_with_unknown_reset(self):
        resource = self.put("stock", id="api-resets", event_id="reported-balance", action="observe",
                            resource_type="digital", unit="resets", quantity=1)
        self.assertEqual(resource["confidence"], "reported")
        self.assertIsNone(resource["replenishes_at"])
        self.assertEqual(resource["quantity"], "1")
        self.assertEqual(json.loads(self.run_cli("report", "stock")), [resource])

    def test_routines_keep_opportunities_and_recurring_work_out_of_the_task_queue(self):
        self.put("routine", action="define", id="top-up", title="Top up devices",
                 cadence="opportunistic")
        self.put("routine", action="define", id="open-workday", title="Open workday",
                 cadence="recurring", starts_on="2026-11-30", interval_days=1)
        top_up = dict(action="record", id="top-up", event_id="charger-1", kind="completed",
                      occurred_at="2026-11-30T09:00:00-05:00")
        self.assertEqual(self.put("routine", **top_up), self.put("routine", **top_up))
        self.put("routine", action="record", id="open-workday", event_id="today", kind="completed",
                 occurred_at="2026-11-30T15:00:00Z")
        today = json.loads(self.run_cli("report", "routines", "--day", "2026-11-30"))
        tomorrow = json.loads(self.run_cli("report", "routines", "--day", "2026-12-01"))
        self.assertEqual([(r["id"], r["state"]) for r in today],
                         [("open-workday", "current"), ("top-up", "on-demand")])
        self.assertEqual(tomorrow[0]["state"], "due")
        self.assertEqual(json.loads(self.run_cli("report", "reminders")), [])
        self.assertEqual(json.loads(self.run_cli("report", "all")), [])

    def test_event_driven_routine_reopens_on_change_with_calendar_fallback(self):
        self.put("routine", action="define", id="cv", title="Refresh CV", cadence="event-driven",
                 starts_on="2026-01-31", interval_months=6)
        def record(event_id, kind, when):
            return self.put("routine", action="record", id="cv", event_id=event_id, kind=kind,
                            occurred_at=when)

        record("refresh", "completed", "2026-08-31T12:00:00Z")
        record("old-change", "triggered", "2026-08-31T09:00:00Z")
        current = json.loads(self.run_cli("report", "routines", "--day", "2026-09-01"))[0]
        self.assertEqual((current["state"], current["next_review"]), ("current", "2027-02-28"))
        record("new-change", "triggered", "2026-11-30T09:00:00Z")
        due = json.loads(self.run_cli("report", "routines", "--day", "2026-11-30"))[0]
        self.assertEqual((due["state"], due["change_pending"]), ("due", True))
        with self.assertRaises(subprocess.CalledProcessError):
            record("new-change", "completed", "2026-11-30T09:00:00Z")

    def test_environment_comparison_preserves_readings_and_handoff_replays(self):
        baseline = dict(id="wall-a", experiment="workroom-warmup", phase="baseline", metric="temperature",
                        value="17.2", unit="C", source="wall display", location="door",
                        observed_at="2026-11-30T08:00:00-05:00", provenance="observed")
        first = self.put("environment", **baseline)
        self.assertEqual(self.put("environment", **baseline), first)
        second = self.put("environment", **(baseline | {
            "id": "shelf-a", "value": "19.1", "source": "portable sensor", "location": "shelf",
            "provenance": "reported",
        }))
        change = self.put("environment", id="fan", experiment="workroom-warmup", phase="intervention",
                          source="operator", location="ceiling", observed_at="2026-11-30T13:15:00Z",
                          provenance="reported", settings="Fan set to low")
        third = self.put("environment", **(baseline | {
            "id": "wall-b", "phase": "follow-up", "value": "18.5",
            "observed_at": "2026-11-30T14:00:00Z", "settings": "Fan set to low",
        }))
        with self.assertRaises(subprocess.CalledProcessError):
            self.put("environment", **(baseline | {"value": "21"}))
        with self.assertRaises(subprocess.CalledProcessError):
            self.put("environment", **(baseline | {"id": "invalid", "value": "101",
                                                   "metric": "humidity", "unit": "%"}))
        self.put("routine", action="define", id="air-check", title="Check room air", cadence="opportunistic")
        self.put("routine", action="record", id="air-check", event_id="check-1", kind="completed",
                 occurred_at=baseline["observed_at"])
        report = ["report", "environment", "--experiment", "workroom-warmup"]
        self.assertEqual(json.loads(self.run_cli(*report)), [second, first, change, third])
        handoff = self.run_cli("export")
        fresh = self.fresh_store()
        receipt = json.loads(self.run_cli("import", "-", env=fresh, input=handoff))
        self.assertTrue(receipt["verified"])
        self.assertEqual(receipt["unsupported"], [])
        self.assertEqual(receipt["inserted"], {"environment": 4, "routine": 1, "routine-event": 1})
        self.assertEqual(json.loads(self.run_cli(*report, env=fresh)), [second, first, change, third])
        self.assertEqual(self.run_cli("report", "routines", env=fresh), self.run_cli("report", "routines"))
        replay = json.loads(self.run_cli("import", "-", env=fresh, input=handoff))
        self.assertEqual(replay["inserted"], {})
        self.assertEqual(replay["unchanged"], receipt["inserted"])
        other = self.fresh_store()
        local = json.loads(self.run_cli("environment", json.dumps(baseline), env=other))
        merged = json.loads(self.run_cli("import", "-", env=other, input=handoff))
        self.assertEqual(merged["conflicts"], [])
        self.assertEqual(merged["unchanged"], {"environment": 1})
        self.assertIn(local, json.loads(self.run_cli(*report, env=other)))

    def test_import_checks_routine_events_against_effective_definitions(self):
        self.put("routine", action="define", id="cv", title="Refresh CV", cadence="event-driven",
                 starts_on="2026-01-31", interval_months=6)
        self.put("routine", action="record", id="cv", event_id="change", kind="triggered",
                 occurred_at="2026-11-30T09:00:00Z")
        handoff = self.run_cli("export")
        payload = json.loads(handoff.split(FENCE + "\n")[1].split("\n```")[0])
        definition, change = payload["records"]
        def import_rows(env, rows):
            ids = {row["kind"]: [row["id"]] for row in rows}
            encoded = json.dumps(payload | {"records": rows, "manifest": {
                "ids": ids, "counts": dict.fromkeys(ids, 1),
            }})
            return self.run_cli("import", "-", env=env, input=f"{FENCE}\n{encoded}\n```")

        orphan_store = self.fresh_store()
        with self.assertRaises(subprocess.CalledProcessError):
            import_rows(orphan_store, [change])
        import_rows(orphan_store, [definition])
        self.assertTrue(json.loads(import_rows(orphan_store, [change]))["verified"])
        other = self.fresh_store()
        self.run_cli("routine", json.dumps({"action": "define", "id": "cv", "title": "Refresh",
                                            "cadence": "opportunistic"}), env=other)
        with self.assertRaises(subprocess.CalledProcessError):
            import_rows(other, [change, definition])
        extreme = change | {"data": change["data"] | {
            "kind": "completed", "occurred_at": "9999-12-31T00:00:00+00:00",
        }}
        with self.assertRaises(subprocess.CalledProcessError):
            import_rows(self.fresh_store(), [extreme, definition])
        self.assertTrue(json.loads(import_rows(self.fresh_store(), [change, definition]))["verified"])

    def test_independent_work_progress(self):
        directory = Path(os.environ.get("CRONICLE_FIXTURES", Path(__file__).parent / "fixtures"))
        scenario = json.loads((directory / "independent-work.json").read_text())
        baseline = self.put("work", **scenario)
        self.assertEqual(baseline["completed"], 0)
        self.assertEqual(baseline["reached_amount_minor"], 0)
        self.assertEqual(self.put("work", **scenario), baseline)
        key = scenario["id"]
        first = self.put("work", id=key, completed=40)
        self.assertEqual(first["reached_amount_minor"], 10000)
        self.assertEqual(first, self.put("work", id=key, completed=40))
        errors = [
            {"id": key, "completed": 39},
            {"id": key, "completed": 92},
            {"id": key, "research_answer": "A substantive answer"},
            {"id": key, "total": 5},
        ]
        for data in errors:
            with self.assertRaises(subprocess.CalledProcessError):
                self.put("work", **data)
        self.assertEqual(json.loads(self.run_cli("report", "work")), [first])
        correction = self.put("work", id=key, completed=39, correction=True)
        self.assertEqual(correction["reached_amount_minor"], 0)
        final = self.put("work", id=key, completed=91)
        self.assertEqual(final["reached_amount_minor"], 20000)
        self.assertEqual(final["remaining"], 0)
        daily = json.loads(self.run_cli("report", "daily", "--day", "2020-01-02"))
        self.assertEqual(daily["independent_work"], [final])

    def test_feature_flag_is_fail_closed_and_keeps_existing_data(self):
        directory = Path(os.environ.get("CRONICLE_FIXTURES", Path(__file__).parent / "fixtures"))
        scenario = json.loads((directory / "independent-work.json").read_text())
        del self.env["CRONICLE_FEATURE_INDEPENDENT_WORK"]
        with self.assertRaises(subprocess.CalledProcessError):
            self.put("work", **scenario)
        self.assertFalse(json.loads(self.run_cli("status"))["feature_flags"]["independent_work"]["enabled"])
        self.env["CRONICLE_FEATURE_INDEPENDENT_WORK"] = "on"
        baseline = self.put("work", **scenario)
        self.env["CRONICLE_FEATURE_INDEPENDENT_WORK"] = "typo"
        with self.assertRaises(subprocess.CalledProcessError):
            self.put("work", id=scenario["id"], completed=40)
        self.assertEqual(json.loads(self.run_cli("report", "work")), [baseline])

    def test_morning_report_protects_the_active_task_and_shows_blockers(self):
        priority = self.put("task-upsert", title="Prepare breakfast", priority="H")
        blocked = self.put("task-upsert", title="Serve breakfast", depends=[priority["uuid"]])
        future = self.put("task-upsert", title="Call plumber next week", wait="2099-01-01")
        subprocess.run(["task", priority["uuid"], "start"], env=self.env, check=True, capture_output=True)
        before = json.loads(self.run_cli("report", "daily"))
        self.assertEqual([t["uuid"] for t in before["current_activity"]["tasks"]], [priority["uuid"]])
        self.assertEqual([t["uuid"] for t in before["tasks"]["blocked"]], [blocked["uuid"]])
        self.assertEqual([t["uuid"] for t in before["tasks"]["deferred"]], [future["uuid"]])
        self.put("task-upsert", id=priority["uuid"], status="completed")
        after = json.loads(self.run_cli("report", "daily"))
        self.assertEqual([t["uuid"] for t in after["tasks"]["ready"]], [blocked["uuid"]])
        self.assertEqual([t["uuid"] for t in after["tasks"]["completed"]], [priority["uuid"]])

    def test_status_probes_dependencies_and_identifies_storage(self):
        state = json.loads(self.run_cli("status"))
        self.assertEqual(state["execution_tier"], "executable")
        self.assertEqual(state["state"]["coordination"]["location"],
                         str(self.directory / ".cronicle.sqlite3"))
        self.assertTrue(state["components"]["taskwarrior"]["available"])
        self.assertTrue(state["components"]["timewarrior"]["available"])
        self.assertEqual(state["host_capabilities"]["speech"], "not_probed")

    def test_daily_clips_intervals_and_keeps_estimates_separate(self):
        config = self.directory / "time"
        config.mkdir()
        self.env["TIMEWARRIORDB"] = str(config)
        subprocess.run(["timew", "track", "2020-01-01T23:30:00Z", "to",
                        "2020-01-02T00:30:00Z", "Synthetic"], env=self.env,
                       check=True, capture_output=True)
        self.put("activity", id="a", title="Dishwasher", kind="elapsed", state="ended",
                 start="2020-01-02T00:00:00+00:00", end="2020-01-02T01:00:00+00:00",
                 start_source="estimated", end_source="reported")
        self.put("activity", id="b", title="Unknown waiting", kind="waiting")
        daily = json.loads(self.run_cli("report", "daily", "--day", "2020-01-02"))
        self.assertEqual(daily["schema_version"], 1)
        self.assertEqual(daily["personal_time"]["closed_seconds"], 1800)
        self.assertEqual(daily["personal_time"]["intervals"][0]["start_source"], "unclassified")
        self.assertEqual(daily["passive_activities"][0]["start_source"], "estimated")
        self.assertEqual(daily["passive_activities"][1]["start_source"], "unknown")
        self.assertIsNone(daily["untracked_intervals"])
        self.assertEqual(daily["window"]["timezone"], "UTC")
        text = self.run_cli("report", "daily", "--day", "2020-01-02", "--format", "text")
        self.assertIn("Closed recorded time: 0:30:00", text)
        self.assertIn("Separate activity records: 2", text)
        self.assertIn("Untracked time: unknown", text)

    def test_observation_lifecycle_and_handoff(self):
        first = self.put("observe", category="bug", source="user", title="Repeated speech", description="An acknowledgment repeated")
        second = self.put("observe", category="bug", source="user", title=" repeated speech ")
        other = self.put("observe", category="bug", source="assistant", title="Repeated speech")
        self.assertEqual(first["id"], second["id"])
        self.assertNotEqual(first["id"], other["id"])
        self.assertEqual(second["frequency"], 2)
        self.assertEqual(second["description"], first["description"])
        handoff = self.run_cli("handoff", "--format", "markdown")
        self.assertIn("Repeated speech", handoff)
        for setting in ("Model: 6.2 Sol", "Intelligence: High", "Speed: Standard"):
            self.assertIn(setting, handoff)
        self.assertIn("/docs/product-research", handoff)
        self.assertNotIn("Publish", self.run_cli("handoff"))
        self.assertIn("Publish", self.run_cli("handoff", "--release", "v1.1.0"))
        self.put("observation", id=first["id"], status="resolved", resolved_version="v1.0.0")
        self.assertEqual(len(json.loads(self.run_cli("report", "improvements", "--release", "v1.0.0"))), 1)

    def test_parallel_activity_unknown_times(self):
        a = self.put("activity", id="a", title="Cook", kind="waiting")
        self.put("activity", id="b", title="Cleanup", kind="delegated")
        self.assertIsNone(a["start"])
        self.assertIsNone(a["duration_seconds"])
        self.put("activity", id="a", state="ended")
        self.assertEqual(len(json.loads(self.run_cli("report", "activity"))["parallel"]), 1)

    def test_thanksgiving_coordination(self):
        probes = self.put("task-upsert", title="Retrieve probes", project="Dinner")
        self.assertEqual(probes["uuid"], self.put(
            "task-upsert", title="retrieve probes", project="Dinner")["uuid"])
        gateway = self.put("task-upsert", title="Set up gateway", project="Dinner",
                           due="2026-11-25", depends=[probes["uuid"]])
        delegated = self.put("task-upsert", title="Monitor oven", project="Dinner")
        self.put("task-meta", id=probes["uuid"], ownership="personal")
        self.put("task-meta", id=gateway["uuid"], ownership="personal", condition="Host requests it")
        self.put("task-meta", id=delegated["uuid"], ownership="other", owner="Guest", delegation="accepted")

        def titles(report):
            return {r["description"] for r in json.loads(self.run_cli("report", report))}

        self.assertIn("Retrieve probes", titles("personal"))
        self.assertNotIn("Set up gateway", titles("personal"))
        self.assertNotIn("Set up gateway", titles("overdue"))
        self.assertIn("Monitor oven", titles("delegated"))
        self.assertNotIn("Monitor oven", titles("personal"))
        self.assertIn("Monitor oven", titles("team"))
        self.put("task-meta", id=delegated["uuid"], ownership="unassigned", owner="", delegation="none")
        self.assertIn("Monitor oven", titles("unassigned"))
        self.put("task-upsert", id=probes["uuid"], title="Retrieve both probes", status="completed")
        self.assertIn("Retrieve both probes", titles("completed"))
        self.assertEqual(probes["uuid"], self.put("task-upsert", title="Retrieve both probes",
                         project="Dinner", status="completed")["uuid"])
        self.assertNotIn("Set up gateway", titles("personal"))
        self.put("task-meta", id=gateway["uuid"], condition_state="satisfied")
        self.assertIn("Set up gateway", titles("personal"))
        self.put("task-meta", id=gateway["uuid"], condition="Another explicit request")
        self.assertNotIn("Set up gateway", titles("personal"))
        self.put("task-meta", id=gateway["uuid"], condition_state="declined")
        self.assertNotIn("Set up gateway", titles("personal"))
        self.assertIn("Set up gateway", titles("conditional"))
        self.assertIn("Set up gateway", titles("deferred"))

    def test_fresh_session_reads_closed_conditional_task_and_pending_delivery(self):
        create = dict(create_id="8b657621-9639-41ea-81a2-6a4b40ad4171", title="Pack sample")
        key = self.put("task-upsert", **create)["uuid"]
        self.put("task-meta", id=key, condition="If the sample arrives")
        self.put("task-upsert", title="Label tray")
        request = dict(task=key, at="2099-06-01T12:00:00Z", message="Check sample")
        pending = self.put("reminder", **request, status="pending")
        self.assertNotIn("receipt", pending)
        self.put("task-upsert", id=key, status="completed")
        self.put("task-upsert", id=key, status="completed")
        self.assertEqual(self.put("task-upsert", **create)["status"], "completed")
        fresh = self.fresh_store()
        handoff = self.run_cli("export")
        for _ in range(2):
            self.assertTrue(json.loads(self.run_cli("import", "-", env=fresh, input=handoff))["verified"])
        daily = json.loads(self.run_cli("report", "daily", env=fresh))["tasks"]
        self.assertEqual([r["description"] for r in daily["ready"]], ["Label tray"])
        self.assertEqual([r["uuid"] for r in daily["completed"]], [key])
        self.assertEqual(json.loads(self.run_cli("report", "conditional", env=fresh)), [])
        self.assertEqual(json.loads(self.run_cli("report", "reminders", env=fresh)), [pending])
        self.assertEqual(json.loads(self.run_cli("report", "reminders", "--active", env=fresh)), [])

        # Synthetic provider lookup. The CLI stores the result; it never sends a notification.
        provider = {"fixture-004": dict(id="fixture-004", status="scheduled", at=request["at"], message="Check sample")}
        provider_id, looked_up = next(iter(provider.items()))
        for mismatch in ({"id": "other"}, {"status": "cancelled"}, {"at": "2099-06-02T12:00:00Z"},
                         {"message": "Check tray"}):
            with self.assertRaises(subprocess.CalledProcessError):
                self.put("reminder", **request, receipt=provider_id, provider="fixture",
                         provider_readback=looked_up | mismatch)
        self.assertEqual(json.loads(self.run_cli("report", "reminders")), [pending])
        scheduled = self.put("reminder", **request, receipt=provider_id, provider="fixture",
                             provider_readback=looked_up)
        self.assertEqual(scheduled["id"], pending["id"])
        self.assertEqual(self.put("reminder", **request, status="pending"), scheduled)
        self.assertEqual(json.loads(self.run_cli("report", "reminders", "--active")), [scheduled])

    def test_failed_destination_readback_has_no_success_receipt(self):
        self.run_cli("report", "measurements")
        with sqlite3.connect(self.directory / ".cronicle.sqlite3") as db:
            db.execute("""CREATE TRIGGER lost_write BEFORE INSERT ON records
                          BEGIN SELECT RAISE(IGNORE); END""")
        request = dict(id="lost", object="sample-box", dimension="length", source="fixture",
                       revision=1, precision="exact", value="8", unit="cm")
        call = subprocess.run(["python3", str(CLI), "measurement", json.dumps(request)],
                              env=self.env, capture_output=True, text=True)
        self.assertNotEqual(call.returncode, 0)
        self.assertEqual(call.stdout, "")
        self.assertIn("SQLite read-back mismatch", call.stderr)
        self.assertEqual(json.loads(self.run_cli("report", "measurements")), [])

    def test_measurement_correction_handoff_and_claim_evidence(self):
        width = dict(id="sample-width", object="sample-box", dimension="width", revision=1,
                     source="measurement-sources.md#ruler-entry-1", precision="approximate", value="18", unit="cm")
        self.put("measurement", **width)
        stale = self.run_cli("export")
        corrected = width | dict(value="19.5", revision=2, source="measurement-sources.md#ruler-correction")
        self.assertEqual(self.put("measurement", **corrected), corrected)
        self.assertEqual(self.put("measurement", **corrected), corrected)
        for dimension, precision in [("height", "unavailable"), ("depth", "never_measured")]:
            self.put("measurement", id="sample-" + dimension, object="sample-box", dimension=dimension,
                     revision=1, precision=precision, source="measurement-sources.md#inspection-history")
        other = width | dict(id="tray-width", object="sample-tray", precision="exact",
                             value="24", source="measurement-sources.md#tray-specification")
        self.put("measurement", **other)
        with self.assertRaises(subprocess.CalledProcessError):
            self.put("measurement", **(corrected | dict(value="99")))  # conflicting write
        with self.assertRaises(subprocess.CalledProcessError):
            self.put("measurement", **width)  # delayed retry
        fresh = self.fresh_store()
        receipt = json.loads(self.run_cli("import", "-", input=self.run_cli("export"), env=fresh))
        self.assertTrue(receipt["verified"])
        conflict = json.loads(self.run_cli("import", "-", input=stale, env=fresh))
        self.assertFalse(conflict["verified"])
        self.assertIn(dict(kind="measurement", id=width["id"]), conflict["mismatches"])
        by_id = {r["id"]: r for r in json.loads(self.run_cli("report", "measurements", env=fresh))}
        self.assertEqual(by_id["sample-width"], corrected)
        self.assertEqual(by_id["tray-width"], other)
        self.assertEqual(by_id["sample-height"]["precision"], "unavailable")
        self.assertEqual(by_id["sample-depth"]["precision"], "never_measured")
        for key in ("sample-height", "sample-depth"):
            self.assertNotIn("value", by_id[key])
            self.assertNotIn("unit", by_id[key])

    def test_reminders_are_receipts_with_stable_identity(self):
        task = self.put("task-upsert", title="Check equipment")["uuid"]
        args = dict(task=task, at="2026-11-27T12:00:00+00:00", message="Check", receipt="host-123")
        a = self.put("reminder", **args)
        self.assertEqual(a, self.put("reminder", **args))
        self.put("task-upsert", id=task, status="completed")
        self.assertEqual([a], json.loads(self.run_cli("report", "reminders", "--reconcile")))
        self.put("reminder", id=a["id"], status="cancelled")
        self.assertEqual(json.loads(self.run_cli("report", "reminders", "--task", task, "--active")), [])


    def test_commitment_survives_overnight_with_every_field(self):
        gig = self.put("task-upsert", title="Synthetic paid session", due="2099-01-02")
        self.put("task-meta", id=gig["uuid"], commitment={
            "state": "tentative", "counterparty": "Example Client", "scope": "Two-hour synthetic review",
            "compensation": {"amount_minor": 15000, "currency": "USD"},
            "estimated_minutes": [120, 150], "restrictions": ["No substantive assistance"]})
        self.put("task-meta", id=gig["uuid"], commitment={"state": "accepted"})
        # A fresh process on another day, with no conversation context.
        daily = json.loads(self.run_cli("report", "daily", "--day", "2099-01-01"))
        [row] = daily["commitments"]
        commitment = row["coordination"]["commitment"]
        self.assertEqual(commitment["state"], "accepted")
        self.assertEqual(commitment["counterparty"], "Example Client")
        self.assertEqual(commitment["scope"], "Two-hour synthetic review")
        self.assertEqual(commitment["compensation"], {"amount_minor": 15000, "currency": "USD"})
        self.assertEqual(commitment["estimated_minutes"], [120, 150])
        self.assertEqual(commitment["restrictions"], ["No substantive assistance"])
        self.assertEqual(row["timing"], "upcoming")
        self.assertEqual(json.loads(self.run_cli("report", "daily", "--day", "2099-01-02"))["commitments"][0]["timing"],
                         "due_today")
        text = self.run_cli("report", "daily", "--day", "2099-01-01", "--format", "text")
        self.assertTrue(text.splitlines()[1].startswith("Commitments: Synthetic paid session · Example Client"))
        self.assertIn("No substantive assistance", text.splitlines()[1])

    def test_commitment_without_due_and_lifecycle(self):
        gig = self.put("task-upsert", title="Unscheduled synthetic gig")
        self.put("task-meta", id=gig["uuid"], commitment={"state": "tentative"})
        self.assertEqual(json.loads(self.run_cli("report", "commitments"))[0]["timing"], "unscheduled")
        with self.assertRaises(subprocess.CalledProcessError):
            self.put("task-meta", id=gig["uuid"], commitment={"state": "fulfilled"})
        self.put("task-upsert", id=gig["uuid"], status="completed")
        self.assertEqual(json.loads(self.run_cli("report", "commitments")), [])
        self.assertEqual(self.put("task-meta", id=gig["uuid"], commitment={"state": "fulfilled"})
                         ["commitment"]["state"], "fulfilled")

    def test_commitment_rejects_invalid_context(self):
        gig = self.put("task-upsert", title="Validated synthetic gig")
        for bad in ({"state": "maybe"}, {"compensation": {"amount_minor": 5, "currency": "usd"}},
                    {"estimated_minutes": [90, 30]}, {"restrictions": [""]}, {"rate": 1}):
            with self.subTest(bad=bad), self.assertRaises(subprocess.CalledProcessError):
                self.put("task-meta", id=gig["uuid"], commitment=bad)
        self.assertNotIn("commitment", self.put("task-meta", id=gig["uuid"], owner="me"))

    def handoff_state(self):
        gig = self.put("task-upsert", title="Synthetic paid session", due="2099-01-02")
        self.put("task-meta", id=gig["uuid"], commitment={"state": "accepted", "counterparty": "Example Client",
                                                          "restrictions": ["No substantive assistance"]})
        self.put("task-upsert", title="Pack synthetic notes", depends=[gig["uuid"]])
        self.put("work", id="review", title="Synthetic review", total=4, expected_minutes=[30, 60],
                 currency="USD", milestones=[{"target": 4, "amount_minor": 1000}])
        self.put("observe", category="bug", source="user", title="Synthetic observation")
        self.put("readiness", action="plan", id="trip", intention="Synthetic trip", conditions=[])
        return gig

    def test_handoff_round_trip_is_lossless_and_idempotent(self):
        gig = self.handoff_state()
        exported = self.run_cli("export", "--host", "test")
        self.assertIn("Synthetic paid session · Example Client", exported.split(FENCE)[0])
        other = self.fresh_store()
        receipt = json.loads(self.run_cli("import", "-", env=other, input=exported))
        self.assertTrue(receipt["verified"])
        self.assertEqual(receipt["conflicts"], [])
        self.assertEqual(receipt["inserted"], {"tasks": 2, "task": 1, "work": 1, "observation": 1, "readiness": 1})
        again = json.loads(self.run_cli("import", "-", env=other, input=exported))
        self.assertEqual(again["inserted"], {})
        self.assertEqual(sum(again["unchanged"].values()), 6)
        self.assertEqual(comparable(exported), comparable(self.run_cli("export", env=other)))
        [row] = json.loads(self.run_cli("report", "commitments", env=other))
        self.assertEqual(row["uuid"], gig["uuid"])

    def test_import_reports_conflict_and_keeps_local(self):
        gig = self.handoff_state()
        exported = self.run_cli("export")
        self.put("task-meta", id=gig["uuid"], commitment={"counterparty": "Changed Client"})
        receipt = json.loads(self.run_cli("import", "-", input=exported))
        self.assertIn({"kind": "task", "id": gig["uuid"], "reason": "differs_from_local"}, receipt["conflicts"])
        self.assertEqual(json.loads(self.run_cli("report", "commitments"))[0]["coordination"]["commitment"]
                         ["counterparty"], "Changed Client")

    def test_import_rejects_bad_payload_without_writing(self):
        good = json.loads(block(self.run_cli("export", env=self.handoff_env())))
        broken = {
            "bad json": "{",
            "missing manifest": {k: v for k, v in good.items() if k != "manifest"},
            "count mismatch": good | {"manifest": good["manifest"] | {"counts": good["manifest"]["counts"] | {"tasks": 9}}},
            "bad uuid": good | {"tasks": [good["tasks"][0] | {"uuid": "not-a-uuid"}] + good["tasks"][1:]},
            "schema version": good | {"schema_version": 2},
        }
        for name, payload in broken.items():
            with self.subTest(name):
                text = f"{FENCE}\n{payload if isinstance(payload, str) else json.dumps(payload)}\n```\n"
                with self.assertRaises(subprocess.CalledProcessError):
                    self.run_cli("import", "-", input=text)
                self.assertEqual(json.loads(self.run_cli("report", "all")), [])
                self.assertEqual(json.loads(self.run_cli("report", "work")), [])

    def handoff_env(self):
        original, self.env = self.env, self.fresh_store()
        self.handoff_state()
        env, self.env = self.env, original
        return env

    def test_fence_inside_string_and_dangling_dependency(self):
        tricky = self.put("task-upsert", title="Synthetic note with ``` fence")
        self.put("task-meta", id=tricky["uuid"], commitment={"scope": "Line one\n```\nline two"})
        payload = json.loads(block(self.run_cli("export")))
        missing = "00000000-0000-4000-8000-000000000000"
        payload["tasks"][0]["depends"] = [missing]
        other = self.fresh_store()
        receipt = json.loads(self.run_cli("import", "-", env=other, input=f"{FENCE}\n{json.dumps(payload)}\n```\n"))
        self.assertIn({"kind": "tasks", "id": tricky["uuid"], "reason": "dangling_dependency"}, receipt["unsupported"])
        [row] = json.loads(self.run_cli("report", "commitments", env=other))
        self.assertEqual(row["coordination"]["commitment"]["scope"], "Line one\n```\nline two")

    def test_chat_fixture_imports(self):
        fixture = Path(os.environ.get("CRONICLE_FIXTURES", Path(__file__).resolve().parent / "fixtures"))
        receipt = json.loads(self.run_cli("import", str(fixture / "handoff-chat.md")))
        self.assertTrue(receipt["verified"])
        self.assertEqual(receipt["inserted"], {"tasks": 2, "task": 1})
        [row] = json.loads(self.run_cli("report", "commitments"))
        self.assertEqual(row["coordination"]["commitment"]["compensation"]["amount_minor"], 15000)
        self.assertEqual(json.loads(self.run_cli("report", "all"))[1]["depends"], [row["uuid"]])

    @unittest.skipUnless(os.environ.get("CRONICLE_ACCEPTANCE"), "Acceptance scenarios not mounted.")
    def test_every_acceptance_scenario_maps_to_a_ledger_test(self):
        features = sorted(Path(os.environ["CRONICLE_ACCEPTANCE"]).glob("*.feature"))
        self.assertTrue(features)
        for feature in features:
            lines = feature.read_text().splitlines()
            for number, line in enumerate(lines):
                if line.strip().startswith("Scenario"):
                    tag = lines[number - 1].strip()
                    with self.subTest(feature=feature.name, scenario=line.strip()):
                        self.assertTrue(tag.startswith("@unittest:"), "Scenario needs a @unittest: tag.")
                        self.assertTrue(hasattr(self, tag.removeprefix("@unittest:")), f"No test {tag}.")

    def test_notes_ledger_with_frontmatter_imports(self):
        fixture = Path(os.environ.get("CRONICLE_FIXTURES", Path(__file__).resolve().parent / "fixtures"))
        receipt = json.loads(self.run_cli("import", str(fixture / "notes-ledger.md")))
        self.assertTrue(receipt["verified"])
        self.assertEqual(receipt["inserted"], {"tasks": 2, "task": 1})
        [row] = json.loads(self.run_cli("report", "commitments"))
        self.assertEqual(row["coordination"]["commitment"]["counterparty"], "Example Studio Client")
        notes = [a["description"] for a in json.loads(self.run_cli("report", "all"))[1].get("annotations", [])]
        self.assertIn("Worked 45 minutes (reported, start unknown)", notes)

    def test_withdrawn_commitment_leaves_reports_and_stays_closed(self):
        audit = self.put("task-upsert", title="Synthetic independent audit", due="2099-01-02")
        self.put("task-meta", id=audit["uuid"], commitment={
            "state": "accepted", "counterparty": "Example Auditor", "scope": "Independent audit",
            "compensation": {"amount_minor": 20000, "currency": "USD"}})
        before = self.run_cli("export")
        with self.assertRaises(subprocess.CalledProcessError):
            self.put("task-meta", id=audit["uuid"], commitment={"state": "fulfilled"})
        kept = self.put("task-meta", id=audit["uuid"], commitment={"state": "withdrawn"})["commitment"]
        self.assertEqual(kept["compensation"]["amount_minor"], 20000)
        self.assertEqual(kept["scope"], "Independent audit")
        self.assertEqual(json.loads(self.run_cli("report", "commitments")), [])
        self.assertEqual(json.loads(self.run_cli("report", "daily", "--day", "2099-01-02"))["commitments"], [])
        receipt = json.loads(self.run_cli("import", "-", input=before))
        self.assertIn({"kind": "task", "id": audit["uuid"], "reason": "differs_from_local"}, receipt["conflicts"])
        self.assertEqual(json.loads(self.run_cli("report", "commitments")), [])

    def timew(self, *args, env=None):
        return subprocess.run(["timew", *args], env=env or self.env, check=True, capture_output=True, text=True).stdout

    def test_intervals_round_trip_and_reimport_is_idempotent(self):
        self.timew("track", "2099-01-01T10:00:00Z", "to", "2099-01-01T10:30:00Z", "Synthetic mixing")
        self.timew("track", "2099-01-01T11:00:00Z", "to", "2099-01-01T11:15:00Z", "studio", "Synthetic cabling")
        exported = self.run_cli("export")
        self.assertNotIn("timewarrior_intervals", json.loads(block(exported))["not_included"])
        other = self.fresh_store()
        first = json.loads(self.run_cli("import", "-", env=other, input=exported))
        self.assertEqual(first["inserted"].get("intervals"), 2)
        self.assertTrue(first["verified"])
        again = json.loads(self.run_cli("import", "-", env=other, input=exported))
        self.assertEqual(again["unchanged"].get("intervals"), 2)
        self.assertNotIn("intervals", again["inserted"])
        self.assertEqual(len(json.loads(self.run_cli("report", "time", env=other))), 2)
        self.assertEqual(json.loads(block(exported))["intervals"], json.loads(block(self.run_cli("export", env=other)))["intervals"])

    def test_unknown_and_estimated_intervals_are_never_counted_as_worked(self):
        payload = {"format": "cronicle-handoff", "schema_version": 1, "tasks": [], "records": [],
                   "intervals": [
                       {"id": "chat-1", "date": "2099-01-02", "minutes": 45, "start_source": "unknown",
                        "end_source": "reported", "note": "Synthetic wiring"},
                       {"id": "chat-2", "start": "2099-01-02T09:00:00Z", "end": "2099-01-02T10:00:00Z",
                        "start_source": "estimated", "end_source": "estimated", "note": "Synthetic estimate"}],
                   "manifest": {"counts": {"intervals": 2}, "ids": {"intervals": ["chat-1", "chat-2"]}}}
        text = f"{FENCE}\n{json.dumps(payload)}\n```\n"
        receipt = json.loads(self.run_cli("import", "-", input=text))
        self.assertTrue(receipt["verified"])
        self.assertEqual(receipt["inserted"], {"intervals": 2})
        self.assertEqual(json.loads(self.run_cli("report", "time")), [])
        self.assertEqual(json.loads(self.run_cli("report", "daily", "--day", "2099-01-02"))["personal_time"]["closed_seconds"], 0)
        self.assertEqual(json.loads(self.run_cli("import", "-", input=text))["unchanged"], {"intervals": 2})
        bad = payload | {"intervals": [payload["intervals"][0] | {"start_source": "guessed"}]}
        bad["manifest"] = {"counts": {"intervals": 1}, "ids": {"intervals": ["chat-1"]}}
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_cli("import", "-", env=self.fresh_store(), input=f"{FENCE}\n{json.dumps(bad)}\n```\n")

    def test_chronicle_entries_are_done_work_only(self):
        self.timew("track", "2099-01-03T10:00:00Z", "to", "2099-01-03T10:45:00Z", "studio", "Synthetic soldering")
        gig = self.put("task-upsert", title="Synthetic planned gig", due="2099-01-03")
        self.put("task-meta", id=gig["uuid"], commitment={"state": "accepted"})
        entries = {"id": "unknown-1", "date": "2099-01-03", "start_source": "unknown", "end_source": "reported",
                   "note": "Synthetic shelf install"}
        estimate = {"id": "estimate-1", "date": "2099-01-03", "start": "2099-01-03T12:00:00Z",
                    "end": "2099-01-03T13:00:00Z", "start_source": "estimated", "end_source": "estimated"}
        payload = {"format": "cronicle-handoff", "schema_version": 1, "tasks": [], "records": [],
                   "intervals": [entries, estimate],
                   "manifest": {"counts": {"intervals": 2}, "ids": {"intervals": ["unknown-1", "estimate-1"]}}}
        self.run_cli("import", "-", input=f"{FENCE}\n{json.dumps(payload)}\n```\n")
        first = json.loads(self.run_cli("report", "chronicle", "--day", "2099-01-03"))
        self.assertEqual(first, json.loads(self.run_cli("report", "chronicle", "--day", "2099-01-03")))
        self.assertEqual(len(first), 2)
        timed, untimed = sorted(first, key=lambda entry: entry["all_day"])
        self.assertEqual((timed["all_day"], timed["start"], timed["end"]), (False, "20990103T100000Z", "20990103T104500Z"))
        self.assertEqual(set(timed["title"].removeprefix("✓ ").split(" · ")), {"studio", "Synthetic soldering"})
        self.assertEqual(untimed["title"], "✓ Synthetic shelf install (time unknown)")
        self.assertTrue(untimed["all_day"])
        for entry in first:
            self.assertTrue(entry["title"].startswith("✓"))
            self.assertTrue(entry["description"].endswith(f"cronicle:{entry['id']}"))
            self.assertNotIn("planned gig", entry["title"])
        self.assertEqual(json.loads(self.run_cli("report", "chronicle", "--day", "2099-01-04")), [])

    def vault(self, name):
        fixtures = Path(os.environ.get("CRONICLE_FIXTURES", Path(__file__).resolve().parent / "fixtures"))
        copy = Path(tempfile.mkdtemp(dir=self.directory))
        shutil.copytree(fixtures / name, copy / name)
        return copy / name

    def notes(self, *args):
        result = subprocess.run(["python3", str(CLI), "notes", *args], env=self.env, text=True, capture_output=True)
        return result.returncode, json.loads(result.stdout or "null"), result.stderr

    def test_good_vault_passes_and_computes_readiness(self):
        code, result, _ = self.notes("check", str(self.vault("vault-good")), "--today", "2099-01-05")
        self.assertEqual(code, 0, result["problems"])
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["readiness"]["cronicle/inventory/manifests/portable-recording.md"], "ready")
        self.assertEqual(result["readiness"]["cronicle/mise-en-place/record-at-desk.md"], "partial")
        self.assertEqual(result["where"]["a-iface"], "Outer pocket › Synthetic backpack › Downstairs sofa › Living room › Synthetic house")
        self.assertEqual(result["values"], {"USD": 63000})
        _, later, _ = self.notes("check", str(self.vault("vault-good")), "--today", "2099-03-01")
        self.assertEqual(later["readiness"]["cronicle/inventory/manifests/portable-recording.md"], "stale")

    def test_moved_asset_keeps_one_row_and_manifests_stay_consistent(self):
        vault = self.vault("vault-good")
        assets = vault / "cronicle/inventory/assets.md"
        text = assets.read_text()
        moved = text.replace("| a-iface | Synthetic audio interface | Example One | loc-pack-outer |",
                             "| a-iface | Synthetic audio interface | Example One | loc-desk |")
        assets.write_text(moved)
        code, result, _ = self.notes("check", str(vault), "--today", "2099-01-05")
        self.assertEqual((code, result["problems"]), (0, []))
        self.assertEqual(result["readiness"]["cronicle/inventory/manifests/portable-recording.md"], "blocked")
        self.assertEqual(result["readiness"]["cronicle/mise-en-place/record-at-desk.md"], "ready")
        line = next(l for l in moved.splitlines() if l.startswith("| a-iface |"))
        assets.write_text(moved + line + "\n")
        code, result, _ = self.notes("check", str(vault), "--today", "2099-01-05")
        self.assertEqual(code, 1)
        self.assertIn("duplicate_asset", {p["code"] for p in result["problems"]})

    def test_bad_vault_reports_every_problem_code(self):
        code, result, _ = self.notes("check", str(self.vault("vault-bad")), "--today", "2099-01-05")
        self.assertEqual(code, 1)
        expected = set("missing_id duplicate_id duplicate_asset unknown_reference unknown_location location_cycle "
                       "ledger_invalid stale_checkpoint artifact_without_uri artifact_pending pending_operation "
                       "report_missing_interval bad_row task_outside_ledger bad_value unknown_campaign campaign_without_why".split()) - {"ledger_invalid"}
        self.assertEqual({p["code"] for p in result["problems"]}, expected)
        self.assertTrue(all(p.get("note") for p in result["problems"]))
        self.assertEqual({p["severity"] for p in result["problems"] if p["code"] == "artifact_pending"}, {"info"})
        broken = self.vault("vault-good")
        (broken / "cronicle/ledger.md").write_text(f"{FENCE}\n{{\n```\n")
        code, result, _ = self.notes("check", str(broken), "--today", "2099-01-05")
        self.assertEqual(code, 1)
        self.assertIn("ledger_invalid", {p["code"] for p in result["problems"]})

    def test_basic_memory_front_matter_is_preserved(self):
        meta, body = ledger_module().front_matter(
            "---\ntitle: index\ngenerated:\n  by: Projector\n  at: '2099-01-05T12:00:00Z'\ntags:\n- cronicle\n- studio\n---\n\n# Body\n")
        self.assertEqual(meta, {"title": "index", "generated": {"by": "Projector", "at": "2099-01-05T12:00:00Z"},
                                "tags": ["cronicle", "studio"]})
        self.assertEqual(body.strip(), "# Body")

    def snapshot(self, vault):
        return {path.relative_to(vault).as_posix(): path.read_bytes() for path in sorted(vault.rglob("*")) if path.is_file()}

    def test_migrate_preview_changes_nothing(self):
        vault = self.vault("vault-legacy")
        before = self.snapshot(vault)
        code, plan, _ = self.notes("migrate", str(vault))
        self.assertEqual(code, 0)
        self.assertEqual(self.snapshot(vault), before)
        classes = {row["note"]: row["class"] for row in plan["notes"]}
        self.assertEqual(classes["cronicle/index.md"], "derived")
        self.assertEqual(classes["cronicle/journal/2099-01-01-operational.md"], "checkpoint")
        self.assertEqual(classes["cronicle/policies/storage.md"], "canonical")
        changes = {row["note"]: row["changes"] for row in plan["notes"]}
        self.assertEqual(changes["cronicle/journal/2099-01-01-operational.md"], {"authoritative": "false"})
        self.assertEqual(set(changes["cronicle/policies/storage.md"]), {"cronicle_id"})
        self.assertEqual(changes["cronicle/index.md"], {})
        codes = {row["code"] for row in plan["conflicts"]}
        self.assertTrue({"no_ledger", "reserved_name", "legacy_path", "needs_interpretation",
                         "task_outside_ledger"} <= codes, codes)
        self.assertEqual([row["note"] for row in plan["conflicts"] if row["code"] == "legacy_path"],
                         ["cronicle/manifests/portable-recording.md"])

    def test_migrate_apply_is_idempotent_and_reversible(self):
        vault = self.vault("vault-legacy")
        before = self.snapshot(vault)
        code, applied, _ = self.notes("migrate", str(vault), "--apply")
        self.assertEqual(code, 0)
        rollback = vault / applied["rollback"]
        self.assertTrue(rollback.exists())
        after = self.snapshot(vault)
        meta, _ = ledger_module().front_matter((vault / "cronicle/journal/2099-01-01-operational.md").read_text())
        self.assertEqual(meta["authoritative"], "false")
        self.assertEqual(meta["permalink"], "synthetic/main/notes/cronicle-operational-checkpoint-2099-01-01")
        code, again, _ = self.notes("migrate", str(vault), "--apply")
        self.assertIsNone(again["rollback"])
        self.assertEqual(self.snapshot(vault), after)
        code, _, _ = self.notes("migrate", str(vault), "--rollback", str(rollback))
        self.assertEqual(code, 0)
        restored = self.snapshot(vault)
        restored.pop(rollback.relative_to(vault).as_posix())
        self.assertEqual(restored, before)

    def test_migrate_flags_a_resurrecting_checkpoint(self):
        vault = self.vault("vault-legacy")
        good = self.vault("vault-good")
        shutil.copy(good / "cronicle/ledger.md", vault / "cronicle/ledger.md")
        _, plan, _ = self.notes("migrate", str(vault))
        self.assertIn(("stale_checkpoint", "cronicle/journal/2099-01-01-operational.md"),
                      {(row["code"], row["note"]) for row in plan["conflicts"]})
        self.notes("migrate", str(vault), "--apply")
        _, result, _ = self.notes("check", str(vault), "--today", "2099-01-05")
        self.assertNotIn("stale_checkpoint", {row["code"] for row in result["problems"]})

    @unittest.skipUnless(os.environ.get("CRONICLE_SKILLS"), "Skills not mounted.")
    def test_chat_skill_states_persistence_invariants(self):
        text = (Path(os.environ["CRONICLE_SKILLS"]) / "cronicle-chat/SKILL.md").read_text()
        for phrase in ("without being asked", "After writing, call `bm_read` on the same project and path",
                       "stable ID and every changed field before acknowledging a save", "only after matching destination read-back", "authoritative",
                       "journal/operations.md", "inventory/assets", "inventory/locations", "inventory/manifests",
                       "Cronicle/<Campaign>/<Project>/", "✓", "withdrawn", "## Purpose", "(inferred)",
                       "telos", "style", "write `index` or `log` notes", "Migrate my Cronicle notes",
                       "capabilities", "planned", "unknown", "a mirror, not a verdict", "sensitive: true", "Never store raw readings", "medical advice", "wind-down", "not a cause"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    @unittest.skipUnless(os.environ.get("CRONICLE_SKILLS"), "Skills not mounted.")
    def test_packaged_hydration_instructions(self):
        for name in ("cronicle", "cronicle-chat"):
            with self.subTest(skill=name):
                skill = Path(os.environ["CRONICLE_SKILLS"]) / name / "SKILL.md"
                section = " ".join(skill.read_text().split("### ChatGPT hydration writes")[1].split())
                for phrase in ("check_connection", "synthetic only", "explicitly consumed",
                               "original UUID", "queued", "matching diary receipt", "get_water_log_status", "needs_review", "device verification"):
                    self.assertIn(phrase, section)

    @unittest.skipUnless(os.environ.get("CRONICLE_SKILLS"), "Skills not mounted.")
    def test_packaged_nutrition_intelligence(self):
        for name in ("cronicle", "cronicle-chat"):
            text = (Path(os.environ["CRONICLE_SKILLS"]) / name / "SKILL.md").read_text()
            for term in ("get_nutrition_targets", "get_nutrition_trends", "apply_nutrition_adjustment",
                         "rollback_nutrition_adjustment", "preview_hash", "snapshot.nutrients.caffeine", "field_evidence", "enrich_nutrition_entry",
                         "preview_nutrition_enrichment", "consumption_time", "known subtotal",
                         "unresolved sources", "three eighths", "I might have coffee",
                         "only speak when directly addressed"):
                with self.subTest(skill=name, term=term):
                    self.assertIn(term, text)

    def interval_payload(self, *intervals, tasks=()):
        ids = {"intervals": [row["id"] for row in intervals]}
        if tasks:
            ids["tasks"] = [row["uuid"] for row in tasks]
        payload = {"format": "cronicle-handoff", "schema_version": 1, "tasks": list(tasks), "records": [],
                   "intervals": list(intervals), "manifest": {"counts": {k: len(v) for k, v in ids.items()}, "ids": ids}}
        return f"{FENCE}\n{json.dumps(payload)}\n```\n"

    def test_interval_tags_cannot_be_timewarrior_hints(self):
        self.timew("track", "2099-02-01T10:00:00Z", "to", "2099-02-01T11:00:00Z", "Synthetic local")
        hostile = {"id": "x", "start": "2099-02-01T09:30:00Z", "end": "2099-02-01T12:00:00Z",
                   "start_source": "measured", "end_source": "measured", "tags": [":adjust", "evil"]}
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_cli("import", "-", input=self.interval_payload(hostile))
        self.assertEqual([row["tags"] for row in json.loads(self.run_cli("report", "time"))], [["Synthetic local"]])

    def test_overlapping_interval_is_a_conflict_not_an_abort(self):
        self.timew("track", "2099-02-01T10:00:00Z", "to", "2099-02-01T11:00:00Z", "Synthetic local")
        overlap = {"id": "o", "start": "2099-02-01T10:30:00Z", "end": "2099-02-01T11:30:00Z",
                   "start_source": "measured", "end_source": "measured", "tags": ["Synthetic other"]}
        later = {"id": "l", "start": "2099-02-01T13:00:00Z", "end": "2099-02-01T14:00:00Z",
                 "start_source": "measured", "end_source": "measured", "tags": ["Synthetic later"]}
        twin = later | {"id": "l2"}
        task_row = {"uuid": "7b1e0c3a-3333-4a8e-9c0d-000000000001", "description": "Synthetic imported task", "status": "pending"}
        receipt = json.loads(self.run_cli("import", "-", input=self.interval_payload(overlap, later, twin, tasks=[task_row])))
        self.assertIn({"kind": "intervals", "id": "o", "reason": "overlaps_local_time"}, receipt["conflicts"])
        self.assertEqual(receipt["inserted"], {"tasks": 1, "intervals": 1})
        self.assertFalse(receipt["verified"])
        tags = sorted(row["tags"][0] for row in json.loads(self.run_cli("report", "time")))
        self.assertEqual(tags, ["Synthetic later", "Synthetic local"])

    def test_duplicate_tags_are_idempotent(self):
        row = {"id": "d", "start": "2099-02-02T10:00:00Z", "end": "2099-02-02T10:30:00Z",
               "start_source": "measured", "end_source": "measured", "tags": ["Synthetic", "Synthetic"]}
        text = self.interval_payload(row)
        self.assertTrue(json.loads(self.run_cli("import", "-", input=text))["verified"])
        again = json.loads(self.run_cli("import", "-", input=text))
        self.assertEqual(again["unchanged"], {"intervals": 1})

    def test_withdrawn_task_is_not_offered_as_ready(self):
        audit = self.put("task-upsert", title="Synthetic withdrawn job")
        self.put("task-meta", id=audit["uuid"], commitment={"state": "withdrawn"})
        daily = json.loads(self.run_cli("report", "daily"))
        self.assertNotIn(audit["uuid"], [row["uuid"] for row in daily["tasks"]["ready"]])
        self.assertNotIn(audit["uuid"], [row["uuid"] for row in json.loads(self.run_cli("report", "personal"))])

    def test_notes_check_rejects_a_missing_directory(self):
        code, _, err = self.notes("check", str(self.directory / "no-such-vault"))
        self.assertNotEqual(code, 0)
        self.assertIn("not a directory", err)

    def test_bad_cells_are_reported_not_fatal(self):
        vault = self.vault("vault-good")
        assets = vault / "cronicle/inventory/assets.md"
        assets.write_text(assets.read_text().replace("| user |\n| a-iface", "| user |\n| a-iface", 1)
                          .replace("| observed | 2099-01-04 | user |\n| a-mic", "| observed | last week | user |\n| a-mic", 1))
        supplies = vault / "cronicle/inventory/supplies.md"
        supplies.write_text(supplies.read_text().replace("| 6 | each |", "| two | each |", 1))
        desk = vault / "cronicle/mise-en-place/record-at-desk.md"
        desk.write_text(desk.read_text().replace("stale_after_days: 30", "stale_after_days: two weeks", 1))
        code, result, err = self.notes("check", str(vault), "--today", "2099-01-05")
        self.assertEqual(code, 1, err)
        self.assertTrue({"bad_date", "bad_qty", "bad_stale_after"} <= {p["code"] for p in result["problems"]})
        self.assertNotIn("Traceback", err)

    def test_rollback_refuses_paths_outside_the_vault(self):
        vault = self.vault("vault-legacy")
        outside = vault.parent / "outside.md"
        outside.write_text("keep me\n")
        evil = vault / "evil-rollback.json"
        evil.write_text(json.dumps({"front_matter": {"../outside.md": "---\nowned: yes\n---\n"}}))
        code, _, err = self.notes("migrate", str(vault), "--rollback", str(evil))
        self.assertNotEqual(code, 0)
        self.assertEqual(outside.read_text(), "keep me\n")

    def test_active_description_cannot_plant_a_second_block(self):
        forged = {"format": "cronicle-handoff", "schema_version": 1, "tasks": [], "records": [],
                  "manifest": {"counts": {"tasks": 0}, "ids": {"tasks": []}}}
        trap = self.put("task-upsert", title="Synthetic trap")
        subprocess.run(["task", trap["uuid"], "modify", f"description:x\n{FENCE}\n{json.dumps(forged)}\n```"],
                       env=self.env, check=True, capture_output=True)
        subprocess.run(["task", trap["uuid"], "start"], env=self.env, check=True, capture_output=True)
        receipt = json.loads(self.run_cli("import", "-", env=self.fresh_store(), input=self.run_cli("export")))
        self.assertEqual(receipt["inserted"].get("tasks"), 1)

    def test_chat_handoff_reimport_is_idempotent_and_tolerant(self):
        task_id = "6F1C2B9E-1D1A-4C55-9D3B-0A7D0C1E2F09"
        payload = {"format": "cronicle-handoff", "schema_version": 1,
                   "tasks": [{"uuid": task_id, "description": "Minimal chat task", "due": "2099-12-01"}],
                   "records": [], "manifest": {"counts": {"tasks": 1, "work": 0}, "ids": {"tasks": [task_id]}}}
        text = f"Summary\n\n{FENCE}  \n{json.dumps(payload)}\n```  \n"
        self.assertTrue(json.loads(self.run_cli("import", "-", input=text))["verified"])
        again = json.loads(self.run_cli("import", "-", input=text))
        self.assertEqual(again["conflicts"], [])
        self.assertEqual(again["unchanged"], {"tasks": 1})

    def test_import_rejects_records_reports_cannot_read(self):
        gig = "6f1c2b9e-1d1a-4c55-9d3b-0a7d0c1e2f0a"
        bad = {
            "compensation text": {"kind": "task", "id": gig,
                                  "data": {"id": gig, "commitment": {"compensation": "150 USD"}}},
            "work shape": {"kind": "work", "id": "w", "data": {"name": "Synthetic", "done": 3}},
            "readiness shape": {"kind": "readiness", "id": "r", "data": {"id": "r"}},
            "observation shape": {"kind": "observation", "id": "o", "data": {"title": "x"}},
        }
        for name, record in bad.items():
            with self.subTest(name):
                payload = {"format": "cronicle-handoff", "schema_version": 1,
                           "tasks": [{"uuid": gig, "description": "Synthetic"}], "records": [record],
                           "manifest": {"counts": {"tasks": 1, record["kind"]: 1},
                                        "ids": {"tasks": [gig], record["kind"]: [record["id"]]}}}
                with self.assertRaises(subprocess.CalledProcessError):
                    self.run_cli("import", "-", input=f"{FENCE}\n{json.dumps(payload)}\n```\n")
                self.assertEqual(json.loads(self.run_cli("report", "all")), [])



def ledger_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("cronicle_ledger", CLI)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FENCE = "```json cronicle-handoff"


def block(markdown):
    return markdown.split(FENCE + "\n", 1)[1].rsplit("\n```", 1)[0]


def comparable(markdown):
    payload = json.loads(block(markdown))
    payload.pop("exported_at")
    payload.pop("source")
    for row in payload["tasks"]:
        for volatile in ("id", "urgency", "modified"):
            row.pop(volatile, None)
    return payload


if __name__ == "__main__":
    unittest.main()
