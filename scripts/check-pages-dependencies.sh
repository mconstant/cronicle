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
  def count: type == "number" and . >= 0 and . <= 2147483647 and . == floor;
  def strings: type == "array" and all(.[]; type == "string");
  ["info","low","moderate","high","critical"] as $levels
  | select(type == "object" and .auditReportVersion == 2 and .error == null)
  | .metadata.vulnerabilities as $counts
  | .metadata.dependencies as $deps
  | .vulnerabilities as $findings
  | select(($counts | type) == "object" and ($deps | type) == "object" and ($findings | type) == "object")
  | select(all(($levels + ["total"])[]; . as $k | $counts[$k] | count))
  | select(all(["prod","dev","optional","peer","peerOptional","total"][]; . as $k | $deps[$k] | count))
  | select(all($findings | to_entries[];
      . as $entry | .value |
      type == "object" and .name == $entry.key and (.name | length > 0)
      and (.severity as $level | $levels | index($level) != null)
      and (.isDirect | type == "boolean") and (.range | type == "string")
      and (.via | type == "array" and length > 0) and (.effects | strings) and (.nodes | strings)
      and (.fixAvailable | type == "boolean" or type == "object")))
  | select(all($levels[]; . as $level | $counts[$level] == ([$findings[] | select(.severity == $level)] | length)))
  | select($counts.total == ($findings | length))
  | [$counts.high, $counts.critical, $counts.total]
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
