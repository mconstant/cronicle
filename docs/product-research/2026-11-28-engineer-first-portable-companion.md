# Research journal — 2026-11-28 — Engineer-first portable companion

> Terminology update: Assistant Mode and Silent Assistant are the current
> names for Helper Mode and Silent Helper. This entry preserves the terms
> used in the original discussion.

## Context and conversation digest

The maintainer and conversational AI explored whether Cronicle solves a real
problem beyond familiar task and time management features. The conversation
drew on maintainer dogfooding with ChatGPT Voice during ordinary physical
work. This is a curated record of the reasoning. The
[dated frontier review](2026-11-28-assistant-frontier.md) tracks follow-up
research about adjacent products.

## Observations and evidence

- **Maintainer observation.** In the reference voice session, conversational
  pacing, contextual inference, interruption recovery and work summaries made
  tracking feel less separate from doing the work.
- **Implementation evidence gap.** No running Cronicle backend was verified
  in that session. Speech recognition and synthesis, pacing, memory,
  reasoning, reminders and rich displays are host or model capabilities
  where available. A persuasive report alone proves neither persisted
  state nor measured time.
- **Market evidence gap.** The project has meaningful maintainer dogfooding.
  Adoption, preference among other users, and commercial demand remain
  unvalidated.

## Accepted philosophy

**Engineer-first, not engineer-only.**

Built by engineers, for engineers, and designed so that nobody needs to be
an engineer to benefit from it.

Keep the internals powerful, transparent and hackable. Preserve the CLI,
terminal, Docker and self-hosted paths, executable skills, scripting,
inspectable state, open formats, diagnostics, bring-your-own-model direction
and interoperability. Make the everyday experience calm through simple
installation, sensible defaults, conversational onboarding, voice and touch
controls, glanceable reports, wearables, understandable privacy settings, and
reliable export and recovery. Aim for equivalent domain behavior and
compatible data. Audience-specific interfaces can expose different controls
while retaining the same underlying capabilities.

## Product hypotheses

Traditional task management usually asks people to plan, perform the work,
and update the system. Cronicle's hypothesis is that capture, adaptation and
reporting can happen alongside work. Success means spending less attention
maintaining a representation of life.

Conversational productivity, executive-function support, ambient assistance,
human activity tracking, deterministic time accounting, hands-free and wearable
interaction, user-owned data, interchangeable intelligence, and open-source
engineering are established ideas or categories. Their combination is the
differentiation hypothesis.

**Human agency is a product decision.** Cronicle can support initiation,
priorities, progress, elapsed time, recovery from detours, accountability,
quiet companionship and administrative records. Silent Helper reduces
unnecessary interruption. Independent Human Work gives users a way to
preserve responsibility for the substance of an assignment. Its rule applies
even when a capable model could answer.

## Architecture and channel decisions

- Prompt portability can preserve instructions. Application portability
  also requires state, operations, clocks, and reproducible outcomes.
- The discussion distinguished prompt-only use, a portable executable
  skill, and a full native backend. Those are deployment ideas. Current
  runtime labels are **conversational**, **executable**, and **native
  on-device**, as defined in the [execution contract](../execution-contract.md).
  A portable executable distribution remains a development milestone.
- Distinguish executable code, behavioral instructions, host capabilities,
  LLM inference and explicit user input. Label measured, reported,
  estimated, unclassified and unknown times as evidence permits. Confirm
  code execution, durable writes and reminder scheduling from receipts.
- Extend deterministic behavior through structured events, idempotent
  processing, portable persistence, canonical reports, capability discovery,
  and only the adapters required by real channels. Keep Taskwarrior and
  Timewarrior where they fit. Test equivalent results across channels.
- Target ChatGPT Voice and other conversational hosts, Codex and terminal
  agents, local LLMs, Watch, iPhone, Android, Linux, touchscreens, standalone
  voice and non-LLM clients. A common minimum should support quick capture,
  current activity, start/pause/resume/complete, next actions, priorities,
  blockers, a daily report and portable state. Add natural conversation,
  rich reporting, notifications, sync and ambient assistance where supported.
- Watch Helper remains an acceptance target. The shipped Watch app has
  offline tasks and timers, one-shot system input and Focus Brief. Live
  Helper and Ambient are pending. Preserve glanceable state, display and
  Crown interactions in the [Watch design](../apple-beta-acceptance.md#watch-voice-session-design).

## Alternatives and strategic risks

A separate premium engineering edition would split the domain and create
artificial user restrictions. A single identical interface for every
channel would waste device affordances. An automation-only assistant would
lose the human-work boundary. Keep sophisticated internals and offer
channel-specific surfaces over consistent behavior.

Watch for overengineering, premature platform breadth, and an unfocused
feature collection. Host behavior can change, and native providers can absorb
features. Configuration burden and ambient privacy can undermine adoption.
Mistaken accounting can undermine trust. The engineering culture matters,
and the hardest architectural problem may still be less important than a
small change that helps someone return to interrupted work.

## Proposed experiment

Recruit five to ten consenting volunteers, including engineers and
nontechnical users, for about two weeks of ordinary use. Let people start
without learning the architecture. Use their current tool or workflow as a
baseline. Keep sensitive task content out of shared records.

Measure voluntary daily use and sustained use near the end of the trial.
Record time to initiate a task, time spent maintaining the system, report
accuracy against participant-confirmed events, interruption recovery,
onboarding completion, channel handoffs, and preference over the previous
workflow. Ask why people returned or stopped using it. The trial is a
proposal and would inform product direction rather than prove market demand.

## Open questions and possible identities

Will people prefer a quiet helper once novelty fades? Which handoff between
voice, Watch, and desktop saves meaningful time? What portable representation
preserves provenance without making capture burdensome? Which material
belongs in a local-only research journal?

Cronicle could remain a powerful personal tool, become an open-source
executive-function companion, serve as a reference architecture for portable
AI-native apps, become an accessible consumer productivity product, or
support an ecosystem of alternative interfaces. Those outcomes can coexist.
Commercial success is optional.

## Verification status

The reference voice experience is a maintainer observation. The
[v1.5.0 release](https://github.com/mconstant/cronicle/releases/tag/v1.5.0)
independently verifies executable provenance, report output and synthetic
administrative milestones, plus the documented native simulator scenarios.
Live cross-host behavior and broader value remain unverified. See the
[capability matrix](../capabilities.md) and [backlog](../development-backlog.md).
