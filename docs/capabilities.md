# Cronicle capability matrix

This matrix records evidence by feature and host. A verified skill artifact
means its generated prompt passed checks. Host execution requires separate
evidence.

| Environment | Evidence | Cronicle-owned behavior | Host dependencies and gaps |
| --- | --- | --- | --- |
| Docker CLI and executable agent | Shell and container CI | Taskwarrior tasks, Timewarrior reports, SQLite observations, status, daily JSON, opt-in independent progress, readiness and inventory | Host needs shell access for execution and separate speech or reminder support. No host-specific inference test. |
| Linux with Python, Taskwarrior and Timewarrior | Local functional suite | Same CLI operations and report calculations | Native dependencies require installation. No desktop GUI. |
| Continuous readiness and environmental experiments | CLI tests cover recurrence, change triggers, safe retries, conflicting measurements and verified handoff restore | Routine definitions and events, review reports, manual sensor readings with provenance | No automatic scheduling, device management, corporate system access or sensor feed. Conversational handling is specified in the skill. |
| ChatGPT Voice | Used daily by the maintainer on v1.9 with Basic Memory and Drive (Nov 29–30, 2026); the issues found shaped v1.10. Live v1.10 behavior untested | Conversational workflow instructions, handoff v1, durable notes | Host supplies audio, turn-taking and optional notifications. Silence and persistence beyond the conversation are unverified. |
| ChatGPT or Claude with Basic Memory Cloud | Note format tested by importing a Basic Memory-style ledger; live plugin behavior untested | Ledger and campaign pages in hosted Markdown notes, checksum-guarded writes | Depends on plugin availability by plan and region. Live voice tool calls and long-note rewrites are unverified. Not end-to-end encrypted. |
| Basic Memory save recovery | Live cloud-agent run on a project record verified in Codex | Applied a pending edit, read back its ID and value, and closed the journal entry. Cloud confirmed the hourly schedule. | Automatic recovery requires an enabled project agent and journaled, eligible edits. Voice host invocation is a separate check. |
| Notes checker and migration (`cronicle notes`) | Fixture vaults in the executable suite; read-only preview against the maintainer's real export | Checks identity, one row per asset, nested places, readiness, stale checkpoints, pending operations and uploads; non-destructive migration with rollback | The interpretive part of migration (prose to registers) is done by the chat skill and is untested live |
| Google Drive, Google Calendar and Apple Health plugins (via ChatGPT) | Drive: the maintainer saved a generated image to Drive in a live test. Calendar and Health: prompt checked, live Cronicle behavior untested | Artifacts by campaign and version; `✓` chronicle events; health and sleep as private aggregates | Which Health metrics are exposed, and reads, notes redaction and reminders during a live session, await acceptance. See [Health evidence](health-evidence.md). |
| Claude and other conversational hosts | Prompt checked, host execution untested | Chat-only workflow and snapshot instructions | Tool access, microphone, barge-in and reminders vary. |
| Codex and terminal agents | CLI verified independently of the host | Executable operations when a running instance is reachable | Agent orchestration and tool permission are host-specific. |
| Hermes Agent | Live on Hermes v0.21.3 (macOS) with Ollama Cloud kimi-k2.6, branch image, synthetic data, 2026-11-29. The skill installs from a raw URL. | Activation prompt, commitments, handoff v1, degraded mode | Passed: a commitment recorded with every field and a receipt; recovered in a fresh session and process with no duplicates; with the container stopped, degraded mode declared and no false save; export imported into another ledger, verified, and re-import was a no-op. Glitch: in degraded mode the model wrongly said the skill was missing. Local qwen2.5:7b-65k stopped without calling tools, and qwen3:14b on a 16 GB Mac timed out after 25 minutes. Voice, iPhone and Watch access to Hermes are not built yet (#46). |
| Local LLMs and standalone voice gateways | Untested | Published protocol and CLI can serve as integration references | No bundled voice gateway or independent model compatibility claim. |
| Apple Watch | Simulator tests for Focus Brief and timer persistence, owner confirmed installing v1.4 build 20.1 | Offline task capture through text input, one timer, recording completion, Focus Brief and read aloud. Local JSON in UserDefaults. | System dictation and voice availability vary. The beta captures and reviews ambient session audio with a configured gateway. Live transcription, readiness, and cross-device sync are unverified or unavailable. |
| iPhone | Simulator tests of local workflows and injected transcripts | Standalone task capture and timers in local UserDefaults. One-shot voice draft and typed fallback. | Hardware mic/Bluetooth untested. iPhone TestFlight needs signing. No continuous session, milestones or sync. |
| Android and other touchscreens | Unsupported native UI | Contract applies to a future implementation | No native client shipped. |

## Watch direction

Use the display for session state, mic status, current task, and pending
changes. Turn the Digital Crown to browse tasks or review a proposal, then
tap or use an accessibility action to confirm. Offline Helper should focus on
glanceable work, quick timer transitions and progress increments. A live
Helper or Ambient session needs a verified way to receive speech. The
paired iPhone is a candidate host. Keep the task controls available when
that host is unreachable. See the [Watch acceptance criteria](apple-beta-acceptance.md).

## Conformance evidence

- Readiness and inventory: executable scenario tests cover waiver and
  transition, optional work, unchanged stock, safe replay, count
  reconciliation, and unknown reset dates. Voice host behavior is untested.

- Independent Human Work: synthetic 91-item fixture in the executable
  suite. Replays, corrections, invalid fields, disabled writes, persistence,
  and milestone calculations are tested. Conversational compliance and
  native controls are untested or unavailable.
- Morning household scenario: executable tests cover priority, a future
  note, dependency readiness, active work, and task completion.
- Dishwasher-style passive activity: executable tests keep elapsed
  activity separate from personal recorded time and preserve unknown times.
- Task switching and relaunch: watchOS simulator coverage. iPhone simulator
  covers relaunch and completion, plus speech draft review and fallback.
- Overnight commitments: executable tests show a commitment and all its
  fields in a later day's report from a fresh process.
- Handoff v1: executable tests cover lossless round trip, idempotent
  re-import (including minimal chat-written tasks), conflicts, rejected
  payloads without writes, forged blocks, dangling dependencies, and a
  chat-written fixture. Live ChatGPT and Claude export quality is untested.
- Silent Assistant, switching hosts, and cross-device reconciliation:
  written expectations. No automated host conformance claim.
