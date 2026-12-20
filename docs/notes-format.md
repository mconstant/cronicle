# Cronicle notes format v1

Cronicle keeps a best-effort digital twin in plain Markdown notes. It
covers three things:

- your **world**: things, places and values;
- your **will**: campaigns, commitments, plans and decisions;
- your **history**: what you did and what moved.

Mise en place is where they meet. It measures what an intended activity
needs against what your world holds right now.

Any Markdown notes tool can hold this format, with Basic Memory as the
reference. `cronicle notes check DIR` verifies a folder of these notes.

## Where things live

Everything is under `cronicle/`:

| Path | Holds | Authority |
| --- | --- | --- |
| `telos.md`, `style.md` | Long-term aims (with optional ikigai) and confirmed cross-campaign style | Authoritative |
| `ledger.md` | Tasks, dependencies, commitments, time intervals, as one [handoff v1](execution-contract.md#handoff-format-v1) block | Authoritative unless an executable Cronicle is reachable, in which case it is a mirror |
| `campaigns/<slug>.md` | One campaign: purpose, outcome, status, plan, decisions, lessons | Authoritative |
| `projects/<slug>.md` | One project, linked to its campaign by ID | Authoritative |
| `inventory/locations.md` | Every place, nested: house › room › shelf › bag › pocket | Authoritative |
| `inventory/assets.md` | Every physical thing, one row each, where it is now | Authoritative |
| `inventory/supplies.md` | Countable supplies, with reorder points | Authoritative |
| `inventory/manifests/<slug>.md` | What belongs in which bag or pocket, by ID | Authoritative |
| `mise-en-place/<slug>.md` | What an activity needs, by ID; can be a reusable template | Authoritative |
| `artifacts/<slug>.md` | A generated image or file: what, prompt, where it is stored, version | Authoritative for metadata |
| `policies/<slug>.md` | Approved preferences such as storage and artifacts | Authoritative |
| `journal/operations.md` | Multi-note updates in progress | Recovery journal |
| `journal/movements.md` | One line per move | History |
| `journal/`, `archive/` | Dated checkpoints and history | Never authoritative |
| `time/reports/<period>.md` | Derived time reports that cite interval IDs | Derived |

Basic Memory generates an `index.md` and a `log.md` in each folder. Cronicle
reads them but never writes them.

## Campaigns and projects

A **campaign** is an enduring *why*: a purpose and outcome that may run for
years, go dormant and come back. A **project** is an optional, bounded
*what*: a deliverable with a finish line that advances one campaign. A
task can belong straight to a campaign. Make a project only when there's
a real deliverable inside the campaign.

Both map to Taskwarrior's project hierarchy. `project:frog` is the FROG
campaign, and `project:frog.digital-twin` is a project inside it. Each
campaign and project note records that dotted name as `slug`, and time
on a project rolls up to its campaign.

## Why, themes, telos and style

Every campaign note has a `## Purpose` that says why it matters; the
checker reports `campaign_without_why` otherwise. It can also have
`## Themes`, the cohesive threads running through it:

- [theme] warm modern-analog (confirmed): chosen for the concept board
- [theme] use what I already own (inferred): repeated in three decisions

Cronicle infers themes from your decisions, tasks and conversation. It
marks each one `(inferred)` with its evidence, and changes it to
`(confirmed)` only when you agree.

`cronicle/telos.md` holds your few long-term aims under `## Aims`, as
`- <slug>: <aim>`. You can add ikigai sections there (`## Love`,
`## Good at`, `## The world needs`, `## Paid for`). A campaign names the
aim it serves with `serves: <slug>`. `cronicle/style.md` holds confirmed
themes that recur across campaigns, including lifestyle and hygge (light,
comfort, rhythm, ritual). When a theme shows up in several campaigns,
Cronicle proposes moving it to `style.md`.

Practices such as meditation or exercise are campaigns too. The purpose
gives the why. Taskwarrior recurring tasks hold the routine
(`recur:daily`). Time intervals and the calendar chronicle record what
you actually did. A missed day is simply absent, never invented.

### Health

A health plugin such as Apple Health is evidence, not storage. Notes hold
only approved aggregates, such as weekly workouts or mindful minutes,
marked `sensitive: true` and `source: apple_health`. Raw readings and
medical records never go in notes. Health data stays out of exports and
handoffs unless you ask.

Sleep is a practice with a wind-down mise en place note. On request,
Cronicle compares weekly sleep and activity aggregates, labels any link as
a correlation, and suggests rather than imposes. A wind-down reminder is
opt-in.

### Aims as lenses

An aim such as being more environmentally aware, frugal, active, kind or
mindful rarely becomes one campaign. It shapes three things:

- **style**, which is how things get done. For example: check what you own
  before buying, show costs before approval, keep the gym bag ready, treat
  a promise to a person as a commitment, stay quiet in Silent mode;
- **practices**, the recurring tasks;
- **evidence**, which the reflection reads from the chronicle and the
  inventory. For example: reused versus new items from `Acquired`, value
  acquired, sessions recorded, promises kept on time.

Cronicle reports only what its records show. It doesn't estimate things it
has no data for, such as carbon. It never scores you, and it keeps other
people's details private.

## Identity and links

Each canonical note's front matter has a `cronicle_id`, a UUID v4 that
never changes. Paths and titles can change. Relations hold IDs, such as
`campaign: <id>` and `project: <id>`. Register rows have short IDs such as
`a-arrow` and `loc-pack-outer`, which are unique within their register.

## Registers

`inventory/locations.md`:

| ID | Name | Kind | Parent | Asset |
| --- | --- | --- | --- | --- |
| loc-pack | Arch Conf backpack | bag | loc-sofa | a-pack |
| loc-pack-outer | Outer pocket | compartment | loc-pack | |

A bag is a place, linked to itself as an asset in the `Asset` column.
Moving the bag changes one `Parent` cell, and everything inside it moves
with it.

`inventory/assets.md` has the columns `ID`, `Name`, `Model`, `Location`,
`Home`, `Owner`, `Condition`, `Value` (for example `450 USD`), `Acquired`,
`Verified` (`observed`, `reported` or `unconfirmed`), `Observed`
(`YYYY-MM-DD`) and `Source`. Moving a thing changes its `Location` cell and
appends a line to `journal/movements.md`. It never adds a second row.

`inventory/supplies.md` has the columns `ID`, `Name`, `Qty`, `Unit`,
`Location`, `Reorder at` and `Observed`.

## Manifests and mise en place

Both use one table, with optional `stale_after_days` in the front matter
(default 30):

| Need | Qty | At | Blocking |
| --- | --- | --- | --- |
| a-arrow | 1 | loc-pack-outer | yes |

A need is met when the item is at `At` or anywhere inside it, in enough
quantity. The resulting state is one of:

- `blocked`: a blocking need is unmet.
- `unknown`: something has no location or observation.
- `partial`: an optional need is unmet.
- `stale`: everything is met, but the oldest observation is past
  `stale_after_days`.
- `ready`: everything is met and current.

Only blocking needs can stop you. That is minimum viable readiness.

## Decisions and notes

Use Basic Memory's observation syntax: `- [decision] YYYY-MM-DD: what (why)`.
A correction is a new dated line. Earlier lines are never edited.

## Multi-note updates

For a task that changes both the ledger and a supporting note, use one ID
for the whole operation. Append a pending line and machine-readable intent
under it, using a checksum guard. This synthetic example shows an absolute
count correction with the required destination set. Substitute real record
IDs and observed checksums on the host.

```text
- op-cable-4 pending 2099-01-04T12:04Z correct packed count
operation: {"event_id":"turn-4","operation_id":"op-cable-4","authority":"session","destinations":[{"project":"fixture","path":"cronicle/ledger.md","record_id":"travel-cables","base_revision":"<ledger checksum>","changes":{"packed":1,"state":"corrected","total":2}},{"project":"fixture","path":"cronicle/inventory/manifests/trip.md","record_id":"travel-cables","base_revision":"<manifest checksum>","changes":{"packed":1,"state":"corrected","total":2}}]}
```

An operation with `authority: session` can be reconciled only in an
authorized session. AUTO always uses that authority. Keep private fields
behind an authorized versioned reference. When the user explicitly approves
the full literal edits for cloud recovery, eligible operations may use
`authority: explicit_recovery`, an `approval_turn` reference and an
`approved_edits:` array with path, record_id, before and after for each
destination. Never generate synthetic approval or split off an eligible
subset. The interactive owner-authorized host records project recovery
controls as `recovery_control:` JSON with positive integer generation and
state ENABLED or PAUSED. A malformed, missing, or incomplete control history
requires session review. Bind each approved operation to `recovery_generation`
and `scope_id`. A `recovery_revoked:` entry identifies its generation,
scope_id and optional operation_id. The agent reads these controls before
each edit and closure. A missing control or matching withdrawal leaves it
pending. Upgrading or resuming a scheduler cannot authorize legacy entries.
[Cloud recovery eligibility](../prompts/basic-memory-recovery.md).

Read back the pending entry before applying edits. Check each revision,
write with the current checksum, and fresh-read **every** destination
together for its ID and all intended fields. Then append one
`- op-<id> done <time>` under checksum protection and verify the closure
by reading the journal again. Report conflicts and partial writes. Recovery
inspects the same IDs after an uncertain acknowledgment or restart. This
protocol exposes interruptions across notes. Each tool write remains
independent. The notes checker reports pending lines; host acceptance
must exercise revision checks, content comparisons and closure read-back.

## What `notes check` reports

| Code | Meaning |
| --- | --- |
| `missing_id`, `duplicate_id` | A canonical note has no ID, or an ID appears twice |
| `duplicate_asset` | A thing has more than one row |
| `unknown_reference`, `unknown_location` | A need or location cites an ID that doesn't exist |
| `location_cycle` | A place is inside itself |
| `ledger_invalid`, `task_outside_ledger` | The ledger block is broken, or a `[task]` lives only in a note |
| `unknown_campaign` | A task's project names a campaign that has no note |
| `campaign_without_why` | A campaign has no `## Purpose` |
| `stale_checkpoint` | A journal note still calls a closed commitment open; mark it `authoritative: false` |
| `artifact_without_uri`, `artifact_pending` | An upload claims success with no link, or is pending or failed (info) |
| `pending_operation` | A multi-note update never finished |
| `report_missing_interval` | A derived report cites time the ledger doesn't hold |
| `bad_row`, `bad_value` | A table row has the wrong cell count, or a value isn't `<amount> <CUR>` |

It also prints readiness for every manifest and mise en place note, the
full path of each asset, and total asset value by currency.
