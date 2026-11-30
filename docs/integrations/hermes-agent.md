# Cronicle in Hermes Agent

[Hermes Agent](https://github.com/NousResearch/hermes-agent) is the first
reference host where Cronicle keeps state between sessions. Hermes runs
Cronicle's documented CLI through its terminal tool. Data stays in the
Cronicle Docker volume, so it outlives Hermes sessions, restarts, model
changes and Hermes itself.

## Set up

On the machine that runs Hermes and Docker:

```sh
docker volume create cronicle-data
docker run -d --name cronicle --restart unless-stopped \
  -v cronicle-data:/data ghcr.io/mconstant/cronicle-cli:v1.10.0 sleep infinity
docker exec cronicle cronicle status
hermes skills install https://raw.githubusercontent.com/mconstant/cronicle/v1.10.0/skills/cronicle/SKILL.md
```

If you already have a `cronicle` container, keep it, and back up its volume
before you upgrade. `sleep infinity` keeps a container running without the
interactive Tasksh view. You can still open that view with
`docker exec -it cronicle cronicle`.

Then paste the [activation prompt](../../prompts/hermes-cronicle-activation.md)
into a new Hermes session.

## What Hermes stores, and where

| State | Where it lives | Authority |
| --- | --- | --- |
| Tasks, commitments, time, readiness, stock, observations | Cronicle volume (Taskwarrior, Timewarrior, SQLite) | Authoritative |
| A one-line bootstrap note | Hermes built-in memory, only with your approval | Pointer only |
| Past conversations | Hermes session history | Evidence, not a ledger |
| Semantic memory | None, unless you enable a provider | Optional |

Hermes includes memory provider plugins such as Hindsight, Honcho, Mem0
and others. Check yours with `hermes memory status`. Cronicle does not
enable any of them. A provider may sync conversation content to its own
service or database, so read its documentation before turning one on.
Cronicle keeps working whether a provider is on, off or replaced, because
commitments are never stored only in a provider.

## Recover after a reset or restart

1. Start a new session and paste the activation prompt again. If you saved
   the bootstrap note, Hermes may prompt you to do this.
2. Hermes runs `status` and `report commitments` and resumes from the
   ledger. Re-pasting the prompt does not create duplicate records.
3. If the container stopped, `docker start cronicle` restores it with
   the same volume.

## Move between hosts

Say "Export Cronicle" to get a [handoff v1](../execution-contract.md#handoff-format-v1)
file. Paste it into a chat with the Cronicle chat skill, or import it into
another Cronicle installation. Import is idempotent and reports conflicts
instead of overwriting. Timewarrior intervals are not carried yet.
