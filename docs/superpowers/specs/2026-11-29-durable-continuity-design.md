# Durable continuity and Hermes activation — design

**Date:** 2026-11-29 · **Target:** v1.8.0 · **Source:** maintainer handoff
"Lifetime Memory, Compounding Knowledge and Hermes Agent Integration" (P0 slice)

## Why

Dogfooding on 2026-11-28/29: the maintainer ran the chat skill in ChatGPT
voice, Helper (Assistant) Mode. Within a ~6-hour session it worked well.
Between sessions nothing carried over, so a Saturday plan for Sunday paid
work (counterparty, compensation, scope, date, restrictions) was gone on
Sunday. Markdown handoffs to Claude, made when voice credits ran out, also
lost detail.

Two root causes:

1. **The chat tier has no durable store.** The conversation is the ledger.
   Nothing can fix that inside ChatGPT voice alone.
2. **The export is loose prose.** `skills/cronicle-chat/SKILL.md` asks for
   "a copyable Markdown snapshot of the approved tasks, dependencies, notes,
   and work entries". There are no required commitment fields, no stable IDs
   and no counts, so the producing model compresses and the receiving model
   cannot detect loss.

## Goals (this release)

- A commitment carries counterparty, scope, compensation, planned date,
  estimate and restrictions in durable storage, and every daily report shows
  every open commitment regardless of the day or readiness filters.
- One strict, human-readable handoff format that ChatGPT, Claude and the
  executable all produce and consume. Import checks it, is idempotent by
  stable ID and reports conflicts instead of overwriting.
- Hermes Agent as the first durable host: the existing skill installs in
  Hermes, and a maintained activation prompt discovers real state, verifies
  writes and enters a declared degraded mode when it can't.
- Chat-only sessions say up front that state lives only in that chat.
- A prior-art review with honest maturity and license data, plus
  acknowledgments.
- Every handoff item not built here becomes a tracked GitHub issue.

## Non-goals (deferred to issues)

Knowledge wiki, consolidation/"dreaming", memory-provider interface,
Hindsight/Honcho integration, bitemporal history, event journal, 50-year
archive tooling, encryption, CRDT sync, retention/forgetting propagation,
benchmark corpus beyond the regression tests below.

## Anti-goals

- Claiming persistence that didn't happen. No "saved" without a command
  receipt.
- A second source of truth for tasks. Taskwarrior UUID stays task identity.
- Turning on an external memory provider or sending personal data anywhere
  without explicit approval.
- Advertising deferred capabilities as shipped.

## Design

### 1. Commitments: Taskwarrior task + coordination metadata

A commitment is a task that matters, plus context. Reuse what exists: the
task lives in Taskwarrior (UUID, due/scheduled date, status). `task-meta`
gains an optional `commitment` object:

```json
{"id": "<task uuid>", "commitment": {
  "state": "tentative|accepted|declined|fulfilled",
  "counterparty": "…", "scope": "…",
  "compensation": {"amount_minor": 15000, "currency": "USD"},
  "estimated_minutes": [120, 180],
  "restrictions": ["…"]}}
```

State transitions are explicit. `tentative → accepted` is the promotion the
incident missed. `fulfilled` requires the task to be completed. Unknown
compensation or estimate is omitted, not guessed.

`report daily` gains a top-level `commitments` list: every pending or waiting
task with commitment state `tentative` or `accepted`, sorted by due date,
each flagged `overdue`, `due_in_window` or `upcoming`. The list is never
clipped to the report day. The text renderer prints it first. A new
`report commitments` returns the same list.

### 2. Handoff format v1 (`cronicle export` / `cronicle import`)

A UTF-8 Markdown file:

1. A human summary: version, exported_at, counts, open commitments with all
   fields, active timer, and what the format does not carry.
