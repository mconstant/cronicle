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

6. **Ambient Mode.** In a voice host that delivers speech during an open
   session, say “Enter Ambient Mode.” Say “I still need to buy foil,” then
   say to someone else, “Can you get the leash?” Verify the task list and
   timers remain unchanged while Ambient Mode is on. Say “Exit Ambient
   Mode.” Cronicle should propose buying foil and leave out the request
   addressed to someone else. Approve the foil task and verify it appears
   once. Repeat with an empty batch, then with two proposals and approval
   for only one. Verify a pending proposal stays unapplied if you end the
   session before review. For a full exchange, have someone ask you to
   take things upstairs, say “I'll do it,” and later say “I took them up.”
   On exit, expect one proposed completed task. Repeat with only “The
   rest goes up to your room.” Expect one clarification about whether you
   handled it. Neither exchange should change a task before approval.
   Read out several turkey temperatures with pauses between them.
   Verify Cronicle holds the readings and any suggestions until you
   explicitly exit, then presents them together for review.

7. **Catch up.** Open Cronicle without a request and verify it offers task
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

8. **Start the workday.** Say “I'm starting my workday.” Verify Cronicle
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
    pending operation first and finishes or rolls it back with you.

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
