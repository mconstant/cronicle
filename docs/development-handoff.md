# Resume Cronicle development

Open this file in a voice-capable coding agent, or paste the prompt below.
An agent with access to your checkout can inspect, edit, and test. A voice
agent without shell access can still discuss decisions and acceptance criteria.

```text
Help me continue development on Cronicle by voice. Read the development handoff
at https://github.com/mconstant/cronicle/blob/main/docs/development-handoff.md
the README, and linked product research when relevant. Use the recommended
execution settings for the work. If you have a checkout, inspect its status, branch, recent
commits, and relevant files. Check CI and releases before reporting what passed
or shipped. If you only have voice or chat, tell me what you can verify.

Give me a short recap of the current state and the next pending check. Then
ask what I want to work on. Treat brainstorming as discussion until I ask you
to implement. Use Ponytail and Obra's Superpowers if available. Keep changes
small, verify them, and tell me what remains untested. Pause before publishing
a release unless I've authorized it.
```

## Current persistence work

The [December 19 candidate handoff](ambient-persistence.md) records the December 18 field regression, implementation decisions, test results, remaining live-host checks and rollback procedure.

## Project knowledge

Read the [product research journal](product-research/README.md) for dated
discoveries and rationale, the [execution contract](execution-contract.md)
for expected behavior, and the [capability matrix](capabilities.md) for
verified support. The [development backlog](development-backlog.md) is the
shared repo priority list. Run `cronicle report unresolved` against a
configured executable ledger for that installation's Developer Mode
observations. State the source when presenting a backlog report and keep
installation-specific observations private unless publication is authorized.

## November 30 reconciliation

| Area | Shipped in v1.10.0 | v1.11 scope |
| --- | --- | --- |
| Readiness and inventory | A readiness plan can become sufficient and transition to participation. Stock events support idempotent corrections. The notes checker understands nested locations and one record per asset. | Reusable opportunistic, recurring, and event-driven routines. Keep correction history in its existing store. |
| Environmental experiments | Notes can hold user-reported context. | Manual baseline, intervention and follow-up measurements with explicit sources, locations, units and timestamps. Automatic sensors await an adapter. |
| Health and sleep | Chat skill guidance for private use of host Health data and a wind-down practice. | [Verification and acceptance guide](health-evidence.md). Native reads, permission handling, and a joined activity timeline still need implementation and device validation. |
| Continuity | Notes and the executable ledger have versioned handoffs, non-destructive note migration, and verified import receipts. Claude Code shipped this foundation. | Routine and observation records round-trip through the existing schema. Verify upgrades with a synthetic v1.10.0 volume. Personal notes reconciliation and native synchronization require separate evidence. |
| Voice | Authorized capture, explicit completion, silent acknowledgments where supported. | Clarify handling of thinking aloud and speech addressed to another assistant. Verify quiet behavior with a live host. |

The [readiness guide](readiness.md) covers workday and financial checkpoints
that keep detailed records in their authorized tools. The public
[research entry](product-research/2026-11-30-continuous-readiness.md) uses
generic examples and synthetic measurements.

## Recommended execution settings

Include the model variant, Intelligence, and Speed in every development
handoff. These are provisional Codex selections for the receiving agent.
Cronicle-specific model benchmarks are still open. Use the requested
settings when supplied and disclose any substitutions.

| Work | Model | Intelligence | Speed |
| --- | --- | --- | --- |
| Routine implementation | 6.2 Sol | Medium | Standard |
| Major implementation | 6.2 Sol | High | Standard |
| Complex architecture | 6.2 Astra | High | Standard |
| Independent review | 6.2 Astra | High | Standard |
| Deep security investigation | 6.2 Astra | Extra High | Standard |

## Historical session digest

- Cronicle is an independent Docker project based on the workflow we liked
  in Jig. Its interactive view puts Tasksh below a live Timewarrior summary.
  Taskwarrior and Timewarrior share a persistent volume across container
  replacement. Voice and terminal should work with the same instance.
- The agent skill lives in `skills/cronicle/SKILL.md`. Starting work in
  conversation can create the task if needed and start timing. “I'm done
  for now” stops timing and leaves the task open. An explicit completion
  closes it. Use Taskwarrior UUIDs for task identity.
- Planning borrows from David Allen's Getting Things Done. Capture quickly,
  clarify the next concrete action, group related tasks in projects, and
  surface what's ready. Record genuine prerequisites as native dependencies.
  Completing a prerequisite can unblock another task. Stopping its timer
  leaves the dependency in place.
- Keep native terminal reports available verbatim in chat. In voice,
  summarize task names, meaningful statuses, and durations in ordinary
  language. The agent needs shell and Docker access to operate the app.
- The Docker integration suite checks persistence, dependencies, timer
  recording, and backfill. GitHub Actions runs it before publishing.
  See `.github/workflows/container.yml` and `tests/container.sh`.
- Release tags follow `vMAJOR.MINOR.PATCH`. A release prompt pins the skill
  commit and image digest. The README on main links to the latest release
  and includes a tested fallback. Check data compatibility and back up
  the volume before rollback.
- At the time of the original session, main CI had passed and the first
  tag-triggered release was pending. Later releases exercised that path.
  Use the capability matrix and current CI for today's evidence.

When a decision changes, write a dated follow-up in the research journal.
Update the capability matrix and backlog as evidence changes. Keep account
details, credentials, and raw voice transcripts out of the public handoff.

## Commit and release notes

Use Conventional Commit subjects, such as `feat(skill): explain blocked tasks`
or `fix(container): include the Timewarrior hook`. For user-facing changes,
add a body explaining why the change was made. The pull request check
validates new commits. GitHub Releases include the commit hash, Git author,
subject, and any body since the preceding release.

## Readiness and prior work

Use the [readiness guide](readiness.md) for the current lifecycle and
stock event contract. The [Mise en Place research entry](product-research/2026-11-29-mise-en-place-and-ambient-campaigns.md)
records the original qualitative evidence. The
[Neo prior-work assessment](product-research/neo-adlc-assessment.md)
suggests an opt-in development handoff integration.

## Container release version preflight

The v1.12.0 container reported v1.11.0. Release preparation accepted a valid-looking tag, and the published-image smoke test caught the mismatch after upload. The v1.13.0 source already reports its matching version. The tag workflow now compares the requested tag with the checked-out CLI in its existing release-notes preflight, before registry login or upload. Run this same command from the intended revision before creating a tag.

```sh
bash scripts/release-notes.sh "$intended_tag" unused "fixture@sha256:$(printf '%064d' 0)" >/dev/null
```

If the intended tag is still unused, correct the source through review and rerun the preflight for that version. If the tag already exists, prepare a new version. Previous image digests and tags keep their identities. No ledger migration or mobile version change is involved. A container rollback uses the last verified image digest and the existing data volume. Validate status and version after replacement. This change is awaiting release.

The regression exercises matching and mismatching versions. Install dependencies with `python3 -m pip install -r tests/release/requirements-release.txt` and run `behave tests/release/release-version.feature` from the checkout. The existing container CI also exercises both cases in `tests/bootstrap.sh`. [Issue 57](https://github.com/mconstant/cronicle/issues/57) · [Pilot PR](https://github.com/mconstant/cronicle/pull/61) · [Historical failed run](https://github.com/mconstant/cronicle/actions/runs/47183739663) · [Regression scenario](../tests/release/release-version.feature)
