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

# Exercise the material actually copied from a release as well as the installed skills.
for prompt in "$chat" "$standard" "$developer" "$(cat prompts/hermes-cronicle-activation.md)" "$(cat skills/cronicle/SKILL.md)"; do
    grep -Fq 'End our voice session?' <<< "$prompt"
done
for prompt in "$chat" "$(cat skills/cronicle/SKILL.md)" "$(cat prompts/hermes-cronicle-activation.md)"; do
    for wording in 'repeated transcript callbacks' 'next clear yes addressed to Cronicle' 'permission withdrawal' 'every changed field'; do
        grep -Fq "$wording" <<< "$(tr '\n' ' ' <<< "$prompt")"
    done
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
copied=$(sed -n '/^`````text$/,/^`````$/p' <<< "$notes")
grep -Fq 'Autosave on each completed user turn' <<< "$copied"
grep -Fq 'Independent Human Work' <<< "$copied"

# Check the shipped blocks, including executable entry points that load the
# full protocol by URL. These are prompt packaging tests, not host trials.
for prompt in "$chat" "$standard" "$developer" "$(cat skills/cronicle/SKILL.md)" "$(cat prompts/hermes-cronicle-activation.md)"; do
    flattened=$(tr '\n' ' ' <<< "$prompt")
    for wording in 'AUTO is the default in active authorized sessions, including Ambient Mode' REVIEW PAUSED approved_edits; do
        grep -Fq "$wording" <<< "$flattened"
    done
    if grep -Eiq 'untouched throughout capture|quiet review batch|Ambient.*only at exit' <<< "$flattened"; then
        echo 'Found an obsolete exit-only capture rule in a runtime prompt' >&2
        exit 1
    fi
done
for wording in 'base_revision' 'explicit_recovery' 'approval' 'every changed field' 'journal and verify the matching closure'; do
    grep -Fq "$wording" <<< "$(tr '\n' ' ' <<< "$chat")"
done
for wording in 'explicit_recovery' 'entire required destination set exactly' 'Never fabricate approved_edits' 'every changed field' 'verify the closure'; do
    grep -Fq "$wording" <<< "$(tr '\n' ' ' < prompts/basic-memory-recovery.md)"
done

recovery=$(tr '\n' ' ' < prompts/basic-memory-recovery.md)
for wording in 'all open operations by (path, record_id)' 'leave both pending for session review even if before or after text matches' 'Skip every destination write and closure for both operations' 'revision_checksum as expected_checksum'; do
    grep -Fq "$wording" <<< "$recovery"
done
grep -Fq 'revision_checksum' <<< "$chat"
for prompt in "$standard" "$developer" "$(cat prompts/hermes-cronicle-activation.md)" "$(cat skills/cronicle/SKILL.md)"; do
    grep -Fq 'docker exec cronicle cronicle capture status' <<< "$(tr '\n' ' ' <<< "$prompt")"
done

for prompt in "$chat" "$standard" "$developer" "$(cat skills/cronicle/SKILL.md)" "$(cat prompts/hermes-cronicle-activation.md)"; do
    grep -Fq 'PAUSED' <<< "$prompt"
    grep -Fiq 'withdrawal' <<< "$prompt"
    grep -Fiq 'installed-worker' <<< "$prompt"
    grep -Fq 'outstanding runs' <<< "$(tr '\n' ' ' <<< "$prompt")"
done
for wording in bm_agent_list bm_agent_runs bm_agent_get 'before disabling or upgrading' 'without publishing approved_edits' 'every run active or queued at withdrawal'; do
    grep -Fq "$wording" <<< "$(tr '\n' ' ' <<< "$chat")"
done
for wording in 'recovery_control:' 'recovery_revoked:' 'Immediately before each destination write' 'Immediately before each closure attempt' 'matching withdrawal'; do
    grep -Fq "$wording" <<< "$recovery"
done
grep -Fq 'scope_id' <<< "$chat"
grep -Fq 'recovery_generation' <<< "$chat"
grep -Fq 'in ChatGPT Voice and Claude awaits separate live trials' <<< "$(tr '\n' ' ' <<< "$notes")"
PYTHONDONTWRITEBYTECODE=1 python3 tests/recovery_control.py

# Exercise the hydration instructions as rendered in all three release prompts.
for prompt in "$chat" "$standard" "$developer"; do
    for term in 'check_connection' 'synthetic only' 'device verification' 'get_nutrition_status' 'revise_entry'; do
        grep -Fq "$term" <<< "$prompt"
    done
done

# The release blocks and the text actually pasted into Hermes must route completed
# intake to the private diary without requiring a second imperative.
hermes=$(awk '/^```text$/ {copy=1; next} copy && /^```$/ {exit} copy' prompts/hermes-cronicle-activation.md)
for prompt in "$chat" "$standard" "$developer" "$hermes" "$(cat skills/cronicle/SKILL.md)"; do
    flat=$(tr '\n' ' ' <<< "$prompt")
    for term in 'without waiting for “log it.”' log_meal log_beverage log_water REVIEW PAUSED; do
        grep -Fq "$term" <<< "$flat"
    done
    if grep -Fq 'plain water that the owner asks to record' <<< "$flat"; then
        exit 1
    fi
done

# Inspect the actual release text and both installed skills.
for prompt in "$chat" "$(cat skills/cronicle/SKILL.md)" "$(cat skills/cronicle-chat/SKILL.md)"; do
    for term in 'capture checkpoints' 'search_supplements' 'log_supplement' 'revise_supplement' 'undo_supplement' 'get_nutrition_targets' 'get_nutrition_trends' 'apply_nutrition_adjustment' 'rollback_nutrition_adjustment' 'cronicle report gems'; do
        grep -Fq "$term" <<< "$prompt"
    done
done
