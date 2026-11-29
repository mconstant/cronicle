# Acknowledgments and prior work

## Software dependencies

- [Taskwarrior](https://taskwarrior.org/) owns native tasks, projects and
  dependencies. [Taskwarrior license](https://taskwarrior.org/docs/license/)
- [Timewarrior](https://timewarrior.net/) owns recorded time intervals.
  The container uses its Taskwarrior hook for timer transitions.
  [Timewarrior source and license](https://github.com/GothenburgBitFactory/timewarrior)
- [Tasksh](https://github.com/GothenburgBitFactory/taskshell) provides the
  interactive task shell in the container.
- [SQLite](https://sqlite.org/) stores Cronicle’s local coordination records.
  [SQLite copyright](https://sqlite.org/copyright.html)

The container distributes these terminal tools as system packages
with their package notices. The Watch simulator tests use Apple XCUITest,
and behavioral specifications use the Gherkin format.

## Conceptual influences and research

- The name Cronicle combines “chronicle,” a record of what happened, with
  a reference to Unix/Linux cron, the job scheduler.
- Culinary mise en place supplies the idea of preparing what the activity
  needs. The maintainer’s Shambhala-inspired discussion of care for the
  immediate environment informed the idea of widening readiness when useful.
  [Research journal](product-research/2026-11-29-mise-en-place-and-ambient-campaigns.md)
- [Neo](https://github.com/skyarkitekten/neo) is an MIT-licensed project for
  agentic software development. Cronicle reviewed its handoffs and evidence
  practices. This release incorporates no Neo code or plugin.
  [Prior-work assessment](product-research/neo-adlc-assessment.md)
- The [assistant frontier review](product-research/2026-11-28-assistant-frontier.md)
  records adjacent products and verification limits.
