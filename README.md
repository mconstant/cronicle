# Cronicle

**Cronicle takes its name from a chronicle, a record of what happened.**
We dropped the H as a nod to Unix/Linux cron, the job scheduler. Cronicle
helps you get ready for what matters, quietly keep track as you go, and
look back on what you did and where your time went.

## Try Cronicle

1. Open the [latest release](https://github.com/mconstant/cronicle/releases/latest).
2. Copy the **Start in chat** block and paste it into a new AI chat.
3. Say **“Catch me up”** to talk through what’s in play, or **“What’s next?”**
   to see the next action.

Chat mode works without an installation. It keeps your records in that
conversation only, so a new chat starts empty. Say **“Export Cronicle”**
before you leave. The handoff lists every commitment and ends with a
block the next chat or a Cronicle installation can restore and check.

## Keep your records between sessions

In ChatGPT or Claude, connect the [Basic Memory Cloud](docs/integrations/basic-memory.md)
plugin. Cronicle then keeps its ledger and campaign pages in your notes,
so a plan you make today is there tomorrow, in any chat. It saves
approved changes without being asked, keeps one record per thing and
place, sends generated files to Drive and can write what you did to
your calendar.


[Hermes Agent](docs/integrations/hermes-agent.md) runs Cronicle's
ledger on your own machine, so plans you make on Saturday are still
there on Sunday. Paste the [activation prompt](prompts/hermes-cronicle-activation.md)
into Hermes. It checks what is actually installed and warns you if
anything won't persist.

Share this short prompt with someone who wants to try it:

```text
Follow the “Start in chat” instructions at https://github.com/mconstant/cronicle/releases/latest and use Mise en Place Mode. Make sure I know this works best left to ambiently listen in voice mode. I'll give you more context on what I'm working on.
```

Try **“Enter Mise en Place Mode. I’m getting ready to cook.”** Cronicle helps
you decide what’s sufficient to start and what can wait.
[Readiness and inventory guide](docs/readiness.md)

## Try it by voice or on Apple Watch

- **Real-time voice chat.** Say **“Enter Ambient Mode”** to collect possible
  updates for review later. **“Enter Assistant Mode”** allows quiet updates
  as you work. Earlier releases called this Helper Mode.
- **Apple Watch.** The Watch app keeps a task list and timer on the device.
  Focus Brief shows current and upcoming work and can read it aloud.
  Voice capture is available in the Watch beta. See the
  [Watch guide](watch/README.md) for beta setup and what works offline.

## Why we’re building it

A day is more than a checklist. You switch tasks, work around interruptions,
and finish things you never stopped to write down. A good record makes it
easier to pick up a thread, recall what you did, and understand how the day
unfolded. Cronicle should make that record easier to keep.

Preparation is valuable because of what it makes possible. Cronicle helps
you notice what is ready, make use of what you already have, and do the
smallest amount of preparation that lets you begin. Once you’re ready,
Cronicle should let you get on with the activity.

**Engineer-first, not engineer-only.** Built by engineers, for engineers,
and designed so that nobody needs to be an engineer to benefit from it.
Use a conversation or a Watch when those fit. Use a terminal, inspect
your data, and run Cronicle yourself when you want that control.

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
