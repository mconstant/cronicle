"""Executable boundary tests for the host-side GitHub adapter."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ADAPTER = Path(__file__).resolve().parents[1] / "scripts/github-backlog.py"

FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["GH_CALLS"], "a") as calls:
    print(json.dumps(sys.argv[1:]), file=calls)
if sys.argv[1:3] == ["issue", "list"]:
    print(json.dumps([{"id":"I_test","number":7,"title":"Support quiet status",
                       "state":"OPEN","url":"https://github.com/mconstant/cronicle/issues/7",
                       "labels":[{"name":"enhancement"}]}]))
elif sys.argv[1:3] == ["project", "item-list"]:
    if os.environ.get("DENY_PROJECT"):
        print("missing required scopes [read:project]", file=sys.stderr)
        sys.exit(1)
    print(json.dumps({"items":[{"id":"PVTI_test","status":"In progress","content":{
        "type":"Issue","url":"https://github.com/mconstant/cronicle/issues/7",
        "title":"Support quiet status"}}]}))
else:
    sys.exit("unexpected gh command")
"""


class GitHubBacklogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        directory = Path(self.tmp.name)
        gh = directory / "gh"
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        self.calls = directory / "calls"
        self.env = dict(os.environ, PATH=f"{directory}:{os.environ['PATH']}",
                        GH_CALLS=str(self.calls))

    def run_adapter(self, *args):
        command = [sys.executable, str(ADAPTER), "--repo", "mconstant/cronicle", *args]
        return subprocess.run(command, env=self.env, text=True, capture_output=True)

    def test_reads_issues_without_a_project_and_marks_limit(self):
        result = self.run_adapter("--limit", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        backlog = json.loads(result.stdout)
        self.assertEqual(backlog["schema_version"], 1)
        self.assertEqual(backlog["provenance"], "github_cli_read")
        self.assertEqual(backlog["issues"]["items"][0]["id"], "I_test")
        self.assertTrue(backlog["issues"]["limit_reached"])
        self.assertEqual(backlog["project"]["status"], "not_requested")
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)

    def test_invalid_repository_is_rejected_before_launching_gh(self):
        result = self.run_adapter("--repo=--help")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.calls.exists())

    def test_preserves_project_fields_and_shared_issue_url(self):
        result = self.run_adapter("--project", "2", "--project-owner", "mconstant")
        self.assertEqual(result.returncode, 0, result.stderr)
        backlog = json.loads(result.stdout)
        item = backlog["project"]["items"][0]
        self.assertEqual(item["status"], "In progress")
        self.assertEqual(item["content_url"], backlog["issues"]["items"][0]["url"])
        self.assertEqual(item["id"], "PVTI_test")

    def test_project_scope_failure_keeps_issue_result_and_signals_partial_read(self):
        self.env["DENY_PROJECT"] = "1"
        result = self.run_adapter("--project", "2", "--project-owner", "mconstant")
        self.assertEqual(result.returncode, 1)
        backlog = json.loads(result.stdout)
        self.assertEqual(backlog["issues"]["status"], "ok")
        self.assertEqual(backlog["project"]["status"], "unavailable")
        self.assertNotIn("items", backlog["project"])
        self.assertIn("read:project", backlog["project"]["error"])


if __name__ == "__main__":
    unittest.main()
