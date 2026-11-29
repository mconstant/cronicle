#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
scratch=$(mktemp -d)
trap 'rm -f "$scratch"/clip.aiff "$scratch"/clip.m4a "$scratch"/transcribe; rmdir "$scratch"' EXIT
say -v Samantha -o "$scratch/clip.aiff" "Cronicle, check the calendar."
afconvert -f m4af -d aac -b 32000 "$scratch/clip.aiff" "$scratch/clip.m4a"
xcrun swiftc -target "$(uname -m)-apple-macosx26.0" \
    Phone/LocalClipTranscription.swift Tests/ClipTranscriptionSmoke.swift -o "$scratch/transcribe"
"$scratch/transcribe" "$scratch/clip.m4a"
