# Lifetime memory: prior art

**Checked:** 2026-11-29. Repository identity, license, last push and latest
release come from the GitHub API on that date. Architecture notes cite the
primary source. Where a note relies only on a project's own description, it
says so. Benchmark numbers are the authors' claims, not Cronicle
measurements. No researcher or project named here has reviewed or endorsed
Cronicle.

## What Cronicle needs from memory

Cronicle must keep three separate promises (see the
[longitudinal continuity entry](2026-11-29-longitudinal-continuity.md)):

- **Horizontal continuity:** state moves between models, apps and hosts.
- **Longitudinal continuity:** commitments and campaigns survive months or
  years of silence.
- **Cumulative intelligence:** help improves with use without rewriting the
  record.

Exact obligations such as commitments, due dates, money and restrictions
need deterministic storage. Fuzzy recall such as "what did I learn about
this tool?" can use retrieval. No system below is a substitute for the
first, and none is required for the second yet.

## Candidates

| Project | License | Last push · latest release | Fit for Cronicle | Recommendation |
| --- | --- | --- | --- | --- |
| [Karpathy LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) (gist, 2026-04-04) | Not stated | n/a | Knowledge layer pattern | **Adopt the pattern** for the P1 knowledge layer |
| [Letta](https://github.com/letta-ai/letta) / [MemGPT](https://arxiv.org/abs/2310.08560) | Apache-2.0 | 2026-10-18 · 0.16.8 (2026-05-14) | Context paging, memory blocks | **Borrow ideas**; don't depend on it |
| [Hindsight](https://github.com/vectorize-io/hindsight) ([arXiv 2512.12818](https://arxiv.org/abs/2512.12818)) | MIT | 2026-11-29 · v1.3.0 (2026-11-24) | Temporal and entity recall, fact/belief split | **Experiment** as an optional provider |
| [Honcho](https://github.com/plastic-labs/honcho) | AGPL-3.0 | 2026-11-25 · v3.6.2 (2026-11-23) | User modeling across agents | **Experiment** later; check AGPL obligations |
| [Mem0](https://github.com/mem0ai/mem0) | Apache-2.0 | 2026-11-27 · ts-v3.3.1 (2026-09-25) | General memory layer | **Defer**; overlaps Hermes providers |
| [Graphiti](https://github.com/getzep/graphiti) | Apache-2.0 | 2026-11-27 · mcp-v1.1.5 (2026-11-24) | Temporal knowledge graph | **Defer** to P2 graph work |
| [OpenViking](https://github.com/volcengine/OpenViking) | AGPL-3.0 | 2026-11-29 · v0.5.6 (2026-11-24) | Context database | **Defer**; pre-1.0 |
| [Supermemory](https://github.com/supermemoryai/supermemory) | MIT | 2026-11-29 · server-v0.0.9 (2026-10-12) | Memory API, local mode claimed | **Defer**; pre-1.0 server |
| [QMD](https://github.com/tobi/qmd) | MIT | 2026-11-20 · v2.9.0 (2026-11-18) | Local search over Markdown | **Experiment** as the wiki's search tool |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent) | MIT | 2026-11-29 · v0.23.5 (2026-11-28) | First durable host | **Adopted** in v1.8.0 |
| [Taskwarrior](https://github.com/GothenburgBitFactory/taskwarrior) / [Timewarrior](https://github.com/GothenburgBitFactory/timewarrior) | MIT | v3.6.0 · v1.10.0 | Durable task and time ledgers | **In use** (container ships 2.6.2 and 1.4.3) |
| [Generative Agents](https://github.com/joonspk-research/generative_agents) (Park et al.) | Apache-2.0 | 2024-08-05 · none | Memory stream, reflection | **Borrow ideas**; research code |
| [Automerge](https://github.com/automerge/automerge) / [local-first](https://www.inkandswitch.com/essay/local-first/) | MIT | js/automerge-3.5.0 | Sync without a central server | **Defer** until multi-device need is real |

## Notes by source

### Karpathy, LLM Wiki

The gist describes three layers. Raw sources are "immutable", and the LLM
reads but never modifies them. The LLM-maintained wiki is a layer the LLM
"owns … entirely". A schema file (such as `AGENTS.md`) makes it "a
disciplined wiki maintainer". There are three operations: **ingest** (one
source "might touch 10-15 wiki pages"), **query** (good answers can be
"filed back into the wiki") and **lint** (a periodic health check). An
`index.md` catalogs content, and an append-only `log.md` records what
happened and when. Obsidian is suggested as the viewer and QMD for search.

**For Cronicle:** this matches the planned knowledge layer almost exactly.
Keep the ledger (tasks, commitments, time) outside the wiki as the raw,
authoritative layer. The wiki links to ledger IDs and never stores
obligations of its own. Lint gets a deterministic check that every
commitment a wiki page mentions still exists in the ledger.

### MemGPT and Letta

MemGPT (Packer et al., 2023) treats the context window like an operating
system's memory hierarchy. It pages data between in-context and external
tiers, and the agent decides what to load. Letta is the maintained platform
built on that work.

**For Cronicle:** don't load a lifetime archive into every call. Startup
loads only the open commitments and today's report. Everything else is
fetched on demand. Letta itself is a full agent server, and Cronicle
deliberately leaves the agent runtime replaceable.

### Hindsight

The paper (Latimer et al., Dec 2025) organizes memory into four networks:
world facts, agent experiences, synthesized entity summaries and evolving
beliefs. Three operations act on them: retain, recall and reflect. The
authors report 91.4% on LongMemEval and 89.61% on LoCoMo with a large
backbone, and 83.6% versus 39% for a full-context baseline with a 20B open
model. These are claims made by the authors. Hermes ships a Hindsight
memory plugin (`hermes memory status` lists it).

**For Cronicle:** the split between facts and beliefs maps onto Cronicle's
existing labels, which separate confirmed items from proposals and
reported values from estimates. Hindsight is the leading candidate for an
optional recall provider. Still to verify: export format, deletion
semantics, behavior when it's offline, and what it sends where.

### Honcho, Mem0, Graphiti, OpenViking, Supermemory

These are known only from their own descriptions so far:
- Honcho: a "memory library for building stateful agents".
- Mem0: "the memory layer for AI agents".
- Graphiti: "real-time knowledge graphs for AI agents".
- OpenViking: a "self-evolving context database".
- Supermemory: a "memory and context engine", with fully local operation
  claimed.

All but Graphiti have Hermes plugins. Two are AGPL-3.0 (Honcho and
OpenViking), which matters if Cronicle ever bundles or hosts them. None has
been tested here.

### QMD

QMD is a local CLI search engine for Markdown and notes. It's the smallest
tool that could give the wiki hybrid search without a service.

### Hermes Agent memory

According to the [Hermes memory docs](https://hermes-agent.nousresearch.com/docs/user-guide/features/memory):
- `MEMORY.md` is limited to 2,200 characters and `USER.md` to 1,375.
- Both are injected as a frozen snapshot when a session starts.
- `session_search` does full-text search over past sessions stored in
  SQLite.
- External providers run alongside the built-in memory.

Cronicle uses the built-in memory only for a short bootstrap note, and
treats session search as evidence, not as a ledger.

### Vannevar Bush, *As We May Think* (1945)

[The essay](https://www.theatlantic.com/magazine/archive/1945/07/as-we-may-think/303881/)
imagines the memex: a personal store with user-made associative trails.
This is inspiration only. The transferable idea is trails the user directs,
through decisions and campaigns, rather than relevance the system infers.

### Local-first software (Kleppmann et al., Ink & Switch)

[The essay](https://www.inkandswitch.com/essay/local-first/) argues for
user ownership, offline work, longevity and privacy, with CRDTs (such as
Automerge) for sync. Cronicle already keeps data in user-owned local files.
CRDT sync is deferred until a real second device needs it.

### Generative Agents (Park et al., 2023)

This work uses a memory stream with recency, importance and relevance
scoring, plus periodic reflection. Reflection is the idea most relevant to
Cronicle, and it's also the riskiest: it must stay proposal-only and never
change commitments.

## Not yet reviewed

The handoff also names these, and they have no primary source here yet:
- Simon Willison on durable instructions.
- Sumers et al. on cognitive architectures (CoALA).
- Martin Fowler on event sourcing.
- Digital preservation standards such as BagIt and OAIS.
- LongMemEval and LoCoMo as Cronicle benchmarks.

They are tracked as an issue, so that nothing is attributed to someone
without a source.
