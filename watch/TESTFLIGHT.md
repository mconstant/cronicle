# Internal TestFlight releases

The TestFlight workflow uploads signed Watch and standalone iPhone builds
to internal tester groups. A successful stable release can trigger a Watch
upload. Use the manual iPhone path below for the standalone app. GitHub
simulator releases work independently of Apple credentials.

## One-time Apple setup

1. Activate your Apple Developer Program membership and accept current
   agreements. Register the explicit bundle ID `com.mconstant.cronicle.watch`
   and create its watchOS app record in App Store Connect.
2. Create an Apple Distribution certificate, export it with its private key
   as a password-protected `.p12`, and create an App Store Connect
   distribution provisioning profile for that bundle and certificate.
   Register the embedded Watch app as `com.mconstant.cronicle.watch.watchkitapp`
   and create a second App Store Connect profile with the same certificate.
3. In App Store Connect, create an API key for uploading builds. Apple
   allows the Developer role to upload. Use a key scoped to the necessary
   role and retain your own secure copy of the private file.
4. Create an internal TestFlight group, add yourself, and turn on automatic
   distribution for builds for that group.

## GitHub Actions setup

Create a repository environment named `testflight` in **Settings →
Environments**. Add these values in that environment.

| Environment secret | Value |
| --- | --- |
| `APPLE_DISTRIBUTION_P12_BASE64` | Base64 of the exported certificate and private key |
| `APPLE_DISTRIBUTION_P12_PASSWORD` | Password on that export |
| `APPLE_PROVISIONING_PROFILE_BASE64` | Base64 of the wrapper App Store Connect `.mobileprovision` |
| `APPLE_WATCH_PROVISIONING_PROFILE_BASE64` | Base64 of the embedded Watch app App Store Connect `.mobileprovision` |
| `ASC_PRIVATE_KEY` | Complete App Store Connect `.p8` file, including the header and footer |

| Environment variable | Value |
| --- | --- |
| `APPLE_TEAM_ID` | Developer Team ID |
| `ASC_KEY_ID` | App Store Connect API Key ID |
| `ASC_ISSUER_ID` | App Store Connect API Issuer ID |

To encode a binary file on Linux or macOS, run
`base64 < signing.p12 | tr -d '\n'` locally. Base64 is an encoding.
Keep the results in GitHub secrets and the original files in secure
storage. The workflow uses a temporary keychain on a hosted macOS runner.

After setting up the environment, add the **repository Actions variable**
`CRONICLE_TESTFLIGHT_ENABLED` with the value `true`. Leave it unset to
skip uploads. For the first run, either publish the next stable tag or run
the **TestFlight** workflow manually with a compatible published tag.
The workflow verifies that the tag points to a released commit on main.

After Apple processes the build, open TestFlight on the paired iPhone and
install the available Watch beta. A successful GitHub upload only confirms
delivery to Apple. Processing and tester availability are separate.

If the upload result is ambiguous, check App Store Connect for the build
before retrying. The workflow uses a build number derived from the GitHub
workflow run and attempt.

## Internal Watch candidates

After the candidate is reviewed, tested in CI, and merged to the default
branch, tag that reviewed commit as `watch-beta-vX.Y.Z`. Then dispatch
**TestFlight** from the default branch with that tag and **watch** selected.
The workflow resolves the tagged commit, checks that it is on the default
branch history, tests the exact source on a Watch simulator, and uploads
using Apple version `X.Y.Z`. The build is for internal testing. This tag
does not trigger container or GitHub Release publication.

