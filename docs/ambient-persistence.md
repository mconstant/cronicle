# Ambient persistence candidate

December 19, 2026 · Development handoff for the December 18 P0 report

The engineering session used Codex (GPT-6). The runtime did not expose separate Intelligence or Speed settings.

## What failed

A maintainer reported several meaningful voice updates missing from Basic Memory until manual catch-up. A subsequent partial read-back was described as broader verification. There was no original host event stream, tool-call trace, pending-operation receipt or complete before/after snapshot supplied with the report. The personal records were not used in this investigation.

| Stage | Evidence and uncertainty |
| --- | --- |
| Host delivery and interpretation | Conversational acknowledgment shows a response occurred. It cannot identify which finalized clauses Cronicle received or classified. This is the earliest unresolved boundary. |
| Eligibility and authorization | At the audited revision, both installed skills and the copied chat prompt held Ambient proposals until exit and approval. This could suppress invocation for a clear, authorized update. It is a reproducible contract defect and a possible cause of the incident. |
| Invocation and journal creation | A conversational host can return a response without a storage tool call. A cloud recovery job sees only work that reached its project. There is no evidence of a pending entry for the original turns. |
| Destination write | Catch-up succeeding shows the connection could write later. It gives no receipt or revision for the original turn. |
| Read-back and closure | The field report establishes that the scope of verification was overstated. A single returned value cannot establish that the authoritative record, every support note and closure all matched. Which original writes, if any, succeeded remains unknown. |

