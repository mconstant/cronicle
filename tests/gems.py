import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import unittest


CLI = Path(os.environ.get("CRONICLE_LEDGER", Path(__file__).resolve().parents[1] / "ledger.py"))


class GemsTest(unittest.TestCase):
    def setUp(self):
        self.env = self.fresh_store()

    def fresh_store(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name)
        (path / "tasks").mkdir()
        (path / "taskrc").write_text(f"data.location={path / 'tasks'}\n")
        (path / "timewarrior").mkdir()
        return dict(os.environ, CRONICLE_DATA=str(path), TASKRC=str(path / "taskrc"),
                    TASKDATA=str(path / "tasks"), TIMEWARRIORDB=str(path / "timewarrior"))

    def run_cli(self, *args, env=None, input=None):
        return subprocess.run(["python3", str(CLI), *args], env=env or self.env,
                              input=input, text=True, capture_output=True)

    def call(self, *args, env=None, input=None):
        result = self.run_cli(*args, env=env, input=input)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def gem(self, action, **data):
        return self.call("gem", action, "-", input=json.dumps(data))

    def reject(self, action, message, **data):
        result = self.run_cli("gem", action, "-", input=json.dumps(data))
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(message, result.stderr)

    def catalog(self):
        self.gem("define", id="fabric", title="Repair fabric",
                 links={"north_star": "Keep everyday things useful", "aim": "repair-first"})
        self.gem("define", id="care", title="Care for shared objects")
        self.gem("define", id="sky", title="Observe the night sky",
                 links={"campaign": "campaign-sky", "mission": "mission-map"})
        self.gem("facet", id="mend", gem="fabric", title="Mending")
        self.gem("facet", id="share", gem="care", title="Shared maintenance")
        self.gem("facet", id="orient", gem="sky", title="Find reference stars")
        self.gem("opportunity", id="patch", title="Try a practice patch",
                 practice="Close one tear on the scrap cloth.", facets=["mend", "share"],
                 minutes=8, energy="low", resources=["scrap", "needle"])
        self.gem("opportunity", id="map", title="Mark two reference stars",
                 practice="Draw their relative positions from the courtyard.", facets=["orient"],
                 minutes=12, energy="steady", resources=["paper"])

    def test_shared_qualitative_experience_improves_the_next_suggestion(self):
        self.catalog()
        context = dict(minutes=16, energy="low", resources=["scrap", "needle"],
                       obligations=[{"title": "Collect a parcel", "minutes": 7}])
        initial = self.gem("suggest", **context)
        self.assertEqual(initial["available_minutes"], 9)
        self.assertEqual([option["id"] for option in initial["opportunities"]], ["patch"])
        self.assertNotIn("lesson", initial["opportunities"][0])
        self.call("activity", json.dumps({"id": "cloth-session", "title": "Patch scrap cloth",
                                         "kind": "personal-unknown", "state": "ended"}))
        evidence = dict(id="first-patch", opportunity="patch", evidence="The patch held at the center.",
                        history={"kind": "activity", "id": "cloth-session"})
        experience = self.gem("record", **evidence)
        self.assertEqual(experience["facets"], ["mend", "share"])
        self.assertEqual(experience["source"], "reported")
        self.assertNotIn("occurred_at", experience)
        reflection = dict(id="first-patch", reflection="One corner puckered.", next_time="Pin the corners first.")
        learned = self.gem("reflect", **reflection)
        self.assertEqual(self.gem("reflect", **reflection), learned)
        self.assertEqual(self.gem("record", **evidence), learned)
        self.reject("record", "already linked", **(evidence | {"id": "duplicate-patch"}))
        self.reject("record", "different data", **(evidence | {"evidence": "Different evidence."}))
        overall = self.call("report", "gems")
        self.assertEqual(overall["experiences"], [learned])
        for facet in ("mend", "share"):
            self.assertEqual(self.call("report", "gems", "--facet", facet)["experiences"], [learned])
        self.assertEqual(self.call("report", "gems", "--gem", "sky")["experiences"], [])
        later = self.gem("suggest", **context)["opportunities"][0]
        self.assertEqual(later["lesson"], {"experience": "first-patch", "next_time": "Pin the corners first."})
        sky = self.gem("suggest", minutes=15, energy="steady", resources=["paper"], facets=["orient"])
        self.assertEqual([option["id"] for option in sky["opportunities"]], ["map"])
        self.assertNotIn("lesson", sky["opportunities"][0])

    def test_context_can_decline_or_fall_back_without_leaving_work(self):
        self.catalog()
        original = self.call("report", "gems")
        context = dict(minutes=20, energy="steady", resources=["paper", "needle", "scrap"])
        both = self.gem("suggest", **context)
        self.assertEqual([option["id"] for option in both["opportunities"]], ["map", "patch"])
        self.assertEqual([option["id"] for option in self.gem("suggest", **context, decline=["map"])["opportunities"]],
                         ["patch"])
        for constrained in (
            context | {"decline": ["map", "patch"]},
            context | {"obligations": [{"title": "Open the repair cafe", "minutes": 14}]},
            context | {"obligations": [{"title": "Open the repair cafe"}]},
            context | {"resources": []},
            {"minutes": 20, "resources": ["paper", "needle", "scrap"]},
        ):
            result = self.gem("suggest", **constrained)
            self.assertEqual(result["opportunities"], [])
            self.assertTrue(result["fallback"])
        self.assertEqual(self.call("report", "gems"), original)
        with sqlite3.connect(Path(self.env["CRONICLE_DATA"]) / ".cronicle.sqlite3") as db:
            self.assertEqual({kind for (kind,) in db.execute("SELECT DISTINCT kind FROM records")},
                             {"gem", "gem-facet", "gem-opportunity"})

    def test_advanced_opportunity_needs_both_readiness_and_current_opt_in(self):
        self.catalog()
        opportunity = dict(id="scope", title="Try the shared telescope", facets=["orient"],
                           practice="Locate one reference star through the eyepiece.",
                           minutes=8, energy="low", resources=["scope"], advanced=True, readiness="scope-setup")
        self.reject("opportunity", "readiness plan", **(opportunity | {"readiness": "missing"}))
        self.call("readiness", json.dumps({"action": "plan", "id": "scope-setup", "intention": "Check the shared telescope",
                                          "conditions": [{"id": "mount", "title": "Confirm mount is steady",
                                                          "level": "blocking"}]}))
        self.gem("opportunity", **opportunity)
        context = dict(minutes=20, energy="low", resources=["scope"], facets=["orient"])
        self.assertEqual(self.gem("suggest", **context, include_advanced=True)["opportunities"], [])
        self.call("readiness", json.dumps({"action": "assess", "id": "scope-setup", "condition": "mount",
                                          "state": "satisfied", "evidence": "Steady on level concrete."}))
        self.assertEqual(self.gem("suggest", **context)["opportunities"], [])
        ready = self.gem("suggest", **context, include_advanced=True)["opportunities"]
        self.assertEqual([option["id"] for option in ready], ["scope"])
        self.gem("record", id="scope-try", opportunity="scope", evidence="Found one reference star.")
        self.assertEqual(self.gem("suggest", **context)["opportunities"], [])

    def test_invalid_readiness_cannot_unlock_an_advanced_practice(self):
        self.catalog()
        plan = dict(id="setup", intention="Prepare telescope", begun_at=None)
        condition = dict(id="mount", title="Check mount", level="blocking")
        self.call("readiness", json.dumps(dict(action="plan", id="setup", intention=plan["intention"],
                                               conditions=[condition])))
        self.gem("opportunity", id="scope", title="Use telescope", practice="Find a reference star",
                 facets=["orient"], minutes=8, energy="low", advanced=True, readiness="setup")
        for assessment in (dict(state="unknown"), dict(state="waived", evidence="Skip it"),
                           dict(level="essential", state="waived", evidence=" "),
                           dict(level="unknown", state="pending")):
            with self.subTest(assessment=assessment):
                invalid = plan | {"conditions": [condition | assessment]}
                # Earlier ledgers accepted invalid states. Leave unrelated suggestions available.
                with sqlite3.connect(Path(self.env["CRONICLE_DATA"]) / ".cronicle.sqlite3") as db:
                    db.execute("UPDATE records SET data=? WHERE kind='readiness' AND id='setup'",
                               (json.dumps(invalid),))
                result = self.gem("suggest", minutes=20, energy="steady", resources=["paper"], include_advanced=True)
                self.assertEqual([o["id"] for o in result["opportunities"]], ["map"])
                payload = {"format": "cronicle-handoff", "schema_version": 1, "tasks": [],
                           "records": [{"kind": "readiness", "id": "setup", "data": invalid}],
                           "manifest": {"counts": {"tasks": 0, "readiness": 1},
                                        "ids": {"tasks": [], "readiness": ["setup"]}}}
                bad = self.run_cli("import", "-", env=self.fresh_store(),
                                   input="```json cronicle-handoff\n" + json.dumps(payload) + "\n```\n")
                self.assertNotEqual(bad.returncode, 0)
                self.assertIn("readiness", bad.stderr.lower())

    def test_input_validation_does_not_infer_facets_or_accept_scores(self):
        self.catalog()
        self.reject("facet", "Unknown Gem", id="unknown", gem="missing", title="Unknown")
        self.reject("record", "Facet", id="no-facets", evidence="Some evidence.")
        self.reject("record", "Unknown Facet", id="unknown", evidence="Some evidence.", facets=["missing"])
        self.reject("record", "Unexpected input fields", id="score", evidence="Some evidence.",
                    facets=["mend"], score=2)
        self.reject("reflect", "Unknown experience", id="never-recorded", reflection="Some reflection.")
        self.assertEqual(self.call("report", "gems")["experiences"], [])
        evidence = dict(id="spontaneous", title="Mended a scrap cloth", evidence="One edge stayed flat.",
                        facets=["mend", "mend"])
        first = self.gem("record", **evidence)
        self.assertEqual(first["facets"], ["mend"])
        self.reject("link", "Unknown Facet", id=first["id"], facets=["share", "missing"])
        self.assertEqual(self.call("report", "gems")["experiences"], [first])
        linked = self.gem("link", id=first["id"], facets=["share"])
        self.assertEqual(linked["facets"], ["mend", "share"])
        self.assertEqual(self.gem("link", id=first["id"], facets=["share"]), linked)
        self.assertEqual(self.gem("record", **evidence), linked)
        self.assertEqual(self.call("report", "gems")["experiences"], [linked])

    @unittest.skipUnless(shutil.which("task") and shutil.which("timew"), "native handoffs need Taskwarrior and Timewarrior")
    def test_handoff_round_trip_and_rejects_dangling_facet(self):
        self.catalog()
        self.gem("record", id="patch-event", opportunity="patch", evidence="The patch covered the tear.")
        self.gem("reflect", id="patch-event", reflection="The corners were loose.", next_time="Pin before sewing.")
        result = self.run_cli("export")
        self.assertEqual(result.returncode, 0, result.stderr)
        other = self.fresh_store()
        self.assertTrue(self.call("import", "-", env=other, input=result.stdout)["verified"])
        self.assertEqual(self.call("report", "gems", env=other), self.call("report", "gems"))
        self.assertTrue(self.call("import", "-", env=other, input=result.stdout)["verified"])
        head, payload = result.stdout.split("```json cronicle-handoff\n")
        forged = json.loads(payload.rsplit("```", 1)[0])
        experience = next(row for row in forged["records"] if row["kind"] == "gem-experience")
        experience["data"]["facets"] = ["missing"]
        empty = self.fresh_store()
        bad = self.run_cli("import", "-", env=empty,
                           input=head + "```json cronicle-handoff\n" + json.dumps(forged) + "\n```\n")
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("Unknown Facet", bad.stderr)
        self.assertEqual(self.call("report", "gems", env=empty)["gems"], [])


if __name__ == "__main__":
    unittest.main()
