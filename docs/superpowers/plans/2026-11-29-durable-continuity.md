# Durable Continuity and Hermes Activation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Commitments survive across sessions and hosts through durable storage and a strict handoff format, and Hermes Agent becomes the first durable host, with a maintained activation prompt.

**Architecture:** Commitments are an optional `commitment` object in the existing `task-meta` coordination record, keyed by Taskwarrior UUID. A new `export` and `import` pair in `ledger.py` reads and writes one Markdown file with an authoritative fenced JSON block. Hermes uses the unchanged `skills/cronicle/SKILL.md` against the existing Docker container.

**Tech Stack:** Python 3 stdlib (`ledger.py`), Taskwarrior 2.6 in the container (3.x locally), Timewarrior, SQLite, Docker, Hermes Agent v0.21.3 on `davidwest@hermes` (Tailscale).

**Spec:** `docs/superpowers/specs/2026-11-29-durable-continuity-design.md`

## Global Constraints

- No new dependencies. Stdlib only in `ledger.py`.
- Taskwarrior UUID stays task identity. There is no second task store.
- Never print or claim success without a command receipt.
- No external memory provider is enabled, and no personal data is sent anywhere.
- Public fixtures are synthetic and sanitized.
- Handoff identifiers: `"format": "cronicle-handoff"`, `"schema_version": 1`, fence line exactly `` ```json cronicle-handoff ``.
- Commitment states: `tentative accepted declined fulfilled`.
- Version `v1.8.0`. Tag only after the maintainer authorizes it.
- Tests run in the container (`tests/container.sh` pipes `tests/ledger.py` into the image), because Timewarrior isn't installed on the dev Mac.

## Review Focus

1. A commitment with no due date must still appear in `report commitments` and in the daily report, with `"timing": "unscheduled"`.
2. A garbled, chat-made handoff (bad JSON, missing manifest, invalid UUID, or a manifest that doesn't match the payload) must be rejected with one clear error and **no partial writes**.
3. A string field containing a backtick fence (```` ``` ````) or newlines must not break parsing of the block.
4. An imported task whose `depends` names a UUID that isn't in the file or the store must import and be listed in `unsupported` as `dangling_dependency`.
5. A commitment on a completed or deleted task must drop out of the open list. `fulfilled` is rejected unless the task is completed.

---

### Task 1: Commitment metadata and reporting

**Files:**
- Modify: `ledger.py`, the functions `task_metadata`, `daily_report`, `render_daily`, `report`, and the report `choices` in `main`
- Test: `tests/ledger.py`

**Interfaces:**
- Produces: `task-meta '{"id": <uuid>, "commitment": {...}}'`. The commitment's keys are a subset of `state counterparty scope compensation estimated_minutes restrictions`, where `compensation = {"amount_minor": int>=0, "currency": "[A-Z]{3}"}`, `estimated_minutes = [int, int]` (ordered and positive, as in `work`), and `restrictions` is a list of nonempty single-line strings. A missing key means unknown.
- Produces: `open_commitments(db, now) -> list[dict]`, the pending or waiting tasks whose `coordination.commitment.state` is `tentative` or `accepted`. Each is the task row plus `"timing"`, one of `overdue due_today upcoming unscheduled`. Sorting is by `due`, then unscheduled last, then UUID.
- Produces: the daily report key `"commitments"` (the same list, not clipped to the window), `report commitments`, and a text-render line `Commitments:` printed **before** `Current:`, with each item rendered as `title · counterparty · due · state · restrictions`.

- [ ] **Step 1: Write failing tests**

```python
def test_commitment_survives_overnight_with_every_field(self):
    gig = self.put("task-upsert", title="Synthetic paid session", due="2099-01-02")
    self.put("task-meta", id=gig["uuid"], commitment={
        "state": "tentative", "counterparty": "Example Client", "scope": "Two-hour synthetic review",
        "compensation": {"amount_minor": 15000, "currency": "USD"},
        "estimated_minutes": [120, 150], "restrictions": ["No substantive assistance"]})
    self.put("task-meta", id=gig["uuid"], commitment={"state": "accepted"})
    # a fresh process on a different day, with no conversation context
    daily = json.loads(self.run_cli("report", "daily", "--day", "2099-01-01"))
    [row] = daily["commitments"]
    c = row["coordination"]["commitment"]
    self.assertEqual(c["state"], "accepted")
    self.assertEqual(c["counterparty"], "Example Client")
    self.assertEqual(c["compensation"], {"amount_minor": 15000, "currency": "USD"})
    self.assertEqual(c["restrictions"], ["No substantive assistance"])
    self.assertEqual(row["timing"], "upcoming")
    text = self.run_cli("report", "daily", "--day", "2099-01-01", "--format", "text")
    self.assertTrue(text.splitlines()[1].startswith("Commitments: Synthetic paid session · Example Client"))

def test_commitment_without_due_and_lifecycle(self):
    gig = self.put("task-upsert", title="Unscheduled synthetic gig")
    self.put("task-meta", id=gig["uuid"], commitment={"state": "tentative"})
    self.assertEqual(json.loads(self.run_cli("report", "commitments"))[0]["timing"], "unscheduled")
    with self.assertRaises(subprocess.CalledProcessError):
        self.put("task-meta", id=gig["uuid"], commitment={"state": "fulfilled"})
    self.put("task-upsert", id=gig["uuid"], status="completed")
    self.assertEqual(json.loads(self.run_cli("report", "commitments")), [])
    self.put("task-meta", id=gig["uuid"], commitment={"state": "fulfilled"})
```