The original checkout was clean on `main` at `57ee02f` (also tagged `watch-beta-v1.14.0`). The latest published product release was [v1.13.0](https://github.com/mconstant/cronicle/releases/tag/v1.13.0). The release's [autosave change](https://github.com/mconstant/cronicle/commit/a784247) added same-turn verification and scheduled recovery. The [subsequent continuity change](https://github.com/mconstant/cronicle/commit/c21f3ae) tightened directed exits and read-back. Neither supplied a reliable conversational execution hook. Of 24 open issues at audit time, [live Ambient](https://github.com/mconstant/cronicle/issues/27), [Watch consent](https://github.com/mconstant/cronicle/issues/23), [cross-device sync](https://github.com/mconstant/cronicle/issues/45), [notes migration](https://github.com/mconstant/cronicle/issues/53) and [simulator relaunch](https://github.com/mconstant/cronicle/issues/55) define important acceptance boundaries.

To reproduce the source conflict at the baseline, inspect `git show 57ee02f:docs/execution-contract.md` and `git show 57ee02f:skills/cronicle-chat/SKILL.md`. The Ambient row explicitly required approval; the Writing section required same-turn autosave of approved changes. The release generator embeds the skill inside the copyable block. The baseline bootstrap checks passed with both rules present. This reproduces the contradictory operator instructions only.

## Execution model

| Independent dimension | Implementation decision |
| --- | --- |
| Interaction | Ordinary, Assistant, Ambient, Silent or Mise en Place controls how much the assistant says. Developer Mode adds a separately authorized feedback stream. |
| Capture | Default AUTO for clear authorized facts. REVIEW requires an explicit decision for each selected proposal. PAUSED prevents capture. Changing modes or policy cannot approve an old proposal. |
| Destination | Keep Taskwarrior for tasks, SQLite for coordination, Markdown for Basic Memory, and the existing device ledger for native tasks. A local receipt speaks only for its named store. |
| Authorization | Scope to the active session, permitted domain and selected destination. Keep preferences across sessions. Reacquire grants after disconnect, expiry or withdrawal. Mic, research, shopping, scheduling and cloud recovery each retain their existing boundaries. |
| Verification | Compare the record ID and every intended field against a fresh read of the actual destination. A multi-note save also requires all named notes, then one read-back of the matching journal closure. |
| Recovery | Store admitted work in the SQLite outbox, device pending entry or existing notes operation journal appropriate to that host. Chat-only context has no durable queue. When only a locator remains or a newer edit conflicts, report the affected record and request review. |

The CLI and native adapter execute the storage step once a qualifying event arrives. ChatGPT Voice and Claude rely on the host to deliver the utterance, the model to classify it, and the connector to accept the operation. The checked-in instructions require invocation before the turn ends. They cannot compel it. Interactive Hermes uses the CLI when its terminal can reach the instance. The mobile Hermes gateway has no personal ledger write tools. See the [capability matrix](capabilities.md) for the scope of each test.

```mermaid
stateDiagram-v2
    [*] --> CAPTURED: finalized event
    CAPTURED --> CLASSIFIED
    CLASSIFIED --> PROVISIONAL: ambiguous or REVIEW
    PROVISIONAL --> REJECTED: dismiss
    PROVISIONAL --> AUTHORIZED: explicit approval
    CLASSIFIED --> AUTHORIZED: AUTO and in scope
    CLASSIFIED --> REJECTED: paused or outside grant
    AUTHORIZED --> CHAT_ONLY: no durable destination
    AUTHORIZED --> PENDING: intent durably admitted
    PENDING --> WRITTEN: apply against expected revision
    PENDING --> CONFLICT: base changed
    WRITTEN --> VERIFIED: every target and field matches
    WRITTEN --> RETRY: uncertain or partial
    PENDING --> RETRY: destination unavailable
    RETRY --> PENDING: inspect under current authority
    VERIFIED --> COMMITTED: verify receipt or journal closure
    COMMITTED --> [*]
```

This is a logical lifecycle. A PAUSED host suppresses admission entirely. The CLI records transition timestamps, reports its closed state as `verified`, and retains the final `COMMITTED` step. SQLite can commit the local mutation and its verification receipt atomically. A Taskwarrior mutation is a separate write and needs read-before-retry. Basic Memory has one revision guard per note. A concurrent writer can still edit a note after verification; the receipt covers the observed revisions, never a permanent guarantee of current state.

## Rollout sequence and exit checks

1. **P0 · Trace the regression.** Establish the baseline conflict and distinguish the earliest unresolved stage from a confirmed write failure.
2. **P0 · Separate preference and authority.** Load policy at activation, scope grants, exercise REVIEW → AUTO and PAUSED → AUTO with pending work, keep Developer observations separate.
3. **P0 · Deliver and verify.** Use stable event/operation/record identities, place intent in durable storage and route through the existing domain writers. Check each cable transition independently.
4. **P0 · Recover and expose failures.** Interrupt before and after writes, revoke during recovery, replay twice, compare every required destination and retain newer corrections.
5. **P0 · Quiet the interaction.** Wait for finalized speech, suppress success narration, keep readiness facts separate from research requests, report a material failure at the first available surface.
6. **P0 · Validate by host.** Run the isolated executable tests and the [live voice procedure](conversational-acceptance.md#active-capture-trials). Record the first missing stage and the coverage of each read.
7. **Release preparation.** Regenerate copyable prompts, check compatibility, and release only the host capabilities with recorded evidence. The candidate is local and untagged.

## Upgrade and rollback

- Back up the entire Docker volume or local data directory while writers are quiescent, including Taskwarrior, Timewarrior and SQLite. Capture tables, operation history, grants and policy are installation-local. Handoff v1 transfers supported canonical records, including packing and decisions. Keep the database backup for pending operations and preferences.
- Existing canonical records keep their IDs. The CLI creates additive capture tables on first use. Existing mobile JSON decodes with optional new fields. For Basic Memory, honor explicit stored REVIEW/PAUSED preferences. Do not reinterpret a legacy batch or generate approval metadata during upgrade. A pre-existing journal operation with insufficient provenance goes to session review.
- To return to review-first behavior, select REVIEW. For a binary downgrade stop admitting events, inspect outstanding work, settle it or record what remains for follow-up, and take a fresh backup. Do not run an older capture status command with queued checkpoints. Older executables and prompts cannot interpret all new record kinds or operate the new outbox. Preserve the newest database, notes and device snapshot. Restore a tested pre-upgrade copy in isolation if necessary; reverting a live volume could discard later corrections.
- Replace copied or pinned activation prompts on each host. The candidate source does not alter a pasted chat or a previously installed cloud-agent note. Compare the user-installed agent template before any explicitly authorized replacement. Retain its prior schedule and permissions.

## Release recommendation

Ship the session contract, CLI and recovery changes together as a minor candidate after container CI. Keep Apple v2 behavior in the beta lane until simulator and physical-device interruption tests pass. Gate claims about automatic ChatGPT Voice and Claude invocation on a live trial in each host. Avoid promising cross-device sync or recovery of pre-journal speech. No version tag, app distribution, image publication or production note migration is part of this handoff.

## December 20 release scope

The v1.14.0 release covers the CLI container and copyable chat activation prompts. The Watch simulator continues to run in CI, and Apple distribution remains in its beta lane. Neither the release tag nor a passing prompt test establishes live voice-host delivery. The December 19 trials below record evidence from that candidate.

## Observability and operational checks

Use `cronicle status` to probe the executable. On entry run `cronicle capture status` to reconcile previously admitted work under valid grants. The latter reports eligible operations, attempts, state counts, callback deduplication, recovery outcomes and mean seconds to durable admission and verified completion. These timings start at CLI admission, after the host delivered and classified a turn. `capture issues` under an active grant identifies unresolved IDs and reasons. `capture inspect` exposes per-operation stages. The acknowledgment guard checks the current revision and counts prevented acknowledgments. Actual spoken false saves are **unknown** to the CLI; the live trial records them independently.

An ordinary `capture end` or grant expiry holds unfinished work. Reauthorization of the same stable session scope and permitted kinds can reconcile it. REVIEW and provisional items still need approval. PAUSED or explicit revocation blocks future delivery and removes outstanding payloads. Grant scopes protect this capture path; the installation owner's ordinary direct CLI access remains independent. The authoritative outbox contains operational data needed for recovery. Diagnostic counts contain no transcripts or record contents.

SQLite serializes cooperating local mutations. Taskwarrior has no revision-conditioned transaction spanning an independent native command and SQLite; the adapter uses stable UUIDs, persistent preflight, fresh native reads and visible conflicts. Use a single active writer for the strongest guarantee. Basic Memory uses a per-note checksum and a compensating recovery journal. Native Apple checks the device-local snapshot and revision within one app process. None of these receipts verifies another device.

## Incremental continuity

In Ambient Mode the host should stay silent for incomplete turns, thinking aloud, quoted or other-directed speech, or an uncertain addressee. Clear, addressed requests can receive a response and authorized, finalized facts can be captured quietly. Research needs a directed request. Explicit silence suppresses spoken feedback. A pause stops admission, and a directed exit, Stop, disconnect, expiry or revocation ends the applicable capture authority. The host determines audible output, microphone state and turn delivery.

The executable accepts `checkpoint` with the regular capture envelope and a `turn` containing `final: true`, `addressee: "cronicle"` and `intent` set to `finalize`, `advance` or `correct`. A missing, ambiguous, speculative or inferred turn yields `ignored` and `speech: "silent"` without an operation. The producer supplies the normalized classification. AUTO commits each eligible operation immediately. REVIEW holds it for explicit approval. PAUSED rejects eligible capture and retires outstanding intents.

Use a stable `record_id` per checkpoint, and separate stable `event_id`, `item_id` and `operation_id` for each change. Use `base_revision: 0` to create. A decision starts with `type: "decision"`, `subject` and `decision`. A development handoff starts with `type: "development"`, `subject` and `summary`. As each detail becomes definitive, `advance` the handoff with its known `next_step`, `verification`, `repository`, `branch`, `commit`, `model`, `intelligence` or `speed`. `correct` replaces fields at the current revision and preserves the earlier version. An explicit `null` can mark an optional development field unknown. Record concise facts and opaque source turn IDs. Keep raw audio and transcripts out of checkpoint storage.

The local CLI trusts the ledger owner. Only issue a session grant after authenticating the owner and getting consent. Keep each owner’s store separate. Never expose the authorize command to an untrusted client. Revoking a grant stops access through that grant. A trusted owner may explicitly reauthorize the session. Revisions merge the supplied fields with the pending proposal. Checkpoint inspection requires a current grant for the same session. Supply a finalized, directly addressed `turn` with the same intent, a new `event_id` and any `item_id` to `capture revise` when changing a staged checkpoint in REVIEW. The verified version cites the revised source and keeps the original operation ID.

SQLite commits the snapshot, provenance and verification receipt together. Every version retains the prior revision token, source event, item and operation IDs, changed field names and the UTC storage time. A corrected decision retains its original record ID. Record and operation history are installation-local. Preserve the SQLite volume to carry that history across process restarts. A chat-only host can carry a handoff only through user-directed export or an authorized, reachable notes project.

After submission, do an independent `capture read` with `kind: "checkpoint"`, `record_id` and `grant_id`. Compare the record ID, every changed field and the returned revision. For a save acknowledgment, use `capture ack` with `operation_id` and the active `grant_id` and require `may_acknowledge_saved: true`. After a newer correction, the acknowledgment guard rejects the older revision, and the same callback still returns its original receipt without adding a version.

After a usage cutoff or offline restart, get a new grant for the same user-selected continuity scope. `capture checkpoints` takes its `grant_id` and returns each latest verified checkpoint and unresolved receipts. Add `record_id` to read that checkpoint's full history and its own unresolved receipts. The read itself makes no record changes. Compare the latest verified version before taking any next action. If there is no receipt for undelivered speech, rely on the last verified version or ask for the missing detail when addressed. A delayed callback keeps the original grant and is rejected if that grant has ended. Recover already admitted work from its existing receipt after fresh authorization.

| Save state | What to report |
| --- | --- |
| Queued or held | The durable local operation has an ID. It is awaiting delivery, retry, or fresh authorization. REVIEW proposals also require explicit approval. |
| Failed | The named destination did not verify. A failed local checkpoint leaves the earlier snapshot intact. |
| Partial | At least one required destination verified and another is pending or failed. This applies when an authorized notes mirror supplements the atomic local write. Use its journal to show each destination and verify closure. |
| Conflicting | A later edit changed the base revision. Keep its verified snapshot and review the conflict before making another write. |
| Verified | The reported checkpoint ID, revision and every changed field matched the named destination on independent read-back. |

The synthetic checkpoint cases in `tests/ambient_persistence.py` exercise eligibility, cutoff, missing final turns, lost acknowledgments, process recovery, concurrent corrections, duplicate callbacks, fresh-session read-back, and the AUTO, REVIEW and PAUSED policies. They establish local behavior for delivered structured events. Voice silence, interruption response and automatic delivery still require validation on each live host.

## Test evidence

### Synthetic and local executable tests

Run from the repository root with Python 3, Taskwarrior and Timewarrior on PATH. All persistence tests allocate their own temporary databases and task stores.

```sh
python3 tests/ambient_persistence.py -v
CRONICLE_FIXTURES="$PWD/tests/fixtures" CRONICLE_SKILLS="$PWD/skills" \
  CRONICLE_ACCEPTANCE="$PWD/tests/acceptance" python3 tests/ledger.py
python3 tests/ambient_gateway.py
python3 tests/ambient_hermes_runner.py
python3 tests/github_backlog.py
python3 tests/ambient_evidence.py --self-test
bash tests/bootstrap.sh
python3 -m behave tests/release --format progress
```

| Check | Candidate result on Linux |
| --- | --- |
| Capture and persistence | 17 tests passed. Independent process reads observed planned/unknown, in progress/unknown, completed 2/2, corrected 1/2. Fresh startup recovered exactly one record. Coverage includes multiple clauses for the same target, callback replay, REVIEW revisions, policy changes, withdrawal, interruption, expiry, a stale worker and two recovery passes. |
| Existing ledger suite | 51 passed with all fixture, skills and acceptance directories enabled. Includes readiness, stock events, commitments, work progress, portable handoffs and notes checks. |
| HTTP gateway, Hermes helper and backlog adapter | 19 gateway, 3 helper and 4 backlog tests passed. Provider calls are simulated. Direct v2 task evidence requires a negotiated client and a complete addressed command. A model proposal cannot promote itself to direct evidence. |
| Evidence validator | Accepted the synthetic four-turn fixture and rejected 15 invalid fixtures, including partial or stale evidence. The validator checks recorded evidence; it does not establish who collected it. |
| Release artifacts | Bootstrap passed, including the expected rejection of a mismatched candidate tag. Three Behave release scenarios passed. Pages built 33 guides and 5 feature files. |
| Native Swift | Shared ledger, policy, direct-command, duplicate, revision conflict and outbox replay assertions passed with Swift 6.2 in Swift 5 mode. Both app source sets and UI tests passed syntax parsing. Gherkin mapped the Watch and phone scenarios. The simulator and audio hardware were unavailable here. |
| Compatibility sample | Created a synthetic task and Developer observation with the v1.13.0 CLI, loaded them with the candidate, added a packing record and reopened the older CLI's reports. The task UUID and observation survived and the candidate could still read the corrected packing count. |

The portable native check is:

```sh
swiftc -swift-version 5 watch/Sources/WatchLedger.swift watch/Sources/AmbientBatch.swift \
  watch/Sources/WatchFeedback.swift watch/Tests/LedgerTests.swift -o /tmp/cronicle-ledger-tests
/tmp/cronicle-ledger-tests
```

### Live Basic Memory connector, synthetic data

Codex ran the following checks manually through the connected tools in a newly created, non-default QA project on December 19. Each write used the revision from a fresh read. Stage names and counts below are synthetic. No production personal records were opened or changed.

| Turn | Ledger | Supporting manifest | Journal |
| --- | --- | --- | --- |
| Plan two cables | planned, packed unknown | 2 required, packed unknown | Exact pending intent and one verified closure |
| Start packing | in progress, packed unknown | in progress, packed unknown | One verified closure |
| Both packed | completed, 2/2 | completed, 2/2 | One verified closure |
| Correct the count | corrected, 1/2 | corrected, 1/2 | One verified closure |

For the correction, execution paused after the ledger write. Independent reads found the ledger at 1/2, the manifest at 2/2 and the journal still open. The manifest was then updated under its expected checksum. Both full records and the journal were read again before closure. Fresh reads on two subsequent reconciliation passes found zero open operations and required zero writes. In a separate stale-revision probe, an old checksum could not append over a newer correction.

A fifth synthetic, session-authority operation named both the ledger and manifest and deliberately remained pending. Two manual runs of the candidate recovery template, installed **without a schedule** in the QA project, each completed with **zero note edits**. An independent read after the second run found the scope probe still open, the four valid closures intact, and 1/2 in both destinations. No `approved_edits` were manufactured for the test. The candidate's positive explicitly approved cloud recovery path still needs a separately authorized live trial.

### Evidence still needed

The connector trial used constructed fixture operations from Codex. It did not exercise a live conversation model interpreting speech, host turn delivery, silent responses, real Hermes orchestration, or an Apple microphone. Run the [host acceptance procedure](conversational-acceptance.md#active-capture-trials) independently on each candidate host. Until it passes, a pre-journal voice omission remains possible. Candidate image tests and simulator UI execution require Docker daemon access and an Apple runner respectively. Neither was available in this checkout.
