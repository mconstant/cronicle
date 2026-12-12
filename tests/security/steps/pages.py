import json
import os
from pathlib import Path
import shlex
import subprocess

from behave import given, when, then

AUDIT = Path(__file__).resolve().parents[3] / "scripts/check-pages-dependencies.sh"


@given("an npm audit with a {result} result")
def audit_fixture(context, result):
    high = int(result == "high")
    report = {"auditReportVersion": 2, "metadata": {"vulnerabilities": {"high": high, "critical": 0, "total": high}}}
    if result == "unavailable":
        report = {"error": {"code": "ENETUNREACH"}}
    npm = context.repo / "npm"
    npm.write_text("#!/bin/sh\nprintf '%s\\n' " + shlex.quote(json.dumps(report)) +
                   "\nexit " + ("0" if result == "clean" else "1") + "\n")
    npm.chmod(0o700)


@when("the Pages gate evaluates the audit")
def audit(context):
    path = str(context.repo) + os.pathsep + os.environ["PATH"]
    context.audit = subprocess.run(["bash", str(AUDIT)], env={**os.environ, "PATH": path},
                                  text=True, capture_output=True)


@then("the exit code is {code:d} and the outcome contains {message}")
def assert_outcome(context, code, message):
    assert context.audit.returncode == code
    assert message in context.audit.stdout + context.audit.stderr
