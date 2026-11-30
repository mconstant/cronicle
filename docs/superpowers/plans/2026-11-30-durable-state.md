# Durable State Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make persistence an invariant across hosts. Withdrawn commitments
stay closed, time intervals travel in handoffs, the calendar chronicle is
defined, and a notes format has a deterministic checker and migration
previewer.

**Architecture:** All code goes in `ledger.py` using only the standard
library, with tests in `tests/ledger.py` against fixture folders. Host
behavior lives in `skills/cronicle-chat/SKILL.md`, backed by acceptance
scenarios.

**Tech Stack:** Python 3 stdlib, Taskwarrior 2.6 and Timewarrior 1.4 in the container, Markdown and YAML-subset front matter.

**Spec:** `docs/superpowers/specs/2026-11-30-durable-state-design.md`

## Global Constraints

- No new dependencies, so there is no YAML library. Parse only the front-matter subset Cronicle writes: `key: value`, `key:` followed by `- item` lines, quoted strings.
- Keep handoff `schema_version` at 1. The new fields are optional.
- Never count estimated minutes as worked time. A missing interval is "unknown", never zero.
- Everything that `notes migrate` changes on disk gets a rollback file. Nothing is ever deleted.
- Fixtures must be synthetic. No personal data.
- Version: `v1.10.0`.

## Review Focus

1. Front matter written by Basic Memory itself (`title`, `type`, `permalink`, `tags` list) must parse alongside Cronicle's keys, and unknown keys must be preserved.
2. A register table whose rows have extra or missing cells must be reported with its line number, not crash.
3. Re-importing a handoff whose intervals already exist must not call `timew track` again.
4. `notes migrate --apply` run twice must change nothing the second time.
5. A withdrawn commitment must not appear in `report commitments`, daily `commitments`, or `report chronicle` as planned work.

---

### Task 1: Withdrawn commitments

**Files:** Modify `ledger.py` (`commitment()`); Test `tests/ledger.py`

**Interfaces:** Produces the commitment state `withdrawn`. It is closed (excluded by `open_commitments`) and allowed from any task status.

- [ ] **Test** `test_withdrawn_commitment_leaves_reports_and_stays_closed`:
  - Create an accepted $200 commitment with `due`, then set `state: withdrawn`.
  - Assert `report commitments == []` and the daily `commitments == []`.
  - Assert the record keeps `compensation.amount_minor == 20000` and `scope`.
  - Export *before* withdrawing, then import that older export afterwards. Assert the conflict is reported and the state stays `withdrawn`.
  - Assert `fulfilled` is still refused while the task is pending.
- [ ] **Run it.** It fails with "Expected one of".
- [ ] **Implement.** Add `withdrawn` to the `choice` list.
- [ ] **Run the suite.** It passes. Commit `feat: add withdrawn commitments`.

### Task 2: Time intervals in handoff v1

**Files:** Modify `ledger.py` (`manifest`, `export_handoff`, `parse_handoff`, `check_record`, `import_handoff`, `KNOWN_KINDS`); Test `tests/ledger.py`

**Interfaces:**
- Produces `interval_id(start, end, tags) -> str`: the first 16 hex characters of a sha256 of `start|end|tag,tag` (tags sorted).
- Payload key `intervals`: a list of `{id, task?, start?, end?, date?, minutes?, start_source, end_source, note?, tags?}`. The sources are `measured`, `reported`, `estimated` or `unknown`.
- `manifest()` counts and lists `intervals` IDs.
- Export takes `timew export :all` rows as `measured`/`measured` and removes `timewarrior_intervals` from `not_included`.
- Import:
  - An interval with both `start` and `end`, and an ID not already local, goes through `timew track <start> - <end> <tags...>`.
  - Any other interval is saved as record kind `time-entry`, with id equal to the interval ID.
  - Local IDs are computed from the current timew export plus existing `time-entry` records.
  - An `estimated` interval is stored as a `time-entry`, never tracked.

- [ ] **Tests:**
  - `test_intervals_round_trip_and_reimport_is_idempotent`: track two intervals, export, import into a fresh store twice. The second import's `unchanged.intervals` is 2 and `report time` has exactly 2 rows.
  - `test_unknown_and_estimated_intervals_are_never_counted_as_worked`: a payload with an unknown-start reported interval of 45 minutes and an estimated one. After import, `report daily` `closed_seconds == 0`, and both appear as `time-entry` records.
  - `test_v1_handoff_without_intervals_still_imports`: the existing chat fixture.
