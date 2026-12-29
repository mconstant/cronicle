# Conversational nutrition on the private Site

This candidate extends the existing owner-private Sites plugin, D1 queue, outbound Vultr worker and pinned OpenNutrition v0.3.3 diary. The iPhone exports the diary's daily values through the existing HealthKit integration. The fixture tests exercise the export payload. Physical Apple Health evidence requires the owner's device.

See the [nutrient evidence contract and deployment procedure](nutrition-intelligence.md) for additional scopes, migrations and historical repair.

## Activate after an approved deployment

Open `/tool-check` on the owner-private Site to see the tool names its MCP endpoint currently returns. The page checks discovery without logging a meal or reading the diary. Compare that list with the tools visible in the ChatGPT session.

> Discover my private OpenNutrition tools. For this session I authorize logging what I consume, including food and water, to my private diary in AUTO. When I describe a meal I ate or how much water I drank, write it in that turn without waiting for “log it.” Use my local date, the amount consumed and the best matching evidence. Include a drink only once. Ask only about material missing details. Check the original receipt and read the diary back. Stay quiet in Ambient or Silent mode and tell me about unresolved writes at the next check-in. Respect REVIEW, pause and withdrawal.

For “I ate half a serving of my saved lentil recipe and drank 250 mL of water with lunch,” the assistant should check the recipe and call `log_meal` once with both components. A later “actually it was 300 mL total” revises the existing record once after checking its revision and authoritative input. With water-only access, a separate plain-water report uses `log_water`. If the needed write tool is unavailable, the assistant reports the unsaved item. Private notes require separate authorization.

| MCP operation | Diary grant | Result |
| --- | --- | --- |
| search_supplements | nutrition:supplements | Native product, ingredients, serving and label hash. |
| log_supplement, revise_supplement, undo_supplement | nutrition:supplements | Dose tied to an exact product, local date and instant. |
| get_nutrition_targets, get_nutrition_trends | nutrition:targets | Daily schedule and weekly evidence. |
| apply_nutrition_adjustment, rollback_nutrition_adjustment | nutrition:adjust | Separately approved preview or reversal. |
| search_foods | nutrition:search | Up to eight snapshots with IDs, serving definitions and provenance. Search by barcode or name. Select source `usda` for imported USDA foods or `recipes` for owned recipes. |
| log_meal, log_beverage | nutrition:log | One stable record ID for a food, meal or drink, with up to 32 component entries. A meal can include its drink. |
| get_nutrition_status | Site tool grant | Exact request receipt. A read result also requires its originating Site grant. |
| get_nutrition_day | nutrition:day | Local date, combined totals and missing counts, meal slots, goal, water and up to eight diary entries. Follow next_offset with a fresh UUID. |
| preview_nutrition_enrichment | nutrition:search | Read-only draft using an exact selected candidate and the shared evidence planner. |
| enrich_nutrition_entry, rollback_nutrition_enrichment | nutrition:enrich | Missing-field transactional merge or conditional inverse, each at an expected revision. |
| revise_entry | nutrition:revise | Full replacement at expected_revision, including cumulative consumption or a date correction. |
| remove_entry | nutrition:remove | Removes the connector's record at expected_revision. A durable tombstone protects its identity. |

Searches and day reads travel through the same outbound queue. Poll the original UUID or replay its original arguments to retrieve the result. A fresh read UUID obtains a new observation. The grants for writing nutrition cover connector records. The legacy hydration token and OAuth tunnel retain their original water permissions.

