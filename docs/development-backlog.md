# Development backlog

Research evidence and proposed experiments live in the
[product research journal](product-research/README.md).

- **P0 · Investigate any unexplained intake before release.** Verify private record identity across the native client, outbox, queue and diary. Review legacy plans separately. See [candidate evidence](product-research/2026-12-27-integrity.md).
- **P0 · Verify ambient persistence on each voice host.** Run the [synthetic host trials](conversational-acceptance.md#active-capture-trials) against the candidate, including fresh-session read-back and interruption before the journal. Track field-stage evidence in [issue 27](https://github.com/mconstant/cronicle/issues/27).
- **P0 · Verify live Silent Assistant.** Exercise explicit mode transitions,
  partial utterances, unrelated speech, no-op turns, completion evidence,
  and Independent Human Work on a real voice host. Record host and model
  versions, missed updates, acknowledgments, and incorrect interruptions.
- **P1 · Portable execution and restoration.** Define a shared event envelope
  and a validated snapshot/restore protocol with stable identities. Compare
  Taskwarrior/SQLite and Swift outcomes on the same fixture before claiming
  parity. Include explicit timer boundary provenance and local-day reporting.
- **P1 · Watch Assistant.** Prototype opt-in voice sessions with a visible
  connection/mic state. Validate stop, connection recovery, and review on a
  physical Watch. Keep the display and Digital Crown acceptance criteria.
- **P1 · Native administrative controls.** Add defer, increment/correct
  progress, milestone review, and portable reports to Watch and iPhone.
  Verify the same 91-item scenario. Verify signed iPhone TestFlight when
  its App Store Connect record and provisioning profile are available.
- **P2 · Host expansion.** Verify chat snapshot restoration and cross-host
  handoff, then test local LLM/voice gateways and additional touchscreen UIs.
  Specify conflict handling before shipping synchronization.
- **P2 · Reporting.** Add Markdown and compact native renderers against
  the canonical JSON corpus. Add coverage windows before reporting
  untracked time. Carry unknown and estimated values through every renderer.


## Durable continuity and lifetime memory

v1.8.0 shipped durable commitments, handoff v1 and the Hermes activation
prompt. Deferred work:

- [iPhone and Watch voice and text client backed by Hermes (#46)](https://github.com/mconstant/cronicle/issues/46)
- [Knowledge wiki layer (#34)](https://github.com/mconstant/cronicle/issues/34) · [Deterministic knowledge lint (#35)](https://github.com/mconstant/cronicle/issues/35)
- [Proposal-only consolidation (#36)](https://github.com/mconstant/cronicle/issues/36) · [Memory provider interface and Hindsight (#37)](https://github.com/mconstant/cronicle/issues/37)
- [Event journal and bitemporal fields (#38)](https://github.com/mconstant/cronicle/issues/38) · [Timewarrior intervals in handoffs (#39)](https://github.com/mconstant/cronicle/issues/39)
- [Lifetime archive and restore (#40)](https://github.com/mconstant/cronicle/issues/40) · [Retention and forgetting (#41)](https://github.com/mconstant/cronicle/issues/41)
- [Memory prompt-injection test (#42)](https://github.com/mconstant/cronicle/issues/42) · [Lifetime campaigns (#43)](https://github.com/mconstant/cronicle/issues/43)
- [Finish prior-art review (#44)](https://github.com/mconstant/cronicle/issues/44) · [Cross-device sync (#45)](https://github.com/mconstant/cronicle/issues/45)

## Readiness and participation

- Validate health and sleep with a live host, then scope Apple HealthKit
  capture and activity timeline alignment. [Acceptance fixtures](health-evidence.md)
- Evaluate an opt-in environmental sensor adapter against manual
  observations. Compare sensor placement and time before inferring a trend.
- Verify notes-to-native reconciliation with a reviewed backup and fixture
  round-trip before enabling synchronization. [Existing migration work](https://github.com/mconstant/cronicle/issues/53)

- [Spatial manifests and container relocation (#24)](https://github.com/mconstant/cronicle/issues/24)
- [Campaigns and shared references (#25)](https://github.com/mconstant/cronicle/issues/25)
- [Reusable templates, procedures and replenishment (#26)](https://github.com/mconstant/cronicle/issues/26)
- [Live ambient acceptance and voluntary shared work (#27)](https://github.com/mconstant/cronicle/issues/27)
- [Opt-in GitHub Projects and agent handoff adapter (#28)](https://github.com/mconstant/cronicle/issues/28)
- [Glanceable Watch readiness (#29)](https://github.com/mconstant/cronicle/issues/29)
- [Watch audio transcription and provider consent (#23)](https://github.com/mconstant/cronicle/issues/23)

## Product research

- **P1 · Test value in ordinary use.** Recruit a small volunteer cohort
  across engineering and nontechnical backgrounds. Compare attention spent
  maintaining the system, recovery after interruptions, report accuracy,
  and voluntary return over roughly two weeks.
  [Study outline](product-research/2026-11-28-engineer-first-portable-companion.md#proposed-experiment)
- **P1 · Compare voice hosts and quiet status.** Run the same synthetic
  session on available hosts. Compare muted or non-spoken status with
  spoken acknowledgments and verify writes with receipts. Apply findings
  to the existing Silent Assistant and Watch work.
  [Frontier review](product-research/2026-11-28-assistant-frontier.md#what-to-test-first)
- **P2 · Evaluate local-only research notes.** Test whether a private,
  user-owned Markdown directory is enough before adding a journal storage
  feature. Keep publication an explicit step.

## Voice and continuity follow-up

| Work still open | Shipped foundation and related work |
| --- | --- |
| Durable reminders | The ledger tracks pending requests and provider receipts. A scheduler, retry worker, provider reconciliation and delivery after the host exits need an adapter. |
| Watch capture and reports | Local recording, review and Focus Brief shipped. [Gateway setup PR #31](https://github.com/mconstant/cronicle/pull/31) and [phone clip transcription PR #22](https://github.com/mconstant/cronicle/pull/22) cover parts of [#23](https://github.com/mconstant/cronicle/issues/23). Physical checks, portable reports and [glanceable readiness #29](https://github.com/mconstant/cronicle/issues/29) remain open. |
| Personal calendar | The CLI produces a calendar chronicle and the chat skill describes approved writes. Verify opt-in calendar selection, provider event read-back and replay before claiming live logging. |
| Inventory | Asset and location registers, manifests and replay-safe stock shipped. Container relocation and portable inventory reconciliation continue in [#24](https://github.com/mconstant/cronicle/issues/24) and [#45](https://github.com/mconstant/cronicle/issues/45). |
| Private health sync | Approved aggregate and deletion guidance shipped. Native HealthKit permission, revocation, private sync and device validation remain open. |
| iPhone, host and backlog adapters | [PR #56](https://github.com/mconstant/cronicle/pull/56) shipped foreground Ambient Helper, explicit Send, review and Hermes processing. Accepted changes are local to the phone. [#46](https://github.com/mconstant/cronicle/issues/46) tracks the connected client. [PR #18](https://github.com/mconstant/cronicle/pull/18) reads GitHub backlog data. Live voice-host acceptance remains in [#27](https://github.com/mconstant/cronicle/issues/27) and simulator relaunch reliability in [#55](https://github.com/mconstant/cronicle/issues/55). |
