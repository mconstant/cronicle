# Cronicle for Apple Watch

A standalone SwiftUI companion for quick task capture and one active timer.
Use the system text field to enter a task by keyboard, Scribble, or
dictation when your Watch offers it. Tap a task to start timing or mark it
complete. Stopping preserves the task and its logged time. Starting a
different task closes the existing timer. Tasks, completions, and elapsed
time are stored on the Watch and restored at launch.

The main screen puts the active timer first, then open tasks. Completed
items stay available at the bottom. Controls have text labels and use
standard watchOS navigation and Dynamic Type.

Tap **Focus Brief** below your open tasks to check what is running, what is next,
the live timer, and a compact `Watch ledger` summary with exact open and complete counts. Recorded time is the total of stopped intervals on this Watch. Use **Start next** when no timer is
running, or **Read aloud** for a spoken recap using watchOS speech
synthesis. Audio follows the active system route. Headset routing and
offline playback still need a physical Watch test.

This app works offline. The Watch ledger and the Docker ledger are
separate. Syncing and reminders require further work.

## Ambient voice

Open **Voice**. Turn the Digital Crown or tap the mode name to choose
**Push-to-Talk** or **Ambient** while the mic is off.

- In **Push-to-Talk**, hold **Hold to Talk** and release to stop. There is
  a 30-second limit. VoiceOver can activate the same control to start or
  stop a short clip.
- In **Ambient**, tap **Start Ambient** to listen for up to five minutes.
  Tap **Stop Ambient** to end the session. The Watch shows the mic state
  and signals successful capture boundaries with distinct haptics.
- **Voice settings** offers double-pinch mode switching on supported
  watches. The option is off by default.

Open **Voice → Connect voice**. If you use Hermes, copy the one-time invitation
from your gateway terminal and tap **Pair Watch**. The paired iPhone keyboard
can enter the invitation for you. The Watch checks gateway access before saving
the credential in Keychain. For an existing gateway, use **Manual gateway setup**.
If your installed build shows **Connect OpenAI**, the host can display its URL
and access code for that screen. Follow the [Hermes Watch setup](../docs/integrations/hermes-agent.md#connect-a-watch).
ChatGPT account sign-in is tracked in the [companion integration](https://github.com/mconstant/cronicle/issues/23).

Choose **Task capture** independently of Push-to-Talk or Ambient. **AUTO** is
the initial setting. Starting a recording authorizes task capture for that
clip. Tap **Send clip** to send it to your configured gateway. With direct
task evidence such as “Cronicle, add task Gather supplies,” AUTO can add one task or complete one uniquely matched open
task in the Watch ledger. The Watch shows the saved title. **REVIEW** lets
you edit the title or action, then approve or skip suggestions with the Crown or touch. Ambiguous and
legacy results also go to review. **PAUSED** disables task storage for the
clip. To re-enable AUTO after changing policy during a recording, begin a
new recording.

Pairing and manual gateway setup are also available after recording.

Recording stays on the Watch until you send it. The gateway needs a
connection for transcription and interpretation. If the service fails,
retry or discard the local clip. Closing the sheet discards the clip and
cancels any pending client request. If you already sent a clip, its
processing may have begun. Use synthetic speech for testing and avoid
recording people who have not agreed to participate.

### Set up a processing gateway

For the Mac mini backend, see [Mac mini ambient gateway](../docs/integrations/hermes-agent.md#mac-mini-ambient-gateway).
It transcribes the clip locally and uses a direct Hermes AIAgent subprocess
with Ollama Cloud to prepare proposals. The Watch uses the same HTTPS address and access code
for either backend. Provider credentials stay on the gateway host.

The default OpenAI backend runs on a host with Python 3 and an OpenAI API key.
Load `OPENAI_API_KEY` on that host and generate a random
`CRONICLE_AMBIENT_ACCESS_CODE` of at least 16 ASCII characters. Keep both
out of shell history and committed files. Then run from the checkout:

```sh
python3 scripts/ambient-gateway.py
```

It binds to loopback at port 8765. Use an existing HTTPS reverse proxy
with a certificate trusted by the Watch, a two-megabyte request limit,
and access controls appropriate for a single tester. Route only
`HEAD /ambient` and `POST /ambient` to the loopback gateway. The Watch needs the full
`https://your-host.example/ambient` URL and gateway access code. Keep the
OpenAI key on the server. The address stays in Watch settings. If you choose **Remember code**,
the Watch saves the verified code in its Keychain for that address.
Choose **Forget saved code** to remove it.

The OpenAI backend sends the audio to OpenAI file transcription and sends the
transcript to a text model to propose changes. It holds request content
in memory and omits it from its own logs. The provider's data handling
still applies. See [file transcription](https://developers.openai.com/api/docs/guides/speech-to-text)
and [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs).
Set `CRONICLE_AMBIENT_PROPOSAL_MODEL` if the default `gpt-5-mini` is
unavailable to your project.

Use a reachable, approved gateway before testing real speech. Simulator tests use synthesized audio and a fixture processing response. Real
microphone capture, wrist-down behavior, Keychain storage, and provider
interpretation are device checks. See the [physical acceptance plan](../docs/superpowers/plans/watch-ambient-assistant.md).

See the [voice processing guide](../docs/watch-voice-processing.md) for the iPhone transcription path and companion acceptance requirements.

## Share beta feedback

Open **Beta feedback**, enter what should improve, then tap **Preview Markdown**.
Share the preview using the Watch share sheet and choose how to send it to
the developer. The report includes your note and the app version/build.
Your audio, task list, and access code stay on the Watch. The draft stays
available to edit or clear.

## Try the simulator build

Use a Mac with Xcode and a watchOS simulator. Download
`cronicle-watch-simulator.zip` from a [release with a Watch build](https://github.com/mconstant/cronicle/releases/tag/v1.13.0), unzip it, and boot
an Apple Watch simulator. Then run:

```sh
xcrun simctl install booted CronicleWatch.app
xcrun simctl launch booted com.mconstant.cronicle.watch
```

If more than one simulator is running, use the Watch simulator UUID in
place of `booted`. This build is for the simulator. A physical Watch,
TestFlight, and App Store distribution require an Apple-signed build.

## Build and test

With Xcode, XcodeGen, and Node.js installed, run `bash watch/qa.sh` from the repository.
QA runs ledger and interaction tests, builds the app, installs and launches it on
a watchOS simulator, and captures a screenshot. The ledger tests cover
duplicate capture, timer switches, completion, and restore from storage.
The [Gherkin scenarios](acceptance/watch.feature) map automated cases to
XCUITest and label checks that require a physical Watch or provider.

## TestFlight

For signed internal betas, see the [TestFlight setup](TESTFLIGHT.md).
