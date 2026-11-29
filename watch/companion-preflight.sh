#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
check=$(mktemp -d "$PWD/build/companion.XXXXXX")
xcodegen generate --spec companion.yml
xcodebuild -project CronicleWatch.xcodeproj -scheme CronicleDistribution -configuration Release \
    -destination 'generic/platform=iOS' -archivePath "$check/Cronicle.xcarchive" \
    CODE_SIGNING_ALLOWED=NO archive -quiet
app="$check/Cronicle.xcarchive/Products/Applications/CronicleDistribution.app"
watch="$app/Watch/CronicleWatch.app"
[[ -x "$app/CronicleDistribution" && -x "$watch/CronicleWatch" ]]
python3 - "$app/Info.plist" "$watch/Info.plist" <<'PY'
import plistlib
import sys

with open(sys.argv[1], "rb") as file:
    phone = plistlib.load(file)
with open(sys.argv[2], "rb") as file:
    watch = plistlib.load(file)
assert phone["CFBundleIdentifier"] == "com.mconstant.cronicle.watch"
assert watch["CFBundleIdentifier"] == "com.mconstant.cronicle.watch.watchkitapp"
assert watch["WKCompanionAppBundleIdentifier"] == phone["CFBundleIdentifier"]
assert watch.get("WKWatchOnly") is not True
assert watch.get("WKRunsIndependentlyOfCompanionApp") is True
print("Companion archive preserves the Watch beta's bundle IDs and embeds a runnable iPhone app.")
PY
