# Private repair of copied diary foods

Use this runner when a fresh OpenNutrition day read contains native food entry IDs on the wrong dates. Yesterday’s meal suggestions and future plans can appear on the diary screen with calories even when the current day contains only drinks. A suggestion has no consumed entry ID and needs no database change.

The runner scans the explicit owner and dates in a local evidence file. Include each confirmed source date and each suspected destination date in the same scan. It compares stored portions, nutrients, evidence, food or recipe identity, meal slot and other content. A native copy is eligible only if it matches one earlier owner-confirmed food and the owner explicitly identifies that copy as unconsumed or confirms that no food was consumed on its date. A day with no confirmed food report alone supplies insufficient evidence. Preserve legitimate later corrections and reported drinks using their IDs.

Amounts, names and provenance can be sensitive. The scan writes a complete backup of the scoped diary rows, day notes and supplement rows together with a digest-bound plan to a fresh operator-owned directory outside version control. The parent directory and evidence directory must have mode 0700. Set the evidence file to mode 0600. Keep these artifacts on the owner's private storage. Retain the existing deployment backup alongside them.

## Evidence

This synthetic example describes an earlier confirmed food, two drinks already identified on the next day and a later date with a plan. Use the database owner's UUID and IDs from private date-scoped reads. `preserve` accepts drinks, corrections and any other entries that should remain. `unconsumed` identifies specific confirmed mistakes on days that also contain legitimate food.

```json
{
  "owner_id": "00000000-0000-4000-8000-000000000001",
  "days": [
    {"date":"2024-01-10","confirmed_food":["00000000-0000-4000-8000-000000000002"],"preserve":[],"unconsumed":[],"no_food_consumed":false},
    {"date":"2024-01-11","confirmed_food":[],"preserve":["00000000-0000-4000-8000-000000000003","00000000-0000-4000-8000-000000000004"],"unconsumed":[],"no_food_consumed":true},
    {"date":"2024-01-12","confirmed_food":[],"preserve":[],"unconsumed":[],"no_food_consumed":false}
  ]
}
```

The plan holds edited copies, entries with notes or import/AI attribution, entries with connector metadata or a registered connector identity, and candidates with missing, conflicting or multiple source rows. Original entries and beverages are protected. Authorized sources are confirmed food IDs. Mark unusual beverages logged using food units in `preserve`. For unresolved provenance, retain the row and collect the missing history privately.

## Scan, approve and apply

Use the PostgreSQL-backed OpenNutrition installation with its existing Node `postgres` package and the nutrition Health refresh migration. Set `OPENNUTRITION_ROOT` to its application directory and `DATABASE_URL` through the existing private environment. Use the same connection settings for the entire operation. The standalone command targets PostgreSQL. The test harness uses a fresh in-memory PGlite instance.

```sh
node integrations/hydration/native_diary_repair.mjs scan "$PRIVATE_JOB_DIR" "$PRIVATE_EVIDENCE_FILE"
```

The command creates the job directory, reads the database in a read-only transaction and prints the plan digest and eligible/held counts. Review the private `native-plan.json` findings against the full rows in `native-backup.json`. Compare the reported dates, protected food and drink IDs, and all proposed removals with owner evidence. Record the owner's approval of that exact digest before applying it. Start a fresh scan if the approved evidence or baseline changes.

```sh
node integrations/hydration/native_diary_repair.mjs apply "$PRIVATE_JOB_DIR" "$APPROVED_DIGEST"
node integrations/hydration/native_diary_repair.mjs verify "$PRIVATE_JOB_DIR" "$APPROVED_DIGEST"
```

Apply compares the complete baseline under PostgreSQL locks, removes only the listed owner/date/ID triples, and bumps Health refresh revisions for affected dates in the same transaction. The locks briefly serialize diary and connector writes. Busy databases can time out before a change. The runner checks the projected rows inside the transaction and again in a fresh read. The row projection covers preserved foods, drinks, source records, supplement intakes and day notes. OpenNutrition computes its diary totals from these rows. Health delivery to a device requires its normal synchronization.

## Recovery

Retry the same command and digest after an interrupted connection. The local intention files and transactional receipt distinguish a committed change from an independently missing row. Replays preserve the refresh revision. If a later edit changes any scoped row, reconciliation stops for private review. The candidate retains native replay receipts. Older versions can expire them. Keep the private job directory and its verified receipts for as long as rollback is required.

Use the rollback command after the owner approves restoration of the same backed-up rows.

```sh
node integrations/hydration/native_diary_repair.mjs rollback "$PRIVATE_JOB_DIR" "$APPROVED_DIGEST"
node integrations/hydration/native_diary_repair.mjs verify "$PRIVATE_JOB_DIR" "$APPROVED_DIGEST"
```

Rollback requires the exact applied state. It restores the original rows with their IDs, timestamps, nutrient evidence and portions, then refreshes each affected date once. After rollback, a new repair requires a new scan and approval.

Run the regression with a patched OpenNutrition checkout and its installed dependencies.

```sh
OPENNUTRITION_ROOT="$PRIVATE_APP_CHECKOUT" node --test integrations/hydration/test_native_diary_repair.mjs
```

The test creates and migrates a disposable database from the app's migration journal. It covers multiple affected dates and owners, prior meals, confirmed drinks, a future plan, edits between phases, response loss after commit, repeated application and exact restoration.