- [ ] **Run them.** They fail.
- [ ] **Implement.** One line on the approach: `timew track` takes ISO times. Convert `YYYYMMDDTHHMMSSZ` to ISO with `datetime.strptime`.
- [ ] **Run the suite.** It passes. Commit `feat: carry time intervals in handoffs`.

### Task 3: Calendar chronicle reference

**Files:** Modify `ledger.py` (`report` kind `chronicle`); Test `tests/ledger.py`

**Interfaces:** Produces `report chronicle --day YYYY-MM-DD`, which returns a list of entries:
`{id, title, all_day, start, end, date, source, description}`.
- Timed entries come from timew intervals that overlap the day. The title is `✓ ` plus the tags joined with " · ".
- A `time-entry` whose `date` equals the day becomes `all_day: true` with the title `✓ <note or task> (time unknown)`.
- `estimated` entries are excluded.
- `description` ends with `cronicle:<id>`.

- [ ] **Test** `test_chronicle_entries_are_done_work_only`. Seed one tracked interval, one unknown-time `time-entry` dated that day, one estimated entry, and an open commitment due that day. Assert:
  - there are exactly 2 entries;
  - their IDs are stable across two calls;
  - every title starts with `✓`;
  - nothing matches the commitment's task.
- [ ] **Run it.** It fails, because the report kind isn't valid yet.
- [ ] **Implement.** Make `--day` allowed for `chronicle` as for `daily`.
- [ ] **Run the suite.** It passes. Commit `feat: add calendar chronicle entries`.

### Task 4: Notes format v1 and `notes check`

**Files:** Modify `ledger.py` (new `front_matter`, `tables`, `load_notes`, `check_notes`, a `notes` subcommand); Create `docs/notes-format.md` and the fixture folders `tests/fixtures/vault-good/` and `tests/fixtures/vault-bad/`; Test `tests/ledger.py`

**Interfaces:**
- `front_matter(text) -> (dict, body)`
- `tables(body) -> list[{"headers": [...], "rows": [{header: cell}], "line": n}]`
- `load_notes(dir) -> {relpath: {"meta", "body", "tables"}}`
- `check_notes(dir) -> {"ok": bool, "problems": [{"code", "note", "detail"}], "readiness": {note: state}}`
- CLI: `cronicle notes check DIR`. Exit code 1 when `ok` is false, and the JSON goes to stdout either way.

**Checks and codes:**

| Code | Condition |
| --- | --- |
| `missing_id` | A canonical note (`campaigns/`, `projects/`, `manifests/`, `mise-en-place/`, `artifacts/`, `policies/`) has no `cronicle_id` |
| `duplicate_id` | Two notes, or two register rows, share an ID |
| `duplicate_asset` | The same asset ID appears in `inventory/assets.md` more than once |
| `unknown_reference` | A manifest or readiness row cites an ID found in neither `inventory/assets.md` nor `inventory/supplies.md` |
| `unknown_location` | An asset's `Location` is not in `locations/index.md` |
| `location_cycle` | A location's chain of parents loops |
| `ledger_invalid` | `ledger.md` fails `parse_handoff` |
| `stale_checkpoint` | A note under `journal/` or `archive/` that lacks `authoritative: false` mentions a commitment UUID next to `accepted` or `tentative`, while the ledger holds that commitment as withdrawn, declined or fulfilled |
| `artifact_without_uri` | An artifact note has `status: uploaded` and an empty `uri` |
| `artifact_pending` | An artifact note has status `pending` or `failed`. Reported as information |
| `pending_operation` | A `journal/operations.md` line has `pending` and no matching `done` line for its op ID |
| `report_missing_interval` | A `time/reports/` note's `intervals:` list cites an ID absent from the ledger |
| `bad_row` | A table row's cell count differs from its header row |

**Readiness states:**
- Each `mise-en-place/` note has a table `Need | Qty | At`.
- Its state is `ready` when every need is present (qty met, location under `At` if given), `partial` when some needs are met, and `blocked` when a row with `Blocking: yes` is unmet.
- `unknown` means a referenced item has no `Observed` value. `stale` means the newest `Observed` value is older than the note's `stale_after_days` (default 30).

