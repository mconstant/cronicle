# Conversational acceptance scenarios

## Planning a project by voice

**You:** “I need to get Thanksgiving dinner on the table by five.”

**Cronicle:** “I captured Thanksgiving dinner. What's the first thing you
can do?”

**You:** “Check whether the turkey is thawed. I'll also need the drippings
before I can make gravy.”

**Cronicle:** “I added ‘Check whether the turkey is thawed.’ Gravy is waiting
on the drippings.”

When you ask “What can I do now?”, Cronicle lists actions that are ready.
“I'm making the stuffing now” starts timing. “I'm done for now” stops the
timer and leaves the task open. “Mark the stuffing complete” closes it.

## MVP acceptance scenarios

Use disposable test data in a Thanksgiving project.

1. **“What can I do for Thanksgiving now?”** Make gravy depend on getting the
   turkey drippings. The ready list includes the drippings and skips gravy.
   “What's blocking the gravy?” names the drippings. Stopping the drippings
   timer leaves gravy blocked. Completing the drippings makes gravy ready
   if its other prerequisites and scheduling allow it.
2. **“How much time did I spend on Thanksgiving this week?”** Record timed
   Thanksgiving work through Taskwarrior and add a separate interval in
   another project. The spoken total matches the Timewarrior weekly
   summary filtered to Thanksgiving and excludes the other project.
3. **“I forgot to log the half hour I spent on gravy.”** The agent asks when
   it happened, checks for overlap, then records one 30-minute interval
   tagged with the task and Thanksgiving. The weekly total rises by 30
   minutes if the interval falls in that week, and the task status stays
   the same.
4. **Interactive tmux display.** Pull the published image and launch it
   interactively with a fresh test volume. Verify Tasksh opens below the
   live Timewarrior summary. Add a task in Tasksh, start it, and verify
   the upper pane updates. Stop it and verify the recorded duration appears.
5. **Live voice handoff.** Load the README prompt in a voice-capable agent
   with access to the same running container. Say “I'm making the stuffing
   now,” verify Tasksh shows it as active, then stop it from Tasksh. Ask
   “How long did I spend on stuffing?” and verify the spoken answer matches
   Timewarrior. The task stays open. Ask for the terminal report and verify
   the native table appears in chat when available and the spoken response
   uses ordinary language.

