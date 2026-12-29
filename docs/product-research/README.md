# Cronicle product research journal

This journal preserves why Cronicle is being built and what changed our
thinking. Use the [development handoff](../development-handoff.md) to resume
work, the [execution contract](../execution-contract.md) for expected behavior,
and the [capability matrix](../capabilities.md) for implementation evidence.
Use the [development backlog](../development-backlog.md) to track work.

| Date | Entry | Scope |
| --- | --- | --- |
| 2026-11-28 | [Engineer-first portable companion](2026-11-28-engineer-first-portable-companion.md) | Philosophy, product hypotheses, architectural discoveries and a proposed study |
| 2026-11-28 | [Assistant frontier](2026-11-28-assistant-frontier.md) | Dated primary-source review and proposed hands-on comparisons |
| 2026-11-29 | [Mise en Place and ambient campaigns](2026-11-29-mise-en-place-and-ambient-campaigns.md) | Readiness, reuse, quiet interaction, and the transition into participation |
| 2026-11-29 | [Neo prior-work assessment](neo-adlc-assessment.md) | Agentic development handoffs, evidence, and possible interoperability |
| 2026-11-29 | [Longitudinal continuity](2026-11-29-longitudinal-continuity.md) | A lost overnight commitment, durable commitments, handoff v1 and Hermes |
| 2026-11-29 | [Lifetime memory prior art](lifetime-memory-prior-art.md) | LLM Wiki, MemGPT/Letta, Hindsight, Honcho and other memory systems |
| 2026-11-30 | [Continuous readiness](2026-11-30-continuous-readiness.md) | Opportunistic maintenance, repeatable checkpoints, and disagreement between sensors |
| 2026-12-19 | [Ambient persistence and recovery](2026-12-19-ambient-persistence.md) | December 18 field evidence, independent capture policy, durable admission and verification scope |
| 2026-12-27 | [Diary integrity and voluntary practice](2026-12-27-integrity.md) | Planned versus eaten, durable decisions and qualitative acceptance |

## Curate a record

Start a new `YYYY-MM-DD-topic.md` with context, a conversation digest,
and a verification status. Add sections for significant observations,
hypotheses, design discoveries, decisions and rationale, alternatives,
questions, proposed experiments, implementation implications, and links
to issues or releases where relevant. Mark maintainer preferences, AI
proposals, accepted decisions, evidence, and superseded ideas explicitly.
For a factual correction or a change in direction, add a dated note or
linked superseding entry so earlier reasoning remains visible.

Write from a sanitized digest. Exclude raw transcripts, credentials,
identifying details, private and third-party conversations, employer and
client details, confidential research, private task history, and personal
financial or medical information. Use synthetic examples when details matter.

## Developer Mode workflow

- **Record this discussion** drafts a dated Markdown entry, with evidence
  labels and links. A draft stays in chat unless repository writing is
  explicitly requested or already authorized.
- **What have we learned?** summarizes relevant entries and identifies the
  evidence behind the main findings.
- **Why did we decide that?** finds the recorded rationale, alternatives,
  and any superseding decisions.
- **Generate a handoff** uses relevant journal evidence alongside the
  implementation state and open backlog. It includes execution settings
  from the [development handoff](../development-handoff.md#recommended-execution-settings).
- **Review our direction** compares past hypotheses with current evidence.
  **What remains unvalidated?** lists open assumptions and experiments.
- **Show the evolution of this idea** traces dated entries and related
  decisions in order, including corrections.

With repository access and explicit authorization for the sanitized entry,
write it alongside its index link. Report the actual state as drafted,
written, committed, or pushed, with the path and commit SHA when available.
Permission to write locally is distinct from approval to publish. Use the
protected pull request workflow for authorized publication. If repository
access is unavailable, provide the complete Markdown and intended path.
Keep sensitive material outside the public repo. A dedicated local-only
journal is an open design question.
