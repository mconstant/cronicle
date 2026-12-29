# Cronicle setup and release guide

For a pinned install, use the executable prompt in the
[latest release](https://github.com/mconstant/cronicle/releases/latest).
To build from a checkout, run the commands below from the repository root.
If you just want to [try Cronicle in chat](../README.md#try-cronicle), you
can leave Docker out of it.

## Optional Docker setup

The Docker version pairs Taskwarrior and Timewarrior in a persistent volume.
Its terminal opens a live time summary above Tasksh.

```sh
docker build -t cronicle .
docker run --rm -it --name cronicle -v cronicle-data:/data cronicle
```

Leave that terminal open. In a second one, check the running instance.

```sh
docker exec cronicle cronicle --version
docker exec cronicle cronicle report activity
```

The first `cronicle` names the container. The second is the command inside
it. If you changed `--name`, change just the first one. For the underlying
records, try `docker exec cronicle task export` or `docker exec cronicle timew summary`.

The `--rm` flag removes the container when it exits. The named volume
`cronicle-data` survives. Reuse it the next time you start Cronicle.

The GitHub Actions workflow builds and publishes the default branch to GitHub
Container Registry.

## Agent skill

Install the [Cronicle skill](../skills/cronicle/SKILL.md) by copying its directory
into your agent's skills directory. For Codex, use `~/.agents/skills/cronicle`.
A coding agent can work with the same running container as Tasksh when its
shell can reach the Docker daemon on your machine.

## Connect a coding agent to Docker

Open the [latest release](https://github.com/mconstant/cronicle/releases/latest)
and copy the prompt from its release notes. It pins both the skill and image.

Check Docker access from the agent's own shell with
`docker version --format '{{.Server.Version}}'`. A mobile chat or a cloud
workspace may be able to read the skill and still be unable to reach your
Docker daemon. If the check fails, use a coding agent on the Docker host
or use Cronicle conversationally for a trial. A conversation-only trial
keeps its notes in the chat.

To roll back, pick an older version from [GitHub Releases](https://github.com/mconstant/cronicle/releases).
Check its data compatibility notes and back up your volume before
recreating the container with that release's prompt.

Maintainers publish by pushing a `vMAJOR.MINOR.PATCH` tag. The workflow
tests the image, pushes the version tag to the registry, and then creates
the GitHub Release. Use semantic versioning. Document breaking changes and data compatibility
in the release notes.

Try “show me the Tasksh task list,” “show all tasks, including completed
tasks,” or “show today's time report.” Ask for the live time pane to see
what tmux is displaying in a running interactive session.

In voice, Cronicle reads task names, statuses, and durations in plain
language. For example, “You spent 15 minutes on stuffing today. Gravy is
running now.” Long reports start with a count and a few relevant items.
The terminal formatting and technical IDs stay in the text report.

## Share the Developer Mode prompt

```text
Use Cronicle from https://github.com/mconstant/cronicle to manage my tasks and track time. Read the README, follow the latest stable release's installation instructions, tell me the execution tier and where my tasks are stored, and enable Developer Mode to continuously capture improvements and draft curated product research entries, and generate Markdown development handoffs on request.
```

## Data and upgrades

Cronicle adds a SQLite file in the existing volume for coordination metadata,
reminder receipts, parallel activities, and observations. Taskwarrior and
Timewarrior keep their native files. Back up the volume before upgrading.
Older images can still read tasks and tracked time, while v1 metadata
requires a v1 image.
