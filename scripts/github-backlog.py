#!/usr/bin/env python3
"""Read a Cronicle backlog view using the host's authenticated GitHub CLI."""
import argparse
from datetime import datetime, timezone
import json
import os
import re
import shutil
import subprocess
import sys


def source(command, limit, select):
    try:
        gh = shutil.which("gh")
        if not gh or not os.path.isabs(gh):
            raise OSError("GitHub CLI must be available on an absolute PATH entry.")
        # Fixed read-only gh subcommands, validated identifiers, and no shell.
        result = subprocess.run(  # noqa: S603
            [gh, *command], text=True, capture_output=True, check=True,
            timeout=45, env={**os.environ, "GH_PROMPT_DISABLED": "1"},
        )
        rows = select(json.loads(result.stdout))
        if not isinstance(rows, list):
            raise ValueError("Expected a list from GitHub CLI.")
    except subprocess.CalledProcessError as exc:
        return {"status": "unavailable", "error": exc.stderr.strip() or f"gh exited with {exc.returncode}"}
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as exc:
        return {"status": "unavailable", "error": str(exc)}
    return {"status": "ok", "limit_reached": len(rows) >= limit, "items": rows}


def project_rows(payload):
    return [
        {"id": row["id"], "status": row.get("status"),
         "content_type": content.get("type"), "title": content.get("title") or row.get("title"),
         "content_url": content.get("url")}
        for row in payload["items"]
        for content in [row.get("content") or {}]
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, metavar="OWNER/REPO")
    parser.add_argument("--project", type=int, metavar="NUMBER")
    parser.add_argument("--project-owner", metavar="LOGIN")
    parser.add_argument("--limit", type=int, default=100, help="maximum rows from each source")
    args = parser.parse_args()
    owner = r"[A-Za-z0-9][A-Za-z0-9-]*"
    if not re.fullmatch(owner + r"/[A-Za-z0-9_.-]+", args.repo):
        parser.error("--repo requires OWNER/REPO")
    if args.project_owner is not None and not re.fullmatch(owner + r"|@me", args.project_owner):
        parser.error("--project-owner requires a GitHub login or @me")
    if args.limit < 1:
        parser.error("--limit must be positive")
    if (args.project is None) != (args.project_owner is None):
        parser.error("--project and --project-owner must be supplied together")
    if args.project is not None and args.project < 1:
        parser.error("--project must be positive")

    limit = str(args.limit)
    issues = source(
        ["issue", "list", "--repo", args.repo, "--state", "open", "--limit", limit,
         "--json", "id,number,title,state,url,labels"],
        args.limit, lambda payload: payload,
    )
    project = {"status": "not_requested"}
    if args.project is not None:
        project = {
            "owner": args.project_owner, "number": args.project,
            **source(["project", "item-list", str(args.project), "--owner", args.project_owner,
                      "--format", "json", "--limit", limit], args.limit, project_rows),
        }
    print(json.dumps({
        "schema_version": 1, "provenance": "github_cli_read",
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "repo": args.repo, "issues": issues, "project": project,
    }, indent=2))
    return int("unavailable" in (issues["status"], project["status"]))


if __name__ == "__main__":
    sys.exit(main())
