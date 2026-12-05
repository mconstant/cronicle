#!/usr/bin/env bash
set -euo pipefail
skill='https://github.com/mconstant/cronicle/blob/test'
image="ghcr.io/mconstant/cronicle-cli@sha256:$(printf '%064d' 0)"
notes=$(bash scripts/release-notes.sh v1.0.0 "$skill" "$image")
# Extract exactly what GitHub renders in the copyable block.
chat=$(awk '/^`````text$/ {copy=1; next} copy && /^`````$/ {exit} copy' <<< "$notes")
standard=${notes#*'## Standard bootstrap'}
standard=${standard%%'## Developer Mode bootstrap'*}
developer=${notes#*'## Developer Mode bootstrap'}
grep -Fq 'Export Cronicle' <<< "$chat"
grep -Fq 'Conversational tier. State is in this chat' <<< "$chat"
grep -Fq 'Independent Human Work' <<< "$chat"
grep -Fq 'cronicle notes migrate' <<< "$notes"
if grep -Eq 'docker run|ghcr\.io' <<< "$chat"; then exit 1; fi
for prompt in "$chat" "$standard" "$developer"; do
    grep -Fq 'Assistant Mode and Ambient Mode are for real-time voice chats.' <<< "$(tr '\n' ' ' <<< "$prompt")"
done
for prompt in "$standard" "$developer"; do
    grep -Fq "$skill/skills/cronicle/SKILL.md" <<< "$prompt"
    grep -Fq "$image" <<< "$prompt"
    grep -Fq 'cronicle-data:/data' <<< "$prompt"
    grep -Fq 'Verify Docker setup' <<< "$prompt"
    grep -Fq 'docker exec cronicle cronicle status' <<< "$prompt"
    grep -Fq 'Silent Assistant' <<< "$prompt"
done
grep -Fq 'Enable Developer Mode' <<< "$developer"
for prompt in "$chat" "$developer"; do
    grep -Fq 'product-research' <<< "$prompt"
    grep -Fq 'complete Markdown' <<< "$(tr '\n' ' ' <<< "$prompt")"
    grep -Fq 'publication authorization' <<< "$(tr '\n' ' ' <<< "$prompt")"
done
if bash scripts/release-notes.sh v1.0.0 "$skill" latest >/dev/null 2>&1; then exit 1; fi

grep -Fq 'Enter Helper Mode' <<< "$chat"
grep -Fq 'Silent Assistant' <<< "$chat"
grep -Fq 'Enter Helper Mode' skills/cronicle/SKILL.md

for prompt in "$chat" "$standard" "$developer"; do
    grep -Fq 'Enter Mise en Place Mode' <<< "$prompt"
done
for skill_file in skills/cronicle-chat/SKILL.md skills/cronicle/SKILL.md; do
    grep -Fq 'non-spoken no-op' "$skill_file"
    grep -Fq 'Wait for a complete utterance' "$skill_file"
    grep -Fq 'Optional work never gates readiness' "$skill_file"
    grep -Fq 'stable event ID before applying it' "$skill_file"
done

# Exercise the material actually copied from a release as well as the installed skills.
for prompt in "$chat" "$standard" "$developer" "$(cat prompts/hermes-cronicle-activation.md)" "$(cat skills/cronicle/SKILL.md)"; do
    grep -Fq 'End our voice session?' <<< "$prompt"
done
for prompt in "$chat" "$(cat skills/cronicle/SKILL.md)" "$(cat prompts/hermes-cronicle-activation.md)"; do
    for wording in 'repeated transcript callbacks' 'next clear yes addressed to Cronicle' 'permission withdrawal' 'every changed field'; do
        grep -Fq "$wording" <<< "$(tr '\n' ' ' <<< "$prompt")"
    done
done
