# Cronicle with Basic Memory Cloud

[Basic Memory Cloud](https://basicmemory.com/) gives ChatGPT and Claude a
hosted notebook of plain Markdown notes. With its plugin connected, Cronicle's
chat mode keeps its ledger and campaign pages there instead of only in the
conversation. Your plans, commitments and manifests carry over to the next
day, the next chat, and the other assistant. You don't have to install
anything or run a server.

## What Cronicle stores

Everything goes in a `cronicle` folder:

| Note | Holds |
| --- | --- |
| `cronicle/ledger` | Every task and commitment, word for word, in [handoff v1](../execution-contract.md#handoff-format-v1) format |
| `cronicle/campaigns/<name>` | One page per campaign: purpose, dated decisions, plan, manifests, lessons |
| `cronicle/index` | One line per campaign |
| `cronicle/log` | One dated line per save |

Notes are ordinary Markdown with `[[wikilinks]]`. You can read and edit them
in Basic Memory's web app, export them as a zip, or open them in Obsidian.
If a ledger note is edited in two chats at once, Basic Memory's checksum
check makes Cronicle re-read and merge rather than overwrite.

## Connect ChatGPT

1. Start a Basic Memory Cloud account at [basicmemory.com](https://basicmemory.com/).
   It has a 7-day trial.
2. In ChatGPT, open **Plugins** in the sidebar, search for **Basic Memory
   Cloud**, select **Connect**, and sign in.
3. In a new chat, type `@`, choose **Basic Memory Cloud**, and ask
   "List my Basic Memory projects." A project list means it's connected.
4. Paste Cronicle's **Start in chat** prompt from the
   [latest release](https://github.com/mconstant/cronicle/releases/latest).
   Cronicle should say "Durable notes: Basic Memory", and on the very first
   run that it will create the ledger at your first confirmed change.
5. In voice, keep the plugin enabled for the conversation and talk as usual.
   Ask "What's in flight?" in a later session to check that it read the
   ledger back.

Plugin availability depends on your ChatGPT plan, region and workspace
settings ([Basic Memory's ChatGPT guide](https://docs.basicmemory.com/integrations/chatgpt/)).

## Connect Claude

Add a custom connector with the server URL
`https://cloud.basicmemory.com/mcp`, sign in, then paste the same Start in
chat prompt ([cloud guide](https://docs.basicmemory.com/cloud/cloud-guide)).

## Move to or from Hermes

The ledger note is a valid handoff, so a Hermes installation can import it
as-is: save the note as a file and run
`docker exec -i cronicle cronicle import - < ledger.md`. Going the other
way, `cronicle export` produces a note Basic Memory can store.

## Privacy

Basic Memory's [security page](https://basicmemory.com/security) says:
- each account gets its own database and file storage;
- data is encrypted in transit and at rest;
- sign-in uses OAuth 2.1;
- notes are never used to train AI models and never sold.

It also says the company doesn't yet hold its own SOC 2 certification. The
notes are not end-to-end encrypted, so Basic Memory can technically read
them. The page doesn't name a data region or describe deletion. Whatever
the assistant reads is also processed by ChatGPT or Claude under their
own terms. Keep secrets and credentials out of Cronicle notes.

## What has been verified

The note format is tested: a Basic Memory-style ledger note, frontmatter
included, imports into the executable ledger and verifies. Live behavior in
ChatGPT voice and Claude is tracked in the
[capability matrix](../capabilities.md).
