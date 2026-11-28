# Watch Ambient working-session acceptance

The installed task-list beta is the offline fallback. The feature under test
is a quiet hands-busy session that starts and ends on the Watch and produces
a useful review. The display and Crown are central to starting, checking,
and reviewing the session.

## First hands-busy scenario

- **Given** a physical Apple Watch with an authorized capture path, **when**
  the user taps Start Ambient, **then** the Watch identifies which device
  supplies audio and shows Listening only after capture actually starts.
- **Given** an active session, **when** the user lowers their wrist, moves
  around and says “I need to gather the supplies,” **then** the review
  contains a possible task. A second synthetic voice saying “I’ll call the
  shop” creates no personal task.
- **Given** the user adds “I found the supplies,” **when** they end the
  session, **then** the review proposes the latest state of the same item.
  No task or timer changes before approval.
- **Given** a pending review, **when** the user turns the Crown, **then**
  the highlight and visible proposal move together. A tap confirms or
  skips that item, and the saved state appears only after a successful write.
- **Given** a permission denial, wrist-down suspension, or transport loss,
  **when** the capture source stops, **then** the Watch stops claiming that
  it is listening and preserves any review items already received.
- **Given** the user taps Stop, **then** capture stops by the confirmed
  session boundary. Audio after that boundary is excluded.
- **Given** a valid session lasting five minutes, **then** record start
  latency, wrist-down capture gaps, false proposals, stop latency, and
  results of Crown and VoiceOver review. Use synthetic speech for testing.

## Feasibility proof

Start with a bounded, explicitly initiated Watch microphone capture on
physical hardware. Test with the wrist down and test stop/relaunch. Apple
documents Watch audio recording separately from the watchOS suspension and
background execution rules. A recorder entry point alone does not establish
that Cronicle can keep listening while the wearer works.

If Watch capture is viable, send only explicitly captured audio or a
transcript to an authorized recognition host. Document what stays local,
what is transmitted, and when it is discarded. Apple’s SpeechAnalyzer
transcription path is unavailable on watchOS.

If the Watch cannot sustain capture, test a phone-hosted listening session
with Watch controls. Show “Listening on iPhone” only after the host confirms
capture. Use a timestamped status receipt and stop action. Validate that
the signing and pairing model supports both apps on hardware.

Evaluate these paths against the same scenario. Ship Ambient only after
one path captures real speech during the work session and passes the
review flow. Add Assistant automation after the Ambient gate establishes
reliable evidence and review behavior.

- [Apple Watch audio recording](https://developer.apple.com/documentation/watchkit/audio-recording-options)
- [watchOS runtime policies](https://developer.apple.com/documentation/watchkit/using-extended-runtime-sessions)
- [Apple Watch connectivity](https://developer.apple.com/documentation/WatchConnectivity/transferring-data-with-watch-connectivity)
- [Apple speech platform support](https://developer.apple.com/videos/play/wwdc2025/277/)

## Processing milestone

Use a watch-native recorder and an explicitly configured HTTPS processing
host for the first standalone path. Keep the audio on the Watch until the
user taps Send for review, show the destination host, and require an access
code. The service returns versioned add/complete proposals. The Watch
validates and deduplicates the batch, then saves only individual approvals.
The network operation is cancellable. The proposal transport and task
ledger remain independent of the transcription provider.

Follow up with a runnable reference gateway and CI tests. Acceptance still
requires a real microphone, a real processing provider, and wrist-down
testing on hardware. The injected simulator fixture tests approval and
persistence only.
