import base64
import hashlib
from pathlib import Path
import subprocess

from behave import given, when, then

SCANNER = Path(__file__).resolve().parents[3] / "scripts/check-secret-history.sh"


def commit_fixture(context, content):
    subprocess.run(["git", "init", "-q", str(context.repo)], check=True)
    path = context.repo / "fixture.txt"
    path.write_text(content)
    subprocess.run(["git", "-C", str(context.repo), "add", path.name], check=True)
    subprocess.run(["git", "-C", str(context.repo), "-c", "user.name=Fixture",
                    "-c", "user.email=fixture@example.invalid", "commit", "-qm", "test fixture"], check=True)


@given("a disposable Git repository with a documented synthetic test key")
def synthetic(context):
    # Exercise Gitleaks' built-in generic-api-key rule using an inert digest.
    context.marker = base64.b64encode(hashlib.sha256(b"Cronicle scanner fixture").digest()).decode()
    commit_fixture(context, 'api_key="' + context.marker + '"\n')


@given("a disposable Git repository containing public text")
def clean(context):
    commit_fixture(context, "Public release notes.\n")


def scan(context, revision):
    context.check = subprocess.run(["bash", str(SCANNER), str(context.repo), revision],
                                   capture_output=True, text=True)
    context.output = context.check.stdout + context.check.stderr


@when("the release scanner checks its history")
def scan_history(context):
    scan(context, "HEAD")


@when("the release scanner is given an unknown revision")
def scan_unknown(context):
    scan(context, "missing-test-fixture")


@then("the gate fails with a finding and its output conceals the key")
def finding(context):
    assert context.check.returncode == 23 and "Secret scan finding" in context.output, context.output
    assert context.marker not in context.output


@then("the gate passes")
def passed(context):
    assert context.check.returncode == 0 and "Secret scan passed" in context.output, context.output


@then("the gate reports an execution error")
def error(context):
    assert context.check.returncode == 2 and "execution error: revision unavailable" in context.output