Add a rejection test for a bad currency, an unordered estimate and an empty restriction.

- [ ] **Step 2: Run them and confirm they fail.** Run `docker build -t cronicle . && bash tests/container.sh cronicle`. Expected: FAIL with "Unexpected input fields."

- [ ] **Step 3: Implement.** In `task_metadata`, add `commitment` to the allowed fields. Merge the incoming commitment into the stored one key by key, so a later `{"state": "accepted"}` keeps the earlier fields. Validate the merged object with the existing `require`/`choice` helpers. Refuse `fulfilled` unless the task is completed. Add `open_commitments`. Timing is computed by comparing `row["due"]` against the UTC date of `now` (Taskwarrior's `due` format is `%Y%m%dT%H%M%SZ`). Add it to `daily_report`, `report` and `render_daily`.

- [ ] **Step 4: Run** `bash tests/container.sh cronicle`. Expected: `Cronicle container tests passed`.

- [ ] **Step 5: Commit** with the message `feat: keep commitment context and report every open commitment`.

### Task 2: Handoff v1 export and import

**Files:**
- Modify: `ledger.py` (new `export_handoff`, `parse_handoff`, `import_handoff`, and the `export`/`import` subcommands), `cronicle` (add `export|import` to the dispatch `case`)
- Test: `tests/ledger.py`, plus the fixture `tests/fixtures/handoff-chat.md`, a synthetic chat-made file with one commitment, one plain task and a dependency

**Interfaces:**
- Consumes: Task 1's `open_commitments` for the summary.
- Produces: `cronicle export [--host NAME]`, which writes Markdown to stdout. The file has a summary section (version, exported_at, counts, then every open commitment with all its fields, the active task, and the `not_included` list), then the fence, then `{"format", "schema_version", "exported_at", "source": {"tier", "host"}, "tasks": [task export rows], "records": [{"kind","id","data"}], "manifest": {"counts": {"tasks": n, "<kind>": n}, "ids": {"tasks": [...], "<kind>": [...]}}, "not_included": ["timewarrior_intervals"]}`.
- Produces: `cronicle import PATH|-`, which prints `{"inserted": {...}, "unchanged": {...}, "conflicts": [{"kind","id","reason"}], "unsupported": [{"kind","id","reason"}], "verified": true}`.

- [ ] **Step 1: Write failing tests**

```python
def test_handoff_round_trip_is_lossless_and_idempotent(self):
    # build state: a commitment task, a dependent task, one work and one readiness record
    exported = self.run_cli("export", "--host", "test")
    other = self.fresh_store()           # helper: a new temp store env
    receipt = json.loads(self.run_cli_env(other, "import", "-", input=exported))
    self.assertTrue(receipt["verified"]); self.assertEqual(receipt["conflicts"], [])
    again = json.loads(self.run_cli_env(other, "import", "-", input=exported))
    self.assertEqual(sum(again["inserted"].values()), 0)
    self.assertEqual(comparable(exported), comparable(self.run_cli_env(other, "export")))

def test_import_reports_conflict_and_keeps_local(self): ...
def test_import_rejects_bad_payload_without_writing(self):
    # one subtest each: bad JSON, missing manifest, counts mismatch, non-UUID task id, wrong schema_version
    # after each, `report all` and every records kind must be unchanged
def test_fence_inside_string_and_dangling_dependency(self): ...
def test_chat_fixture_imports(self):  # tests/fixtures/handoff-chat.md
```

`comparable(md)` parses the block and drops `exported_at`, plus each task's `id`, `urgency` and `modified`.

- [ ] **Step 2: Run them and confirm they fail.** Expected: argparse error `invalid choice: 'export'`.

- [ ] **Step 3: Implement.** `parse_handoff(text)` finds the line exactly equal to the fence, then the next line exactly equal to ```` ``` ````, runs `json.loads` on what's between, and validates everything (format, version, UUIDs, manifest counts and ids equal to the payload) **before any write**. `import_handoff` classifies each item as insert, unchanged or conflict against local state. A conflict means the item exists and differs, and for tasks it also means the local `modified` is ≥ the incoming one. A newer incoming task with a differing local copy is also a conflict in v1 (report only). Records are written in one SQLite transaction. Tasks to insert go to a temp JSON file and through a single `task import FILE`. Afterwards, re-read and set `verified` to whether every manifest id is now present. Unknown record kinds are stored verbatim and listed in `unsupported` with the reason `unknown_kind`.

- [ ] **Step 4: Run** `bash tests/container.sh cronicle`. Expected: passed.

- [ ] **Step 5: Commit** with the message `feat: add lossless, idempotent handoff export and import`.

### Task 3: Skills and acceptance scenarios

**Files:**
- Modify: `skills/cronicle-chat/SKILL.md` (export paragraph lines 34-38, getting-started warning, commitment capture), `skills/cronicle/SKILL.md` (commitments via `task-meta`, `export`/`import`, a short "In Hermes" note), `docs/conversational-acceptance.md` (add the Saturday→Sunday scenario and a ChatGPT→Claude handoff scenario), `docs/execution-contract.md` (handoff v1 and the `commitments` daily key)

**Interfaces:**
- Consumes: Task 2's exact format. The chat skill embeds a minimal valid example copied from `tests/fixtures/handoff-chat.md`.

- [ ] **Step 1:** Make the chat skill's first reply in a fresh session carry this exact copy: "State lives only in this chat. Say 'Export Cronicle' before you leave, or use a durable host like Hermes."
- [ ] **Step 2:** The chat skill gives each task a UUID v4 when it's created, captures commitment fields and asks once for a missing date or counterparty. On restore it checks the manifest counts and says aloud which ids are missing.
- [ ] **Step 3: Verify** with `python3 -c` that the fixture's block passes `parse_handoff`. Then grep that both skills mention `cronicle-handoff`.
- [ ] **Step 4: Commit** with the message `docs(skills): carry commitments and strict handoffs across hosts`.

### Task 4: Hermes integration and activation prompt

**Files:**
- Create: `prompts/hermes-cronicle-activation.md`, `docs/integrations/hermes-agent.md`

**Interfaces:**
- Consumes: the commands `status`, `report commitments`, `report daily --format text`, `export`, `import`.

- [ ] **Step 1:** Write the prompt: the handoff §12 contract, trimmed to the modes defined in `skills/cronicle/SKILL.md` (Assistant, Silent Assistant, Ambient, Mise en Place, Developer, Independent Human Work, with Helper accepted as legacy). It pins the skill with `hermes skills install https://raw.githubusercontent.com/mconstant/cronicle/v1.8.0/skills/cronicle/SKILL.md`. It writes a bootstrap note to Hermes memory only after approval. Its activation report has the fields listed in the spec, and it declares degraded mode when Docker or the container is missing.
- [ ] **Step 2:** Write the integration doc: setup, the container run command from `docs/setup.md`, privacy (`hermes memory status`, no provider enabled by default, and what each plugin would sync), and recovery after a reset or restart.
- [ ] **Step 3: Live verification** over `ssh davidwest@hermes`, with synthetic data only. Use a branch-built image or the PR image, and the skill from the branch URL:
  - B: activate, create a commitment, `/new` session, re-activate. Expect the commitment in the report and the same UUID count.
  - C: restart the Hermes process, then re-activate. Expect the same.
  - M: run with `docker stop cronicle`. Expect degraded mode to be declared and no claimed writes.
  - D (partial): `export` on hermes, then `import` locally, then compare.
  - Record the Hermes version, the model and the result for each check. Afterwards remove the synthetic container and volume, or confirm with the maintainer before keeping them.
- [ ] **Step 4: Commit** with the message `feat(hermes): add activation prompt and integration guide`.

### Task 5: Prior-art review and acknowledgments

**Files:**
- Create: `docs/product-research/lifetime-memory-prior-art.md`, `docs/product-research/2026-11-29-longitudinal-continuity.md`
- Modify: `docs/acknowledgments.md`, `docs/product-research/README.md`

- [ ] **Step 1:** For every candidate in handoff §3, check the repo, license and latest release with `gh api repos/<owner>/<repo>` and `.../releases/latest`, and record the date checked. Fetch the primary papers and essays. Write one row per candidate (problem, architecture, license, maintenance, local deploy, export, deletion, relevance, adopt/experiment/reject) plus a short section on transferable ideas. Label marketing claims and benchmarks as claims. Include no endorsement language.
- [ ] **Step 2:** Write the journal entry: the incident, the root causes, what shipped and what's deferred.
- [ ] **Step 3: Commit** with the message `docs(research): review lifetime memory prior art`.

### Task 6: Release docs, issues and version

**Files:**
- Modify: `ledger.py` (`VERSION = "v1.8.0"`), `README.md`, `docs/capabilities.md`, `docs/development-backlog.md`, `site/` sources if they enumerate capabilities

- [ ] **Step 1:** Create GitHub issues for each deferred item listed under the spec's non-goals, plus Timewarrior intervals in handoffs. Link them from the backlog.
- [ ] **Step 2:** Update the capability matrix with Task 4's evidence, marking untested items as untested. In the README, link the activation prompt and describe the handoff.
- [ ] **Step 3: Run** `bash tests/container.sh cronicle` and `cd site && npm ci && node build.mjs`. Expected: both succeed.
- [ ] **Step 4: Commit, push the branch and open the PR.** Wait for CI to be green.
- [ ] **Step 5: Stop and ask the maintainer to authorize tag `v1.8.0`.** After authorization, follow the existing release workflow. Verify the release URL and the GHCR digest are publicly reachable, then report them.
