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
