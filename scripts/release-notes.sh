#!/usr/bin/env bash
set -euo pipefail

version=$1
source_url=$2
image=$3
if [[ ! $version =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ||
      ! $image =~ @sha256:[0-9a-f]{64}$ ]]; then
    echo 'Expected a vMAJOR.MINOR.PATCH tag and an image digest.' >&2
    exit 1
fi

# The tag workflow calls this before building or logging in to the registry.
source_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
actual=$(python3 "$source_dir/ledger.py" --version)
if [[ "$version" != "$actual" ]]; then
    printf 'Requested release %s but the checkout reports %s.\n' "$version" "$actual" >&2
    exit 1
fi

cat <<NOTES
## Diary integrity, continuity and optional practices

The [diary update]($source_url/docs/integrations/chatgpt-nutrition.md) keeps plans separate from confirmed intake and adds supplement receipts. The updated diary and connector require a separate rollout. No automatic repair, goal change or Apple distribution is included.

The CLI adds [optional Gems]($source_url/docs/gems.md) and [conversation checkpoints]($source_url/docs/ambient-persistence.md). Host support for voice events and persistence varies.

## Adaptive nutrition

Read [daily targets and weekly evidence]($source_url/docs/integrations/adaptive-nutrition.md) after upgrading the private connector and diary. Recommendations preserve current goals. Applying a change requires separate permission. This release skips Apple CI and distribution.

## Caffeine accounting

