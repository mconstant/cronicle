# Security checks on release candidates

The reusable quality workflow has three independently visible jobs. The existing `security` job runs Ruff lint/SAST, ShellCheck and synthetic loopback gateway tests. The new jobs scan Git history for credentials and audit the dependency graph in `site/package-lock.json`. Container publication and the internal TestFlight candidate check already call this workflow. Their existing release policies determine promotion. GitHub Pages has a separate deployment workflow.

| Job | Input, scope and threshold | Outcome |
| --- | --- | --- |
| `secret-history` | Checked-out commit and all reachable ancestors, including merge diffs. Requires a full clone. Uses Gitleaks 8.30.1 default rules. Any finding blocks. | Exit 0 means clean. Exit 23 means a finding. Exit 2 means unavailable or incomplete execution. |
| `pages-dependencies` | Audits the actual npm lockfile for the static documentation generator against the public npm advisory service. Counts all reported severities. Blocks on high or critical. | Exit 0 means below threshold. Exit 23 means a threshold finding. Exit 2 means missing lockfile, unavailable registry, malformed response, or inconsistent scanner status. |

The secret job verifies the Linux x64 release archive before extracting it. Archive SHA-256 is `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb`. Unavailable downloads, checksum mismatches, missing tools and test setup failures fail the job. The audited commit and scan status appear in the public log. The wrapper enforces full redaction, uses the pinned built-in rules and suppresses output that might identify private material. It accepts no repository-local ignore list or inline allow comments and uploads no findings as artifacts. Review any positive finding privately on the affected revision with the pinned tool before assigning remediation. Never paste source lines, secret values or raw scanner output into tickets or public CI logs. [Gitleaks release](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1)

Reproduce the jobs in a full checkout of the candidate using Gitleaks 8.30.1 on PATH, Python 3, Git, npm, jq and network access to the npm registry:

```sh
bash scripts/check-secret-history.sh . HEAD
bash scripts/check-pages-dependencies.sh
python3 -m venv /tmp/cronicle-security-acceptance
/tmp/cronicle-security-acceptance/bin/pip install -r tests/security/requirements-test.txt
/tmp/cronicle-security-acceptance/bin/behave tests/security --format progress
```

The secret scenarios exercise the actual binary against isolated temporary Git history. A deterministic digest of public fixture text exercises its built-in generic-api-key rule with a value that has no issuer, account or permissions. The Pages scenarios exercise error classification with synthetic npm responses. The actual advisory query runs separately in the Pages dependency job. Network availability and audit results can change over time. Binary archives, system packages, native app dependencies and container layers require their own controls. [npm audit](https://docs.npmjs.com/cli/v11/commands/npm-audit/)

## Dependency report validation

Review of the initial proposed gate found that incomplete npm metadata could be accepted as a clean result. The corrected gate requires an npm v2 report with typed package findings and nonnegative integer counts. It independently counts the findings for each severity and compares the totals. Five malformed synthetic report scenarios failed before the fix at `d6c4e54` and pass in the revised [acceptance suite](../tests/security/pages-audit.feature). If npm changes its report format, the gate reports an execution error until the parser and tests are updated. The remediation is tracked in the private coordination evidence for [PR #62](https://github.com/mconstant/cronicle/pull/62).
