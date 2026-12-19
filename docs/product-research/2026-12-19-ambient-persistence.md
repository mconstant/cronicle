# Ambient persistence and recovery

Decision recorded December 19, 2026 from the December 18 development handoff. The field report is a sanitized maintainer observation. All examples used to verify the candidate are synthetic.

## Field observation

Several meaningful voice updates were acknowledged but missing from Basic Memory at the subsequent check. An explicitly requested catch-up succeeded. A read-back covering part of the destination was described as if it covered more. There is no per-turn receipt chain for that session. The later successful write does not establish whether a tool was available or invoked during the original turn.

## Accepted decisions

- Quiet interaction and permission to persist are independent. Making a person remember to approve an entire day of clear updates defeats the ambient workflow. AUTO therefore applies clear changes by default inside an active storage grant. REVIEW is an explicit preference. PAUSED suspends capture. A stored preference alone supplies no grant.
- Admit intended work durably before applying it when the host supports that sequence. Give an operation its own ID so a later correction to the same record is distinguishable from delivery of the same callback twice.
- Compare the expected fields, destination, revision and stable ID. A write response can be lost after the service has already applied a change. A matching read of one destination cannot close work spanning several.
- Preserve an open operation after a partial save. Automatic capture has narrower recovery rights than explicit approval for the scheduled Basic Memory agent. A future authorized session can inspect the journal. Missing authority or missing intent requires review.
- Keep diagnostics to stage, counts, coarse timing, reason and verification coverage. Speech transcripts, task text and private payloads belong outside diagnostic logs. Developer observations have their own opt-in and storage.

## Evidence and open question

The pre-change chat skill and execution contract both deferred Ambient edits, while the same release also promised same-turn persistence. The generated prompt delivered both instructions. This establishes an instruction conflict. Whether delivery, interpretation, policy, connector invocation or a later stage first failed in the reported session remains unknown.

The earlier [Ambient research](2026-11-29-mise-en-place-and-ambient-campaigns.md) and historical design plans document the previous approval policy. This decision supersedes it for authorized active sessions. The [architecture and test handoff](../ambient-persistence.md) gives the evidence by host and the procedure for establishing the first missing stage in a new live trial.
