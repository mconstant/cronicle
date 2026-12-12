# Mise en Place Mode

Say **“Enter Mise en Place Mode. I’m getting ready to cook.”** Describe the
specific meal or name the conditions that matter. Cronicle helps you decide
what is sufficient to start, keeps optional work visible, and gets quiet
when the activity begins. You decide what is ready and whether to act.

1. Name the activity and agree on the smallest useful set of conditions.
2. Check what already holds and what needs attention first. Known blockers
   and essential preparation determine Minimum Viable Readiness.
3. Record what you confirmed. If reassessment shows an essential step can be
   skipped, record a waiver with the reason.
4. Say **“I’m starting now.”** Cronicle marks the transition and stops
   prompting you to do more preparation.

Example. A floor needed vacuuming and possibly mopping. You vacuum it and
decide the floor is clean enough. Cronicle can record vacuuming as satisfied
and mopping as waived without changing a Taskwarrior task or counting a
cleaning pad as used. You can start while optional refinements remain.

## Where your records live

With a notes plugin such as Basic Memory, readiness lives in
`cronicle/mise-en-place/` notes and packing lists in
`cronicle/inventory/manifests/`. Both point at the one inventory of things
and places ([notes format](notes-format.md)), so moving something updates
every list that needs it. Without notes, plans live in the conversation
until you say “Export Cronicle”. A running executable keeps them in its
SQLite ledger, and `cronicle import` brings a chat handoff into it.
Cross-device sync is future work. The Watch beta has its own local task
ledger.

## Executable commands

Run these from an existing Cronicle container, or prefix each with
`docker exec cronicle` from its host.

```sh
cronicle readiness '{"action":"plan","id":"prep","intention":"Cook dinner","conditions":[{"id":"counter","title":"Clear the counter","level":"blocking"},{"id":"wash","title":"Wash the cutting board","level":"essential"},{"id":"tidy","title":"Tidy pantry","level":"optional"}]}'
cronicle readiness '{"action":"assess","id":"prep","condition":"counter","state":"satisfied"}'
cronicle readiness '{"action":"assess","id":"prep","condition":"wash","state":"waived","evidence":"A clean cutting board is available"}'
cronicle report readiness
cronicle readiness '{"action":"begin","id":"prep"}'
```

Choose `blocking`, `essential`, `improvement`, `optional`, or `stewardship`.
Blocking prerequisites must be satisfied. Essential conditions may be
satisfied or waived with evidence. An assessment can return a condition to
`pending` before the activity begins. `begin` records the time of the
executable transition and freezes the preparation record. Repeating the
same plan or begin operation is safe. An ID belongs to a single plan. Use a
fresh one for a new activity. Cronicle keeps the most recent assessment per
condition. Plans can inform task updates that you separately authorize.

## Stockkeeping

Record a count with `observe` or revise it with `correction`. A `plan`
records intended use without changing the balance. Confirmed `consume`
and `replenish` adjust a known balance. Each update needs a stable
`event_id` within the resource. Reuse that ID and the same payload for
retries. A conflicting replay or an overdraw fails without a write.

```sh
cronicle stock '{"action":"observe","id":"api-resets","event_id":"count-1","resource_type":"digital","unit":"resets","quantity":1}'
cronicle stock '{"action":"observe","id":"cleaning-pads","event_id":"count-1","resource_type":"physical","unit":"pads","quantity":4}'
cronicle stock '{"action":"consume","id":"cleaning-pads","event_id":"cleaning-1","quantity":1}'
cronicle report stock
cronicle report stock-events
```

Supply `resource_type` and `unit` when adding a resource. Quantities accept
integers or decimal strings. The reports return exact decimal strings.
Use `confidence` of `reported` (default), `observed`, or `estimated`.
A confirmed adjustment to an estimated balance keeps that balance
estimated. `location` is an optional text label. `replenishes_at` accepts
an ISO timestamp with a timezone or `null` when unknown. Reported counts
are absolute. Repeating a count does not imply another use. No shopping
or replenishment is triggered by these commands.

