# Cronicle

**Other task managers get in the way by making recording tasks one more
source of cognitive overhead. Cronicle listens ambiently, gets out of the
way and keeps track of everything you need to kick ass.**

Cronicle's name blends *chronicle*, a record of what happened, with *cron*,
the Unix scheduler that reliably runs recurring jobs. It helps you get
ready for what matters, quietly keep track as you go, and look back on what
you did and where your time went.

## Try Cronicle

1. For durable notes, connect **Basic Memory Cloud** in a tool-enabled
   ChatGPT or Claude session and verify the selected project. [Setup guide](docs/integrations/basic-memory.md)
   Google Drive, Google Calendar and Apple Health are optional extras.
2. Open the [latest release](https://github.com/mconstant/cronicle/releases/latest),
   copy the **Start in chat** block and paste it into a new chat. In voice, check
   which tools that session can actually call. If note tools are unavailable, continue in text or export the chat.
3. Say **“Catch me up”**, **“What’s next?”** or **“Enter Mise en Place Mode.”**

Without a notes plugin, chat mode still works but keeps records only in
that conversation. Say **“Export Cronicle”** before you leave to take an
exact, checkable copy with you.

## What Cronicle keeps

With a writable Basic Memory project, the chat instructions call for a
same-turn write and a fresh read of every changed field. A scheduled recovery
agent can finish eligible note-only edits explicitly approved for recovery
while their authorization is current. Ledger edits and AUTO operations
require an authorized session. [Automatic saves and recovery](docs/integrations/basic-memory.md#automatic-saves-and-recovery)

Cronicle records:

- **Your world:** each thing and where it is, down to the bag pocket, with
  its value and when it was last seen.
- **Your will:**
  - campaigns, each with its *why* and the themes inferred from your work;
  - your long-term aims (telos, with optional ikigai);
  - your style, including lifestyle and hygge;
  - commitments, including ones you later withdraw.
- **Your history:** time worked, with unknowns kept unknown, plus what moved
  and a calendar chronicle of what you did.

Mise en place is where will meets world: it shows what an activity still
needs. When you ask, Cronicle can reflect on whether your time matches
your aims. It offers a mirror, not a verdict. Health and sleep data from
Apple Health serve as private evidence for practices such as exercise,
mindfulness and better sleep. They are never stored raw and never come
with medical advice. Generated images and files go to Drive by campaign.
[Notes format](docs/notes-format.md)

## Log water from ChatGPT

Start by checking which tools your account and chat surface can use. The owner verified the personal Sites connection on web text. The hosted D1 queue delivered one synthetic request to an isolated diary on Vultr. A subsequent approved installation verified the persistent outbound worker and private Site deployment. The v1.15.0 remote MCP adapter can record water after authorized setup. Verify a diary write in OpenNutrition and its daily total separately on the iPhone. [Setup and activation](docs/integrations/chatgpt-water.md)

Once you authorize private diary logging in AUTO for the session, “I had two eggs and drank 250 mL of water” is enough to log the meal and water in OpenNutrition. Cronicle checks each food and drink for supported nutrients before the first save, including vitamins, minerals and caffeine. Unknown values stay visible. When new evidence arrives, repair the existing connector entry or review a dry run for one local date. [Repair an entry or day](docs/integrations/private-nutrition-repair.md). [Evidence, deployment and rollback](docs/integrations/nutrition-intelligence.md). [Nutrition setup, acceptance and rollback](docs/integrations/chatgpt-nutrition.md)

## Keep your records between sessions


[Hermes Agent](docs/integrations/hermes-agent.md) runs Cronicle's
ledger on your own machine, so plans you make on Saturday are still
there on Sunday. Paste the [activation prompt](prompts/hermes-cronicle-activation.md)
into Hermes. It checks what is actually installed and warns you if
anything won't persist.

Share this short prompt with someone who wants to try it:

```text
Follow the “Start in chat” instructions at https://github.com/mconstant/cronicle/releases/latest and use Mise en Place Mode. Check which storage tools this session can use and tell me where my changes will be saved. I'll give you more context on what I'm working on.
```

Try **“Enter Mise en Place Mode. I’m getting ready to cook.”** Cronicle helps
you decide what’s sufficient to start and what can wait.
[Readiness and inventory guide](docs/readiness.md)

Keep a routine for work that comes around again. Record a completed
workday check, top up devices when a charger is handy, or compare workspace
readings before and after a change.

## Try it by voice or on Apple Watch

- **Real-time voice chat.** Say **“Enter Ambient Mode”** in a voice session
  that delivers completed turns. The CLI/chat update defaults to AUTO in
  active, authorized sessions. **“Review before saving”** stages proposals;
  **“Pause capture”** stops capture. Prompt packaging and connector tests
  cover different parts of the path. End-to-end AUTO persistence in ChatGPT
  Voice and Claude awaits separate live trials. Check the actual destination
  before relying on a save. The v1.13.0 release used review at Ambient exit.
  [Host evidence and limitations](docs/capabilities.md)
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
