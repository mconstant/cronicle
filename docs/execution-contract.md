# Cronicle experience and execution contract v1

Contract v1 describes observable behavior. The JSON status and daily report
each carry their own `schema_version: 1`. Producers can add optional fields.
Consumers should retain unknown fields if they store or forward a report.

## Candidate boundaries

A plan or previous meal cannot authorize intake. Target previews, changes,
repair and diary logging have separate scopes. A request retry keeps its
original identity and local date. [Diary evidence](product-research/2026-12-27-integrity.md)
describes the distinction between a planned item and a confirmed row.

A finalized decision or development update can become a [versioned
checkpoint](ambient-persistence.md) in an authorized continuity scope.
Speech, persistence and external actions are independent permissions.
[Gems](gems.md) are optional user-defined records. A suggestion creates
no obligation or evidence.

## Execution and host capabilities

| Tier | Who applies changes | State and clock |
| --- | --- | --- |
| Conversational | The loaded skill guides LLM interpretation of user input | Working copy in chat or authorized Basic Memory project with verified writes. Chat-only snapshot export is explicit. Use host time only when available and identify reported, estimated, and unknown boundaries. |
| Executable | Cronicle validates structured operations, then uses SQLite, Taskwarrior, and Timewarrior | Local files, normally in the mounted Docker volume. Reports use the executable clock and source timestamps. |
| Native on-device | The Apple app applies local task and timer changes | Per-device storage and clock. Sync and the executable report contract are future work. |

Host speech, turn detection, barge-in, notifications, rich rendering and
authorizations are independent of the tier. An adapter should identify its
input source, operation proposal, applied result, state location and clock
source. It should advertise a host capability only after checking it and
treat host confirmation of a reminder as a receipt. No plugin system is
required to use this interface.

Run `docker exec cronicle cronicle status` or `python3 ledger.py status`.
The executable reports its version, native version probes, SQLite path,
Taskwarrior configuration and resolved data location where available, and
any Timewarrior directory override. A null location means the executable
did not resolve it. The bundled container initializes Taskwarrior and
Timewarrior under `/data`. A version probe establishes that a component
responds. A successful command establishes execution of that command.
Host capabilities are explicitly unprobed by the CLI. The executable's
storage persists as long as its underlying volume or directory persists.
Ending a chat does not stop a native timer.

## Capture boundaries

Interaction mode controls conversation and quietness. The stored preference
controls handling of operational facts. An active, scoped user authorization
controls who can write which destinations. Default AUTO applies in ordinary,
Assistant, Silent and Ambient sessions within that grant. REVIEW stages
clear proposals until approved. PAUSED stops staging and writing. On restart
load the preference and reacquire session authorization. Stop, expiry,
revocation and disconnect close the session. Developer Mode is a separate
opt-in for feedback. A packaging need grants no shopping or payment authority.