**Evidence and portions.** Chat interprets natural-language reports and photos and asks about actual intake, added ingredients and the preparation method. Only structured portions and evidence enter the queue. For a catalogue result map foodId or recipeId to the corresponding snake-case tool argument. For a custom snapshot give known values per serving or per 100 g/mL, then supply the consumed amount and unit. For half a recipe serving with 12 g protein per serving, the diary contribution is 6 g. Use the actual product label or matching restaurant portion when available. Preserve source IDs and distinguish label data from analytical reference data. [USDA data types](https://fdc.nal.usda.gov/data-documentation/)

**Hydration.** A drink has both consumed volume and water content. Plain water contributes its consumed mL. For a mixed drink the diary first uses its scaled water nutrient, then water computed from the final batch yield and ingredient water masses, then an explicitly sourced volume fraction. For a homogeneous 400 mL fixture batch holding 272 g water, 100 mL consumed contributes approximately 68 mL water. Missing water stays unknown on the item and increments the unknown-water count. The day water total sums known contributions. Caffeine and alcohol are separate fields. Potential diuresis has no numeric deduction. Change the personal water goal in OpenNutrition Settings. The legacy diary calculation still applies to entries created outside this integration.

**Verification.** Each mutation reserves its request UUID and updates the record, diary entries and replay evidence in one PostgreSQL transaction. A second worker exchange reads the stored rows or checks deletion. Concurrent stale revisions and changes made in the diary UI return a conflict. The logical record ID survives revisions. The component diary entry IDs may change. D1 distinguishes queued, diary_recorded and read_back_verified, retains acknowledgment timestamps in Unix milliseconds and always reports HealthKit as unverified. An expired, unknown or conflicting receipt calls for private reconciliation, including after rollback.

## Caffeine on the first pass

Search the specific preparation or product. The worker returns a separate `caffeine_reference` alongside real catalogue results. It has no food ID and never writes a dose. A broad search such as “tea” offers refinements. Exact package evidence takes precedence. Use the [USDA SR Legacy dataset](https://fdc.nal.usda.gov/download-datasets/) nutrient 1057 for the corresponding reference food only.

| Lookup | Reference caffeine | Basis and source |
| --- | ---: | --- |
| Brewed regular coffee / decaf / espresso | 40 / 1 / 212 mg | 100 g, FDC 171890 / 171889 / 171891 |
| Brewed black / green tea | 20 / 12 mg | 100 g, FDC 173227 / 171917 |
| Milk / white chocolate | 20 / 0 mg | 100 g, FDC 167587 / 167571 |
| Dark chocolate 45–59% / 60–69% / 70–85% cacao | 43 / 86 / 80 mg | 100 g, FDC 170271 / 170272 / 170273 |
| [Red Bull Energy Drink](https://www.redbull.com/int-en/energydrink/products/red-bull-energy-drink) | 80 mg | Original 250 mL serving |
| [Monster Energy Original Green](https://www.monsterenergy.com/en-us/energy-drinks/monster-energy/original-green/) | 160 mg | US 16 fl oz serving |
| Trader Joe’s [Chai Tea Mints](https://www.traderjoes.com/home/products/pdp/chai-tea-mints-074888) and [Green Tea Infused Mints](https://www.aldireviewer.com/trader-joes-chai-tea-mints-and-green-tea-infused-mints/) | Unknown | Ingredients or packaging review only. No verified mg per mint in these sources. |

For half the matching Red Bull serving, send 80 mg on a serving basis, amount 0.5 and consumed volume 125 mL. The saved dose is 40 mg. Never count the parent drink and its ingredients twice. Compare weighed brewed liquids by mass. A volume-to-mass assumption or similar brew used for an unmeasured product needs explicit estimate evidence. A reference zero applies only to that reference. Do not round an unknown or trace down to a confirmed zero.

Only the assistant should infer an unknown dose. Cite the exact comparator, preparation, conversion and uncertainty. Persist `field_evidence.caffeine` with state `estimated`, source, method and qualitative confidence. Confidence describes the evidence for that use. It is not a statistical probability. If the basis is missing, preserve the unresolved component and log other supported fields. The service validates the shape of evidence. A person or assistant still needs to judge whether a source applies.

Use `coverage.caffeine` for caffeine-specific completeness. Generic raw nutrient flags still count missing nutrient columns. The daily subtotal includes all three disjoint amounts, confirmed, other sourced and estimated. Legacy `sourced_contribution` includes confirmed. Page totals repeat. The combined diary test drives scripted assistant tool calls over MCP through the local Site, queue, Python worker and migrated OpenNutrition with synthetic records. It checks per-item doses, provenance, unresolved mints and multi-page totals. Live chat behavior and deployment require independent verification.

Upgrade the private worker for lookup, the patched OpenNutrition service for coverage and the Site for tool descriptions using the [deployment procedure](nutrition-intelligence.md). Release publication alone leaves private services and historical entries unchanged. Use [reviewed repair](private-nutrition-repair.md) for missing evidence.

## Synthetic checks

Run from a feature checkout with Node 22 or later, Python 3.11 or later and the hydration dependencies installed in a virtual environment.

```sh
node --test integrations/hydration/sites/*.test.mjs
(cd integrations/hydration && python -m unittest -q)
bash tests/bootstrap.sh
CRONICLE_SKILLS="$PWD/skills" python3 tests/ledger.py LedgerTest.test_packaged_hydration_instructions
```

With the CI-pinned Miniflare installed in an isolated npm prefix, set NODE_PATH to that prefix's node_modules and TEST_PYTHON to the virtual environment's Python. Run `node integrations/hydration/sites/d1-replay.cjs`. It stages the previous journal, migrates D1 with a pending water job, and runs the actual outbound worker over loopback against a synthetic diary. Both queues rehearse a lost acknowledgment.

Against a disposable checkout at `11bf5ffd7c344a3994f5ac42febbeaecec4bea31`, apply `integrations/hydration/opennutrition-v0.3.3.patch` with `git apply --check` followed by `git apply`. Run `npm ci`, `npm run typecheck`, and the following isolated database and mobile payload tests.

```sh
npx vitest run tests/integration/cronicle-nutrition.test.ts tests/integration/cronicle-hydration.test.ts tests/integration/diary.test.ts tests/integration/opengym-link.test.ts tests/unit/native-app.test.ts --maxWorkers=1
```

To exercise all seven tools across the complete local transport, copy `sites/combined-diary.test.ts` from the hydration integration to `tests/integration/cronicle-transport.test.ts` in that disposable upstream checkout. Set CANDIDATE_SITES to the absolute Cronicle hydration/sites directory, NODE_PATH to the same Miniflare node_modules, and TEST_PYTHON to the hydration virtual environment's Python. Run `npx vitest run tests/integration/cronicle-transport.test.ts --maxWorkers=1`. It uses a temporary D1 database, a synthetic user and loopback HTTP on ephemeral ports.

| Conversation rehearsal using synthetic data | Expected action |
| --- | --- |
| “Log this plate” with an unlabeled food photo | Identify visible components, ask how much was eaten and about the highest-impact hidden ingredients. Keep an unresolved portion in draft. |
| “We shared this equally” with a two-serving label | Clarify how many people and how much was eaten. Scale the per-serving basis once. |
| “The shaker holds 500 mL. I've had 120 mL so far.” Later, “200 mL total now.” | Queue one 120 mL drink, then revise the same record to 200 mL. Check the water contribution and caffeine fields independently. |
| “Here's yesterday's whole day” near midnight | Resolve the owner's local date. Group by slot, report each pending or verified receipt, and retry only the affected operation. |
| “Save this privately for later” | Check the authorized personal destination, save and read back the draft. Diary and HealthKit remain separate destinations. |

## Deployment checklist

1. Record the owner's deployment approval, exact commit, existing Site version, private audience, plugin identity, current worker units, app image digest and Compose override in the private operator record. Check a restorable database backup, D1 recovery options, private listeners and Tailscale Serve/Funnel status. Keep credential files, diary history and the operator record outside the repository.
2. Build the patched pinned OpenNutrition app away from production using the existing [app-only procedure](chatgpt-water.md). Verify the image's tests and digest. On the existing private Compose project apply the app image and additive migrations through 0026 following the installation's migration policy. Confirm app health, existing water grant and a loopback-only app listener. Use a separate Connected apps token with only the required nutrition scopes. Deselect the default summary grant.
3. Stage the existing owner-private Worker checkout with `python3 integrations/hydration/sites/stage.py --bridge PRIVATE_CHECKOUT`. Confirm the ordered journal, unchanged water migration and additive nutrition migrations through 0002 in the archive. Use the existing Site and MCP plugin. Start with an empty `NUTRITION_TOOLS`. Preserve water runtime settings and service credentials.
4. In the private Site environment set a distinct high-entropy `NUTRITION_POLLER_TOKEN` and the owner's IANA `NUTRITION_TIMEZONE`. `NUTRITION_TOOLS` is a comma-separated allowlist of the approved MCP names in the table above. A matching owner and a separate poller credential are required. The queue uses the existing configured TTL (120–3600 seconds), 60-second leases and five attempts per phase. Choose a delivery window long enough for both phases.
5. Install the candidate `poller.py`, `diary.py`, `nutrition_repair_plan.py` and its venv under root-owned `/opt/cronicle-nutrition`. Put `WATER_SITE_ORIGIN`, `WATER_DIARY_URL` and `WATER_OWNER_ID` in `/etc/cronicle-nutrition/worker.env`. These existing names select the same private transport and owner. In that directory place mode-0600 `site-service` (existing Sites service credential), `site-poller` (new nutrition poller secret) and `diary-token` (new scoped diary token). Install and verify the [separate systemd unit](../../integrations/hydration/sites/cronicle-nutrition-worker.service). It runs `poller.py --nutrition` and uses its own private runtime directory. Confirm a stable PID and restart count.
6. After the approved private publish and grant activation, verify audience, discovery and a scoped read. A hosted synthetic rehearsal needs a fixture diary. Keep fixture entries out of the owner's real diary. On the first authorized real write, compare its status to the private diary day and exported values. Check a water-only token still receives 403 on nutrition operations.
7. D1 clears the structured payload on terminal acknowledgment. Completed read results remain retrievable until the delivery TTL and opaque receipts for seven days. Cleanup runs during nutrition operations including idle claims. Total inactivity defers physical cleanup until the next exchange. Provider backups and chat retention are independent. Keep the worker polling through cleanup on withdrawal. The private diary retains request fingerprints and record revisions for durable replay. Never send raw bodies or exceptions containing SQL parameters to telemetry.

## Rollback

1. Stop accepting new nutrition work by withdrawing its Site allowlist. Inspect outstanding nutrition requests privately against the diary. A previously leased call may already have committed. Retain its original identifiers. Keep the water service and grants active.
2. Allow cleanup claims with the nutrition credential through the retention window, or arrange an authorized private cleanup. Then stop and disable only the nutrition worker and revoke its diary token and dedicated poller credential. Preserve a shared Sites service credential still required by water.
3. Restore the prior owner-private Site bundle and private app image/override with the same Compose project, database and volumes. Retain the additive tables and migration history. Restoring a whole database backup would also revert intervening diary activity. Check app health, water discovery and worker status. Diary changes and exported HealthKit samples require their own reconciliation.

## Reconcile the private draft after approval

Use the owner's selected private Basic Memory destination. Read the draft at its current checksum. For every local date read **all** OpenNutrition pages, including entries created by other clients. Check that day_version matches across pages, repeating the read if the diary changed. Compare stable record IDs and revisions first, then meal slot, item identity, portion, nutrients and water. A similar name alone cannot establish a match. Mark existing matches in the draft, hold ambiguous matches for the owner, and submit only confirmed missing consumed entries.

Persist the chosen record and request UUIDs in the draft before submission. On interruption reuse those UUIDs and inspect the current receipt and day. Read back each completed revision, check the expected change in daily nutrient totals and water, and verify counts against the pre-import baseline. Use a checksum-guarded private draft update and read it back. Keep the list and all totals out of the PR and shared notes.

On the iPhone refresh each affected date in the native app with its Health permissions enabled. Inspect OpenNutrition's source-specific Apple Health samples for water and each exported nutrient, including both dates of a moved entry. Compare amounts to the diary's rounded export and check that repeated refreshes replace the daily sample. Record `apple_health_verified` privately only for dates and fields independently observed. Record pending device verification wherever evidence is missing.

See [adaptive nutrition](adaptive-nutrition.md) for permissions, reports and recovery.

## Candidate diary integrity and supplement checks

Use the pinned upstream revision in the quality workflow. Migrations 0025
and 0026 add target receipts and planned entries. Back up and rehearse
restoration in isolation before an authorized upgrade. No existing intake
moves automatically. During rollback keep both additive migrations, pause
new plan confirmations and retain the new client outbox. Older builds
cannot display these plans or safely interpret every pending operation.

Set the same owner zone in OpenNutrition and the private Site. For water
also set WATER_TIMEZONE on the Site and water worker. Check the device's
local clock and optional day boundary. UTC is the fallback for unconfigured
queue date validation. Preserve the consumed local date even if delivery
crosses midnight. If the intended date is unclear, ask before logging.
For an explicit date correction supply correct_from_date matching the
original stored date on revise_entry. Verify both affected dates.
The native diary refreshes visible data every 30 seconds while online and
on visibility changes. The dashboard displays plans separately. Confirm a
planned item only after consumption. Legacy pending writes from older
clients may lack a plan marker. When the original zone or cutoff could make
the date a future day, the updated outbox keeps the meal as a plan or
flags the dose for review. Check these before reconnecting older clients.
Food imports containing future dates are refused as a whole. Scheduled
food appears on shopping lists and separately in JSON exports.

Use search_supplements to match the exact product and label. The log,
revise and undo operations share the nutrition:supplements grant, and
the Site must separately allow each operation. A dose uses the quantity
and unit printed on the label, a product UUID, the returned label_hash,
a timestamp with offset, the configured timezone and local date. The diary
converts this quantity to native servings. It rejects wrong units, stale
labels and duplicate product timestamps. Check supplement_reconciliation
on every day page with nutrition:day. Inspect counts_toward_totals and
possible_double_count before interpreting combined values. A conflict
requires fresh evidence. Never substitute a medication or food entry.

### Apple acceptance

Watch supplement logging is outside the CLI and chat release. A paired
transport and hardware trial remain open. Verify the date, quantity, owner, offline retry and read-back
after reconnecting before enabling any real shortcut.

The synthetic Health bridge checks export values, correction and removal
for authorized fields. On an authorized device, check OpenNutrition's
source, a single daily Water total, a partial serving, a correction, a
second sync and removal. Compare dates and individual nutrient samples.
Apple documents replacement of a sample with the same [sync identifier](https://developer.apple.com/documentation/healthkit/hkmetadatakeysyncidentifier)
and a higher version. [Waterllama's guide](https://waterllama.notion.site/Apple-Watch-Sync-other-devices-205e78a7b8f3496cb377a7583b75d3dc)
describes Apple Health sharing. It does not establish that Waterllama
imports this daily total or propagates its edits. Check the receiving app
separately, and keep a single writer for each drink.
