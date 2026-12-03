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
  -v cronicle-data:/data ghcr.io/mconstant/cronicle-cli:v1.11.0 sleep infinity
docker exec cronicle cronicle status
hermes skills install https://raw.githubusercontent.com/mconstant/cronicle/v1.11.0/skills/cronicle/SKILL.md
```

If you already have a `cronicle` container, keep it, and back up its volume
before you upgrade. `sleep infinity` keeps a container running without the
interactive Tasksh view. You can still open that view with
`docker exec -it cronicle cronicle`.

Then paste the [activation prompt](../../prompts/hermes-cronicle-activation.md)
into a new Hermes session.

## Mac mini ambient gateway

The ambient gateway takes a clip after the user taps **Send for review**.
On the Mac mini, `faster-whisper` transcribes the audio locally and Hermes
sends the transcript to Ollama Cloud for inference. The gateway returns
validated task proposals for explicit review. This path does not write to
Cronicle Docker. Approved proposals are saved only in the current device's
local ledger. iPhone, Apple Watch, and Docker ledgers are separate; this
flow does not synchronize them.

Install `faster-whisper` in the gateway's dedicated Python virtual
environment. Local transcription runs in the gateway process. The
inference subprocess runs the installed Hermes source with its own
`venv/bin/python` on macOS and Linux. The default source directory is
`~/.hermes/hermes-agent`. Set `CRONICLE_HERMES_AGENT_HOME` to use a
different Hermes source directory.

Set `OLLAMA_API_KEY` and a randomly generated
`CRONICLE_AMBIENT_ACCESS_CODE` of 16–256 printable ASCII characters without
spaces in the service environment. The inference subprocess inherits
the Ollama Cloud key from that environment and uses a temporary
`HERMES_HOME` for each request.

From the checkout, run:

```sh
python3 -m venv .venv-ambient
.venv-ambient/bin/python -m pip install faster-whisper
.venv-ambient/bin/python scripts/ambient-gateway.py --backend hermes
```

`CRONICLE_AMBIENT_BACKEND=hermes` also selects the backend. The default
backend is `openai`. Set `--whisper-model` or
`CRONICLE_AMBIENT_WHISPER_MODEL` to override the local `base` model.
The first use of an uncached model can download its weights. Set
`--hermes-model` or `CRONICLE_AMBIENT_HERMES_MODEL` to override
`kimi-k3.1-pro`. The helper calls Hermes' `AIAgent` directly with tools,
context files, memory, background review, and trajectory saving disabled.
The gateway passes the prompt on stdin and accepts only the final response
of a completed turn, within a 45-second deadline. This path uses no Hermes
messaging gateway or normal Hermes session database.

The gateway binds only to `127.0.0.1:8765` by default. For device access,
use Tailscale with an HTTPS proxy such as Tailscale Serve, or an existing
authenticated HTTPS reverse proxy reachable by the device. Use a trusted
certificate, restrict access to intended testers, and forward
`POST /ambient` with the bearer access code to the loopback listener.
Enforce the 2,000,000-byte request limit at the proxy and omit request
bodies and authorization headers from proxy logs. Configure the client
with the full HTTPS URL ending in `/ambient` and the gateway access code.

## What Hermes stores, and where

| State | Where it lives | Authority |
| --- | --- | --- |
| Tasks, commitments, time, readiness, stock, observations | Cronicle volume (Taskwarrior, Timewarrior, SQLite) | Authoritative for the Hermes CLI path |
| Approved mobile ambient proposals | Current iPhone or Watch local storage | Device-local; not synchronized with Docker |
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
