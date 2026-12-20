# Cronicle with Basic Memory Cloud

[Basic Memory Cloud](https://basicmemory.com/) gives ChatGPT and Claude a
hosted notebook of plain Markdown notes. To keep work across chats, select the same project
in a tool-enabled session and check the records through a fresh read. The
synthetic connector trial verified storage and read-back. End-to-end AUTO
capture in ChatGPT Voice and Claude awaits separate live trials.

## What Cronicle stores

Everything goes in a `cronicle` folder:

| Note | Holds |
| --- | --- |
| `cronicle/ledger` | Every task and commitment, word for word, in [handoff v1](../execution-contract.md#handoff-format-v1) format |
| `cronicle/campaigns/<name>` | One page per campaign: purpose, dated decisions, plan, manifests, lessons |
| `cronicle/inventory/{locations,assets,supplies}` | Where items are, quantities, condition and date seen |
| `cronicle/inventory/manifests/<name>` | Packing or shopping checklists |
| `cronicle/artifacts/<name>` | Generated images, diagrams and documents: what, prompt, where the file is |
| `cronicle/journal/operations.md` | Pending changes and verified completion receipts |

Campaign pages use the same headings everywhere: Purpose, Outcome,
Status, Plan, Decisions, Manifests, Artifacts and Lessons. A task's
project names its campaign. The full layout is in the
[chat skill](../../skills/cronicle-chat/SKILL.md#layout).

Notes are ordinary Markdown with `[[wikilinks]]`. You can read and edit them
in Basic Memory's web app, export them as a zip, or open them in Obsidian.
If a ledger note is edited in two chats at once, Basic Memory's checksum
check makes Cronicle re-read and merge rather than overwrite.

## Automatic saves and recovery

In an active authorized session, AUTO persists clear operational updates on
each completed turn, including Ambient speech. Select REVIEW for proposals
and explicit approval, or PAUSED to suspend staging and writes. The durable
preference lives at `cronicle/policies/storage.md`. Opening a project
or restoring that preference does not start capture. A chat-only session
can hold a working copy and export it explicitly. Check the selected project
and policy on startup and surface a failed or ambiguous lookup.

For tasks with supporting notes, journal the ledger **and** each affected
note before writing. Use the operation and record IDs across retries, guard
writes with current checksums, preserve unrelated records and compare all
changed fields at every destination before closing. Read the closure back.
Request a structured JSON read. The Cloud `revision_checksum` is the full
revision guard to pass as `expected_checksum`. This also preserves the
revision boundary when review threads are open. [Basic Memory revision
guards](https://docs.basicmemory.com/reference/mcp-tools-reference#revision-guards).

A connector outage leaves the operation visibly pending. A change that
never reached storage remains recoverable only while its context survives.
See the [writing protocol](../../skills/cronicle-chat/SKILL.md#writing).

For recovery after the chat closes, a Basic Memory Cloud project with
agents can run the [Cronicle save recovery agent](../../prompts/basic-memory-recovery.md).
On an explicit request to enable scheduled recovery, the authorized host
initializes and verifies an ENABLED generation in the operations journal.
Each exact approval carries the matching generation and originating scope.
PAUSED advances the generation; a scoped withdrawal revokes an operation
or its whole originating scope. A resumed schedule cannot revive prior
approvals. The host checks the stored control after the write. A failed
control write leaves cloud withdrawal unverified. The agent rechecks the
journal immediately before each destination write and the final closure,
including on retry. Separate note writes have a race window between a
control read and a destination write; inspect partial outcomes on withdrawal.
The closure itself uses the fresh journal checksum. These rules also apply
when upgrading an older recovery template. Install the updated template
and initialize the journal under the project owner's authorization.

To install it, ask the connected assistant to save that template with its
frontmatter at `cronicle/agents/save-recovery.md` in the same project and
verify its schedule with `bm_agent_list`. It checks the operation journal
hourly and completes only whole operations carrying explicitly approved
exact literal edits for recovery. AUTO, ledger edits, legacy summaries and
mixed or incomplete operations require an authorized session. A session
must never fabricate `approved_edits` to make AUTO work cloud-recoverable. An incompatible change stays
pending for review. It reads only project notes. It has no access to
microphones, closed conversations, or the local phone and Watch ledgers.
Cloud agent runs use workspace credits. Set `enabled: false` in the agent
note to stop scheduling new runs. To withdraw authority from pending work,
persist and verify the journal PAUSED control or the scoped withdrawal.
An already-issued destination write may still complete.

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
5. In voice, verify the tool is available in that session. Check an actual
   saved record through a separate read before relying on it. Use a supported
   text session or Export Cronicle if tools are missing. Voice support varies
   by app, account and surface. [OpenAI's app troubleshooting guide](https://help.openai.com/en/articles/20001497-troubleshooting-plugins-and-apps-in-chatgpt).
   Ask "What's in flight?" in a later session to check that it read the
   ledger back.

Plugin availability depends on your ChatGPT plan, region and workspace
settings ([Basic Memory's ChatGPT guide](https://docs.basicmemory.com/integrations/chatgpt/)).

## Migrate notes you already have

If you used Cronicle with Basic Memory before v1.10, your notes may be
dated checkpoints and prose. To convert them to notes format v1:

1. In Basic Memory, open **Settings → Snapshots** and take a snapshot.
2. In ChatGPT, with the plugin connected, paste the latest Start in chat
   prompt and say **"Migrate my Cronicle notes."**
3. Review the preview. It proposes the ledger, the inventory registers,
   one note per campaign with its why and themes, and which old notes to
   mark `authoritative: false`. Correct it, then approve.

Nothing is deleted. To check the result yourself, download the project
ZIP and run `cronicle notes check <folder>`, or run
`cronicle notes migrate <folder>` for a preview on your own computer
([notes format](../notes-format.md)).

## Bring in work from an earlier chat

If you already planned a campaign in ChatGPT before connecting Basic Memory:

1. Open that **existing** conversation, the one that holds the history.
2. Connect Basic Memory Cloud to it (type `@` and choose it, or use
   **+ → More**).
3. Paste the **Start in chat** prompt from the
   [latest release](https://github.com/mconstant/cronicle/releases/latest).
4. Say **"Save this chat to Cronicle."** Cronicle reads the conversation and
   proposes campaigns, decisions, plans, manifests, inventories, tasks in
   flight, commitments and artifacts, with counts.
5. Correct anything it got wrong, then approve. It writes the notes and
   marks each item "reconstructed from conversation".
6. Download any images it generated that you want to keep. Put them in
   your local backup folder under `cronicle/artifacts/` (see below). Their
   artifact notes say where each file lives.

Repeat in each older chat that holds part of the work. Later saves merge
by name and ID rather than duplicating.

## Add a calendar chronicle (optional)

Connect ChatGPT's Google Calendar plugin, or another calendar plugin, and
tell Cronicle which calendar to use. A separate "Cronicle" calendar works
best, if the plugin can reach it. Cronicle then writes finished work as
`✓ <task>` events with details, and shows unknown times as all-day events.
Plans and commitment dates stay ordinary events, so done and planned
never blur. The calendar is a view: moving an event doesn't change your
recorded time.

## Connect Claude

Add a custom connector with the server URL
`https://cloud.basicmemory.com/mcp`, sign in, then paste the same Start in
chat prompt. Verify project selection, write and fresh-session readback on
your chosen Claude surface. Claude supports connected tools in voice mode;
Cronicle's end-to-end capture there still requires a live host trial.
[Basic Memory Cloud guide](https://docs.basicmemory.com/cloud/cloud-guide) ·
[Claude voice-mode guide](https://support.claude.com/en/articles/11101966-use-voice-mode).

## Back up everything

Your notes are plain Markdown, so a backup is just a folder of files. Use
one or more of these:

**1. Download a ZIP (easiest).** In the Basic Memory web app, open
**Settings → Projects** and download each project as a ZIP. Do it weekly,
or before big changes.

**2. Take a snapshot in the cloud.** Open **Settings → Snapshots** and
create a manual snapshot before bulk imports, reorganizing, or deleting
([web app guide](https://docs.basicmemory.com/cloud/web-app),
[snapshots guide](https://docs.basicmemory.com/cloud/cloud-snapshots)).
A snapshot protects against mistakes but stays on Basic Memory's servers.

**3. Keep a local copy that updates itself (Mac or Linux).** This copies
every new or changed note to a folder on your computer. You can also open
that folder in Obsidian.

1. Install the CLI ([install guide](https://docs.basicmemory.com/local/local-install)):
   `uv tool install basic-memory`, or Homebrew on macOS.
2. Sign in: `bm cloud login`, then `bm cloud setup`.
3. Find your project names with `bm project list`. Link each one to a
   local folder, for example:
   `bm cloud sync-setup main ~/Documents/basic-memory/main`
4. Run a first copy and check it: `bm cloud pull --name main --dry-run`,
   then `bm cloud pull --name main`.
5. Schedule it. On a Mac, run `crontab -e` and add this line for a daily
   3 a.m. copy:
   `0 3 * * * $HOME/.local/bin/bm cloud pull --name main --on-conflict keep-both >> $HOME/bm-backup.log 2>&1`

`pull` only adds and updates files; it never deletes local files, so your
copy keeps notes even if they're removed from the cloud
([sync guide](https://docs.basicmemory.com/cloud/cloud-sync)).
`--on-conflict keep-both` keeps both versions if you also edited a file
locally. Back up that folder like any other, for example with Time Machine.
If you use Obsidian on the same folder, don't also run `bm cloud push`
unless you want your local edits sent back to the cloud.

**Also:** say "Export Cronicle" in any chat to get a copy of the ledger
as one file you can keep or import into Hermes.

## Move to or from Hermes

The ledger note is a valid handoff, so a Hermes installation can import it
as-is: save the note as a file and run
`docker exec -i cronicle cronicle import - < ledger.md`. Going the other
way, `cronicle export` produces a note Basic Memory can store.

## What's stored, and leaving without lock-in

Basic Memory stores **plain Markdown files**, one per note, in folders.
Each file starts with a short YAML header (title, type, permalink, tags)
and uses `[[wikilinks]]`. It isn't a Logseq or Obsidian database. Obsidian
opens these files directly. Logseq's file-based version can open a folder
of Markdown too, but it expects outline bullets, so pages look flatter
there. Logseq's newer database version doesn't read Markdown folders
two-way yet.

To leave, take your files with you. Use a ZIP from **Settings →
Projects**, or the local copy from `bm cloud pull`. The software is open
source ([GitHub](https://github.com/basicmachines-co/basic-memory)), so
you can also run it locally on the same files. Cronicle's own data is the
`cronicle/ledger` note, a standard handoff that any Cronicle installation
can import.

Images are a limit to know about. Basic Memory's docs describe Markdown
notes and don't say whether the cloud stores image files, so Cronicle keeps
images elsewhere and links them from artifact notes.

## Keep generated images in Google Drive

ChatGPT's Google Drive plugin can save an image it generated straight to
your Drive. The maintainer saved a full-resolution concept board this way
on 2026-11-29.

1. In ChatGPT, open **Plugins**, connect **Google Drive**, and sign in.
2. On Google's permission screen, prefer **"See, edit, create, and delete
   only the specific Google Drive files you use with this app."** ChatGPT
   can then create its own files and folders but can't read the rest of
   your Drive. Choose broader access only if you also want ChatGPT to read
   existing files.
3. Generated files go to Drive by default, under
   `Cronicle/<Campaign>/<Project>/` in Concepts, References, Deliverables
   or Archive. Each new version is a new file. Cronicle links each one
   from its artifact note and says "uploaded" only after Drive confirms
   it. It doesn't upload your own reference photos unless you ask.

Images and other files can still go out of date. If a board shows an
older budget, the artifact note records the current figure. The notes
and the ledger are the source of truth, not the picture.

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

On December 19, a Codex session using the live Cloud connector verified a
synthetic packing record across ledger, manifest and journal after each of
four changes. Two manual runs of the candidate cloud recovery template each
made zero edits to a session-only operation. See the [test handoff](../ambient-persistence.md).

The note format is tested: a Basic Memory-style ledger note, frontmatter
included, imports into the executable ledger and verifies. Live behavior in
ChatGPT voice and Claude is tracked in the
[capability matrix](../capabilities.md).