For Ambient Assistant, use the [Watch setup](README.md#ambient-voice) and
the [physical acceptance plan](../docs/superpowers/plans/watch-ambient-assistant.md)
to verify capture and review before a stable release.

## Standalone iPhone beta

Register the explicit ID `com.mconstant.cronicle.ios` and create the iOS app
record in App Store Connect. Create an App Store Connect provisioning profile
for this ID using the existing Apple Distribution certificate. Set the
`APPLE_IPHONE_PROVISIONING_PROFILE_BASE64` secret in the same environment.
Create an internal tester group for the iPhone app and enable automatic
distribution if desired.

### Verify the iPhone candidate

Open **Today → Ambient Listening** with no gateway configured. The microphone
stays off until you tap **Start recording**. A session runs for up to five
minutes and stops when Cronicle goes into the background. Set your private
HTTPS processing gateway and access token in Ambient Listening before sending
a recording. **Send for review** requests suggestions. Choose the changes you
want, then tap **Apply selected changes** to save them to the iPhone’s local
task list.

From the candidate checkout on a Mac with Xcode 26.5, an iPhone simulator
runtime, XcodeGen, and `jq`, run the simulator suite and build the device target
in Release configuration with signing disabled. If needed, set `DEVELOPER_DIR`
to the installed Xcode app’s `Contents/Developer` for this shell.

```bash
bash watch/phone-qa.sh
(
  cd watch
  xcodegen generate --spec phone.yml
  xcodebuild -project CronicleWatch.xcodeproj -scheme CroniclePhone \
    -configuration Release -destination 'generic/platform=iOS' \
    -derivedDataPath "$PWD/build/phone-release" CODE_SIGNING_ALLOWED=NO build
  /usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' \
    build/phone-release/Build/Products/Release-iphoneos/CroniclePhone.app/Info.plist
)
```

Expect `com.mconstant.cronicle.ios` from the unsigned build. The simulator
suite writes `watch/build/phone-test.*/phone-results.xcresult` and uses
synthetic audio bytes and mocked proposals to verify direct access, discard,
and explicit approval. Physical acceptance requires the installed TestFlight
build and checks microphone permission, visible start and stop, and
backgrounding. On a separately authorized private gateway, verify a recording
flows from the iPhone through the Mac mini and Hermes/Ollama back to iPhone
review, with local task changes only after approval.

### Dispatch and identify the build

For a standalone internal build, push the candidate to a branch named
`beta/iphone-*`. Dispatch **TestFlight** on that branch with **product**
set to **iphone-beta**. Enter the Apple marketing version (`vX.Y.Z`) in
the **tag** field. This mode archives the exact dispatch SHA and takes the
version directly from that field. Example:

```bash
gh workflow run testflight.yml --ref beta/iphone-internal-20261211 \
  -f product=iphone-beta -f tag=v1.13.0 -f run_simulator_tests=true
```

Simulator tests default to enabled. For a personal beta, explicitly pass
`-f run_simulator_tests=false` to bypass that step. The signed Release
archive, bundle and build identity checks, and App Store Connect upload
validation run in both cases. The build number is
`<TestFlight workflow run number>.<run attempt>`. After delivery, the
status job checks the exact build, internal-only audience and assigned
internal tester group in App Store Connect. If that check fails after
upload, dispatch the same version with `-f verify_build=<build-number>`
to query its current TestFlight state without creating another archive.

### Prior iPhone release evidence

- GitHub release `v1.12.0` points to `8c1e818`, which includes iPhone Ambient
  support from `38bd46a`. The manual iPhone upload attempt passed both Ambient
  tests, then failed iPhone simulator QA when the task-timer relaunch test
  timed out terminating the app. The archive/upload step was skipped. [GitHub release](https://github.com/mconstant/cronicle/releases/tag/v1.12.0) · [iPhone TestFlight attempt](https://github.com/mconstant/cronicle/actions/runs/47183743014/attempts/1)
- The latest successful iPhone upload found in GitHub Actions was `1.7.0`
  build `65.1`, from tag `v1.7.0` at `52b878d`, before iPhone Ambient support.
  Apple processing, tester availability, and the build installed on the
  iPhone require separate confirmation. [Successful iPhone upload](https://github.com/mconstant/cronicle/actions/runs/46325130752/job/141542074431)
