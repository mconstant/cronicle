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
  practices. The release-version pilot used the [personal Neo fork](https://github.com/mconstant/neo) for planning and independent review. The framework retains the upstream MIT notice, copyright 2026 Chad Thomas.
  [Prior-work assessment](product-research/neo-adlc-assessment.md)
- The [assistant frontier review](product-research/2026-11-28-assistant-frontier.md)
  records adjacent products and verification limits.
- [Hermes Agent](https://github.com/NousResearch/hermes-agent) (MIT) is the
  first durable host for Cronicle. Cronicle uses its terminal tool, skill
  installer and built-in memory and ships no Hermes code.
- Andrej Karpathy's [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)
  pattern shapes the planned knowledge layer. Also informing the design:
  MemGPT and [Letta](https://github.com/letta-ai/letta),
  [Hindsight](https://github.com/vectorize-io/hindsight), Vannevar Bush's
  *As We May Think*, and Ink & Switch's
  [local-first software](https://www.inkandswitch.com/essay/local-first/).
  None of these projects or authors has reviewed or endorsed Cronicle.
  [Prior-art review](product-research/lifetime-memory-prior-art.md)
- [Basic Memory](https://github.com/basicmachines-co/basic-memory) (AGPL-3.0)
  and its hosted Basic Memory Cloud are the reference durable notes store
  for chat hosts. Cronicle uses it only through its published plugin and
  tools and ships none of its code.
- Google Drive, Google Calendar and Apple Health are used only through the
  host's own plugins, with the user's consent.
