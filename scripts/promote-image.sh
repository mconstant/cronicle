#!/usr/bin/env bash
# Copy a tested loopback index with manifest digests preserved, then verify the remote alias.
set -euo pipefail
digest=${1:?tested index digest required}
repo=${2:?destination repository required}
tag=${3:?destination tag required}
mode=${4:?immutable or moving required}
local_repo=127.0.0.1:5000/cronicle
[[ "$digest" =~ ^sha256:[a-f0-9]{64}$ && "$tag" =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$ ]]
[[ "$mode" == immutable || "$mode" == moving ]]
tls=true
if [[ "$repo" == "$local_repo" ]]; then
  tls=false
else
  [[ -n "${GITHUB_REPOSITORY:-}" && "$repo" == "ghcr.io/${GITHUB_REPOSITORY,,}-cli" ]]
fi
target="docker://$repo:$tag"
read_digest() {
  local hash
  hash=$(skopeo inspect --tls-verify="$tls" --raw "$target" | sha256sum)
  printf 'sha256:%s\n' "${hash%% *}"
}
if [[ "$mode" == immutable ]]; then
  # List success distinguishes a missing tag from an unavailable repository.
  tags=$(skopeo list-tags --tls-verify="$tls" "docker://$repo")
  exists=$(jq -er --arg tag "$tag" '.Tags | if type == "array" then (index($tag) != null | tostring) else error("invalid tag list") end' <<< "$tags")
  if [[ "$exists" == true ]]; then
    if [[ "$(read_digest)" != "$digest" ]]; then
      echo "Immutable tag already names different bytes: $repo:$tag" >&2
      exit 1
    fi
    echo "Verified existing $repo:$tag at $digest"
    exit 0
  fi
fi
skopeo copy --retry-times 2 --all --preserve-digests --src-tls-verify=false --dest-tls-verify="$tls" \
  "docker://$local_repo@$digest" "$target"
[[ "$(read_digest)" == "$digest" ]] || { echo "Digest readback failed for $repo:$tag" >&2; exit 1; }
echo "Verified $repo:$tag at $digest"