For a connected chat inspect the selected project's canonical notes and
operation journal; without a connector mark state as chat-only. For a
shell-enabled agent invoke the executable capture adapter and verify its
local receipt, then independently verify authorized note mirrors. Native
controls operate within their device's supported record types. A gateway
response, model summary or scheduled recovery run alone proves no local
write. Name unavailable, pending, conflicting and local-only destinations
on the same turn or in the host's visible status when speech is suppressed.
See [active capture](../skills/cronicle-chat/SKILL.md#active-capture) and
the [executable capture adapter](../skills/cronicle/SKILL.md#executable-capture-adapter).

## Core behavior

| Capability | Observable behavior |
| --- | --- |
| Capture and clarify | Capture quickly with an explicit title. Match an existing task in its project. Resolve ambiguity before a write. |
| Organize and prioritize | Preserve the user's project, due date, priority, and dependencies. Keep a new future note from stealing an active timer. |
| Start, pause, resume, complete | Identify the current personal action. A switch closes the prior interval at the boundary. A pause leaves the task open. Completion requires evidence. |
| Next action | Separate ready, blocked, deferred, and completed work. Keep unresolved conditions and delegated work out of personal ready actions. |
| Passive activities | Keep elapsed, waiting, and delegated time separate from personal effort. |
| Interruptions and catch-up | Maintain the primary objective across topics. Ask material follow-ups and apply approved catch-up changes. Preserve unknown start or end times. |
| Daily report | Show current work, ready actions, blockers and recorded intervals, with an explicit report window. Give concise spoken output when supported. |
| Portability | Chat supports explicit snapshot export and restoration. Executable JSON reports are readable outside the host. Preserve the container volume for full executable state, including the native databases. |

## Enhanced interactions

| Enhancement | Required behavior and fallback |
| --- | --- |
| Assistant Mode | An opted-in real-time voice host can apply supported updates quietly. Use explicit task controls without one. |
| Ambient | During an authorized real-time session AUTO persists clear changes before exit. REVIEW stages a batch, PAUSED suppresses capture. |
| Silent Assistant | Requires a real-time voice host. Skip routine acknowledgments and partial utterances. If the host requires output, use its least intrusive response. Report material failures when appropriate. |
| Independent Human Work | Explicit opt-in restricts assistance to administration across mode changes. Keep counts, milestones, and compensation terms. Decline substantive assignment assistance. |
| Developer Mode | Opt-in keeps improvement observations separate from user tasks. Capture evidence and generate handoffs without initiating development or release. |
| Notifications | Show due times by default. Schedule only with a working host capability and confirmation. |
| Touchscreen and Watch | Offer explicit capture, start, pause, resume, complete, defer, progress, review and report controls where implemented. Preserve the same state transitions. |

The voice host controls interruptions, audio focus, partial delivery,
silence, and full duplex. Cronicle's skill controls the interpretation of
delivered turns. Discard unrelated speech and weak evidence. Explicitly
correct existing tasks rather than creating duplicates. A future test
harness should record missed updates, unsupported changes, spoken
acknowledgments, and false interrupts. Simulated transcripts cannot prove
audible silence or real latency.

In every voice mode, act on a complete utterance once per host turn ID.
Ignore repeated transcript callbacks. A goodbye to someone in the room,
“that’ll be all” at a counter, and quoted goodbyes get silence. Keep the
session open for the next instruction. Only an explicit request addressed
to Cronicle to end this voice session prompts “End our voice session?”
Ask once. Close once only on the next clear yes addressed to Cronicle.
Clear the pending confirmation on refusal, silence, interruption, other
speech, or uncertain addressee. A later yes cannot close the session.
Honor Stop, microphone permission withdrawal and host disconnect immediately.
Report the actual connection and mic state. Resume capture only on user
action with permission. If the host has no end control, say how to use Stop.

Persist each clear, authorized AUTO change and each approved REVIEW change in the same turn. Before saying “saved” or
“synced”, read the named destination back and compare the stable record ID
and every changed field. Reuse the ID across retries and handoffs. Report
local-only, queued, failed or conflicting changes with their destination.
For “What's in play?”, reload the authoritative ledger, including completion
state and unrelated open work. Read the cited source itself and check the
object, dimension, value, units, precision and revision against the claim.
Identify stale, irrelevant or conflicting evidence and say what is unknown.
A reminder stays pending until the provider returns an ID and a lookup of
that ID verifies its status, time and message.

## Independent Human Work

Independent work uses an opt-in, installation-controlled flag.
`CRONICLE_FEATURE_INDEPENDENT_WORK` is off by default. Set it to `on` for
the process that invokes Cronicle to enable structured writes. For a running
container, use `docker exec -e CRONICLE_FEATURE_INDEPENDENT_WORK=on cronicle
cronicle ...` on authorized writes. For sustained opt-in, set the variable
when launching the container. There is no remote flag service.

Absent, off, or invalid settings deny writes. A disabled flag leaves reports
and existing records accessible, and leaves task and timer commands
available. A conversational mode toggle cannot change deployment flags.
Flags are checked in the command handler at execution and independent of the
CLI transport. Add future flags at feature entry points with tests for
default behavior and rollback. Avoid using a feature flag as an access
control boundary.

The synthetic exercise has 91 items, with 40 and 51 in the two stages, an
expected 180–300 minutes, and two $100 milestones. Targets are cumulative.
Amounts are integers in the currency's minor units.

```sh
export CRONICLE_FEATURE_INDEPENDENT_WORK=on
python3 ledger.py work '{"id":"independent-91","title":"Independent Research","total":91,"expected_minutes":[180,300],"currency":"USD","milestones":[{"target":40,"amount_minor":10000},{"target":91,"amount_minor":10000}]}'
python3 ledger.py work '{"id":"independent-91","completed":40}'
python3 ledger.py work '{"id":"independent-91","completed":39,"correction":true}'
python3 ledger.py report work
```

Use a stable ID and absolute completed count. A retry does not increment
anything. A conflicting definition or invalid count fails without changing
the record. A decrease requires an explicit correction. The reached amount
is an administrative calculation and does not indicate payment. Use short
generic titles and never place assignment material in tracking fields.

## Canonical daily JSON

Run `docker exec cronicle cronicle report daily --day 2026-11-28`.
If no day is supplied, the command uses today's UTC date.

| Field | Meaning |
| --- | --- |
| `window` | Inclusive start and exclusive end in UTC. |
| `current_activity` | Current native task state and open intervals that intersect that window. |
| `tasks` | Ready, blocked, and deferred queues from the current snapshot plus completions in the chosen day. No historical task queue reconstruction. |
| `personal_time` | Timewarrior intervals with original boundaries and a union of closed intervals clipped to the window. Open intervals are excluded from the total. |
| `passive_activities` | Intersecting or undated activity records. Boundaries can be reported, estimated, unclassified or unknown. A reported duration can include estimates and is never added to personal time. |
| `independent_work` | Current progress and milestone outcomes with estimates and integer currency amounts. |
| `untracked_intervals` | Null without an agreed coverage window. A gap alone does not prove inactivity. |
| `provenance` | Native data source, executable calculations and scope of the snapshot. |

Native history has unclassified boundary origin because Timewarrior stores
both live and backfilled intervals in the same format. The calculated total
describes recorded time. It does not prove how the times were obtained.
Renderers should preserve this distinction. The CLI produces JSON or a plain-text summary with
`--format text`. The skills can render summaries from the same data. Native terminal reports remain available.

## Commitments

`task-meta` accepts an optional `commitment` object on a task: `state`
(`tentative`, `accepted`, `declined`, `withdrawn`, `fulfilled`; default `tentative`; `withdrawn` means cancelled after acceptance, closed, never fulfilled),
`counterparty`, `scope`, `compensation` (`amount_minor` integer and
three-letter `currency`), `estimated_minutes` (ordered positive pair), and
`restrictions` (single-line strings). Updates merge. `fulfilled` requires a
completed task. The daily report's `commitments` array lists every pending
or waiting task whose commitment is tentative or accepted, whatever the
report day. Each row's `timing` is `overdue`, `due_today`, `upcoming`, or
`unscheduled`, relative to the report window. `report commitments` uses
today's window. The text renderer prints commitments first.

## Handoff format v1

A handoff is a UTF-8 Markdown file. Any human summary comes first. The
authoritative content is one fenced block whose opening line is exactly
```` ```json cronicle-handoff ```` and whose closing line is exactly
```` ``` ````. The block holds:

| Field | Meaning |
| --- | --- |
| `format`, `schema_version` | `"cronicle-handoff"`, `1` |
| `exported_at`, `source` | Export time and `{tier, host, version?}` |
| `tasks` | Taskwarrior export objects; `uuid` and `description` are required |
| `records` | `{kind, id, data}` coordination records such as `task`, `work`, `readiness`, `stock`, `stock-event`, `observation`, `activity`, `reminder`, `routine`, `routine-event`, `environment` |
| `manifest` | `counts` and `ids` per `tasks` and record kind; must equal the arrays |
| `intervals` | Optional. Time intervals: `{id, task?, start?, end?, date?, minutes?, start_source, end_source, note?, tags?}`, sources `measured`, `reported`, `estimated` or `unknown` |
| `not_included` | State the producer did not carry, such as a running timer |

Frontmatter and text around the block are ignored, so a notes app's copy
of a handoff (such as a Basic Memory note) imports as-is.
`cronicle import FILE|-` validates the whole block before writing,
including each `task`, `work`, `readiness`, and `observation` record's
shape. It rejects a file with more than one block. Fence lines may carry
surrounding spaces. Task UUIDs are case-insensitive, and zero counts may
be omitted from the manifest. It
inserts what is missing, skips what is identical, and reports anything
that differs as a conflict without overwriting. Unknown record kinds are
kept and listed as `unsupported`, as are dependencies on tasks that are
in neither the file nor the ledger. An existing task is unchanged when
every field the file supplies matches after Taskwarrior normalization,
so defaults and date formats don't count as conflicts. The receipt's `verified` is true
after the imported fields match a fresh read of the destinations and
all items are supported and conflict-free. Task comparisons ignore
`id`, `urgency`, and `modified`. Chat hosts can also carry reminders and object dimensions in the authoritative block.

A `measurement` record has a stable id for one object and dimension, a
positive revision, source locator and precision. Exact and approximate
measurements have a decimal value and unit. Use `unavailable` for a
previous measurement whose value is lost and `never_measured` only with
explicit evidence. Omit unknown dimensions. The CLI accepts this data via
`measurement` and returns it via `report measurements`. Correct a record
with the next revision; duplicate deliveries at that revision are harmless.

Import replays an interval into Timewarrior only when both ends are known
and neither source is `estimated` or `unknown`. Replays are keyed by start,
end and tags, so a repeat import never duplicates time. Every other
interval is kept as a `time-entry` record and is never counted as recorded
time. Handoffs without `intervals` stay valid.

## Calendar chronicle

`report chronicle --day YYYY-MM-DD` returns entries for finished work on a
UTC day: `{id, title, all_day, start, end, date, source, description}`.
- Titles start with `✓`.
- A Timewarrior interval becomes a timed entry.
- A `time-entry` with unknown boundaries becomes an all-day
  `(time unknown)` entry.
- Estimates and planned work never appear.
- The description ends with `cronicle:<id>`, so a host can update an
  event instead of duplicating it.

The calendar is a derived view. The ledger stays authoritative.

## Notes format

Durable notes follow [notes format v1](notes-format.md). `notes check`
verifies a folder of notes and `notes migrate` previews or applies a
non-destructive migration with a rollback file.
