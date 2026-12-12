#!/usr/bin/env bash
# Exit 0 when clean, 23 on findings, 2 when the check could not complete.
set -u
umask 077
repo=${1:-.}
revision=${2:-HEAD}
blocked() { echo "Secret scan execution error: $1" >&2; exit 2; }
[[ "$(git -C "$repo" rev-parse --is-shallow-repository 2>/dev/null)" == false ]] ||
  blocked 'a full Git checkout is required'
commit=$(git -C "$repo" rev-parse --verify --end-of-options "$revision^{commit}" 2>/dev/null) ||
  blocked 'revision unavailable'
[[ "$(gitleaks version 2>/dev/null)" == 8.30.1 ]] || blocked 'Gitleaks 8.30.1 is required'
scratch=$(mktemp -d) || blocked 'temporary storage unavailable'
trap 'rm -r -- "$scratch"' EXIT
printf '[extend]\nuseDefault = true\n' > "$scratch/defaults.toml" || blocked 'cannot stage default rules'
touch "$scratch/ignore" || blocked 'cannot stage empty ignore file'
gitleaks git --config "$scratch/defaults.toml" --gitleaks-ignore-path "$scratch/ignore" \
  --ignore-gitleaks-allow --no-banner --no-color --redact=100 --exit-code 23 \
  --timeout 240 --log-opts="--full-history -m $commit" "$repo" > "$scratch/log" 2>&1
case $? in
  0)  echo "Secret scan passed at $commit" ;;
  23) echo "Secret scan finding at $commit. Inspect the redacted results privately." >&2; exit 23 ;;
  *)  blocked 'scanner did not complete' ;;
esac
