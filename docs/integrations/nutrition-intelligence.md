# Nutrient evidence and release acceptance

The v1.17.0 candidate extends the existing v0.3.3 private diary patch. A captured snapshot is an observation on one original serving, 100 g or 100 mL. The component amount determines the multiplier. Daily totals use scaled diary values. Nutrient concentrations, evidence bounds and the selected product formulation stay on the original basis.

## Failure chain and regressions

| Stage | Observed on the nutrition-capable baseline | Candidate check |
| --- | --- | --- |
| Conversation | Tool guidance accepted a drink classification with no numeric dose. The existing drink and meal schemas required no comprehensive evidence. | Search for exact foods, negotiate material ambiguity, track nutrient-level evidence and verify the complete day. An unresolved dose stays visible. |
| Food source | Imported products and recipes can legitimately lack nutrients, have partial ingredients, or lack density. Full-text search returns candidates, including irrelevant matches. | Match identity, preparation, serving basis and conflicting values. A component can combine label, catalogue and ingredient estimates. |
| Payload and validation | Numeric canonical caffeine already survived a custom snapshot. The public Site schema accepted arbitrary numeric keys that the strict diary endpoint rejected. It could not carry per-field evidence or local times. | Registry-parity transport check, bounded evidence map, validated local time and IANA zone. |
| Persistence and correction | Custom snapshot resolution constructed empty flags. Full revisions deleted and inserted component rows. Native edits could invalidate a connector revision. | Persist field flags/evidence. Lock the stored rows for a missing-field merge. The audit stores the inverse in the same transaction. |
| Aggregation | The reducer omitted entirely absent codes. A value already marked partial could become estimated in a nested sum. Combined totals included counted supplements while the connector returned only food rows. | Registry-wide coverage, counts of unresolved entries, preserved partial subtotals, paged supplement detail and stable day versions. |
| Presentation | A mutation receipt verified a stored row fingerprint without establishing the expected nutrition or completeness. | Compare the requested scaled changes with fresh full-day data. Report known subtotals, numeric contributions and unresolved sources. |
| Native export | The baseline already exported caffeine in mg and water in mL. Refresh observed the visible date and previous date. A whole-day fingerprint could hide a previously denied field. | Transactional per-date revisions, per-account/device acknowledgements and field-level native receipts. Apple Health and downstream observations require device evidence. |

## Connector contract

- A search result identifies a candidate. The optional read-only preview accepts its exact food or recipe ID, name, basis, and known nutrient map. For a serving or recipe include the selected capture timestamp. The worker uses the same planner as the historical job and its existing search grant. No portion is written by a preview.
- An entry can carry a default `consumption_time`; a component can override it. Use `local_time`, `timezone`, `approximate` and `reported`. A late log retains the local diary date and reported time. Readback includes `logged_at`.
- `snapshot.nutrients` and `snapshot.field_evidence` use canonical registry keys. Evidence holds state, source, method, confidence and optional low/high on the original basis. Record the label, source ID or URL in source. Method records match, calculation and portion assumptions. Store missing measurements as absent numeric fields. Declared zeros and traces can both be numeric zero and retain different states.
- `get_nutrition_day` returns combined totals and registry-wide coverage. `known_subtotal` includes estimates; `sourced_contribution` includes explicitly confirmed values. Never add the confirmed subset again. Null subtotal indicates no numeric observation. An explicitly not-applicable value or absent supplement ingredient does not create a missing meal measurement. Check `unresolved_caffeine` for individual sources. Read every page, including supplement-only pages. A new UUID starts each read and the original UUID retrieves its receipt. Send `expected_day_version` on subsequent pages and restart on conflict.
- `enrich_nutrition_entry` and `rollback_nutrition_enrichment` require the additional `nutrition:enrich` grant and separate explicit Site allowlist entries. The merge accepts exact component IDs, missing per-basis nutrients, field evidence and an expected record revision. The private repair ingress additionally requires the target local date. A before-image protects the prior evidence. A stale revision, altered fingerprint, tombstone, existing numeric field or inconsistent drink classification prevents the write.
- A repair never submits the scaled day payload to `revise_entry`. Whole-container progress and intentional time corrections still use the authoritative replacement input. Refresh every affected date, including both dates of a moved record.
- Keep each write within 32 KiB and 32 components. Day pages contain up to eight rows and shrink for large evidence maps. Follow `next_offset` instead of assuming eight. A single logical repair that exceeds the write limit requires review. Avoid splitting a consumption event merely to attach metadata.

## Deployment and rollback

1. Record the approved commit and deployment identity privately. Save the existing image digest, Compose override, worker version, Site version, audience, D1 bindings and migration journal. Create a protected PostgreSQL archive and restore it to a disposable database. Verify the restored table data and backup checksum. Maintain a rollback path for uploads and D1.
2. Apply the repository patch to upstream v0.3.3 at `11bf5ffd7c344a3994f5ac42febbeaecec4bea31`. Build and test the replacement app image. On the existing Compose project, roll forward the additive diary migrations through 0024. Keep app-only, loopback and private HTTPS settings. Verify health and the effective migrations and scoped token on the real installation.
3. Install the matching worker, including `nutrition_repair_plan.py` beside `diary.py`. Keep the existing water worker running. Deploy the staged bridge to the existing private Site with D1 migrations 0000–0002. Verify the exact Site version, owner-only audience, original water tools, new tool discovery and fresh readback. Keep the repair ingress disabled until the deployment, permissions and backup have been verified.
4. Activate the one-time repair using its private local date, owner binding and separate repair token. Record a dry-run report, conditional mutation receipts, before-images and the final independent rerun in owner-only storage. Run the deployment hook described in the historical repair runbook. Withdraw the short-lived repair credential when the job is verified.
5. Build/install the matching native iPhone app through the authorized distribution process. Enable supported dietary permissions in the app and allow its next foreground sync. On upgrade, an iPhone with a legacy unbound Health export preference must turn on Apple Health once while signed into the intended account. Inspect the historical date in Apple Health by source and quantity, including a repeat sync. Verify downstream applications and Watch independently.
6. For rollback, disable new repair submissions, reconcile in-flight receipts, and conditionally undo only the affected enrichment requests at their exact resulting revisions. Hold subsequent owner/native edits for review. Restore prior Site code, worker and app image after reconciling the queue. Keep additive tables and existing volumes. Recheck the private water path and refresh affected dates on the iPhone.

The local and CI suites use synthetic diary content. The published repository carries no real repair target, receipt or diary data.

## Synthetic evaluation index

| Evaluation | Evidence |
| --- | --- |
| A–D | Combined Site/worker/diary fixture checks 32 mg per 100 mL at 250 and 125 mL, plus food caffeine. Coverage and enrichment tests exercise unknown sources and failed corrections. |
| E–G | Migrated diary tests check a shared restaurant order, a separately eaten egg, portion evidence and a multi-serving package. |
| H–J | The combined fixture verifies identical component IDs and water, a real second planner run and rollback. The historical runner tests complete-day validation and interruptions. Coverage tests distinguish zeros, traces, partials and entirely missing fields. |
| K | D1 lease/replay tests, exact receipts, interrupted jobs, date/version validation, native edit conflicts and conditional rollback. |
| L | Native payload and historical refresh tests, iOS shell compilation in CI. Device consent, source samples and downstream observations remain separate acceptance steps. |
| M | Use the synthetic turns in `tests/acceptance/nutrition-conversation.json` with the packaged skill. Withhold the expected answers during the run and compare speech, owner attribution, writes and cumulative corrections. Packaging tests exercise instruction distribution. |

[Private historical repair configuration and CLI](private-nutrition-repair.md)
