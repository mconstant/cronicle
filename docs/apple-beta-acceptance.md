# Cronicle Apple beta acceptance

Cronicle on iPhone works by itself. The home screen opens directly into today's
work and makes speaking a task the primary capture action. Watch has a shorter
flow for checking what's next, starting or stopping a timer, and checking
something off. Both experiences keep core task actions available offline.

| Given | When | Then | Evidence |
| --- | --- | --- | --- |
| iPhone opens offline with an empty ledger | I type a task and start its timer | Relaunch restores the timer and completing the task survives a second relaunch | iPhone XCUITest |
| My speech produces a draft | I cancel it, then speak and save again | Only the saved task appears | iPhone XCUITest with injected transcript |
| Voice access is unavailable | I request voice capture | The reason is visible and I can type and save in the same sheet | iPhone XCUITest with unavailable speech fixture |
| On-device recognition is available and allowed | I speak, edit the result, and background the app | I can review the transcript and backgrounding stops the mic | Physical iPhone beta |
| I have two tasks ready on Watch | I start the next task from Focus Brief | The current task changes and time stays with the previous task | Watch ledger and simulator tests |
| I have the same work available on both devices | I start it offline on Watch and reconnect | iPhone reports the same task and time once, with a visible pending state if needed | Cross-device acceptance, pending sync |
| Both builds are accepted by Apple | I open TestFlight and install on supported hardware | Both apps launch and work independently offline | TestFlight and device smoke tests |

The simulator speech fixture exercises UI and save behavior. It cannot establish
microphone permission handling, offline recognition availability, audio routing,
or Bluetooth behavior on actual hardware.

## Watch voice-session design

The Watch is a first-class voice interface. Its display gives the user a
glanceable view of the session and a way to act when speaking is inconvenient.
Use the Digital Crown for browsing and selection, with touch and VoiceOver
equivalents. Keep the Crown's press behavior available to watchOS.

| Given | When | Then |
| --- | --- | --- |
| No voice session is active | I open Cronicle on the Watch | Assistant and Ambient are reachable immediately, and I can turn the Crown to browse modes and task controls |
| A voice session is active | I glance at the Watch | The display shows the mode, actual microphone state, and any connection issue. Stop is accessible from the session screen |
| Ambient has proposed changes | I stop listening and rotate the Crown | I can move one item at a time, see which item has focus, and choose which changes to approve |
| Assistant detects clear task updates | I glance at the Watch | I can see the latest saved action without a spoken acknowledgment for every update |
| I scroll, turn the Crown, or change the selected item | I have yet to confirm an action | The app leaves the microphone and task ledger in their current states |
| My paired iPhone is handling speech | Its audio session stops or the connection drops | The Watch shows the changed state promptly and gives me a way to recover |

The [Watch Gherkin suite](../watch/acceptance/watch.feature) ties automated
scenarios to XCUITest results and calls out the physical checks. See the
[conversational acceptance guide](conversational-acceptance.md) for live
agent and Taskwarrior/Timewarrior scenarios.

## Task storage during native voice capture

On iPhone Ambient Listening and Watch Push-to-Talk and Ambient, **Task
capture** starts in **AUTO** and remembers the choice on that device.
Opening Voice or changing policy does not start a recording. Starting the mic
grants capture for that recording, and **Send clip** authorizes transmission to
the configured gateway. The ordinary iPhone “Speak a task” draft and file
transcription viewer keep their existing explicit-save and read-only behavior.

| Exercise using synthetic speech | Expected result |
| --- | --- |
| Send “Cronicle, add task Gather supplies” to a compatible gateway in AUTO | One task is added, or one uniquely matching open task is completed at processing time. The device shows the saved title after local storage reads it back. |
| Send “Cronicle add task mail the letter scratch that” with punctuation omitted | Both gateway backends route the transcript through the version 1 review path. The initial command cannot auto-save. |
| Return ordinary action/title proposals, conflicting titles, weak evidence or a completion with no unique target, or change the ledger during capture | Review opens. Only explicitly selected items change the ledger. |
| In review, edit a proposal’s title or action and return to the list | The draft reflects the correction. On iPhone select it again and apply, or approve the item on Watch. Closing before approval discards the edit. |
| Start in REVIEW, or switch away from AUTO and back during capture or upload | This clip cannot auto-save. Starting a new clip uses the current setting. |
| Select PAUSED before or during capture, then send | The mic and Send controls still work. The clip cannot stage or write tasks even if AUTO is reselected. |
| Interrupt application after the pending entry is written | Reopening reads the local outbox and replays the same event and task IDs. A change to the ledger revision or capture policy invalidates automatic replay. The home screen offers discard for a stale entry and retry for a pending write. |
| Lose the acknowledgement after the queue or receipt has been written | Reload the local ledger. A matching pending entry can be retried, and a matching receipt confirms prior application. A new edit succeeds on the recovered revision without relaunch. |
| Receive the same event after completing its task | The receipt suppresses a second application. A newly recorded clip is a distinct event. |

Both clients request version 2 using `X-Cronicle-Ambient-Version`. Automatic
application requires a single canonical proposal and the gateway’s
`capture_evidence: "direct_task"` classification. Version 1 suggestions
always enter review under AUTO or REVIEW. Only the device ledger receives
native updates. Measurements, campaign notes, other devices and cloud notes
have no native write path. Review selections remain session-local. The durable
outbox begins after an authorized direct response arrives. Closing an unsent
recording discards its audio.

The shared [ledger and routing tests](../watch/Tests/LedgerTests.swift)
exercise policy revocation, evidence checks, deduplication and crash replay
using synthetic proposals. The [iPhone UI suite](../watch/PhoneUITests/PhoneFlowTests.swift)
and [Watch UI suite](../watch/UITests/WatchFlowTests.swift) include direct-save
and legacy review fixtures. Run the simulator suites on
macOS, then verify real audio, gateway behavior, permission changes and local
read-back across relaunch on each physical device.

## Returning to a stopped Ambient recording

The iPhone simulator sometimes missed the intermediate background state after
pressing Home. This failed the acceptance check even when the recording was
ready to review on return. The regression now opens Settings, verifies that it
has the foreground, and returns to Cronicle. It then verifies that the microphone
stayed stopped, the recording can be discarded, and starting again requires a
user action. CI binds the scenario to the recorded XCTest result. The test uses
synthetic audio and leaves Settings untouched. The iPhone runner waits for the
selected simulator to finish booting before Xcode launches the tests.

[Issue 64](https://github.com/mconstant/cronicle/issues/64) · [Regression scenario](../watch/acceptance/phone-background.feature) · [PR 58 and integration status](https://github.com/mconstant/cronicle/pull/58)

## Find CI results

Open the run in **GitHub Actions** and scroll to **Artifacts**. Download
the `cronicle-watch-xcuitest-attempt-*` artifact for Watch CI,
`cronicle-watch-candidate-xcuitest-attempt-*` for an internal Watch
candidate, or `cronicle-iphone-qa` for iPhone CI. Unzip the artifact and
open its `.xcresult` bundle in Xcode to review tests and their recorded
attachments. Watch results are kept for 14 days and are uploaded when
Xcode produces a bundle, including on failing runs. The Watch simulator
app and its home screenshot have a separate `cronicle-watch` artifact.
