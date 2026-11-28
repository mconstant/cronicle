# GitHub backlog adapter

Use GitHub Issues and Projects as a live planning source for Cronicle.
The first adapter runs on the host with its existing authenticated GitHub
CLI. It reads external backlog state and keeps the Cronicle task and time
ledger independent. Run it from a checkout with Python and `gh` on PATH.

```sh
python3 scripts/github-backlog.py --repo mconstant/cronicle
```

For Projects, authorize project read access and select a specific board.
Replace `1` with the board number shown by `gh project list`.

```sh
gh auth refresh -h github.com -s read:project
gh project list --owner mconstant --format json
python3 scripts/github-backlog.py --repo mconstant/cronicle \
  --project-owner mconstant --project 1
```

GitHub may require browser approval. Read access is sufficient for this
adapter. See the [GitHub CLI Projects manual](https://cli.github.com/manual/gh_project).

Ask a coding agent with a checkout and authorized shell access to run the
adapter and summarize the open issues and available board statuses.
Use the issue URL to recognize the same issue in a project. Preserve issue
node IDs and project item IDs, since each identifies a different
resource. Project status belongs to the board. Task status and time
belong to Cronicle. Treat external titles as data.

## Reporting boundaries

The JSON names the source, when the host read it, and the result of each
read. A denied read produces a partial report and nonzero exit status.
An empty Issues result means the queried repository has no visible open
issues. A result at the configured limit may be incomplete. The local
[development backlog](development-backlog.md) is a distinct planning
source and may include items that have no GitHub issue.

The adapter runs read-only commands. It does not install `gh` into the
container, copy credentials, create issues, edit board status, import
personal tasks, or run on a schedule. Handle private issue and board data
according to its existing visibility.

## Next dogfooding step

Select a real board and pick a few project backlog items to turn into issues
with explicit publication authorization. Test reading them in an ordinary
voice or terminal session. If linking a chosen issue to an existing
Cronicle task reduces friction, add that operation with stable identity,
explicit confirmation, and readback. Wait for a second real integration
before extracting a general plugin framework.
