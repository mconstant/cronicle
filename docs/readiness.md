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
