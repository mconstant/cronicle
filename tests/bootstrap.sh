#!/usr/bin/env bash
set -euo pipefail
skill='https://github.com/mconstant/cronicle/blob/test'
image="ghcr.io/mconstant/cronicle-cli@sha256:$(printf '%064d' 0)"
version=$(python3 ledger.py --version)
next_patch="${version%.*}.$((${version##*.} + 1))"
if bash scripts/release-notes.sh "$next_patch" "$skill" "$image" >/dev/null; then
    echo "Release preflight accepted a mismatched tag" >&2
    exit 1
fi
notes=$(bash scripts/release-notes.sh "$version" "$skill" "$image")
chat=${notes%%'## Standard bootstrap'*}
standard=${notes#*'## Standard bootstrap'}
standard=${standard%%'## Developer Mode bootstrap'*}
developer=${notes#*'## Developer Mode bootstrap'}
grep -Fq 'Export Cronicle' <<< "$chat"
grep -Fq 'Conversational tier. State is in this chat' <<< "$chat"
grep -Fq 'Independent Human Work' <<< "$chat"
grep -Fq 'cronicle notes migrate' <<< "$chat"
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
if bash scripts/release-notes.sh "$version" "$skill" latest >/dev/null 2>&1; then exit 1; fi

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

# Guard the copyable release prompts, which are the runtime in a chat host.
grep -Fq 'Autosave on each completed user turn' <<< "$chat"
grep -Fq 'bm_read' <<< "$chat"
grep -Fq 'read before retrying with the same ID' <<< "$chat"
grep -Fq 'approved_edits' <<< "$chat"
for prompt in "$standard" "$developer"; do
    grep -Fq "$skill/skills/cronicle-chat/SKILL.md#writing" <<< "$prompt"
done
grep -Fq 'approved_edits' prompts/basic-memory-recovery.md

# A single copy button must include the protocol below the nested handoff example.
copied=$(sed -n '/^`````text$/,/^`````$/p' <<< "$chat")
grep -Fq 'Autosave on each completed user turn' <<< "$copied"
grep -Fq 'Independent Human Work' <<< "$copied"
