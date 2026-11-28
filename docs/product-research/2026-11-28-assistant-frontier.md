# Research journal — 2026-11-28 — Assistant frontier

> Terminology update: Assistant Mode and Silent Assistant are the current
> names for Helper Mode and Silent Helper. This entry preserves the terms
> used in the original discussion.

## Scope and evidence

A primary-source desk review of adjacent assistants, capture hardware, and
companion interfaces. The sources establish what vendors document or
announce. Availability is subject to device, region, account, and rollout.
We did not run a comparative product trial or measure quality, latency, or
retention. The implications below are research hypotheses.

## Frontier observations

| Product or surface | Documented capability | What to compare with Cronicle |
| --- | --- | --- |
| **Meta Muse** | The personal agent can use connected apps, work in a hosted VM, and show activity. Meta documents reminders, controls for connected services and memory, approval for consequential actions, and a November rollout of real-time voice and avatars. UK documentation describes glasses integration as upcoming. Muse is the product and Muse Spark is a model family. [Launch](https://about.fb.com/news/2026/09/introducing-muse-personal-ai-agent/) · [Voice rollout](https://about.fb.com/news/2026/11/introducing-muse-ai-voice-expressive-avatars/) · [UK availability](https://about.fb.com/news/2026/11/introducing-muse-in-the-uk-a-personal-ai-agent-you-control/) · [Reminder help](https://www.meta.com/en-gb/help/superintelligence/1331373868832401/) | Strong overlap in hands-free assistance, personalization, and actions across services. Compare whether a status view makes completed actions and permission boundaries clear. Product and model API availability say little about portable Cronicle state. |
| **ChatGPT Voice and Work** | Live supports simultaneous speaking and listening and can combine voice, text, and supported visual results. Connected tools and approval flows depend on the surface and account. [ChatGPT Voice](https://help.openai.com/en/articles/20001274-chatgpt-voice) · [ChatGPT Work and Codex](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex) | The reference for pacing and interruption recovery. Test whether the host can stay silent when asked, show a write receipt, and continue after interruption with the same ledger. |
| **ChatGPT and Codex Pets** | Optional animated companions show activity states such as working, awaiting input, ready, and blocked. The desktop, web, and terminal surfaces differ. OpenAI describes the pet as presentation for agent activity. [Pets documentation](https://learn.chatgpt.com/docs/pets) | An adjacent interaction pattern. Test a glanceable state indicator against a spoken acknowledgment. Cronicle should distinguish **listening**, **timer running**, and **needs review**, because any one can be true independently. Start with the Watch display and an optional haptic. |
| **Omi and ambient wearables** | Omi describes hands-free wearable audio capture, transcription, summaries, searchable memories, and extracting tasks and reminders. [Omi documentation](https://help.omi.me/en/articles/13135007-overview) | Direct comparison for ambient capture and review. Test capture consent, unexpected speech, and the ability to inspect, reject, or discard a proposed change. |
| **Claude Voice** | Anthropic documents voice on mobile, desktop and web, switching between text and voice, and use of connected tools in voice. [Claude voice documentation](https://support.claude.com/en/articles/11101966-use-voice-mode) | A second host for the same Cronicle trial. Compare where voice-to-text handoff, backend access, and confirmation expectations differ. |
| **Gemini Live** | Google documents camera and screen sharing, a hold control, and connected-app actions on supported Android devices. [Gemini Live documentation](https://support.google.com/gemini/answer/15274899?hl=en-gb) | A benchmark for situational help and visible capture controls. Check microphone, camera, and screen state independently when designing multimodal modes. |
| **Programmable voice** | OpenAI documents GPT-Live delegation to developer-controlled backend work and Realtime speech sessions with application-managed interruptions and tools. [GPT-Live guide](https://developers.openai.com/api/docs/guides/live) · [Realtime guide](https://developers.openai.com/api/docs/guides/realtime-conversations) | A potential route to test silence, interruption, and durable tool receipts with a Cronicle-owned backend. Treat vendor transport as replaceable and compare against push-to-talk before investing. |

## Provisional landscape

| Research lead | Relevant overlap to verify |
| --- | --- |
| Todoist | Conversational or natural-language capture and task management |
| Tiimo | Executive-function support, visual planning and wearables |
| Amazing Marvin | Behavioral productivity and accountability |
| Toggl | Time accounting and agent integrations |
| Taskwarrior | Open, scriptable task management and dependencies |
| Timewarrior | Open, scriptable time tracking and reporting |
| Omi and ambient AI wearables | Ambient capture and assistance |
| Taski | Conversational productivity and body doubling |
| Meta Muse, ChatGPT and Claude | General conversational intelligence and connected tools |
| Local-first productivity tools | Data ownership and portability |

These are leads for further research. The table is neither an exhaustive
market map nor a claim about feature parity or unavailable capabilities.

## What to test first

1. **Silent Helper.** Run the same synthetic hands-busy session in
   ChatGPT Voice, Muse, and Claude where accessible. Use deliberate detours,
   background speech, a partial utterance, a correction, and explicit
   completion. Log spoken acknowledgments, unwanted interrupts, missed
   updates, incorrect writes, and recovery time. Record host version, tier,
   device, region, and whether a Cronicle backend was reachable.
2. **Quiet status.** Compare a persistent Watch display and optional
   haptic with spoken acknowledgments. Verify that a user can tell at
   a glance whether the mic is active, a task timer is running, or review
   is pending. Test stop and reconnect on a physical Watch. Use the
   [Watch acceptance criteria](../apple-beta-acceptance.md#watch-voice-session-design).
3. **Durable handoff.** Run the synthetic Independent Human Work scenario
   with a host change partway through. Compare what each interface reports
   with known counts, milestone calculations, and event timestamps.
   Record proposed, applied, and rejected writes separately. Capture
   readiness and persistence from receipts and readback.
4. **Bounded recording.** Compare opt-in listening and push-to-talk on
   the same tasks, with synthetic background speech. Measure capture misses,
   unintended starts, stop response, and recovery from lost connectivity.
   Record what audio was shared, what was retained, and where.

Use the [product study](2026-11-28-engineer-first-portable-companion.md#proposed-experiment)
to test whether the improvements save attention in ordinary use. The
frontier already includes real-time speech, proactive action, and ambient
capture. A plausible Cronicle advantage is pairing quiet assistance with
auditable work records and explicit human-work boundaries. Whether that
combination is preferable remains an open question.
