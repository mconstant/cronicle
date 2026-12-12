#!/usr/bin/env bash
# Exit 0 below the threshold, 23 on findings, 2 when the audit cannot complete.
set -u
umask 077
blocked() { echo "Dependency audit execution error: $1" >&2; exit 2; }
cd "$(dirname "$0")/../site" || blocked 'Pages package directory unavailable'
[[ -f package-lock.json ]] || blocked 'Pages lockfile missing'
scratch=$(mktemp -d) || blocked 'temporary storage unavailable'
trap 'rm -r -- "$scratch"' EXIT
npm audit --registry=https://registry.npmjs.org --package-lock-only --ignore-scripts \
  --audit-level=high --json > "$scratch/audit.json" 2>"$scratch/log"
status=$?
if ! counts=$(jq -er '
  select(.auditReportVersion == 2 and .error == null)
  | .metadata.vulnerabilities
  | [.high, .critical, .total]
  | select(all(.[]; type == "number" and . >= 0))
  | @tsv' "$scratch/audit.json"); then
  blocked 'registry response unavailable or invalid'
fi
read -r high critical total <<< "$counts"
printf 'Pages dependency audit: %s high, %s critical, %s total.\n' "$high" "$critical" "$total"
if (( status == 1 && (high > 0 || critical > 0) )); then
  echo 'Dependency finding exceeds the release threshold.' >&2
  exit 23
fi
(( status == 0 && high == 0 && critical == 0 )) || blocked 'npm audit status disagrees with its report'
