# Development backlog

Research evidence and proposed experiments live in the
[product research journal](product-research/README.md).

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


## Readiness and participation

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