The [acceptance scenarios](../tests/acceptance/readiness.feature) describe
the workflows exercised by the executable ledger suite.

## Keep readiness over time

A campaign gives ongoing work a purpose. A project describes a finite
outcome. A task is one action. A routine keeps something ready through
repeated checks or maintenance. Inventory describes the resources you have.
An experiment groups observations so you can see what changed.

- **Opportunistic** routines have no due date. Top up equipment when a
  compatible charger is handy, or restore a workspace when you have a
  moment. Follow the device's battery settings and manufacturer guidance.
- **Recurring** routines become due after a chosen interval. Finish the
  workday startup check or the daily review of upcoming obligations, and
  record an explicit completion. A clear inbox is a checkpoint.
- **Event-driven** routines become due after a documented change. A refresh
  can also have a calendar fallback. For example, review a professional
  profile after a material change or within six calendar months of the
  last review, whichever comes first.

Give each routine a stable ID. The first scheduled review is due on
`starts_on`. After completion, `interval_days` adds days and
`interval_months` adds calendar months, clipping to the last day of short
months. The executable uses UTC report dates. A change after the last
completion keeps an event-driven review due until a completion is recorded.
Give each occurrence its own `event_id` and reuse it when retrying the
same event. These commands create no tasks, timers, or notifications.

```sh
cronicle routine '{"action":"define","id":"top-up","title":"Charge devices when convenient","cadence":"opportunistic"}'
cronicle routine '{"action":"define","id":"startup","title":"Workday startup check","cadence":"recurring","starts_on":"2026-12-01","interval_days":1}'
cronicle routine '{"action":"define","id":"portfolio","title":"Refresh portfolio","cadence":"event-driven","starts_on":"2026-12-01","interval_months":6}'
cronicle routine '{"action":"record","id":"portfolio","event_id":"new-credential","kind":"triggered","occurred_at":"2026-12-02T10:00:00Z"}'
cronicle routine '{"action":"record","id":"portfolio","event_id":"refreshed","kind":"completed","occurred_at":"2026-12-02T11:30:00Z"}'
cronicle report routines --day 2026-12-02
```

Use the authorized financial or workplace tool for the detailed workflow.
For Cronicle, record that a readiness check happened, its relevant blocker,
and the next step in terms safe to retain in your chosen store.

## Record changes in a room or workspace

Give each observation its own ID and group comparable readings under one
experiment ID. Use `baseline`, `intervention`, or `follow-up` for the
phase. Capture source, location and an offset-bearing timestamp. Keep
outdoor readings separate from indoor readings. A follow-up can describe
the changed equipment settings without attributing the outcome to them.
For an intervention by itself, supply `settings` and omit the metric,
value, and unit.

```sh
cronicle environment '{"id":"door-baseline","experiment":"workroom-warmup","phase":"baseline","metric":"temperature","value":"17.2","unit":"C","source":"wall display","location":"by the door","observed_at":"2026-12-01T09:00:00-05:00","provenance":"observed"}'
cronicle report environment --experiment workroom-warmup
```

Supported metrics are temperature (`C` or `F`), humidity (`%`), CO₂
(`ppm`), PM2.5 (`ug/m3`), and VOCs (`ppb` or `ug/m3`). Use
`observed`, `reported` or `estimated` for provenance. Reports retain
separate readings and their units even when they disagree. These are
manual observations. Automatic sensor ingest and cross-device sync
remain future work.

Routine definitions, occurrences, and environment readings are part of the
same [versioned handoff](execution-contract.md#handoff-format-v1). Executable
exports include the readings you entered. Keep the export private or review
it before sharing.

When both stores contain the same occurrence or reading under the same ID,
import preserves the local receipt timestamp. A change to the reported
content under an existing ID is a conflict.
Older versions preserve these records in handoffs and identify the new
kinds as unsupported. Upgrade the receiving instance to use their reports.
