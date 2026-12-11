from pathlib import Path
import subprocess
from behave import given, when, then

ROOT = Path(__file__).resolve().parents[3]


@given("the release checkout reports its current CLI version")
def current(context):
    context.actual = subprocess.check_output(
        ["python3", ROOT / "ledger.py", "--version"], text=True).strip()


def prepare(context, tag):
    context.tag = tag
    context.result = subprocess.run(
        ["bash", ROOT / "scripts/release-notes.sh", tag, "https://example.invalid/source",
         "fixture@sha256:" + "0" * 64], cwd=ROOT, capture_output=True, text=True)


@when("release preparation is requested for the following patch")
def mismatch(context):
    prefix, patch = context.actual.rsplit(".", 1)
    prepare(context, prefix + "." + str(int(patch) + 1))


@when("release preparation is requested for that version")
def match(context):
    prepare(context, context.actual)


@then("preparation fails and identifies the requested and actual versions")
def rejects(context):
    assert context.result.returncode != 0, "mismatched release was accepted"
    assert context.tag in context.result.stderr and context.actual in context.result.stderr
    assert not context.result.stdout


@then("preparation succeeds and includes the intended version in the notes")
def accepts(context):
    assert context.result.returncode == 0, context.result.stderr
    assert context.tag in context.result.stdout
