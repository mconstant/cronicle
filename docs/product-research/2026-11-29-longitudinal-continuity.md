# Longitudinal continuity

**Date:** 2026-11-29 · **Status:** v1.8.0 implementation in progress ·
**Sources:** maintainer dogfooding report and handoff, recorded here as
a sanitized digest.

## Observation (maintainer report)

The maintainer used the chat skill in ChatGPT voice, in Helper (Assistant)
Mode. Within sessions of roughly six hours it "took care of everything".
On Saturday they described something they would do on Sunday, with
details. On Sunday, in a new session, that plan and its details were gone.
Markdown handoffs made to switch to Claude when voice credits ran out also
lost some information.

## Root causes (verified against the skill text)

1. The chat tier keeps its ledger in the conversation. A new ChatGPT
   session starts with nothing.
2. The chat export asked for "a copyable Markdown snapshot" without
   required fields, stable IDs or counts. The producing model could drop
   detail, and the receiving model could not tell.

The executable ledger had no commitment fields either, so a durable host
could only have stored a generic task.

## Decisions

- Commitments are an optional `commitment` object on a Taskwarrior task's
  coordination record. There is no separate store. Every daily report
  lists every open one, whatever the day. (AI proposal, maintainer approved)
- Handoff format v1 is one Markdown file with an authoritative JSON block
  and a manifest. Import is idempotent and reports conflicts rather than
  overwriting. (AI proposal, maintainer approved)
- Hermes Agent is the first durable host, using the same `SKILL.md`. Chat
  sessions warn that state is chat-local. (Maintainer direction)
- The knowledge wiki, consolidation, memory providers, bitemporal history,
  archives and sync are deferred to issues. (AI proposal, maintainer approved)

## Three dimensions, judged separately

Horizontal continuity (across hosts) is what handoff v1 addresses.
Longitudinal continuity (across time) is what durable commitments plus
Hermes address. Cumulative intelligence is not addressed in this release.

## Open questions

- Can live voice on a phone or Watch reach Hermes directly? The
  maintainer wants iOS and Watch voice and text with Hermes behind them.
  This is a separate project.
- How well do small local models follow the activation prompt? This is
  being tested on qwen3:14b.

See the [prior-art review](lifetime-memory-prior-art.md).

## Follow-up: durable chat tier (2026-11-29, v1.9.0)

The maintainer wanted the ChatGPT voice experience "everywhere" without
anyone having to self-host. We compared Honcho, Mem0, Hindsight, Supermemory,
Obsidian, Logseq, Notion and Basic Memory. The memory services (Honcho, Mem0,
Hindsight, Supermemory) extract facts with an LLM, which risks dropping
details the way the original incident did. Obsidian and Logseq can't be
reached by ChatGPT or Claude without self-hosting. **Decision (maintainer):**
use Basic Memory Cloud as the reference durable store for the chat tier.
It holds Markdown notes verbatim, is in ChatGPT's plugin directory, and
offers checksum-guarded writes. The chat skill keeps `cronicle/ledger` (handoff v1)
plus Karpathy-style campaign pages. Any Markdown notes tool can play the
same role. Live voice behavior is still to be verified.

## Follow-up: a best-effort digital twin (2026-11-30, v1.10.0)

The maintainer's real ChatGPT use showed lost tasks, checkpoints piling up
instead of canonical records, a withdrawn commitment that needed manual
reconciliation, gear duplicated across manifests, and images left in chat
history. Their export (20 notes) had no ledger. Tasks lived only in a
dated project checkpoint, Basic Memory generated an index and a log in
every folder, and inventory was prose.

The maintainer framed Cronicle as a **best-effort digital twin** of three
things:
- **world**: things, places, values, each with how and when it was known;
- **will**: telos with optional ikigai, campaigns with a required why and
  inferred-then-confirmed themes, style including lifestyle and hygge, and
  commitments;
- **history**: time, movements, and a calendar chronicle of what was done.

Mise en place is where will meets world. Reflection is a mirror, not a
verdict. Aims act as lenses through style, practices and evidence.
Repertoire (#50) and a purchase log are deferred.

Decisions:
- persistence by default;
- one authority per record type;
- one row per thing, with bags as nested places;
- `withdrawn` commitments;
- intervals in handoffs;
- a checker and a non-destructive migration;
- campaigns mapped to the Taskwarrior project hierarchy.