- [ ] **Tests:**
  - `test_good_vault_passes_and_computes_readiness`
  - `test_moved_asset_keeps_one_row_and_manifests_stay_consistent`. A moved fixture copy keeps the same ID, so the check passes. A copy with a duplicated row fails with `duplicate_asset`.
  - `test_bad_vault_reports_every_problem_code`. Every code appears once in `vault-bad`.
  - `test_basic_memory_front_matter_is_preserved`
  - `test_ragged_table_is_reported_not_fatal`
- [ ] **Run them.** They fail.
- [ ] **Implement.**
- [ ] **Run the suite.** It passes. Commit `feat: add notes format v1 checker`.

### Task 5: `notes migrate` preview, apply and rollback

**Files:** Modify `ledger.py`; Test `tests/ledger.py` with `tests/fixtures/vault-legacy/`, which mirrors the maintainer's known note names using synthetic content.

**Interfaces:**
- `cronicle notes migrate DIR [--apply] [--rollback FILE]`
- The preview prints `{"notes": [{"note", "class": canonical|checkpoint|derived|unknown, "changes": {key: value}}], "conflicts": [...]}`.
- A dated note under `journal/`, or one with a date in its name outside `journal/`, is a `checkpoint` and gets `authoritative: "false"`.
- Canonical notes without an ID get a new `cronicle_id`.
- `--apply` rewrites only the front matter and writes `migrations/<timestamp>-rollback.json` with the original front matter of each changed note.
- `--rollback FILE` restores those front matters.

- [ ] **Tests:**
  - `test_migrate_preview_changes_nothing`, by comparing file hashes.
  - `test_migrate_apply_is_idempotent_and_reversible`. Apply, then apply again: no changes the second time. Then roll back, and the bytes are identical to the original.
  - `test_migrate_flags_a_resurrecting_checkpoint`. A legacy journal note says a withdrawn commitment is accepted, so it appears in `conflicts`.
- [ ] **Run them.** They fail.
- [ ] **Implement.**
- [ ] **Run the suite.** It passes. Commit `feat: add non-destructive notes migration`.

### Task 6: Skills, docs and acceptance

**Files:**
- Modify `skills/cronicle-chat/SKILL.md`: replace "Durable notes", "Note layout" and "Save this chat" with the v1.10 rules from the spec, §1–§9.
- Modify `skills/cronicle/SKILL.md`: withdrawn, intervals, `report chronicle`, `notes check/migrate`.
- Modify `docs/execution-contract.md`, `docs/integrations/basic-memory.md` (migration how-to, calendar hookup, Drive layout), `docs/conversational-acceptance.md` (scenarios 16–22 for host-only behavior: persistence without a save command, capability negotiation, Ambient approval, a host without durable storage, a failed upload, the calendar chronicle, a pending-operation recovery), `tests/acceptance/continuity.feature`, `README.md`, `scripts/release-notes.sh`, `site/build.mjs` (add `docs/notes-format.md`), `docs/capabilities.md`, and a research journal entry.
- Test: extend `tests/bootstrap.sh`, or add a ledger test, `test_chat_skill_states_persistence_invariants`. It asserts the skill text contains the invariant phrases: "without being asked", "only after the tool reports success", "authoritative", "journal/operations.md", "Cronicle/", "✓".

- [ ] **Write the skill test.** It fails.
- [ ] **Edit the skills and docs.**
- [ ] **Run the suite and the site build.** Both pass. Commit `docs(skills): make persistence a default across notes, Drive and calendar`.

### Task 7: Live migration preview (needs the maintainer's notes copy)

- [ ] Unzip the provided export to a scratch directory. Run `notes check` and `notes migrate` in preview mode only. Report the classification and conflicts to the maintainer.
- [ ] Apply nothing to the live notes without approval. The chat skill's "Migrate my Cronicle notes" does the interpretive work in ChatGPT after a Basic Memory snapshot.

### Task 8: Review and release

- [ ] Bump `VERSION` to `v1.10.0`. Push and open a PR. Get CI green.
- [ ] Have an independent reviewer focus on storage consistency and migration safety, and fix Critical/Important findings with RED→GREEN tests.
- [ ] Merge, tag, and verify the release, the multi-arch image and Pages. Upgrade the Hermes Mac after a volume backup.
