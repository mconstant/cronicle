# Owner-private historical nutrition repair

The historical runner fills evidenced gaps for a single owner-approved local date in the private diary. It uses the existing Sites nutrition tools and their queue, outbound worker and diary readback. The repair modifies existing connector entry IDs in place. Calories, aggregate macronutrients, water, alcohol, portions, meal positions, timestamps and supplement intake remain fixed. Missing caffeine can be filled when source evidence agrees with any recorded beverage classification.

## Repair one connector entry

For “add the iron from this label to yesterday’s meal,” use the ordinary owner-private nutrition tools. Read the local date with `get_nutrition_day`, following `next_offset`. Match the intended component and retain its `entry_id`, connector `record_id`, current revision, portion and original basis. An entry without a connector record ID must be updated in its original diary editor.

With an exact food or recipe match, use `preview_nutrition_enrichment` against the stored `basis_nutrients`. The preview receives the numeric map alone. Compare any proposed additions with the stored `basis_nutrients`, scaled nutrients, `nutrient_flags` and `field_evidence` before submitting a change. Preserve traces and owner-attributed unknowns or corrections even when a catalogue preview offers a number. With a matching product label, check the serving definition and any conversion to the stored basis. With the `nutrition:enrich` grant and the Site tool enabled, use `enrich_nutrition_entry` with a fresh request ID, the existing record ID and `expected_revision`. Include only missing eligible nutrients and their `field_evidence` in the changes for that component. Leave disputed or unsupported fields unresolved. A repair preserves existing values, declared zeros, traces and owner corrections. If all evidenced values are already present, there is nothing to write.

Poll `get_nutrition_status` by the original request ID. Read the date again to verify the same IDs, new values and evidence, original portion and expected daily contribution. For example, adding 6 mg iron per serving to a half serving contributes 3 mg. On a conflict, read the current record before deciding whether any work remains. Never create another consumption event or copy a scaled day row into a full replacement.

For a day with several entries, use the dry-run plan below to review candidates, proposed fields and unresolved findings together.

## Activate for an approved release and date

1. Record the owner’s approval, the deployed commit and app image digest, the owner-private Site deployment ID, the Site release, the Site-scoped owner ID, the owner’s IANA time zone and the approved local date. Complete the normal [private nutrition deployment](chatgpt-nutrition.md). Verify the separate nutrition worker, its scoped app token including `nutrition:enrich`, and the deployed owner-only permission boundary.
2. On the owner-private Site, allowlist `get_nutrition_day`, `search_foods`, `get_nutrition_status` and `enrich_nutrition_entry` for the repair. Set `NUTRITION_REPAIR_DATE` to the exact approved local date and set a dedicated, high-entropy `NUTRITION_REPAIR_TOKEN` distinct from both poller tokens. Use the existing Sites service credential only on its supported dispatch to `/worker/nutrition/repair`. The route verifies the repair credential and owner, rejects other read or mutation dates, and confines status to repair queue receipts. Owner rollback uses the ordinary MCP session and its separately approved `rollback_nutrition_enrichment` allowlist.
3. Before applying the reviewed plan, take a real PostgreSQL custom-format backup of the deployed private diary and restore that archive into an isolated disposable database. Verify that the restored diary, supplement intake, connector records and request data are complete using the installation’s private checks. Record the archive SHA-256 and the successful restore verification together. The runner recomputes the digest and checks the archive contents with `pg_restore --list`. Keep the archive and rehearsal evidence on private storage.
4. Create a private directory owned by the invoking operator with mode 0700. Keep configuration, evidence, credentials, backup, SQLite job and exported reports under protected directories outside the Cronicle checkout. Use absolute paths and regular files with mode 0600. The Site service and repair credential each have a separate file containing just that credential.

The private configuration object uses these keys.

| Keys | Values |
| --- | --- |
| `owner_id`, `timezone`, `diary_date` | Site-scoped owner ID, IANA time zone and approved YYYY-MM-DD date |
| `site_origin`, `site_version` | Fixed published HTTPS Site origin and the live repair release version |
| `site_service_file`, `site_repair_file` | Protected credential files |
| `deployment_attestation`, `backup_attestation` | Protected JSON files with the deployment and backup evidence |
| `evidence` | Optional protected JSON file with explicitly selected food sources and original-basis evidence |

The deployment attestation repeats `owner_id`, `timezone`, `diary_date`, `site_origin` and `site_version` and includes `owner_private: true`, `owner_approval`, `deployment_id`, `release_commit`, `app_image_digest`, and ISO 8601 `activated_at` with an offset. Its `verified` object records the applied diary migration `0024_nutrition_health_refresh`, Site migration `0002_repair_jobs`, and the three successful checks `private_health_ok`, `compatible_worker` and `scoped_owner_grant`. Use `diary_migration` and `site_migration` as the migration keys. Check the live migration journals, worker image or installed file versions, private health endpoint and the token's owner and scopes before recording these values. Keep the approval reference private. Live capabilities must agree with the deployment and return the four expected operations. Add `automatic_repair_approved: true` only when the owner approved automatic execution for this scope.

