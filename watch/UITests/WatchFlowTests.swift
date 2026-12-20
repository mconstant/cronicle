import XCTest

final class WatchFlowTests: XCTestCase {
    func testAmbientSpokenClipAppliesOnlyApprovedTask() throws {
        let app = try sendAmbientClip(directTask: false)
        let gather = app.descendants(matching: .any)["open-task-Gather supplies"].firstMatch
        let proposal = app.staticTexts["ambient-proposal"]
        XCTAssertTrue(proposal.waitForExistence(timeout: 8))
        XCTAssertEqual(proposal.label, "Gather supplies")
        app.buttons["ambient-approve"].tap()
        XCTAssertEqual(proposal.label, "Check calendar")
        let done = app.buttons["Done"]
        if !done.isHittable { app.swipeUp() }
        done.tap()

        app.terminate()
        app.launch()
        for _ in 0..<3 where !gather.isHittable { app.swipeUp() }
        XCTAssertTrue(gather.waitForExistence(timeout: 8))
        XCTAssertFalse(app.descendants(matching: .any)["open-task-Check calendar"].firstMatch.exists)
    }

    func testDirectTaskSavesAfterSendAndSurvivesRelaunch() throws {
        let app = try sendAmbientClip(directTask: true)
        XCTAssertTrue(app.staticTexts["Saved · Gather supplies"].waitForExistence(timeout: 8))
        app.buttons["Done"].tap()
        app.terminate()
        app.launch()
        let gather = app.descendants(matching: .any)["open-task-Gather supplies"].firstMatch
        for _ in 0..<3 where !gather.isHittable { app.swipeUp() }
        XCTAssertTrue(gather.waitForExistence(timeout: 8))
    }

