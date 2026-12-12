#!/usr/bin/env bash
# Build the same staged sources and schemes that the protected signing job receives.
set -euo pipefail
staged=$1
product=$2
version=${3#v}
build=$4
case "$product" in
    iphone) scheme=CroniclePhone; spec=phone.yml; bundle=com.mconstant.cronicle.ios ;;
    watch) scheme=CronicleDistribution; spec=distribution.yml; bundle=com.mconstant.cronicle.watch ;;
    *) exit 2 ;;
esac
cd "$staged"
xcodegen generate --spec "$spec"
xcodebuild -project CronicleWatch.xcodeproj -scheme "$scheme" -configuration Release \
    -destination 'generic/platform=iOS' -archivePath "$PWD/$product.xcarchive" \
    CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO MARKETING_VERSION="$version" CURRENT_PROJECT_VERSION="$build" archive
app="$PWD/$product.xcarchive/Products/Applications/$scheme.app"
for plist in "$app/Info.plist"; do
    /usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' "$plist" | grep -Fx "$bundle"
    /usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' "$plist" | grep -Fx "$version"
    /usr/libexec/PlistBuddy -c 'Print CFBundleVersion' "$plist" | grep -Fx "$build"
done
if [[ "$product" == watch ]]; then
    /usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' "$app/Watch/CronicleWatch.app/Info.plist" | grep -Fx "$bundle.watchkitapp"
fi
