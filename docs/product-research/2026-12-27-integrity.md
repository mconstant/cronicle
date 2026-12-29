# December 27 • Diary dates, continuity and optional practice

## Question and evidence

Can a diary show two drinks and no food today while retaining yesterday's
food and tomorrow's plans? A second question was whether a conversation
could stop without losing decisions already finalized. These are local
candidate results using fictional activities, disposable ledgers and
migrated test databases.

## Diary observations and decisions

* An empty card displayed food names and calories from the previous day.
  A read of today's rows did not insert those meals. The candidate keeps
  the explicit copy action in the meal menu and removes inline repeats.
* Meal prep and autoplan wrote ordinary intake rows. The candidate stores
  plans separately, including delayed plans tagged at the client. A
  confirmation moves one plan into intake atomically. Rollover and reads
  cannot confirm it. A revision that moves a consumed record must name
  the original date. Historical rows receive no automatic reclassification.
* A native request could commit before its receipt. A lost response body
  or interrupted copy could leave an ambiguous pending write. The
  candidate binds account, route, key and body, commits the receipt in
  the same transaction, and preserves attempted requests for follow-up
  edits. Existing ambiguous reservations require review. An assistant
  issuing fresh identities for the same event can still defeat replay
  detection. Never deduplicate meals by name, amount or similarity alone.
* Estimated water and a measured ingredient can coexist. Portion uncertainty
  affects every scaled dose. Ingredient-specific uncertainty belongs to
  that field. Dose changes recheck the native supplement label.
* A separate target write bypassed the weekly check-in. The candidate
  shares the native acceptance record and preserves the schedule. A
  rollback keeps the original decision in history. No workout calorie
  estimate is added to a target already adjusted by the diary.

## Conversation and optional practice

A finalized turn can be checked against its prior revision and read in a
fresh process. A missing turn cannot be recovered from silence. Simulations
expire a 30-minute grant, replay callbacks, introduce conflicting edits and
restart before commit. Live voice invocation and audio routing remain open.

For voluntary practice the alternative to a scored progress model is a
linked experience with an optional reflection. In a synthetic rehearsal,
ask someone to find an opportunity within a constrained activity, decline
it, change the conditions, and explain what later helped or got in the way.
Check that they can name their own reason to try or decline, explain the
fallback, and independently use their reflection on a different day. Ask
whether any step disrupted the original activity. A completed command is
only evidence of software behavior. No participant study has been run.

## Release gate

Keep release blocked while unexpected real diary writes remain unresolved.
Compare fresh owner-scoped IDs against queue receipts, the native outbox,
plans and actual intake only with private authorization. Record the result
privately. Review the [native copy repair](../integrations/native-diary-repair.md)
separately from [nutrient enrichment](../integrations/private-nutrition-repair.md).
A dry run or a release approval gives no authority to change personal data.
