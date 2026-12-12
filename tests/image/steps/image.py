import hashlib
import json
from pathlib import Path
import subprocess

from behave import given, when, then

PROMOTE = Path(__file__).resolve().parents[3] / "scripts/promote-image.sh"


def out(*args):
    return subprocess.check_output(args, text=True, timeout=120).strip()


def identity(c, tag):
    data = subprocess.check_output(["skopeo", "inspect", "--raw", "--tls-verify=false",
                                    f"docker://{c.repo}:{tag}"], timeout=30)
    return "sha256:" + hashlib.sha256(data).hexdigest()


def assign(c, digest, tag, mode="moving", check=True):
    return subprocess.run(["bash", str(PROMOTE), digest, c.repo, tag, mode],
                          check=check, timeout=120, capture_output=True, text=True)


def cli(c, digest, *args):
    mount = ["-v", c.volume + ":/data"] if hasattr(c, "volume") else []
    return out("docker", "run", "--rm", "--platform", "linux/amd64", *mount, c.repo + "@" + digest, *args)


def observation(c, digest):
    items = json.loads(cli(c, digest, "report", "unresolved"))
    assert any(item["id"] == c.record["id"] and item["title"] == "Immutable image rehearsal"
               for item in items), items


@given("the tested Cronicle candidate in the disposable registry")
def tested(c):
    assert identity(c, "candidate") == c.digest


@when("I promote its digest to the rehearsal alias")
def move(c):
    assign(c, c.digest, "rehearsal")


@then("the alias resolves to the exact tested index and runs the checked CLI")
def available(c):
    digest = identity(c, "rehearsal")
    assert digest == c.digest and cli(c, digest, "--version") == out("python3", "ledger.py", "--version")


@given("the previous public release digest and a synthetic persistent observation")
def previous(c):
    assert identity(c, "previous") == c.previous
    c.volume = out("docker", "volume", "create")
    c.add_cleanup(subprocess.run, ["docker", "volume", "rm", c.volume], check=True, timeout=15)
    assign(c, c.previous, "rehearsal")
    data = json.dumps({"source":"user", "category":"testing", "title":"Immutable image rehearsal"})
    c.record = json.loads(cli(c, c.previous, "observe", data))
    observation(c, c.previous)


@when("the tested candidate replaces the old image and is rolled back")
def rollback(c):
    assign(c, c.digest, "rehearsal")
    digest = identity(c, "rehearsal")
    assert digest == c.digest
    observation(c, digest)
    assign(c, c.previous, "rehearsal")


@then("the previous digest and original observation are readable again")
def recovered(c):
    digest = identity(c, "rehearsal")
    assert digest == c.previous
    observation(c, digest)
    print(f"Verified registry promotion {c.digest} and rollback {digest} with shared synthetic data")


@given("the previous public release digest already owns an immutable local tag")
def fixed(c):
    assign(c, c.previous, "immutable-fixture", mode="immutable")
    assign(c, c.previous, "immutable-fixture", mode="immutable")


@when("I try to assign that tag to the new candidate")
def conflict(c):
    c.conflict = assign(c, c.digest, "immutable-fixture", mode="immutable", check=False)


@then("the request fails and the tag still resolves to the previous digest")
def preserved(c):
    assert c.conflict.returncode != 0 and "already names different bytes" in c.conflict.stderr
    assert identity(c, "immutable-fixture") == c.previous
