# Cronicle capability matrix

This matrix records evidence by feature and host. A verified skill artifact
means its generated prompt passed checks. Host execution requires separate
evidence.

| Environment | Evidence | Cronicle-owned behavior | Host dependencies and gaps |
| --- | --- | --- | --- |
| Docker CLI and executable agent | Synthetic CLI tests with real Taskwarrior and SQLite on Linux for this candidate | Durable AUTO/REVIEW/PAUSED preference, scoped expiring grants, outbox, stable record and operation IDs, revision checks, recovery and local receipts | Starts after a caller submits a normalized update. Capture status on activation reconciles pending work. Requires a persistent volume. Candidate container CI still required. |
| Linux with Python, Taskwarrior and Timewarrior | Local functional suite | Same CLI operations and report calculations | Native dependencies require installation. No desktop GUI. |
| Continuous readiness and environmental experiments | CLI tests cover recurrence, change triggers, safe retries, conflicting measurements and verified handoff restore | Routine definitions and events, review reports, manual sensor readings with provenance | No automatic scheduling, device management, corporate system access or sensor feed. Conversational handling is specified in the skill. |
| ChatGPT Voice | Historical maintainer use; December 18 field report of missing updates. Candidate prompt extracted and tested | Instructions classify finalized speech, invoke same-turn note tools and verify all destinations | No Cronicle-owned final-turn callback, guarantee of silence, or background writer. Pre-journal outages may leave only chat context. Candidate live audio trial outstanding. |
| ChatGPT or Claude with Basic Memory Cloud | Synthetic multi-note, checksum-guarded connector trial from Codex on December 19 | Ledger, manifest, pending journal and closure checked for each cable transition | Establishes connector mechanics only. Invocation, turn interpretation and reacquisition in ChatGPT and Claude require separate trials. A multi-note operation has no cross-note atomic transaction. |
| Basic Memory save recovery | Historical positive cloud run on an eligible edit. Two candidate manual runs in an isolated project each completed with zero edits and left a session-only operation pending | Reconciles an explicitly approved complete set of eligible literal edits. Session-only AUTO and ledger operations await a suitably authorized session | Requires a durable journal and agent in the intended project. No access to closed voice/chat context. Legacy entries without the new full authorization evidence require session review. |
| Notes checker and migration (`cronicle notes`) | Fixture vaults in the executable suite; read-only preview against the maintainer's real export | Checks identity, one row per asset, nested places, readiness, stale checkpoints, pending operations and uploads; non-destructive migration with rollback | The interpretive part of migration (prose to registers) is done by the chat skill and is untested live |
| Personal Sites plugin (experimental) | Owner-reported synthetic invocation in personal ChatGPT web text, owner-private publication and an outbound HTTPS nonce verified from Vultr | Hosted D1 delivered one synthetic request to the Vultr fixture diary with a matching receipt. Lost-ack replay passed locally. The persistent Vultr worker subsequently acknowledged a live request with a validated diary entry ID | Visual diary confirmation and a physical Health check require owner evidence. See the [per-surface evidence](integrations/chatgpt-water.md#sites-capability-matrix). |
| [Checkpoints](ambient-persistence.md) | Synthetic cutoff, replay, conflict and restart tests | Versioned decisions and development handoffs in the local capture journal | Host delivery, audible silence and remote mirrors require separate verification. |
| [Gems](gems.md) | Synthetic CLI and handoff tests | Optional contextual practice, shared experiences and qualitative reflections | No participant study or automatic advancement. |
| [Diary integrity](product-research/2026-12-27-integrity.md) | Local MCP, D1, worker and patched diary | Plans, native supplement doses, target previews and scoped changes | Watch logging is outside this release. Device sync and private deployment unverified. |
| Conversational nutrition on the existing private Site (feature branch) | Synthetic catalogue, meal, beverage, day, revision and removal operations in the bridge and patched diary | Separate nutrition grants, leased delivery, diary read-back and native daily export payload | Production nutrition deployment, private draft import and physical-device source verification await owner approval and access. [Runbook and acceptance](integrations/chatgpt-nutrition.md). |
| Remote custom MCP hydration tool → OpenNutrition → Apple Health | Synthetic MCP authorization and diary integration tests | One water-only token, per-drink retry receipt and native daily Water export | Live workspace connection and physical-device sample need owner verification. [Setup and acceptance](integrations/chatgpt-water.md). |
| Google Drive, Google Calendar and Apple Health plugins (via ChatGPT) | Drive: the maintainer saved a generated image to Drive in a live test. Calendar and Health: prompt checked, live Cronicle behavior untested | Artifacts by campaign and version; `✓` chronicle events; health and sleep as private aggregates | Which Health metrics are exposed, and reads, notes redaction and reminders during a live session, await acceptance. See [Health evidence](health-evidence.md). |
| Claude and other conversational hosts | Candidate prompt packaging tested. Live Claude session pending | Same capture policy and notes protocol when a project connector is available, otherwise chat-only | Tool invocation, permissions, voice availability and silent output belong to the host. |
| Codex and terminal agents | CLI verified independently of the host | Executable operations when a running instance is reachable | Agent orchestration and tool permission are host-specific. |
| Hermes Agent | Historical live v0.21.3 CLI trial verified commitments across a reset. Candidate activation, CLI and synthetic gateway checks | Shell-enabled agent invokes the same Docker capture path. Mobile clip gateway performs limited transcription/classification and returns results to the device | Invocation still depends on the agent. Gateway mode cannot write the Docker ledger. A candidate live Hermes session remains open. |
| Local LLMs and standalone voice gateways | Reference gateway HTTP and provider boundaries tested with synthetic transcripts and stubbed providers | Explicit clip transfer, negotiated direct task or review response | Live transcription and model behavior require host testing. An HTTP response alone confirms no device write. |
| Apple Watch | Candidate shared Swift ledger, replay checks and UI source. Prior simulator evidence covers older workflow | Device-local task outbox and revision-checked read-back for one supported direct command in an authorized clip. REVIEW and PAUSED available | Requires explicit microphone start and Send. Open-ended speech and legacy responses go to review. No Basic Memory sync. Candidate simulator and real-device run pending. |
| iPhone | Same shared Swift code and synthetic checks; earlier simulator coverage for typed/voice and relaunch workflows | Local task capture, direct-command outbox, policy preference, review fallback and independent local timers | Explicit Start and Send. No always-listening hook or cloud sync. Candidate UI, interruption behavior and hardware mic need Apple testing. |
| Android and other touchscreens | Unsupported native UI | Contract applies to a future implementation | No native client shipped. |

Detailed [test commands, results and rollout limits](ambient-persistence.md) accompany this matrix.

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