    private func sendAmbientClip(directTask: Bool) throws -> XCUIApplication {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        let file = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "ambient", withExtension: "m4a"))
        app.launchEnvironment["CRONICLE_TEST_AUDIO"] = try Data(contentsOf: file).base64EncodedString()
        if directTask { app.launchEnvironment["CRONICLE_TEST_DIRECT_TASK"] = "1" }
        continueAfterFailure = false
        app.launch()
        let voice = app.buttons["ambient-mode"]
        let mode = app.buttons["voice-mode-selector"]
        XCTAssertTrue(voice.waitForExistence(timeout: 10))
        voice.tap()
        if !mode.waitForExistence(timeout: 6), voice.isHittable { voice.tap() }
        XCTAssertTrue(mode.waitForExistence(timeout: 6), app.debugDescription)
        mode.tap()
        let toggle = app.buttons["ambient-start"]
        XCTAssertTrue(toggle.isHittable, app.debugDescription)
        toggle.tap()
        XCTAssertTrue(app.staticTexts["Ambient · listening"].waitForExistence(timeout: 5))
        toggle.tap()
        XCTAssertTrue(app.staticTexts["Clip ready · mic off"].waitForExistence(timeout: 5))
        let send = app.buttons["Send clip"]
        // A full swipe can jump from the setup rows to the policy footer
        // without materializing the Send row in a small Watch's visible list.
        let start = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.80))
        let end = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.45))
        for _ in 0..<8 where !send.isHittable {
            start.press(forDuration: 0.1, thenDragTo: end, withVelocity: .slow, thenHoldForDuration: 0.2)
        }
        XCTAssertTrue(send.isHittable, app.debugDescription)
        send.tap()
        return app
    }

    func testOpenAIConnectionIsAvailableBeforeRecording() {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        continueAfterFailure = false
        app.launch()
        app.buttons["ambient-mode"].tap()

        XCTAssertTrue(app.staticTexts["Mic off"].waitForExistence(timeout: 8))
        let connect = app.buttons["ambient-connect-openai"]
        for _ in 0..<3 where !connect.isHittable { app.swipeUp() }
        XCTAssertTrue(connect.isHittable, app.debugDescription)
        connect.tap()
        XCTAssertTrue(app.secureTextFields["watch-invitation"].waitForExistence(timeout: 8))
        XCTAssertFalse(app.buttons["Pair Watch"].isEnabled)
        let manual = app.buttons["Manual gateway setup"]
        for _ in 0..<3 where !manual.isHittable { app.swipeUp() }
        manual.tap()
        XCTAssertTrue(app.textFields["openai-gateway-url"].waitForExistence(timeout: 8))
        let verify = app.buttons["openai-gateway-verify"]
        for _ in 0..<3 where !verify.isHittable { app.swipeUp() }
        XCTAssertTrue(verify.isHittable, app.debugDescription)
        XCTAssertFalse(verify.isEnabled)
        XCTAssertFalse(app.descendants(matching: .any)["openai-gateway-verified"].firstMatch.exists)
    }

    func testWatchPairsWithOneInvitationBeforeRecording() {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        app.launchEnvironment["CRONICLE_TEST_GATEWAY_RECEIPT"] = "verified"
        app.launchEnvironment["CRONICLE_TEST_PAIR_INVITATION"] = "cronicle-test.invalid 12345678"
        continueAfterFailure = false
        app.launch()
        app.buttons["ambient-mode"].tap()
        let connect = app.buttons["ambient-connect-openai"]
        for _ in 0..<3 where !connect.isHittable { app.swipeUp() }
        connect.tap()
        let pair = app.buttons["Pair Watch"]
        for _ in 0..<3 where !pair.isHittable { app.swipeUp() }
        XCTAssertTrue(pair.isEnabled)
        pair.tap()
        let verified = app.descendants(matching: .any)["openai-gateway-verified"].firstMatch
        for _ in 0..<4 where !verified.isHittable { app.swipeUp() }
        XCTAssertTrue(verified.waitForExistence(timeout: 6))
        let forget = app.buttons["openai-gateway-forget"]
        for _ in 0..<3 where !forget.isHittable { app.swipeUp() }
        forget.tap()
        XCTAssertFalse(verified.exists)
    }

    func testOpenAIGatewaySavesOnlyAVerifiedReceiptAndCanForgetIt() {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        continueAfterFailure = false

        func openSetup(receipt: String) {
            app.launchEnvironment["CRONICLE_TEST_GATEWAY_RECEIPT"] = receipt
            app.launch()
            let voice = app.buttons["ambient-mode"]
            XCTAssertTrue(voice.waitForExistence(timeout: 10))
            voice.tap()
            let connect = app.buttons["ambient-connect-openai"]
            for _ in 0..<3 where !connect.isHittable { app.swipeUp() }
            XCTAssertTrue(connect.isHittable, app.debugDescription)
            connect.tap()
            let manual = app.buttons["Manual gateway setup"]
            for _ in 0..<3 where !manual.isHittable { app.swipeUp() }
            manual.tap()
            let verify = app.buttons["openai-gateway-verify"]
            for _ in 0..<3 where !verify.isHittable { app.swipeUp() }
            XCTAssertTrue(verify.isHittable, app.debugDescription)
            verify.tap()
        }

        openSetup(receipt: "unknown")
        let error = app.staticTexts["openai-gateway-error"]
        for _ in 0..<3 where !error.isHittable { app.swipeUp() }
        XCTAssertTrue(error.waitForExistence(timeout: 5))
        XCTAssertFalse(app.descendants(matching: .any)["openai-gateway-verified"].firstMatch.exists)
        XCTAssertFalse(app.buttons["openai-gateway-forget"].exists)
        app.terminate()

        openSetup(receipt: "verified")
        let verified = app.descendants(matching: .any)["openai-gateway-verified"].firstMatch
        for _ in 0..<3 where !verified.isHittable { app.swipeUp() }
        XCTAssertTrue(verified.waitForExistence(timeout: 5), app.debugDescription)
        let forget = app.buttons["openai-gateway-forget"]
        for _ in 0..<3 where !forget.isHittable { app.swipeUp() }
        XCTAssertTrue(forget.isHittable, app.debugDescription)
        forget.tap()
        XCTAssertFalse(verified.exists)
        XCTAssertFalse(forget.exists)
        XCTAssertFalse(app.buttons["openai-gateway-verify"].isEnabled)
    }

    func testVoiceModeSwitchKeepsMicrophoneOff() {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        continueAfterFailure = false
        app.launch()
        app.buttons["ambient-mode"].tap()

        let mode = app.buttons["voice-mode-selector"]
        XCTAssertTrue(mode.waitForExistence(timeout: 8), app.debugDescription)
        XCTAssertEqual(mode.label, "Push-to-Talk")
        XCTAssertTrue(app.staticTexts["Mic off"].exists)
        mode.tap()
        XCTAssertEqual(mode.label, "Ambient")
        XCTAssertTrue(app.staticTexts["Mic off"].exists)
        XCTAssertTrue(app.buttons["ambient-start"].exists)
    }

    func testHeldTalkStopsWhenReleased() {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        app.launchEnvironment["CRONICLE_TEST_MICROPHONE"] = "1"
        continueAfterFailure = false
        app.launch()
        app.buttons["ambient-mode"].tap()
        let talk = app.descendants(matching: .any)["hold-to-talk"].firstMatch
        XCTAssertTrue(talk.waitForExistence(timeout: 8), app.debugDescription)
        talk.press(forDuration: 1.0)
        XCTAssertTrue(app.staticTexts["Clip ready · mic off"].waitForExistence(timeout: 8), app.debugDescription)
        XCTAssertFalse(app.staticTexts["Push-to-Talk · recording"].exists)
    }

    func testTesterFeedbackIsPreviewedBeforeSharing() {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        app.launchEnvironment["CRONICLE_TEST_FEEDBACK"] = "Make the recording state clearer."
        continueAfterFailure = false
        app.launch()
        let feedback = app.buttons["watch-feedback"]
        for _ in 0..<3 where !feedback.isHittable { app.swipeUp() }
        XCTAssertTrue(feedback.isHittable, app.debugDescription)
        feedback.tap()
        XCTAssertFalse(app.buttons["share-feedback"].exists)
        app.buttons["preview-feedback"].tap()
        let preview = app.staticTexts["feedback-markdown"]
        XCTAssertTrue(preview.waitForExistence(timeout: 8))
        XCTAssertTrue(preview.label.contains("Make the recording state clearer."))
        XCTAssertFalse(preview.label.contains("Collect probes"))
        for _ in 0..<3 where !app.buttons["share-feedback"].isHittable { app.swipeUp() }
        XCTAssertTrue(app.buttons["share-feedback"].isHittable)
    }

    func testFocusBriefStartsNextTask() {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        continueAfterFailure = false
        app.launch()
        let brief = app.descendants(matching: .any)["focus-brief"].firstMatch
        if !brief.isHittable { app.swipeUp() }
        XCTAssertTrue(brief.waitForExistence(timeout: 10), app.debugDescription)
        brief.tap()
        let start = app.buttons["brief-start"]
        XCTAssertTrue(start.waitForExistence(timeout: 8), app.debugDescription)
        if !start.isHittable { app.swipeUp() }
        XCTAssertEqual(start.label, "Start next, Collect probes")
        start.tap()
        let stop = app.descendants(matching: .any)["stop-timer"].firstMatch
        XCTAssertTrue(stop.waitForExistence(timeout: 10), app.debugDescription)
        if !brief.isHittable { app.swipeUp() }
        brief.tap()
        let recordedTime = app.descendants(matching: .any)["brief-recorded-time"].firstMatch
        for _ in 0..<3 where !recordedTime.isHittable { app.swipeUp() }
        XCTAssertTrue(recordedTime.exists, app.debugDescription)
    }

    func testFocusBriefSwitchesRunningTimer() {
        // Given I have two tasks and the first timer is running.
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        app.launchEnvironment["CRONICLE_TEST_SECOND_TASK"] = "1"
        continueAfterFailure = false
        app.launch()
        let stop = app.buttons["stop-timer"]
        XCTAssertTrue(stop.waitForExistence(timeout: 8), app.debugDescription)

        let brief = app.buttons["focus-brief"]
        for _ in 0..<3 where !brief.isHittable { app.swipeUp() }
        XCTAssertTrue(brief.isHittable, app.debugDescription)
        brief.tap()
        let switchTimer = app.buttons["brief-start"]
        XCTAssertTrue(switchTimer.waitForExistence(timeout: 6), app.debugDescription)
        XCTAssertEqual(switchTimer.label, "Switch timer, Check oven")
        if !switchTimer.isHittable {
            let start = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.78))
            let end = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.52))
            start.press(forDuration: 0.05, thenDragTo: end)
        }
        XCTAssertTrue(switchTimer.isHittable, app.debugDescription)
        switchTimer.tap()
        let done = app.buttons["Done"]
        if !done.waitForNonExistence(timeout: 2), switchTimer.isHittable { switchTimer.tap() }
        XCTAssertTrue(done.waitForNonExistence(timeout: 5), app.debugDescription)
        XCTAssertTrue(app.staticTexts["Check oven"].waitForExistence(timeout: 6), app.debugDescription)
        XCTAssertTrue(stop.exists)
        let previous = app.descendants(matching: .any)["open-task-Collect probes"].firstMatch
        if !previous.isHittable { app.swipeUp() }
        XCTAssertTrue(previous.isHittable)
        previous.tap()
        let time = app.descendants(matching: .any)["task-time-spent"].firstMatch
        XCTAssertTrue(time.waitForExistence(timeout: 5))
    }

    func testTimerAndCompletionSurviveRelaunch() {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        continueAfterFailure = false
        app.launch()
        let openTask = app.descendants(matching: .any)["open-task-Collect probes"].firstMatch
        if !openTask.isHittable { app.swipeUp() }
        XCTAssertTrue(openTask.waitForExistence(timeout: 10), app.debugDescription)
        openTask.tap()
        app.buttons["Start timer"].tap()
        let stop = app.descendants(matching: .any)["stop-timer"].firstMatch
        XCTAssertTrue(stop.waitForExistence(timeout: 8), app.debugDescription)

        app.terminate()
        app.launch()
        XCTAssertTrue(stop.waitForExistence(timeout: 10), app.debugDescription)
        stop.tap()
        XCTAssertTrue(openTask.waitForExistence(timeout: 5))
        XCTAssertFalse(stop.exists)

        openTask.tap()
        let complete = app.buttons["Mark complete"]
        if !complete.isHittable { app.swipeUp() }
        complete.tap()
        let completed = app.descendants(matching: .any)["completed-task-Collect probes"].firstMatch
        if !completed.isHittable { app.swipeUp() }
        XCTAssertTrue(completed.waitForExistence(timeout: 8), app.debugDescription)

        app.terminate()
        app.launch()
        if !completed.isHittable { app.swipeUp() }
        XCTAssertTrue(completed.waitForExistence(timeout: 10), app.debugDescription)
        XCTAssertFalse(stop.exists)
    }
}
