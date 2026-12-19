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

The device sends audio to the configured gateway only after the user taps Send.
On the Hermes backend, `faster-whisper` transcribes locally. A client requesting
`X-Cronicle-Ambient-Version: 2` can receive direct task evidence for a complete
addressed command such as “Cronicle, add task pack cables.” The gateway
recognizes that narrow form before inference. Other clips go to Hermes for
Ollama Cloud inference and return v1 proposals for review. Only the receiving
device can authorize a local write. The phone, Watch and Docker use independent
ledgers. An interactive Hermes agent operating Docker should use the
[executable capture adapter](../../skills/cronicle/SKILL.md#executable-capture-adapter).

Install `faster-whisper` in the gateway's dedicated Python virtual
environment. Local transcription runs in the gateway process. The
inference subprocess runs the installed Hermes source with its own
`venv/bin/python` on macOS and Linux. The default source directory is
`~/.hermes/hermes-agent`. Set `CRONICLE_HERMES_AGENT_HOME` to use a
different Hermes source directory.

### Connect a Watch

Use a Cronicle checkout containing the Watch setup commands on the Hermes host.
The host needs its installed Hermes runtime, an [Ollama Cloud API key](https://docs.ollama.com/cloud)
and an HTTPS hostname the Watch can reach. On a Mac, double-click
`scripts/setup-watch-hermes.command` and choose the screen you see on your Watch.
The launcher installs the local transcriber if needed and starts the appropriate
setup command. To run the steps yourself, install the transcriber once:

```sh
python3 -m venv .venv-ambient
.venv-ambient/bin/python -m pip install faster-whisper
```

Point your HTTPS proxy at `127.0.0.1:8765`, preserving the `/ambient` path,
authorization header, and content type for HEAD and POST. If your Watch has
a route to your tailnet and you have a free HTTPS listener on the host,
`tailscale serve --bg http://127.0.0.1:8765` prints a private HTTPS address.
Use the hostname from that address in place of `voice.example.com` below.
[See Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve).

- **Watch shows Connect voice.** Start the gateway in a private terminal:

  ```sh
  .venv-ambient/bin/python scripts/ambient-gateway.py --backend hermes --pair-watch voice.example.com
  ```

  Open **Voice → Connect voice**. Enter the single invitation from the terminal
  (hostname and eight digits) and tap **Pair Watch**. You can paste the whole
  invitation using the paired iPhone keyboard. It expires after five minutes,
  one use, or five attempts. Restart the command for a fresh invitation.
  The Watch verifies access and saves the credential in Keychain.

- **Watch shows Connect OpenAI or asks for a URL and code after recording.**
  Start the gateway with the compatibility option:

  ```sh
  .venv-ambient/bin/python scripts/ambient-gateway.py --backend hermes --watch-settings voice.example.com
  ```

  Enter the two values printed in the terminal into the Watch. Choose
  **Verify and save** if available. Older builds offer **Remember code**
  when you send a clip.

Both commands keep the gateway running in the foreground. If you already
run this gateway as a service, use its existing access code and URL with
the installed Watch, or use the setup option the next time you start the
service interactively. The gateway asks privately for the Ollama key when
`OLLAMA_API_KEY` is unset. It uses `CRONICLE_AMBIENT_ACCESS_CODE` if set,
otherwise the setup commands generate and reuse an owner-only credential at
`~/.config/cronicle/ambient-access-code`. This single-owner credential works
on each paired device. To revoke access, rotate the gateway credential,
restart the gateway, and pair the devices you want to keep.

Pairing checks connectivity without audio or provider usage. For a live test,
record “I will water the basil,” tap **Send clip**, and check the proposed
task before approving it. A connection error points to the HTTPS address,
certificate or route. A 502 after sending a clip points to host-side
transcription or Hermes inference.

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
bodies and authorization headers from proxy logs. Use **Manual gateway setup** for a custom HTTPS path.

## What Hermes stores, and where

| State | Where it lives | Authority |
| --- | --- | --- |
| Tasks, commitments, time, readiness, stock, observations | Cronicle volume (Taskwarrior, Timewarrior, SQLite) | Authoritative for the Hermes CLI path |
| Authorized mobile task changes | Current iPhone or Watch local storage | Device-local; not synchronized with Docker |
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
