# Adaptive nutrition

Upgrade the patched v0.3.3 diary, worker and owner-only Site in that order. Grant nutrition:targets to read goals and trends. Add get_nutrition_targets and get_nutrition_trends to NUTRITION_TOOLS. Set NUTRITION_TIMEZONE to the owner's IANA zone. Preserve the separate food and water grants.

Each read takes a fresh request_id, diary_date and timezone. Poll get_nutrition_status until read_back_verified. For a week pass days=7 to get_nutrition_trends with the first date after the week. The server follows every page at one day_version per date within a transaction. It returns up to 28 daily summaries. The expenditure engine uses its normal longer lookback. Completeness follows OpenNutrition's known-energy and minimum-intake heuristic, which cannot detect every omitted meal. Exclude known partial dates from averages. Give denominators.

Set WATER_OWNER_ID for the worker and weekly timer. Set NUTRITION_PROFILE_FILE to a mode 0600 private worker-readable JSON file containing the Site owner_id and a baseline object. Optional fields are energy (kcal), protein, carbohydrate, fat, fibre, fibre_max (g) water (ml) and caffeine (mg, including an explicit zero). These owner-supplied display values fill missing goals. Optional activity is an array of authorized daily Apple Health aggregates keyed by date and timezone with complete=true. Supported fields are active_kcal, resting_kcal, weight_kg, walking_steps, exercise_minutes and completed_workouts. Use daily totals from a single source per metric. Partial coverage and conflicts are flagged. Diary weight remains authoritative. Device data never adds an exercise bonus.

## Owner-controlled changes

Weekly previews run lazily through checkInState. Pause in OpenNutrition to retain manual preferences. To authorize target changes separately, grant nutrition:adjust and enable apply_nutrition_adjustment and rollback_nutrition_adjustment on the Site. Revoke the scope to stop writes. Approve today's exact preview. Send record_id, revision as expected_revision, preview_hash and a new request_id. Rollback also takes the applied target_request_id. Retry unchanged IDs after transport failures. A conflict requires a fresh preview. Only read_back_verified confirms persistence. Changes take effect today and keep future targets and unrelated fields. Rollback refuses intervening macro changes.

## Recovery

Verify a fresh dump in an isolated PostgreSQL instance. Retain uploads, image IDs, worker unit, credentials and Site version. On failure disable new tools, restore the previous Site, worker and application image and verify health, private access and diary reads. Keep the nullable receipt column. Never restore a stale dump over newer diary activity. Use the disposable combined transport suite for mutation rehearsals.

### Optional weekly timer

Only after separate explicit consent, run integrations/hydration/weekly.py weekly with a private TARGET_TOKEN_FILE holding a dedicated nutrition:targets and nutrition:adjust token, WATER_DIARY_URL, NUTRITION_TIMEZONE and AUTO_APPROVED_RECORD set to the approved record_id. Leave the timer disabled by default. Remove the variable or revoke that token to withdraw. Pause in OpenNutrition before manual edits. Review an interrupted run against last_change before retrying. Do not expose this token to the Site.
