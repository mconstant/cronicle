"""Resolve an internal beta tag and stage supported inputs for the trusted signer."""
import argparse
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent
SPECS = ("project.yml", "phone.yml", "distribution.yml")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args])  # nosec B603 B607


def resolve(repo, tag, product, expected):
    match = re.fullmatch(r"(iphone|watch)-beta-(v[0-9]+\.[0-9]+\.[0-9]+)-b([1-9][0-9]{0,3})", tag)
    if not match or match[1] != product or not re.fullmatch(r"[a-f0-9]{40}", expected):
        raise ValueError("expected a product-specific version/build tag and a full commit SHA")
    sha = git(repo, "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}").decode().strip()
    if sha != expected:
        raise ValueError("beta tag moved or does not identify the requested commit")
    return sha, match[2], match[3]


def stage(repo, sha, output):
    if not re.fullmatch(r"[a-f0-9]{40}", sha):
        raise ValueError("invalid candidate revision")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    for spec in SPECS:
        trusted = (ROOT / spec).read_bytes()
        if trusted != git(repo, "show", f"{sha}:watch/{spec}"):
            raise ValueError(f"review and enroll the changed signing specification: {spec}")
        (output / spec).write_bytes(trusted)
    for directory in ("UITests", "PhoneUITests"):
        (output / directory).mkdir()
    # Construct a clean tree from regular Git blobs. Project generators, build phases,
    # scripts, compiler plugins and candidate Git config never enter the signing tree.
    entries = git(repo, "ls-tree", "-rz", sha, "--", "watch/Sources", "watch/Phone", "watch/Assets.xcassets")
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        header, raw = entry.split(b"\t", 1)
        mode, kind, oid = header.decode().split()
        name = raw.decode().removeprefix("watch/")
        parts = name.split("/")
        asset = any(part.endswith(".xcassets") for part in parts[:-1])
        if (mode != "100644" or kind != "blob" or any(not re.fullmatch(r"[a-zA-Z0-9_ -][a-zA-Z0-9_ .-]*", part) for part in parts)
            or not ((not asset and name.endswith(".swift")) or
                    (asset and (parts[-1] == "Contents.json" or name.lower().endswith((".png", ".jpg", ".jpeg")))))):
            raise ValueError(f"unsupported signing input: {name}")
        dest = output / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(git(repo, "cat-file", "blob", oid))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    r=sub.add_parser("resolve")
    for field in ("repo","tag","product","expected"):
        r.add_argument(field)
    s=sub.add_parser("stage")
    s.add_argument("repo")
    s.add_argument("sha")
    s.add_argument("output",type=Path)
    args=parser.parse_args()
    if args.action=="stage":
        stage(args.repo,args.sha,args.output)
    else:
        sha,version,build=resolve(args.repo,args.tag,args.product,args.expected)
        print(f"sha={sha}\ntag={version}\nbuild={build}\ncandidate=true\noff_main=true")