The private connector can return [caffeine references and evidence limits]($source_url/docs/integrations/chatgpt-nutrition.md#caffeine-on-the-first-pass) for specific drinks, chocolates and tea mints. Daily coverage separates potential sources from unrelated missing fields. The chat skills distinguish confirmed, other sourced, estimated and unresolved amounts. The synthetic connector test checks 12 products across multiple diary pages. Upgrade the private services separately. This CLI and chat release does not modify existing diary rows or ship an Apple build.

## Log water from ChatGPT

Check the account and chat surface first. The owner verified the synthetic Sites check in web text. The hosted queue delivered one synthetic request to a Vultr fixture diary, and lost-ack replay passed locally. Live deployment requires separate approval. The v1.15.0 remote MCP adapter supports water-only writes after separate setup and consent. A matching diary receipt verifies the diary. Check the OpenNutrition daily total on the iPhone for Apple Health evidence. [Setup and activation prompt]($source_url/docs/integrations/chatgpt-water.md)

## Conversational nutrition

With private diary AUTO capture authorized, describing what you ate or how much water you drank starts the OpenNutrition write in the same turn. Cronicle checks each component for label, recipe and catalogue nutrients before logging. It preserves supported vitamins, minerals and other nutrients on the first save and reports unresolved fields. For older connector entries, add newly evidenced fields in place or review a dry run for one local date. [Repair an entry or day]($source_url/docs/integrations/private-nutrition-repair.md). The private Site requires separate nutrition grants. The updated iPhone bridge can refresh affected historical dates on its next authorized sync. The [nutrition runbook]($source_url/docs/integrations/chatgpt-nutrition.md) covers scopes, synthetic checks and private draft reconciliation.

## Automatic Basic Memory saves

The executable capture adapter persists supported changes in an active
authorized session. The chat prompt directs a connected assistant to save
clear operational updates in the same turn, including Ambient Mode. REVIEW stages proposals for approval.
PAUSED stops capture. Same-ID retries check the stored record first.
For interrupted multi-note updates, a scheduled Basic Memory agent can
finish only eligible exact note edits explicitly approved for recovery.
The updated worker checks PAUSED and scoped withdrawals. Older installed
workers may still process outstanding approvals. Verify the installed
template and outstanding runs before relying on cloud withdrawal.
Ledger and AUTO operations remain for an authorized session.
[Set up automatic recovery]($source_url/docs/integrations/basic-memory.md#automatic-saves-and-recovery) · [Recovery agent template]($source_url/prompts/basic-memory-recovery.md)

## Keep readiness between sessions

Use opportunistic routines for things you can do when the moment is right,
recurring routines for checks such as a workday startup, or an event-driven
routine with a calendar fallback for a periodic review. Record confirmed
completion with a stable occurrence ID. Routines do not create tasks or
schedule notifications.

Record baseline and follow-up room measurements with their source,
location, units and settings. Differences stay visible. Routine records
and measurements move with your existing handoff.
[Continuous readiness guide]($source_url/docs/readiness.md)

The [Health evidence guide]($source_url/docs/health-evidence.md) explains
the optional host connector and how to test sleep and health reporting with
synthetic data. Native HealthKit ingestion is not included.

## Durable state by default

The executable uses AUTO for clear authorized updates and REVIEW for explicitly
approved proposals. A verified write to the chosen destination keeps a
best-effort digital twin of your world (things, places, values), your will
(campaigns with their why and themes, telos, commitments) and your history
(time and a calendar chronicle of what you did). Equipment has one record
and one place, so bags and pockets nest without duplicates. Withdrawn
commitments stay closed, and unknown time stays unknown. \`cronicle notes
check\` and \`cronicle notes migrate\` verify and safely migrate existing notes.
[Notes format]($source_url/docs/notes-format.md)

## Campaign notes in a tool-enabled chat

Connect Basic Memory in the session you intend to use. Verify the project,
save a test record and read it from a new session. The connector's synthetic
multi-note trial checked storage and readback. End-to-end AUTO persistence
in ChatGPT Voice and Claude awaits separate live trials. If a voice session
cannot call the note tools, use a supported text chat or export the current
chat. [Host evidence]($source_url/docs/capabilities.md) ·
[Set up durable notes]($source_url/docs/integrations/basic-memory.md)

## Runs natively on Apple Silicon

The container image is published for linux/amd64 and linux/arm64, so
Cronicle runs natively on Apple Silicon Macs, including Hermes hosts.
If you started an earlier image with --platform linux/amd64, back up the
volume, then recreate the container from this image without that flag.

## Commitments that survive the night

Commitments now keep their counterparty, scope, pay, estimate, date and
restrictions, and every daily report lists each open one. Handoff format
v1 carries structured state between hosts. Executable import is idempotent
and reports conflicts instead of overwriting. Chat
sessions now warn that their state lives only in that chat.

[Execution contract and handoff format]($source_url/docs/execution-contract.md) · [Platform capabilities]($source_url/docs/capabilities.md) · [Prior-art review]($source_url/docs/product-research/lifetime-memory-prior-art.md)

The capture adapter adds operation tables and revision tracking to the existing
SQLite database on first use. Back up the cronicle-data volume before upgrading.
Taskwarrior and Timewarrior keep their data and formats.

## Activate in Hermes Agent

Hermes keeps Cronicle's ledger between sessions on your own machine. See
the [Hermes guide]($source_url/docs/integrations/hermes-agent.md) and paste the
[activation prompt]($source_url/prompts/hermes-cronicle-activation.md).

## Start in chat

Paste this block into your AI chat or voice-capable agent. It is self-contained.

\`\`\`\`\`text
Use Cronicle $version.
NOTES
awk 'BEGIN { markers = 0 } /^---$/ && markers < 2 { markers++; next } markers == 2 { print }' skills/cronicle-chat/SKILL.md
cat <<NOTES
\`\`\`\`\`
NOTES

docker_prompt() {
    local variant=$1
    printf '\n## %s\n\n' "$variant"
    cat <<NOTES
\`\`\`text
Use Cronicle $version to manage my tasks and track time.
Load the skill from $source_url/skills/cronicle/SKILL.md.
Use the Docker image $image.
AUTO is the default in active authorized sessions, including Ambient Mode.
REVIEW stages proposals. PAUSED stops capture. Restore the stored preference,
verify active scope, and invoke the skill's executable capture adapter for
each clear completed work ledger turn. Use stable IDs and revisions. On failed grants
or writes report the affected destination. Keep Developer Mode separate.
With Basic Memory connected, journal ledger plus support notes, verify every
changed field at each destination, and read the journal closure back.
Never fabricate approved_edits. AUTO cannot authorize cloud recovery.
Persist and verify cloud PAUSED and scoped withdrawals in the authorized
operations journal independently of the local grant. Apply the installed-worker
check before enabling recovery, recording approved_edits or confirming
enforcement. Verify the template and outstanding runs. A legacy worker can
still act after a journal pause.
For the full write protocol load $source_url/skills/cronicle-chat/SKILL.md#writing.

At startup discover the actual OpenNutrition tools, session diary scope and capture preference.
In authorized AUTO, a clear completed report of what I ate or how much water I drank
triggers the actual write in the same turn without waiting for “log it.” Group the meal
in one log_meal, use log_beverage for a standalone nutrition drink or log_water under
water-only access. Count each drink once. Verify quietly in Ambient or Silent mode.
REVIEW holds proposals for approval. PAUSED neither stages nor writes. On uncertain
delivery check the original receipt and reconcile the day before any authorized retry
with the same UUID and payload. Surface a missing tool, grant or receipt.
The Sites tool check_connection is synthetic only. Keep drinks out of shared
notes. A diary receipt confirms a diary write. Apple Health needs device verification.
For meals, beverages, photographs or a full day, load the conversational nutrition
section of the skill. Ask up to three portion questions and retain facts, assumptions
and evidence. Use get_nutrition_status for receipts and revise_entry for corrections.
Before logging each component, check its label or recipe and use search_foods and
preview_nutrition_enrichment for exact matches when available. Include every supported
registry field, numeric snapshot.nutrients.caffeine in mg when evidenced, field_evidence
and consumption_time when known. Leave unsupported values unresolved. For later repairs,
use enrich_nutrition_entry on the existing component at its revision and read it back.
Keep previously supplied values. Offer a date-scoped dry run for several entries.
Save nutrition drafts only to a separately authorized private Basic Memory project.

Check Docker access from your shell with docker version --format '{{.Server.Version}}'.
If Cronicle is already running, check its image and ask before replacing it.
Back up and preserve the existing cronicle-data volume before switching versions.
Ask before starting a new installation:

docker run --rm -it --name cronicle -v cronicle-data:/data $image

Verify Docker setup and persistence before reporting success. Run
docker exec cronicle cronicle status to report the active execution tier,
version, storage, and feature flags. On every activation of a supporting
container, run docker exec cronicle cronicle capture status to reconcile
pending work and surface any failures. Name host capabilities only when
verified. For daily reports use cronicle report daily in the container.
If Docker is
unavailable, offer the Start in chat prompt or give me the command for a
persistent Docker host. Show native reports in chat and summarize them in
voice. Follow the loaded skill's voice-session confirmation rule. For a
direct request to end the session, ask “End our voice session?” Background
farewells get silence. Read the matching ID and changed fields back from the
destination before confirming a save. Verify reminders with the provider.
If I haven't given you a task, offer a ready action or ask what I want to
accomplish today. Tell me directly in the opening message: "Assistant Mode and
Ambient Mode are for real-time voice chats." In text chat, offer task work
or catch-up. In real-time voice, also offer both modes and Silent Assistant.
For preparation, I can say "Enter Mise en Place Mode" and name the activity.
Show me the remaining requirements and get quiet when I begin.
Use routines for repeatable readiness. Record explicit completion and
keep reminders off unless I request them.
NOTES
    if [[ $variant == 'Developer Mode bootstrap' ]]; then
        cat <<NOTES

Enable Developer Mode alongside normal operation. Quietly persist bugs,
limitations, feature requests, workflow friction, product feedback, and
improvement suggestions. Distinguish my explicit feedback from your
recommendations. Verify persistence before confirming. On request, generate
a self-contained Markdown engineering handoff with priorities, supporting
observations, recommendations, and acceptance criteria. Include model
variant, Intelligence, and Speed. For product research use the journal at
$source_url/docs/product-research/README.md. Draft sanitized Markdown,
trace discoveries to dated sources, and separate evidence from hypotheses.
Require explicit repository access and publication authorization for any
public entry. Without access, return complete Markdown and its intended
path. For a requested
release handoff, include implementation, test, build, publication, and
verification steps for the requested version. Generating a handoff itself
does not edit source code or publish a release.
NOTES
    fi
    printf '\x60\x60\x60\n'
}

docker_prompt 'Standard bootstrap'
docker_prompt 'Developer Mode bootstrap'
