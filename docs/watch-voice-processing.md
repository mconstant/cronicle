# Watch voice processing

The Watch 1.6.1 beta records audio and can send it to a configured HTTPS
gateway. The gateway route needs a server-side OpenAI API key. The simulator
can prove the recorded clip reaches review and only approved changes are
saved. The simulator fixture supplies its own proposal response.

## iPhone processing

The iPhone source includes **Transcribe a clip** on iOS 26 and later. Select
a saved audio file of up to five minutes. Apple Speech analyzes the audio
on the phone and displays a transcript without changing the task ledger.
The first use may require downloading the language model. Existing
one-shot task dictation remains available on supported earlier iOS releases.

The [manual iPhone QA job](https://github.com/mconstant/cronicle/actions/workflows/phone.yml)
has a real speech smoke check for a synthesized AAC clip. Its availability
depends on the runner's hardware and its access to Apple's speech assets.
The simulator UI check uses a fixture to exercise the preview and confirm
that reviewing it does not add a task.

## Companion flow

The next device test is a Watch recording sent to the paired iPhone, a
local transcript, and a task proposal back on the Watch. Keep the audio and
credentials local to the devices wherever possible. Have the phone acknowledge
receipt before the Watch discards its clip. Keep proposal approval on the
Watch. The connected service should receive text only after explicit
permission. A refused connection or unavailable model should leave the
clip available for retry or deletion.

A Watch request can wake a paired companion in the background. The Watch
should indicate when to open Cronicle on iPhone to complete the provider's
browser sign-in. Verify the actual iOS app and embedded Watch build
identifiers together before distributing a companion beta. The current
Watch TestFlight wrapper and the separate iPhone target have different
bundle IDs. An optional **companion preflight** in iPhone QA checks an
unsigned archive with an iPhone executable and a Watch app using the
existing TestFlight wrapper and Watch bundle IDs. Signed installation
and a paired-device transfer still require separate verification.

Sign in with ChatGPT is the first provider target. OpenAI's open-source
preview supports eligible text requests and excludes its transcription API.
The published preview uses a loopback OAuth callback. Verify a callback on a
physical iPhone before promising a native sign-in flow. Store granted tokens
on the iPhone and distinguish account sign-in from permission to use the plan.
The reference HTTPS gateway remains available to people who already run it.

- [Apple on-device speech processing](https://developer.apple.com/documentation/speech/speechanalyzer)
- [Watch Connectivity](https://developer.apple.com/documentation/watchconnectivity)
- [OpenAI registration and OAuth](https://developers.openai.com/siwc/token-sharing-open-source/sign-in)
- [OpenAI preview limitations](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations)