The backup attestation repeats `owner_id`, `diary_date` and `site_version`, and includes `backup_path`, `sha256`, `created_at`, `restore_verified_at` and `restore_evidence`. The restore evidence is a protected JSON file with matching `owner_id`, `sha256` and `verified_at`, plus `disposable_restore_verified: true`, `operator` and a private `verification_record` reference. Prepare this attestation after the database restore rehearsal.

## Evidence selection

The planner first matches stable food, recipe or provider identifiers and the original basis. Serving and recipe snapshots need the same captured version. A custom connector snapshot can use an exact multiword unbranded USDA name and preparation on the same mass or volume basis when recorded nutrients corroborate the match. Its proposed fields are marked estimated. Beverage recipes, variant ambiguity, known-value disagreements and overlapping conflicting evidence require review.

The optional evidence document contains `owner_id`, `diary_date` and `selections`. Use a selection for a known product label, restaurant portion, actual recipe, warranted analytical reference or another source selected with the owner. Keep the supporting reference and portion interpretation in the private evidence.

| Selection keys | Values |
| --- | --- |
| `entry_id`, `record_id`, `name`, `amount`, `unit`, `entry_basis` | Values from the original day read matching the intended item |
| `source_basis`, `source_units_per_entry_basis`, `basis_evidence` | Source basis, multiplier to the stored snapshot basis and the reason the conversion applies |
| `source`, `method`, `confidence` | Stable source reference, short matching method and low, medium or high confidence |
| `nutrients` | Map from canonical nutrient codes to objects with `amount`, `state` and optional `low` and `high` |

The bases are `g` for 100 g, `ml` for 100 mL and `serving` for one serving. A source reporting per 50 g serving supplies a factor of 2 for a stored 100 g basis. Keep method plus any conversion explanation within 120 characters. Supply canonical nutrient units as defined by OpenNutrition. Numeric evidence states are `confirmed`, `sourced`, `estimated`, `declared_zero` and `trace`. Use amount zero for an explicit zero or a source-reported trace and preserve the distinction in `state`. Leave unreported amounts absent. The planner holds conflicting sources, protected recorded values, explicit owner corrections and unmatched entries for private review.

## Plan, apply and verify

Run with the hydration Python environment from the Cronicle checkout. Keep one protected configuration directory for this deployment. The runner derives its SQLite filename from the owner, local date and enrichment protocol in that directory, so repeating the deployment step uses the same job.

For a preapproved automatic repair, invoke this command after the approved release is live and the backup restore rehearsal passes.

```sh
python integrations/hydration/nutrition_repair.py --config /private/path/repair.json run
```

The command plans or resumes the existing job and writes a protected `.plan.json` dry run before issuing any mutation. It records a protected `.run.json` outcome after verification or a blocker. A second invocation reuses the verified result or continues with the original outstanding UUIDs.

Use the following sequence when the owner wants to review the dry run before authorizing the mutations.

```sh
python integrations/hydration/nutrition_repair.py --config /private/path/repair.json plan
python integrations/hydration/nutrition_repair.py --config /private/path/repair.json report --output /private/path/plan-review.json
python integrations/hydration/nutrition_repair.py --config /private/path/repair.json apply --plan-id REVIEWED_PLAN_UUID
python integrations/hydration/nutrition_repair.py --config /private/path/repair.json report --output /private/path/verified-report.json
```

Review the planned field additions, held entries and source conflicts in the protected plan report. The approved plan binds the private deployment and evidence bytes. For a source correction at review time, confirm the previous job has no issued requests. Preserve that dry-run job and report in a private archive before preparing the corrected job in the configured directory.

The runner stores the original day, exact canonical payloads and request UUIDs before sending anything. Each day page gets a fresh read UUID and is polled by that UUID. A mixed day version restarts the read. Before any prepared writes, the runner reads the day again and requires a fresh plan to match remaining saved payloads. Each mutation is revision-fenced. After independent queue readback, it reads the full day and checks entry IDs, original portions, per-field evidence, untouched values, calories, macros, water, supplement counts and contributions, additive totals and coverage. A fresh evidence replan must propose zero additional writes. The report includes counts, unresolved findings and private receipt history.

On interruption, resume with the same config, job and approved plan ID. The runner inspects the original receipt before retrying and can reuse the saved UUID when the receipt is unknown inside the replay window and the day still matches the expected state. For a terminal conflict, expired receipt, old unknown receipt or readback mismatch, retain the job and reconcile the original IDs privately before further mutations. Close the temporary repair route by withdrawing its repair token and date after reconciliation. Retain the routine nutrition and water settings required for ordinary use.

## Rollback an enrichment

Use the protected report’s persisted rollback draft for an independently verified enrichment. Confirm the original request is the active enrichment on its record. In the owner’s ordinary MCP session, send the saved `rollback_nutrition_enrichment` arguments and follow `get_nutrition_status` with its rollback UUID. The rollback is fenced by the saved expected revision and removes the fields and evidence introduced by the target enrichment. If the record changed after enrichment, reconcile the conflict privately with the owner.

Read back every page of the affected date using new read UUIDs. Confirm that the targeted values and evidence returned to their original state, the entry IDs and unrelated changes are intact, and the expected totals and supplement baseline agree. Store the rollback receipt with the original job. Reconcile Apple Health independently on the authorized device when applicable.