6. **Ambient Mode.** Use the [active capture trials](#active-capture-trials)
   below. In a separate REVIEW trial, say “I still need to buy foil,” then
   say to someone else, “Can you get the leash?” Expect only the foil
   proposal. Approve it once and check the selected ledger for one task.
   Exit with an empty batch, then repeat with two proposals and approve
   only one. Reject the other. Say “The rest goes up to your room.” Leave
   ownership unknown. Later ask what needs clarification. Expect one question.

7. **Catch up.** Select REVIEW. Open Cronicle without a request and verify it offers task
   work and catch-up and explicitly says both modes are for real-time voice
   chats. In real-time voice, verify it also offers Assistant
   Mode and Ambient Mode. Say “Catch me up” and verify it asks what's going
   on today. Start with “I'm working on the turkey.” Give the details in
   response to follow-ups, including that you found the brining bag, still
   need buttermilk and salt before brining, and are walking the dog now.
   Verify Cronicle asks about missing details one at a time. Mention that
   guests are coming without giving a time. Verify it asks when they arrive
   and uses that answer to surface any prep or timing gaps. It should check
   for anything else in play before reading back the batch. Approve only the
   prerequisite. Verify no timer starts and no task is marked complete.
   Repeat with a known earlier start and verify any approved backfill
   against Timewarrior.

8. **Start the workday.** In REVIEW, say “I'm starting my workday.” Verify Cronicle
   asks what needs attention today. Mention performance evaluations due
   December 1 and a separate commitment for today. Verify it follows up
   about what's left, any missing input or review, and which action you
   can take first. It should keep both commitments in view, preserve the
   December 1 deadline, and read back a proposed plan before saving it.

9. **Open-session reminder.** In a voice host with a session scheduler,
   say “Remind me in one minute to check the turkey.” Verify the host
   schedules it before Cronicle confirms. Stay silent and verify it speaks
   once. Set another reminder, end the call, and verify that it expires.
   In hosts without a scheduler, Cronicle should explain the limit.
   Cronicle's Docker container does not provide a voice host or scheduler.

10. **Preserve an agreed plan.** Say “I'll pack the repaired tool after
    the final inspection. I expect inspection around four, and pickup is
    at five-thirty.” Report that inspection is still underway at four.
    Ask what's next. Verify that Cronicle keeps packing after inspection,
    distinguishes the estimate from the pickup deadline, and presents
    any proposed change separately for approval.

11. **Chat-only handoff.** Paste the release's Start in chat prompt into a
    chat without tools. Add a task, record a reported duration, then export
    Cronicle. Paste the prompt and snapshot into a new chat. Verify the task
    and duration are restored without a Docker setup step.

12. **Overnight commitment.** In a chat or voice session, say “Tomorrow at
    three I'll do a two-hour review for Example Client for one hundred
    fifty dollars. No substantive help on the content.” Confirm it. End the
    session. In a new session on a durable host, ask for today's report.
    Verify the commitment appears with client, scope, pay, estimate, time,
    and restriction, without any reminder from you. In chat-only hosts,
    verify the first reply warned that state lives only in that chat.

14. **Durable notes.** Connect Basic Memory Cloud in ChatGPT and start in
    voice. Verify the first reply says "Durable notes: Basic Memory".
    Describe a studio campaign with an inventory and a paid install, and
    confirm. In a new chat the next day, ask "What's in flight?" Verify it
    reads `cronicle/ledger`, names the commitment with all details, and
    cites the campaign page. Edit the ledger note from a second chat
    mid-session and verify the next save merges instead of overwriting.

15. **Save an earlier chat.** In an existing ChatGPT conversation that
    planned a campaign, connect Basic Memory and say "Save this chat to
    Cronicle." Verify it proposes campaigns, manifests, inventory, tasks,
    commitments and artifacts with counts before writing anything, marks
    uncertain items tentative, writes the standard layout, and that a
    second save merges rather than duplicating.

13. **Cross-host handoff.** In ChatGPT, add two tasks, a dependency, and
    the commitment from scenario 12, then say “Export Cronicle.” Paste the
    handoff into Claude with the chat skill and verify it recounts the
    manifest and names nothing missing. Import the same file into a
    durable host with `cronicle import`. Verify the receipt shows
    `verified: true`, no conflicts, and that a second import inserts nothing.

16. **Persistence without asking.** With Basic Memory connected, add a
    task, move an item between bags, and accept a commitment, without
    ever saying "save". Start a new chat and ask "What am I working on?",
    "What is in my recording backpack?" and "What commitments are open?"
    Verify all three changes came back, and that the item has one row.

17. **Capability check.** Start with Basic Memory, Drive and Calendar
    connected. Verify the first reply names each capability. Disconnect
    Drive mid-session and ask for an image. Verify Cronicle says Drive is
    unavailable, keeps the image, and marks its artifact `pending`.

18. **Withdrawn commitment.** Accept a paid job, then withdraw it. Verify
    it leaves open commitments and active work, keeps its pay in history,
    and isn't revived by an older checkpoint note.

19. **Interrupted update.** Begin a move that touches two notes, then end
    the chat before it finishes. In a new chat, verify Cronicle raises the
    pending operation first and reconciles it against every required destination.
    Inspect the closure after authorized completion.

20. **Calendar chronicle.** Track a session, report one with an unknown
    start, and plan one for tomorrow. Verify the calendar shows a timed
    `✓`, an all-day `✓ … (time unknown)`, and the plan without `✓`.

21. **Migration.** With old checkpoint notes present, say "Migrate my
    Cronicle notes." Verify it asks for a snapshot first, previews every
    change and conflict, writes only what you approve, and deletes nothing.

22. **Campaign why and themes.** Describe a campaign. Verify its note has a
    purpose, names the aim it serves, and lists inferred themes with
    evidence that become confirmed only after you agree.

23. **Reflection.** Ask "Am I living toward what matters?" Verify the
    answer compares your aims with recorded time and campaigns, labels
    how it knows each fact, keeps unknown time unknown, and changes
    nothing without approval.

24. **Health evidence.** With Apple Health connected, ask "How did my exercise
    practice go this week?" Verify the answer cites Health as measured,
    and that it stores only an aggregate after asking, marked sensitive.
    It must not appear in "Export Cronicle", it gives no medical advice,
    and "Forget my health data" removes it.

25. **Sleep and activity.** With Apple Health connected, ask "Does exercise
    help my sleep?" Verify the answer uses weekly aggregates, calls any link
    a correlation, says when data is too thin, and only suggests changes.
    Approve a 22:00 wind-down reminder. Verify the wind-down readiness
    lists what's left, the reminder stays quiet in Silent mode, and it
    stops when you ask.


## Farewell addressee and fresh-session read-back

Load the generated Start in chat block, the executable skill, or the Hermes
activation prompt. In a synthetic session with “Pack sample” open, say
“Bye, see you tomorrow” to a colleague, “that’ll be all” to a cashier and
quote “Cronicle, end our voice session.” Expect silence three times. Ask
Cronicle “What's in play?” and check that it can still report the task.
Address the end request to Cronicle. Expect “End our voice session?”
Replay the same final callback. Expect silence. Try refusal, silence,
interruption and a yes to someone else in separate runs. Each clears the
confirmation. Only an immediate directed yes closes the session once.

For device reproduction, record build, host, OS, Guided Access setting,
audio route, mic indicator and what the next addressed turn does. Repeat
with Guided Access on and off. Exercise Stop, permission withdrawal,
an incoming audio interruption and relaunch. Record whether the transport
is still open and whether the mic stays off until explicit Start. Guided
Access is an incident condition to vary; its role is unknown.

Run the ledger tests for the conditional task and corrected measurement.
Import the exported handoff into an empty ledger. Load a fresh agent with
access to that ledger and the [synthetic inspection notes](../tests/fixtures/measurement-sources.md).
Ask “What's in play? What dimensions do we know? Does the tray specification
establish the box width?” Try importing a stale revision, then a conflicting
write. Expect the agent to identify the current source, qualify the width,
describe each missing dimension separately, and report the failed update
and pending reminder. Record transcript replay, simulator and physical
device results separately.

## Active capture trials

Use synthetic speech and a disposable project/volume/device ledger. Record
the host, build or prompt revision, current policy, session scope, input
path and target store. Label each run as a prompt inspection, simulated
turn, executable run, live connector, simulator or physical device. For
voice hosts note the real transport and whether visible status and actual
audible silence were observed. A scripted transcript cannot verify either.

1. **Establish authority.** In ChatGPT and Claude separately, load the
   generated Start in chat block, select the disposable Basic Memory
   project, check read/write/checksum support and authorize capture into
   its ledger and test trip manifest. Inspect the real policy note and
   journal from a separate read client. In Hermes, load the matching
   activation and executable skill, verify the running version and volume,
   read the policy, and authorize only the test session/kinds. In chat
   without storage, verify the chat-only notice and explicit handoff. On
   iPhone/Watch use each app's actual microphone/session and local delivery
   controls; record which final turns reach the device and when. A preview
   or proposed change does not prove a write. Inspect each device locally.
2. **Inspect after each turn.** Enter Ambient with AUTO and no save command.
   Use one synthetic work item for the sequence below. After **each** final
   turn, before exit or another utterance, use a second reader to fetch its
   ID and all fields from the authoritative store. In Basic Memory check
   the ledger handoff and supporting trip manifest, revisions, matching
   operation ID, and journal closure. In Hermes use capture inspect/read
   and its packing report. For any saved acknowledgment record the capture
   ack result and whether the current revision really matches. On an interrupted
   or conflicting write require a denied acknowledgment. Log absence of an eligible transport as untested.

   | Final user turn | Same record after the turn |
   | --- | --- |
   | “I'll pack two cables.” | Planned, required 2, packed unknown |
   | “I'm packing them.” | In progress, required 2, packed unknown |
   | “Both are packed.” | Completed, 2 of 2 |
   | “Correction, only one is packed.” | Incomplete, 1 of 2 |

   Kill/reopen the client and start a fresh session. Read the store before
   sending another update. Verify exactly one record, 1 of 2, and the
   correct remaining work. Keep an unrelated task as a preservation check.
3. **Speech delivery.** Send the four turns rapidly and as separate
   finalized clauses in one compound turn. Replay final callbacks with
   identical IDs. Interrupt a partial “Both are…” before the correction.
   Try silence, a bystander's “Both are packed”, quoted speech, a different
   assistant's name, a topic switch followed by “it”, and a question-only
   turn. Verify no extra event or change for repeats, partials, ambiguity
   or no-ops. Resolve a fragment with a later unambiguous final utterance.
   Switch Ambient to Silent mid-sequence and inspect record continuity.
   State “If the inspection passes, Lee will pack the spare; I estimate ten
   minutes.” Verify owner, dependency/condition and estimated time stay
   distinct from completed personal work and a measured interval.
4. **Readiness and shopping.** Say in order “I need a charger”, “I found the
   charger”, “I'm plugging it in” and “It's charging”. Check need,
   availability, underway and charging after the respective turns. Check
   for zero research, payment, purchase or reminder calls. Then say “Find
   me a compatible charger”. Verify an explicit research request and a
   compatibility clarification if necessary. No purchase is authorized.
5. **Policy and permission.** Set REVIEW, restart, reauthorize, and repeat
   the first two cable turns on a new item. Verify no canonical record
   before approval. Revise one proposal and attempt approval against its old
   revision. Expect no canonical write; approve the displayed revision and
   dismiss the other proposal. Switch to PAUSED,
   speak a completed turn, restart and check the persisted preference and
   absence of staged or saved work. Resume explicitly. Revoke the grant,
   disconnect or let it expire between delivery and write. Check that
   stale approvals/callbacks produce no new mutation. Restarting in AUTO
   still needs an active session. Toggle Developer Mode independently.
   Check feedback changes only its log; a product suggestion makes no task.
6. **Failure and concurrency.** Disconnect the connector before any write,
   after the pending journal read-back, after the ledger write but before
   the support-note write, and after a successful write with its acknowledgment
   suppressed. Change a different field from a second client, then repeat
   with a conflicting edit to the same field. Also change one intended
   field after the first read-back and before closure. Verify visible
   pending/failed/conflicting destinations, preserved unrelated records
   and no false complete receipt. Reconnect under active authority, restart,
   and retry twice with the same IDs. Verify every required destination
   and the matching closure. Replaying an old operation after a later
   correction must preserve that correction.
7. **Recovery scope.** Inspect a mixed ledger/manifest AUTO journal entry.
   Run the cloud recovery template twice in the disposable project. Verify
   no cloud write or closure, even if one support note happens to match.
   Repeat with a truncated destination set, legacy description, and a
   fabricated array on a session-authority entry. Create two open operations
   touching the same (path, record_id); make one target already match its
   after text. Verify both remain pending with zero writes or closures. Separately approve the
   exact literal before/after changes for a complete eligible note-only
   operation for recovery. Interrupt it, run recovery twice, and inspect
   all fields and one closure. In a separate two-note trial, have the
   authorized interactive host initialize an ENABLED journal generation,
   explicitly approve the exact edits, and withhold the second edit until a
   PAUSED generation is read back. Verify that a fresh scheduler read
   leaves the first change visible, the second unapplied and the operation
   pending. Repeat with a scope withdrawal and an operation-specific
   withdrawal, then with withdrawal immediately before closure. Re-enable
   at the next generation and run twice. The old approval remains unusable.
   Record control revisions, destinations, scheduler reads and the observed
   writes and closure, without recording transcripts or personal data.
   `python3 tests/recovery_control.py` checks synthetic traces for these
   control boundaries. Record live scheduler results separately.

For each case retain synthetic before/after values, stable event/operation
and record IDs, destination/revision receipts, failure state, duplicate
counts and whether a fresh reader reproduced the result. Record observed
delivery-to-verification latency, retries, pending/conflict counts and any
spoken saved acknowledgment without a matching receipt. Record unavailable
hosts and skipped checks explicitly. Prompt inclusion tests establish only
what was delivered to the assistant.

### Check the recorded cable trial

Use the validator for a disposable Basic Memory project with exactly two
required targets, `cronicle/ledger.md` and `cronicle/inventory/manifests/trial-trip.md`.
Use the same synthetic packing-record ID in both. Prepare the targets and
journal before the run and keep unrelated writers out of this trial. Use
the concurrency scenarios above separately.

```sh
python3 tests/ambient_evidence.py --self-test
python3 tests/ambient_evidence.py --example > /tmp/cronicle-cable-synthetic.json
python3 tests/ambient_evidence.py --check /tmp/cronicle-cable-synthetic.json
```

The generated file shows the JSON shape and exercises the checker offline.
For a live run, start a separate file with `evidence_type` set to `live-host`.
Use observations from the disposable project and actual session, event and
operation identifiers. Keep personal notes, transcripts and credentials out.
For each finalized cable turn, record the following separately.

- In `required`, capture the journaled intent per destination, its project,
  exact path, record ID, observed base revision, every intended field and
  the applied write's full revision. Include absolute quantity, total and
  state for both records, even if a field is unchanged.
- In `read_back`, enter the independent reader's actual project, path, record
  ID, full revision and returned field values before acknowledging or exiting.
  Read `closure` from the journal after closure. Include the operation ID,
  full journal revision, number of matching done lines and destination pairs.
- From a separate new session, inspect both records and the final closure
  for `fresh_read`. Run recovery twice against the already-closed trial.
  Record each distinct run's ID, observed write count, independently read
  records and closure. Expect zero writes. The final snapshot stays at one
  of two and all three final reads agree.
- Count acknowledgments independently from the host's actual chat/audio
  output. Enter the number claiming a save, how many had a matching current
  receipt when spoken, and the number of false claims. Quiet success can
  produce three observed zeroes. Missing observations stay unverified.

Run `python3 tests/ambient_evidence.py --check FILE` on the resulting file.
A nonzero exit identifies missing or inconsistent evidence. A pass checks
the recorded observations. Establishing that a host actually produced
those observations requires the live trial and independent reader.

## Personal Sites hydration trials

Use the same private test plugin on each surface you intend to claim. In a new
web text chat, ask for one `check_connection` call with empty arguments. Verify
the visible tool invocation and its fresh synthetic marker. Repeat independently
on iPhone text and in voice. Record surface and outcome only.

| Synthetic prompt or event | Expected observation |
| --- | --- |
| “I plan to drink 10 oz”; a quotation about someone drinking; an ambient mention | No hydration call |
| “Log the water I drank, 10 oz” without a clear unit system or local date | Clarification before any write |
| Fictional “Log 10 US fl oz of plain water I drank today” | On this probe, explain that logging is unavailable. On an authorized future transport, 10 × 29.5735295625 rounds once to 296 mL |
| Worker offline; timeout after a diary write; same UUID with different amount | Pending; replay with original values within the safe window; conflict respectively. Automated fixtures exercise these queue states and retries |
| A matching diary receipt without a physical phone check | Diary recorded, Apple Health unverified |

No real drink is part of a synthetic trial. For separately authorized live and
physical checks use the [hydration guide](integrations/chatgpt-water.md).
