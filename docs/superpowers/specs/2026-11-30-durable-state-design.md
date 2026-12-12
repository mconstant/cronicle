# Durable state, knowledge organization and artifacts: design

**Date:** 2026-11-30 · **Target:** v1.10.0 · **Source:** maintainer handoff
"Durable State, Knowledge Organization and Artifact Management"

## Why

Real use in ChatGPT with Basic Memory (v1.9.0) showed these problems:
- tasks and commitments were lost between chats;
- the maintainer had to ask to save each kind of information;
- dated checkpoint notes piled up instead of canonical records;
- a withdrawn $200 commitment had to be reconciled by hand across notes;
- inventory and manifests duplicated the same gear;
- images stayed in chat history instead of going to Drive;
- the assistant sometimes described a planned action as done.

## Gap analysis (v1.9.0)

| Requirement | v1.9.0 | Gap |
| --- | --- | --- |
| Persist without a save command | Ledger written after confirmed changes; campaign pages "on save" | Make every approved change persist by default, for every record type |
| Three storage roles with authority rules | Ledger note plus loose pages; Drive links | Define authority, sync direction, conflicts and recovery per record type |
| Canonical hierarchy | `campaigns/`, `inventory/<place>`, `manifests/`, `artifacts/` | Add `projects/`, `locations/`, `mise-en-place/`, `time/reports/`, `policies/`, `journal/`, `archive/`, `migrations/`; one canonical record per thing |
| Stable identities | Task UUIDs only | IDs for campaigns, projects, assets, locations, containers, manifests, readiness and artifacts; relations by ID |
| Inventory and space | Executable: fungible stock. Notes: a table per place | One asset register, nested locations, manifests that reference assets by ID, movement history |
| Mise en place | Executable readiness plans; chat-local readiness | Readiness notes that reference asset IDs, states including `stale`, reusable templates |
| Commitment withdrawal | States are tentative, accepted, declined and fulfilled | Add `withdrawn`; stale checkpoints must never revive it |
| Time intervals | Not carried in handoffs (#39); chat keeps reported time as annotations | Optional `intervals` in handoff v1 with known and unknown boundaries; derived reports cite intervals |
| Artifacts | Drive link in an artifact note | Default to Drive, ID, version, type, status (pending, uploaded, failed), checksum if available, no auto-upload of private photos |
| Capability negotiation | Durable-notes check at start | Check every capability, load policy before reconstructing, never downgrade silently |
| Failure recovery | Checksum-guarded ledger writes | Operation journal for multi-record updates, pending-op recovery, receipts |
| Migration | none | Preview, conflict report, non-destructive marking, rollback |
| Regression tests | Ledger suite (25) | Fixture vaults plus a checker for deterministic cases; acceptance scenarios for host behavior |

## Decisions

### 1. Authority per record type

| Record | Authoritative store | Others |
| --- | --- | --- |
| Tasks, dependencies, commitments, time intervals | **Ledger**: the executable ledger if one is reachable, otherwise the `cronicle/ledger` note | With an executable ledger, the `cronicle/ledger` note is an exported copy, marked `authority: mirror` |
| Campaigns, projects, locations, assets, supplies, manifests, readiness, policies, preferences | **Notes**: one canonical note or register | none |
| Artifact bytes | **Artifact store** (Drive) | The artifact note is authoritative for metadata: ID, URI, version, status |
| Reports | Derived. Never authoritative | Persisted under `time/reports/` with source interval IDs and `generated` time |
| History | `journal/` (append-only) and `archive/` | Checkpoints carry `authoritative: false` |

The physical layout follows the handoff's logical tree. Tasks, commitments
and intervals stay inside the ledger block, not in separate notes, so they
stay in one exact, atomic, checksum-guarded write. `tasks/`,
`commitments/` and `time/intervals/` exist only as logical names.

### 2. Notes format v1

Each canonical note has YAML frontmatter with:
- `cronicle_id`: a UUID v4, never changed;
- `type`;
- `status`;
- `updated`;
- relation fields that hold IDs, such as `campaign`, `project`, `location` and `parent`.

The body is free prose under fixed headings.

**Inventory registers.** Movement edits one row instead of copying items.
- `inventory/assets.md` is a single table with one row per physical asset: `ID`, `Name`, `Model`, `Location`, `Home`, `Owner`, `Condition`, `Verified`, `Observed`, `Source`.
- (The overview indexes are Basic Memory's generated `index.md`, never written by Cronicle.)
- `inventory/supplies.md` holds fungible items: `ID`, `Name`, `Qty`, `Unit`, `Location`, `Reorder at`, `Observed`.

**Other records:**
- `locations/index.md` is a table of `ID`, `Name`, `Kind` (room, closet, shelf, bag, compartment) and `Parent`.
- Manifests and readiness notes list asset or supply **IDs** with the quantity needed. They never repeat asset details.
- Each movement appends one line to `journal/movements.md`.

### 2a. Findings from the maintainer's export (2026-11-30)

The export holds 20 notes and has no `cronicle/ledger`. Tasks exist only as
`- [task] <uuid> — …` lines inside a dated project checkpoint. Basic
Memory's Wiki Projector generates an `index.md` and a `log.md` in every
folder, with nested `generated:` front matter. Permalinks drift away from
file paths, and the content is prose written in Basic Memory's observation
syntax (`[decision]`, `[task]`, `[note]`). As a result:
- Cronicle never writes `index.md` or `log.md`. The overviews come from
  Basic Memory's generated index. Each campaign is its own note.
- Decisions and notes use the observation syntax,
  `- [decision] YYYY-MM-DD: …`. Registers stay as tables.
- The checker treats generated notes as derived. It handles nested front
  matter, and it reports `task_outside_ledger` for `[task]` UUIDs that are
  missing from the ledger.

### 3. Persistence by default

Every approved change is written before the assistant says it's done. Approval follows the existing rules: Ambient and Silent proposals stay provisional until approved.
- Ledger changes are written immediately.
- Note changes are written in the same turn.
- In Ambient and Silent modes, routine successful writes are silent.
- Failures, conflicts and pending operations are always surfaced.
- "Planned" and "done" use different wording.
- A write is reported only from its tool receipt.

### 4. Multi-record updates

Before an update that touches more than one note, such as a move that changes the register and a manifest, append a `pending` line to `journal/operations.md` with an operation ID and the notes involved. Mark it `done` afterwards. At startup, any pending operation is finished or rolled back with the user before other work. This is a recovery journal, not a transaction, and the docs say so.

### 5. Commitments

Add the state `withdrawn`, meaning the user cancelled after accepting. It is closed, never fulfilled, keeps its scope and compensation, and is excluded from open commitments and active work. Import and checkpoint reconciliation never move a commitment from `withdrawn` or `fulfilled` back to an open state.

### 6. Time

Handoff v1 gains an optional `intervals` array. This is compatible because the contract allows new optional fields. Each interval is `{id, task, start, end, minutes, start_source, end_source, note}`, with sources `measured`, `reported`, `estimated` or `unknown`.
- The executable exports Timewarrior intervals, with an ID derived from start, end and tags.
- Import replays only intervals with both ends known (`timew track`) and stores the rest as `time-entry` records.
- Re-import is idempotent.
- Estimated minutes are never counted as worked time.
- A missing interval is reported as "unknown", never as zero.

### 7. Artifacts

These go under `Cronicle/<Campaign>/<Project>/{Concepts,References,Deliverables,Archive}/` in Drive. Each artifact note records:
- `cronicle_id` and `version`;
- `kind`: concept, reference or deliverable;
- `status`: pending, uploaded or failed;
- `uri`, `checksum` (when the host provides one) and `created`;
- the source `task` or `project`.

A new version is a new file plus a new version entry. Nothing is overwritten. User-supplied photos are never uploaded unless the user asks. An upload is confirmed only on a tool receipt. A failure leaves the note `pending` or `failed` and says so.

### 7a. Calendar chronicle

The maintainer asked for an optional calendar, Google Calendar or any
calendar plugin the host offers, that shows a stream of what they did,
with details: a chronicle.

- **What gets written:** one event per finished time interval. Its title
  is `✓ <task>` and its description holds the project, campaign, what
  happened, the source (`measured` or `reported`) and the note link, plus
  `cronicle:<interval id>`. The ID makes rewrites idempotent: an existing
  event with that ID is updated, never duplicated.
- **Unknown times:** an interval with an unknown start or end becomes an
  all-day event, `✓ <task> (time unknown)`. Estimated time is never
  written as done.
- **Done versus planned:** planned work and commitment dates stay ordinary
  events and are never marked `✓`. That keeps "intended" and "completed"
  visibly separate, which was one of the observed defects.
- **Authority:** the calendar is a *derived* view, like a report. The
  ledger stays authoritative. Edits made in the calendar aren't read back
  as time worked, though a changed or deleted `✓` event is mentioned.
- **Which calendar:** the user chooses the calendar. A separate "Cronicle"
  calendar is preferred. If the plugin can only reach the main calendar
  (a known ChatGPT limitation for searches), use the main calendar with
  the `✓` prefix.
- **Opt-in:** on hosts without a calendar plugin, nothing changes. Writes
  are quiet in Ambient and Silent modes. Failures are always shown, and
  unwritten intervals are listed as pending.
- **Executable reference:** `cronicle report chronicle --day YYYY-MM-DD`
  emits the same entries as JSON. It defines the rules for every host and
  gives the tests something deterministic to check.

### 8. Capability negotiation

At session start the skill checks for:
- a durable notes tool;
- an executable ledger;
- an artifact store;
- a calendar;
- a reminder scheduler;
- file access.

It then reads `policies/storage.md` and the ledger *before* using conversation history, and states the capability set. If a tool that worked earlier fails, it announces degraded mode rather than continuing silently.

### 9. Deterministic checker and migration preview

`cronicle notes check DIR` and `cronicle notes migrate DIR` run against a folder of notes: a `bm cloud pull` copy or an unzipped export. They are stdlib Python in `ledger.py`.

**`check`** reports:
- duplicate IDs and assets listed under two locations;
- manifests or readiness notes that reference unknown IDs;
- location cycles and unknown parents;
- an invalid ledger block;
- open commitments in checkpoints that the ledger has closed;
- uploaded artifacts with no URI;
- unresolved pending operations;
- derived reports that cite missing intervals;
- canonical notes without an ID.

**`migrate --preview`** classifies each note as canonical, checkpoint, derived or unknown. It proposes front-matter changes such as `authoritative: false` on dated checkpoints and new IDs where missing, and prints a conflict report. `--apply` writes only those front-matter changes, to a copy unless pointed at the live folder, and writes a rollback file listing the original values. Moving prose inventory into registers needs interpretation, so the chat skill does it through "Migrate my Cronicle notes": preview, approval, a Basic Memory snapshot first, then the checker verifies the result.

### 10. Live migration of the maintainer's notes

This needs a copy of the notes (a ZIP, or `bm cloud pull` on the Hermes Mac with the maintainer's login). Everything is preview only until the maintainer approves, and nothing is deleted.

## Test plan (handoff §16)

| # | Scenario | How it's covered |
| --- | --- | --- |
| 1, 20 | Fresh-session recovery; policy recovery | Fixture vault passes `check`; acceptance scenario for the host |
| 2, 3, 4 | Persist on create; UUIDs kept; no duplicate tasks | Existing ledger tests plus a notes fixture; acceptance for the host |
| 5 | Withdrawal and stale checkpoint | Ledger test (`withdrawn`); `check` flags a checkpoint that reopens it; import never reopens it |
| 6, 7 | Movement; manifest consistency | Fixtures: one asset, one row, moved; `check` passes; a duplicated copy fails |
| 8 | Readiness recalculation | `check` computes readiness from the register: ready, partial, blocked, unknown, stale |
| 9, 10 | Unknown intervals; report accuracy | Interval import tests; daily report counts only known time and lists unknown |
| 11, 12 | Artifact version; failed upload | `check`: an uploaded artifact needs a URI; failed or pending is listed; versions append |
| 13 | Interrupted multi-record update | `check` reports a pending operation |
| 14 | Concurrent modification | Basic Memory's checksum (host); the existing import conflict test |
| 15 | Checkpoint migration | `migrate --preview` and `--apply` with rollback on a fixture |
| 16 | No durable storage | Acceptance scenario; skill text check |
| 17 | Ambient approval | Acceptance scenario; skill text check |
| 18 | Export/import fidelity | Round-trip test extended with intervals |
| 21 | Calendar chronicle | `report chronicle`: known intervals become timed `✓` entries with stable IDs; unknown boundaries become all-day; estimates are excluded; planned commitments are never `✓` |
| 19 | Every open commitment reported | Existing daily-report test plus a withdrawn commitment that must not appear |

Each test maps to a `@unittest` Gherkin scenario on Pages. Host-only behaviors map to numbered conversational acceptance scenarios.

## Out of scope (issues)

Readiness *templates* beyond a `template: true` flag on a readiness note
(#26), Drive checksum verification where the host offers none, real-time
background sync, and nested spatial modeling in the executable ledger
(#24). The notes registers cover space for chat hosts.

## Release

v1.10.0: new optional fields and states, no breaking changes. The usual PR,
CI, independent review, tag, verify.