2. One fenced ```` ```json cronicle-handoff ```` block with
   `{"format": "cronicle-handoff", "schema_version": 1, "exported_at",
   "source": {"tier", "host"}, "tasks": [Taskwarrior export rows],
   "records": [{"kind","id","data"}], "manifest": {"counts": {...},
   "ids": {...}}, "not_included": ["timewarrior_intervals", ...]}`.

The JSON block is authoritative and the summary is derived. Import:

- Validate format and schema version, and require the manifest to match the
  payload.
- Tasks go through `task import`, which is idempotent by UUID. Before
  importing, compare against existing tasks: if missing, insert. If
  identical, skip. If different and the local `modified` is newer or equal,
  report a conflict and skip.
- Records use the same three-way rule on `(kind, id)`.
- Unknown record kinds and unknown fields are preserved and reported.
- Print a JSON receipt (`inserted`, `unchanged`, `conflicts`, `unsupported`)
  and re-read the store to verify that the manifest's IDs exist.

Timewarrior intervals are listed under `not_included` in v1 and become an
issue.

The chat skill emits the same file by hand: it gives each task a UUID v4
when it is created, so IDs survive every hop. On restore it compares the
manifest counts and says aloud if anything doesn't match.

### 3. Chat skill changes

- The first reply in a fresh session states: "State lives only in this chat.
  Say 'Export Cronicle' before you leave, or use a durable host."
- Capture commitments with the same fields, and ask for a missing date or
  counterparty once.
- Replace the export paragraph with the v1 format, including an example.

### 4. Hermes Agent

- The skill is installed with
  `hermes skills install https://raw.githubusercontent.com/mconstant/cronicle/<tag>/skills/cronicle/SKILL.md`
  (pinned by tag). There is no second skill spec. Small Hermes notes are
  added to the same SKILL.md only where behavior differs.
- Storage stays the existing `cronicle` Docker volume, reached through
  `docker exec cronicle cronicle …` from Hermes' terminal tool.
- Native Hermes memory holds only a bootstrap note: where Cronicle lives,
  how to reload the skill, and the fact that Cronicle is authoritative. It is
  written only after the user approves.
- `prompts/hermes-cronicle-activation.md` is the handoff's contract trimmed
  to the skill's real modes (Assistant, Silent Assistant, Ambient, Mise en
  Place, Developer, Independent Human Work; Helper Mode is accepted as the
  legacy name). It runs `cronicle status`, `report commitments` and
  `report daily`, then prints the activation report. If Docker or the
  container is missing, it declares conversational-tier degraded mode.
- `docs/integrations/hermes-agent.md` covers setup, the privacy note on
  memory providers (`hermes memory status`; none are enabled by default),
  and recovery after a session reset or restart.

### 5. Docs

- `docs/product-research/lifetime-memory-prior-art.md`: each candidate in
  the handoff §3 with source, license and latest release (verified with the
  GitHub API), architecture in a paragraph, transferable idea, and a
  recommendation (adopt, experiment or reject). Verified facts are kept
  apart from claims.
- Acknowledgments, README, capability matrix, backlog and a research journal
  entry, plus a GitHub Pages refresh through the existing build.

## Verification

- `tests/ledger.py`, using synthetic, sanitized fixtures:
  - A Saturday commitment shows on Sunday's report from a fresh process,
    with every field intact (acceptance A).
  - Export → import into an empty store → export gives identical JSON
    (round trip).
  - Re-import is a no-op (idempotent).
  - A modified record is reported as a conflict and not overwritten.
  - A manifest mismatch is rejected.
- The container suite passes in CI.
- Hermes, run live on this machine (v0.18.2): install the skill, activate,
  create a commitment, start a fresh session and see it recovered without
  duplicates (B). Run without the container and see degraded mode declared
  (M). Results are recorded in the capability matrix, including anything
  untested (C/D are partial).

## Release

Branch `durable-continuity` → PR → CI → tag `v1.8.0` through the existing
protected workflow. The maintainer authorizes the tag before it is pushed.
Verify the GitHub release and GHCR digest, then publish the URLs.

## Builder's calls (made here, open to veto)

- Commitments are metadata on Taskwarrior tasks, not a new record kind.
- The handoff is one Markdown file with an embedded JSON block, not a
  separate manifest file or archive.
- Timewarrior intervals are not exported in v1.
- The version is v1.8.0: new features, backward-compatible data.
