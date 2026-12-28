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


@when("the tag workflow evaluates the following patch before registry login or push")
def tag_workflow(context):
    import os
    import yaml

    workflow = yaml.safe_load((ROOT / ".github/workflows/container.yml").read_text())
    steps = workflow["jobs"]["publish"]["steps"]
    preflight = next(step for step in steps if step.get("name") == "Validate release tag")
    assert preflight["if"] == "github.ref_type == 'tag'"
    assert not preflight.get("continue-on-error", False)
    publishing = [step for step in steps if any(token in step.get("run", "")
                  for token in ("docker login", "--push"))]
    assert publishing and all(steps.index(preflight) < steps.index(step) for step in publishing)
    assert all("always(" not in step.get("if", "") and "failure(" not in step.get("if", "")
               for step in steps[steps.index(preflight) + 1:])
    assert "publish" in workflow["jobs"]["release"]["needs"]
    prefix, patch = context.actual.rsplit(".", 1)
    context.tag = prefix + "." + str(int(patch) + 1)
    context.result = subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", preflight["run"]], cwd=ROOT,
        capture_output=True, text=True, env={**os.environ, "GITHUB_REF_NAME": context.tag})


@when("the CLI and chat publication step runs against a recording GitHub CLI")
def cli_chat_release(context):
    import os
    from tempfile import TemporaryDirectory
    import yaml

    workflow = yaml.safe_load((ROOT / ".github/workflows/container.yml").read_text())
    release = workflow["jobs"]["release"]
    create = next(step["run"] for step in release["steps"] if step.get("name") == "Create GitHub Release")
    download = next(step for step in release["steps"] if "download-artifact" in step.get("uses", ""))
    assert download["if"] == "github.ref_name != env.CLI_CHAT_ONLY_TAG"
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    with TemporaryDirectory() as directory:
        recorder = Path(directory, "gh")
        recorder.write_text("#!/bin/sh\n"
                            'case "$1 $2" in\n'
                            '"release list") exit 0;;\n'
                            '"release create") printf "%s\\n" "$@";;\n'
                            '*) exit 1;;\n'
                            'esac\n')
        recorder.chmod(0o700)
        context.created = subprocess.check_output(
            ["bash", "-euo", "pipefail", "-c", create], cwd=ROOT, text=True,
            env={**os.environ, "PATH": directory + os.pathsep + os.environ["PATH"],
                 "CLI_CHAT_ONLY_TAG": context.actual, "GITHUB_REF_NAME": context.actual,
                 "GITHUB_SHA": sha, "GITHUB_SERVER_URL": "https://example.invalid",
                 "GITHUB_REPOSITORY": "fixture/cronicle", "RUNNER_TEMP": directory,
                 "RELEASE_IMAGE": "fixture@sha256:" + "0" * 64}).splitlines()
        context.notes = Path(directory, "release-notes.md").read_text()


@then("the release contains the pinned chat bootstrap and no Apple assets")
def check_cli_chat_release(context):
    assert context.created[:3] == ["release", "create", context.actual]
    assert context.created[3:6] == ["--verify-tag", "--title", context.actual]
    assert context.created[6] == "--notes-file" and len(context.created) == 8
    assert "## Start in chat" in context.notes and f"Use Cronicle {context.actual}" in context.notes
    assert "Apple changes remain in beta." in context.notes


@then("its tag publishes the tested image independently of mobile builds")
def independent_nutrition_tag(context):
    import yaml

    workflows = ROOT / ".github/workflows"
    container = yaml.safe_load((workflows / "container.yml").read_text())
    quality = yaml.safe_load((workflows / "quality.yml").read_text())
    phone = yaml.safe_load((workflows / "phone.yml").read_text())
    version = "v1.19.0"
    tag = f"refs/tags/{version}"
    branch = f"release/cli-chat-{version}"
    apple_gate = container["jobs"]["quality"]["with"]["check_apple"]
    watch_gate = container["jobs"]["watch"]["if"]
    phone_gate = phone["jobs"]["iphone"]["if"]
    for gate in (apple_gate, watch_gate):
        assert f"github.ref != '{tag}'" in gate
        assert "github.ref_name == github.event.repository.default_branch" in gate
        assert f"contains(github.event.head_commit.message, 'Cronicle-CI: cli-chat-{version}')" in gate
    for gate in (apple_gate, watch_gate, phone_gate):
        assert f"github.head_ref == '{branch}'" in gate
        assert "github.event.pull_request.head.repo.full_name == github.repository" in gate
    assert quality[True]["workflow_call"]["inputs"]["check_apple"]["default"] is True
    assert quality["jobs"]["nutrition-ios"]["if"] == "inputs.check_apple"
    release = container["jobs"]["release"]
    assert release["env"]["CLI_CHAT_ONLY_TAG"] == version
    assert "needs.publish.result == 'success'" in release["if"]
    assert f"github.ref == '{tag}' && needs.watch.result == 'skipped'" in release["if"]
    assert tag in container["concurrency"]["group"]
    flight = yaml.safe_load((workflows / "testflight.yml").read_text())
    for source in ("github.event.workflow_run.head_branch", "inputs.tag"):
        assert f"{source} != '{version}'" in flight["jobs"]["validate"]["if"]
    assert version == context.actual
