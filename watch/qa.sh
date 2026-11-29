#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
app="$PWD/build/derived/Build/Products/Release-watchsimulator/CronicleWatch.app"
build_app() {
    swiftc Sources/WatchLedger.swift Sources/AmbientBatch.swift Sources/WatchFeedback.swift Tests/LedgerTests.swift -o build/ledger-tests
    build/ledger-tests
    xcodegen generate
    xcodebuild -project CronicleWatch.xcodeproj -scheme CronicleWatch \
        -configuration Release -sdk watchsimulator -destination 'generic/platform=watchOS Simulator' \
        -derivedDataPath build/derived CODE_SIGNING_ALLOWED=NO build -quiet
    test -d "$app"
    ditto -c -k --keepParent "$app" build/cronicle-watch-simulator.zip
}
test_app() {
    local device result_dir
    mkdir -p build/voice-fixtures
    say -o build/voice-fixtures/ambient.aiff "Cronicle, I will gather supplies. I also need to check the calendar."
    rm -f build/voice-fixtures/ambient.m4a
    afconvert -f m4af -d aac -b 32000 build/voice-fixtures/ambient.aiff build/voice-fixtures/ambient.m4a
    xcodegen generate
    npm ci --prefix acceptance --no-audit --no-fund
    result_dir=$(mktemp -d "$PWD/build/watch-test.XXXXXX")
    device=$(xcrun simctl list devices available -j | jq -er '
      [.devices | to_entries | sort_by(.key) | reverse[] | select(.key | contains("watchOS"))
       | .value[] | select(.name | startswith("Apple Watch"))]
      | (map(select(.name | contains("40mm"))) + .)[0].udid')
    xcrun simctl bootstatus "$device" -b
    xcodebuild -project CronicleWatch.xcodeproj -scheme CronicleWatch \
        -sdk watchsimulator -destination "platform=watchOS Simulator,id=$device" \
        -parallel-testing-enabled NO -test-timeouts-enabled YES -maximum-test-execution-time-allowance 60 \
        -resultBundlePath "$result_dir/watch-results.xcresult" \
        -derivedDataPath build/derived CODE_SIGNING_ALLOWED=NO test
    xcrun xcresulttool get test-results tests --path "$result_dir/watch-results.xcresult" > "$result_dir/tests.json"
    node acceptance/verify.mjs "$result_dir/tests.json"
    if ! xcrun simctl list devices booted -j | jq -e --arg id "$device" '.devices[][] | select(.udid == $id and .state == "Booted")' >/dev/null; then
        xcrun simctl boot "$device"
    fi
    for attempt in {1..10}; do
        if xcrun simctl install "$device" "$app"; then break; fi
        if [[ $attempt == 10 ]]; then exit 1; fi
        sleep 3
    done
    xcrun simctl launch "$device" com.mconstant.cronicle.watch
    sleep 3
    xcrun simctl io "$device" screenshot build/cronicle-watch.png
    test -s build/cronicle-watch.png
}

case "${1:-all}" in
    build) build_app ;;
    test) test_app ;;
    all) build_app; test_app ;;
    *) printf 'Usage: %s [build|test]\n' "$0" >&2; exit 2 ;;
esac
