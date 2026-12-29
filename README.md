# Cronicle

**Cronicle is an open-source logbook for work in progress.** Tell it what
you’re doing, what’s running in the background and where you put the hex key.
Come back after lunch and ask **“Where was I?”**

The name borrows from *cron* and *chronicle*. Some things happen on
schedule. The rest make good reading.

## Try Cronicle

Copy **Start in chat** from the [latest release](https://github.com/mconstant/cronicle/releases/latest)
into a new ChatGPT or Claude conversation. Ask where this session can save
changes. You can try the following in plain text without installing anything.

> Enter Mise en Place Mode. I’m opening the repair café at ten. We need
> the tool roll and a charged drill. The tool roll is packed. The drill
> is charging. Printing signs would be nice. What’s holding us up?

[Mise en Place Mode](docs/readiness.md) checks what you need to begin.
The drill is the blocker. The signs can wait. Now give Cronicle an update.

> The drill is charged. I spent 12 minutes setting up the benches.
> I put the hex key in the zip pouch of the repair tote. Catch me up.

Check the result. You should see 12 minutes of work, a drill ready to use
and a lead on the whereabouts of a small, notoriously itinerant tool.
The charging time stays separate from your time at the bench.

## Keep your records between sessions

| Where you work | Where the record lives | How to check |
| --- | --- | --- |
| Chat alone | This conversation | Say **“Export Cronicle”** before leaving. Keep the export for your next chat. |
| ChatGPT or Claude with [Basic Memory Cloud](docs/integrations/basic-memory.md) | Markdown notes in the selected project | Open a fresh chat in the same project and ask where you put the hex key. |
| [Hermes Agent](docs/integrations/hermes-agent.md) | A ledger on your machine | Run the [activation prompt](prompts/hermes-cronicle-activation.md) to check the installation and storage. |
| [Docker](docs/setup.md) | Taskwarrior and Timewarrior data in a persistent volume | Run `docker exec cronicle cronicle report activity` against the running container. |
| [Apple Watch](watch/README.md) | Tasks and timers on the watch | Open Focus Brief to review current and upcoming work. |

With writable Basic Memory notes, Cronicle asks the host to save authorized
changes in the same turn and read back each changed field. If a save is
interrupted, check the [recovery rules](docs/integrations/basic-memory.md#automatic-saves-and-recovery).
A recovery agent can finish eligible, explicitly approved note edits.
Ledger changes and automatic capture still need an authorized session.

## What Cronicle keeps

A **campaign** gives related work a home. For the repair café, that might
include why you run it, the packing list, decisions from last month and
who promised to bring the soldering iron.

- **Before you start**, ask “What’s missing from the kit?” Check the
  inventory, including when and where each item was last seen.
- **While you work**, record interruptions, completed tasks and changes
  of plan. Leave a duration unknown if you don’t know it.
- **Afterwards**, ask “How much time went into repairs and how much into
  setup?” Compare the record with your aims and adjust the next session.

The [notes format](docs/notes-format.md) shows how campaigns, places,
commitments and time fit together. Optional integrations can file artifacts
in Google Drive, record completed work in Google Calendar and use approved
[health and sleep summaries](docs/health-evidence.md) privately.

## Try it by voice or on Apple Watch

Say **“Enter Ambient Mode”** in a voice session. Cronicle works from
completed turns the host delivers. In an authorized session, AUTO requests
a save as you go. Say **“Review before saving”** to stage changes or
**“Pause capture”** to stop.

Check a test entry at its destination before relying on voice saves.
End-to-end AUTO capture in ChatGPT Voice and Claude still needs separate
live trials. [Platform capabilities](docs/capabilities.md) lists the checks
for each host.

On Apple Watch, Focus Brief can read your queue aloud. Voice capture is
available in the [Watch beta](watch/README.md).

## Log water from ChatGPT

With the [private OpenNutrition connection](docs/integrations/chatgpt-water.md)
configured and authorized, try **“I drank 250 mL of water.”** Check the
entry in the diary. If you use Apple Health, verify the daily total on the
iPhone separately.

[Food logging](docs/integrations/chatgpt-nutrition.md) takes its own permission.
Once enabled, you can log breakfast in the same sentence. Missing nutrient
values stay unknown. If you find the label later, [repair the entry](docs/integrations/private-nutrition-repair.md)
instead of logging breakfast twice.

With [weekly reports](docs/integrations/adaptive-nutrition.md), ask how
many complete days went into the average. You can preview a target change
without applying it. Changes require separate authorization.
[How Cronicle checks nutrient evidence](docs/integrations/nutrition-intelligence.md)

## Why we’re building it

A calendar can tell you the repair café ran for three hours. It takes a
different sort of record to tell you the first forty minutes went into
finding an extension cord. Next month, put it on the packing list.

That’s the bargain we want from a logbook. A few words while the details
are fresh should save you some trouble next time. You can keep that
record in conversation, inspect the Markdown or run the ledger yourself.

## GitHub backlog

Use the [host GitHub adapter](docs/github-backlog.md) to read open issues
and an optional Project board. GitHub retains its planning state while
Cronicle keeps tasks and time local.

## Explore further

- [Cronicle website, guides, and test reports](https://mconstant.github.io/cronicle/)
- [Voice and task guide](docs/coordination.md)
- [Durable chat memory with Basic Memory](docs/integrations/basic-memory.md)
- [Notes format: your world, will and history](docs/notes-format.md)
- [Cronicle in Hermes Agent](docs/integrations/hermes-agent.md) and its [activation prompt](prompts/hermes-cronicle-activation.md)
- [Execution contract and handoff format](docs/execution-contract.md)
- [Docker setup, pinned installs, and Developer Mode](docs/setup.md)
- [Supported platforms and limitations](docs/capabilities.md)
- [Product research journal](docs/product-research/README.md)
- [Acknowledgments and prior work](docs/acknowledgments.md)
- [Developer handoff](docs/development-handoff.md)
