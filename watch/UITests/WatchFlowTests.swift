import XCTest

final class WatchFlowTests: XCTestCase {
    func testAmbientSpokenClipAppliesOnlyApprovedTask() throws {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        let file = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "ambient", withExtension: "m4a"))
        app.launchEnvironment["CRONICLE_TEST_AUDIO"] = try Data(contentsOf: file).base64EncodedString()
        continueAfterFailure = false
        app.launch()
        let gather = app.descendants(matching: .any)["open-task-Gather supplies"].firstMatch
        XCTAssertFalse(gather.exists)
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
        let send = app.buttons["Send for review"]
        for _ in 0..<3 where !send.isHittable { app.swipeUp() }
        XCTAssertTrue(send.isHittable, app.debugDescription)
        send.tap()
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
        let next = app.descendants(matching: .any)["brief-next"].firstMatch
        if !next.isHittable { app.swipeUp() }
        XCTAssertTrue(next.waitForExistence(timeout: 8), app.debugDescription)
        XCTAssertEqual(next.label, "Collect probes")
        let start = app.descendants(matching: .any)["brief-start"].firstMatch
        if !start.isHittable { app.swipeUp() }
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
        app.descendants(matching: .any)["open-task-Collect probes"].firstMatch.tap()
        app.buttons["Start timer"].tap()

        // When I open the brief and switch to the next task.
        let brief = app.descendants(matching: .any)["focus-brief"].firstMatch
        for _ in 0..<3 where !brief.isHittable { app.swipeUp() }
        XCTAssertTrue(brief.isHittable, app.debugDescription)
        brief.tap()
        let next = app.descendants(matching: .any)["brief-next"].firstMatch
        if !next.isHittable { app.swipeUp() }
        XCTAssertEqual(next.label, "Check oven")
        let switchTimer = app.descendants(matching: .any)["brief-start"].firstMatch
        for _ in 0..<3 where !switchTimer.isHittable {
            let start = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.8))
            let end = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.49))
            start.press(forDuration: 0.05, thenDragTo: end)
        }
        XCTAssertTrue(switchTimer.isHittable, app.debugDescription)
        XCTAssertEqual(switchTimer.label, "Switch timer")
        switchTimer.tap()
        let done = app.buttons["Done"]
        if !done.waitForNonExistence(timeout: 3), switchTimer.isHittable { switchTimer.tap() }
        XCTAssertTrue(done.waitForNonExistence(timeout: 6), app.debugDescription)
        XCTAssertTrue(app.staticTexts["Check oven"].waitForExistence(timeout: 6), app.debugDescription)

        // Then the next task persists as active and the previous task stays open.
        app.terminate()
        app.launch()
        XCTAssertTrue(app.staticTexts["Check oven"].waitForExistence(timeout: 8), app.debugDescription)
        XCTAssertTrue(app.descendants(matching: .any)["stop-timer"].firstMatch.exists, app.debugDescription)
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
