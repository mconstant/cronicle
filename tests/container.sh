#!/usr/bin/env bash
set -euo pipefail

image=${1:-cronicle}
volume=
cleanup() {
    if [[ -n "$volume" ]]; then
        docker volume rm "$volume" >/dev/null
    fi
}
trap cleanup EXIT
volume=$(docker volume create)
run() {
    docker run --rm -v "$volume:/data" "$image" "$@"
}

run task add project:Thanksgiving Get turkey drippings
run task add project:Thanksgiving Make gravy depends:1
run task project:Thanksgiving ready | grep -F 'Get turkey drippings'
run task project:Thanksgiving blocked | grep -F 'Make gravy'

run task 1 start
run timew | grep -F 'Get turkey drippings'
sleep 2
run task 1 stop
run task project:Thanksgiving blocked | grep -F 'Make gravy'
run timew summary :week Thanksgiving | grep -F 'Get turkey drippings'

run task 1 'done'
run task project:Thanksgiving ready | grep -F 'Make gravy'

run timew track 2020-01-02T10:00:00Z to 2020-01-02T10:30:00Z Thanksgiving 'Make gravy'
run timew export :all Thanksgiving |
    python3 -c 'import json, sys; from datetime import datetime; rows = json.load(sys.stdin); assert any("Make gravy" in row["tags"] and (datetime.strptime(row["end"], "%Y%m%dT%H%M%SZ") - datetime.strptime(row["start"], "%Y%m%dT%H%M%SZ")).total_seconds() == 1800 for row in rows)'
run routine '{"action":"define","id":"device-charge","title":"Charge when convenient","cadence":"opportunistic"}' | grep -F '"cadence": "opportunistic"'
run environment '{"id":"baseline","experiment":"workspace","phase":"baseline","metric":"temperature","value":"17.5","unit":"C","source":"thermometer","location":"desk","observed_at":"2026-11-30T09:00:00Z","provenance":"observed"}' | grep -F '"value": "17.5"'
run gem define '{"id":"bread","title":"Make bread"}' | grep -F '"id": "bread"'
run notes check /data | grep -F '"ok": true'
docker run --rm -i -v "$PWD/tests/fixtures:/fixtures:ro" -v "$PWD/tests/acceptance:/acceptance:ro" -v "$PWD/skills:/skills:ro" \
    -e CRONICLE_FIXTURES=/fixtures -e CRONICLE_ACCEPTANCE=/acceptance -e CRONICLE_SKILLS=/skills \
    -e CRONICLE_LEDGER=/usr/local/lib/cronicle/ledger.py "$image" python3 - < tests/ledger.py
docker run --rm -i -e CRONICLE_LEDGER=/usr/local/lib/cronicle/ledger.py "$image" python3 - < tests/gems.py

docker run --rm -v "$PWD/tests/ambient_persistence.py:/usr/local/lib/cronicle/tests/ambient_persistence.py:ro" \
    "$image" python3 /usr/local/lib/cronicle/tests/ambient_persistence.py

previous=ghcr.io/mconstant/cronicle-cli@sha256:5243d6095a4b1f0a987f74fca117f1dbff85a438719ce057ee72b3cc57333331
migration_volume=$(docker volume create)
trap 'docker volume rm "$migration_volume" >/dev/null; cleanup' EXIT
docker run --rm -v "$migration_volume:/data" "$previous" task add 'Original task'
docker run --rm -v "$migration_volume:/data" "$previous" timew track 2020-01-03T10:00:00Z to 2020-01-03T10:30:00Z Legacy
docker run --rm -v "$migration_volume:/data" "$previous" observe '{"title":"Upgrade observation","category":"test","source":"user"}'
docker run --rm -v "$migration_volume:/data" "$previous" readiness '{"action":"plan","id":"legacy","intention":"Original readiness plan","conditions":[]}'
docker run --rm -v "$migration_volume:/data" "$image" report all | grep -F 'Original task'
docker run --rm -v "$migration_volume:/data" "$image" report time | grep -F 'Legacy'
docker run --rm -v "$migration_volume:/data" "$image" report unresolved | grep -F 'Upgrade observation'
docker run --rm -v "$migration_volume:/data" "$image" report readiness | grep -F 'Original readiness plan'
docker run --rm -v "$migration_volume:/data" "$image" readiness '{"action":"plan","id":"upgrade","intention":"Existing routines","conditions":[]}' | grep -F '"phase": "ready"'
docker run --rm -v "$migration_volume:/data" "$image" stock '{"action":"observe","id":"upgrade","event_id":"initial","resource_type":"digital","unit":"credits","quantity":1}' | grep -F '"quantity": "1"'
docker run --rm -v "$migration_volume:/data" "$previous" report unresolved | grep -F 'Upgrade observation'
docker run --rm -v "$migration_volume:/data" "$image" report readiness | grep -F 'Existing routines'
docker run --rm -v "$migration_volume:/data" "$image" report stock | grep -F '"quantity": "1"'
docker run --rm -v "$migration_volume:/data" "$previous" task export | grep -F 'Original task'
docker run --rm -v "$migration_volume:/data" "$previous" timew export :all | grep -F 'Legacy'
echo 'Cronicle container tests passed'
