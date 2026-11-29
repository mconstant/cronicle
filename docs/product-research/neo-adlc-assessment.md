# Neo and Cronicle’s development workflow

Source review dated 2026-11-29. Reviewed Neo source at
[434e2ec](https://github.com/skyarkitekten/neo/tree/434e2ecafba7d71108a59d213eb601af25669784)
and the published [2.0.4 release](https://github.com/skyarkitekten/neo/releases/tag/2.0.4).
This assessment covers repository evidence. The plugins and operational
workflows were not run.

## What the repository shows

| Area | Source evidence |
| --- | --- |
| Architecture and roles | The Copilot CLI marketplace exposes a core crew and an optional product crew. The product engineer coordinates discovery and a PRD. The core agents cover feature and task authoring, research, implementation planning, coding, review, and verification. [Plugin tree](https://github.com/skyarkitekten/neo/tree/434e2ecafba7d71108a59d213eb601af25669784/plugins) |
| Requirements and specifications | A human Business Engineer accepts the PRD, signs business verification criteria, and approves the task breakdown. Each task has one feature parent and machine-checkable validation. [Architecture](https://github.com/skyarkitekten/neo/blob/434e2ecafba7d71108a59d213eb601af25669784/docs/concepts/architecture.md) |
| Workflow and review gates | The technical crew describes a path from issue to researched plan, implementation, review and draft PR. The process model marks the complete coding and verification-to-deployment loops as targets. It assigns technical validation and business verification to different gates. [Process flow](https://github.com/skyarkitekten/neo/blob/434e2ecafba7d71108a59d213eb601af25669784/docs/concepts/process-flow.md) |
| GitHub and Azure | A task is carried by a GitHub Issue or Azure DevOps story. The handoff schema documents validation, dependencies, repository routing and approval context. This review found no documented GitHub Projects board workflow. [Filing work](https://github.com/skyarkitekten/neo/blob/434e2ecafba7d71108a59d213eb601af25669784/docs/guides/filing-work.md), [handoff schema](https://github.com/skyarkitekten/neo/blob/434e2ecafba7d71108a59d213eb601af25669784/docs/contributing/reference/task-handoff-schema.md) |
| Evidence and artifacts | PRDs, feature contracts, task specs and draft PRs form the handoffs. An evidence skill describes evidence quality. The observability hooks can log run data locally, including an excerpt from the input. Enforcement hooks are opt-in and documentation describes failure cases that allow the tool call to proceed. [Observability](https://github.com/skyarkitekten/neo/blob/434e2ecafba7d71108a59d213eb601af25669784/docs/contributing/guides/observability.md), [enforcement](https://github.com/skyarkitekten/neo/blob/434e2ecafba7d71108a59d213eb601af25669784/docs/contributing/guides/enforcement.md) |
| Releases, licensing and maturity | The repo has a published release and plugin validation checks. A workflow computes version bumps when plugin changes merge and proposes them in a PR. Live operation, adoption, and end-to-end maturity still need direct evaluation. [Validation workflow](https://github.com/skyarkitekten/neo/blob/434e2ecafba7d71108a59d213eb601af25669784/.github/workflows/validate.yml), [version bump workflow](https://github.com/skyarkitekten/neo/blob/434e2ecafba7d71108a59d213eb601af25669784/.github/workflows/version-bump.yml), [MIT license](https://github.com/skyarkitekten/neo/blob/434e2ecafba7d71108a59d213eb601af25669784/LICENSE) |

## Implications for Cronicle

- **Directly relevant.** Add verifiable outcomes at the point an intention
  becomes a handoff. Keep human acceptance distinct from automated checks.
  Link the originating observation, issue, change, test evidence and release.
- **Integration candidate.** Export a reviewed Markdown issue with stable
  references, scoped acceptance criteria and expected evidence. Import an
  issue or PR URL and its verified state into a campaign report. A Neo
  operator can use the issue as a handoff without granting Cronicle access
  to the coding session.
- **Outside this scope.** Keep code planning, agent orchestration, hooks,
  reviews and deployment under the project's existing engineering tools.
- **Architectural differences.** Cronicle supports multiple hosts and
  multiple outcome relationships per task. Neo assumes Copilot CLI and a
  task with one feature parent. Preserve native IDs and map a primary
  handoff context explicitly. Keep private conversation out of issue bodies
  and third-party diagnostic logs.
- **Interoperability experiment.** Round-trip one synthetic issue in a
  test repository. Verify what a human approves, what a machine validates,
  and whether the evidence can be reconciled to the original intention.
  Watch for duplicate project items and permission failures.
- **Open questions.** Check Neo’s live agent routing, hook reliability,
  support burden, and what the project actually needs from GitHub Projects.
  No Neo dependency or adapted code is included in Cronicle.

## GitHub and portable host integration

Cronicle has tested a read-only Issues query. Board writes still need a
permissioned test and an explicit approval flow. Use GitHub’s native issue,
PR and release URLs as the authority for external state. An opt-in adapter
can later read Project items, propose a field change and return a write
receipt after it succeeds. Avoid mirroring an entire private board into
the personal ledger. [GitHub Projects REST endpoints](https://docs.github.com/en/rest/projects/items),
[GitHub issue API](https://docs.github.com/en/rest/issues/issues),
[Cronicle integration issue](https://github.com/mconstant/cronicle/issues/28)

An MCP adapter could expose typed read operations and narrowly scoped
writes around the same CLI semantics. ChatGPT’s plugin guide documents
packaged skills and MCP configuration. Its Live documentation describes
access to available plugins subject to account and workspace permission,
and on-screen approval for actions that require approval on web and mobile.
Test the actual host, plan, voice surface, and approval flow before promising
an integration. Validate a plain execution-capable adapter first and keep
the chat-only workflow portable. [Plugin quickstart](https://developers.openai.com/plugins/quickstart),
[Custom MCP connections](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt),
[ChatGPT Voice](https://help.openai.com/en/articles/20001274-chatgpt-voice)
