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
    counts = {"info": 0, "low": 0, "moderate": 0, "high": high, "critical": 0, "total": high}
    deps = {"prod": 2, "dev": 0, "optional": 0, "peer": 0, "peerOptional": 0, "total": 1}
    report = {"auditReportVersion": 2, "metadata": {"vulnerabilities": counts, "dependencies": deps},
              "vulnerabilities": {"example": {"name": "example", "severity": "high", "isDirect": True,
                                             "range": "*", "via": ["fixture-advisory"], "effects": [],
                                             "nodes": ["node_modules/example"], "fixAvailable": False}} if high else {}}
    if result == "fractional total":
        counts["total"] = 0.5
    elif result == "inconsistent total":
        counts["total"] = 2
    elif result == "missing objects":
        del report["vulnerabilities"]
    elif result == "invalid finding":
        report["vulnerabilities"]["example"] = {"severity": "not-a-severity"}
    elif result == "missing count":
        del counts["moderate"]
    if result == "unavailable":
        report = {"error": {"code": "ENETUNREACH"}}
    npm = context.repo / "npm"
    npm.write_text("#!/bin/sh\nprintf '%s\\n' " + shlex.quote(json.dumps(report)) +
                   "\nexit " + ("1" if result in ("unavailable", "high") else "0") + "\n")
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
