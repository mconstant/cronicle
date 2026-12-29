# Gems

A Gem is something you choose to cultivate. A Facet names one aspect of it.
For example, a fictional repair group might name **Repair fabric** as a Gem
and **Mending** as a Facet. One experience can belong to several Facets, even
across different Gems. It has one identity and one reflection in the ledger.

Use `cronicle report gems` to browse the Gems, Facets, opportunities, and
experiences you added. Use `--gem ID` or `--facet ID` to follow one area.
Rows keep their IDs and links in each view. `cronicle gem --help` lists the
commands. The same commands work with `python3 ledger.py` for a local ledger.

You can start with one Gem and Facet. The Gem can carry optional `links`
with a `north_star` statement, a Telos `aim` slug, a `campaign` note ID,
or a `mission` reference. Use the bounded project note ID when the mission
already lives in a project. Keep the referenced notes authoritative.
[Notes format](notes-format.md#why-themes-telos-and-style)

## From a free moment to a useful reflection

This synthetic example uses a scrap of cloth in a fictional repair group.
The command payloads also accept `-` to read JSON from standard input.

```sh
cronicle gem define '{"id":"fabric","title":"Repair fabric"}'
cronicle gem facet '{"id":"mend","gem":"fabric","title":"Mending"}'
cronicle gem opportunity '{"id":"patch","title":"Try a practice patch","practice":"Close one tear on the scrap cloth.","facets":["mend"],"minutes":8,"energy":"low","resources":["scrap","needle"]}'
cronicle gem suggest '{"minutes":16,"energy":"low","resources":["scrap","needle"],"obligations":[{"title":"Collect a parcel","minutes":7}]}'
```

This leaves nine available minutes. The eight-minute practice fits when you
have the scrap and needle. Each context uses the supplied `minutes` before
obligations, `energy` of `low`, `steady`, or `high`, and available
`resources` by ID. Omitting time or energy, or listing an obligation with
unknown duration, returns the fallback. Supply `facets` when looking for
practice in a particular area. Include an opportunity ID in `decline` to
skip it in that query, or stop at the fallback and continue with your day.
The query creates no tasks, timers, schedules, or practice history.

Once you have practiced, enter what you observed. Record a concrete
adjustment if one comes to mind.

```sh
cronicle gem record '{"id":"patch-1","opportunity":"patch","evidence":"The patch held in the center."}'
cronicle gem reflect '{"id":"patch-1","reflection":"One corner puckered.","next_time":"Pin the corners first."}'
cronicle report gems --facet mend
```

Asking for that practice again under fitting conditions brings back **Pin
the corners first** with the ID of the experience it came from. The most
recent explicitly recorded idea for the same practice is used. A later
suggestion still checks current conditions. The reflection describes what
the person observed and would try, with no appraisal of ability.

For an experience you did on your own, give `record` an ID, `facets` and
`evidence`. Set a `title` or known `occurred_at` if useful. When an
existing chronicle record supplies context, link it with
`history: {"kind":"activity","id":"…"}`, using the ID of an ended activity,
a completed `routine-event`, or a `time-entry`. An existing history record
links to one experience. Put all relevant Facet IDs on that experience.
If another Facet comes to mind later, use
`cronicle gem link '{"id":"patch-1","facets":["shared-maintenance"]}'`
with an existing Facet ID.
Evidence is user-reported and qualitative. Time can stay unknown. The
opportunity's time estimate and energy requirement describe fit in the
current context.

## Readiness and advanced practice

An opportunity can reference a `readiness` plan ID. It becomes eligible only
when the existing plan has no outstanding required conditions. A fictional
night-sky observer could require a steady mount for a shared telescope
before trying to locate a reference star. An `advanced: true` opportunity
requires such a plan and appears in a suggestion only when that request
includes `include_advanced: true`. Browsing the catalog shows the practice
definition. Practicing and recording an experience remain the user's
decisions. [Readiness guide](readiness.md)

## Persistence and acceptance

Gems, Facets, opportunities, and experiences use the local coordination
ledger and its existing versioned export and import. Choose a stable ID
and reuse it on retries. An experience retry after reflection returns the
same experience with its reflection. A different definition, evidence
entry, or reflection on a used ID reports a conflict. A handoff preserves
catalog links and shared experience IDs. Keep a handoff private if its
evidence is private. [Handoff format](execution-contract.md#handoff-format-v1)

The synthetic acceptance cases cover two unrelated settings. In the repair
case the suggestion reserves time for an obligation, honors available
supplies, and carries a concrete adjustment into the next fitting moment.
In the night-sky case borrowed equipment introduces a readiness
requirement and advanced opt-in. Decline, limited time, missing resources,
and unknown context can all leave the person with only the fallback.

For a first use, discovery takes three short definitions before a
context-aware suggestion. Browsing needs one command. Repeating a
practice needs context and an experience ID, with a reflection entry
when there is something to carry forward. The tests verify those command
paths, shared evidence, and the handoff. How easily people discover them,
whether the choices fit their circumstances, and whether the reflections
improve future practice remain questions for live use.
