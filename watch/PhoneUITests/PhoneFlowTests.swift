import XCTest

final class PhoneFlowTests: XCTestCase {
    func testCaptureTimeAndCompleteAcrossRelaunch() {
        // Given an empty offline ledger.
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        app.launch()

        // When I capture a task and start its timer.
        let title = "Review tomorrow's plan"
        app.buttons["capture-task"].tap()
        let field = app.textFields["task-title"]
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        field.tap()
        field.typeText(title)
        app.buttons["save-task"].tap()
        app.buttons["start-" + title].tap()

        // Then my timer survives relaunch, and completion survives another relaunch.
        app.terminate()
        app.launch()
        XCTAssertTrue(app.staticTexts["running-task"].waitForExistence(timeout: 5))
        XCTAssertEqual(app.staticTexts["running-task"].label, title)
        app.buttons["complete-running"].tap()
        app.terminate()
        app.launch()
        XCTAssertTrue(app.staticTexts["completed-" + title].waitForExistence(timeout: 5))
        XCTAssertFalse(app.staticTexts["running-task"].exists)
    }

    func testSpokenTaskCanBeReviewedOrDiscarded() {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        app.launchEnvironment["CRONICLE_TEST_SPEECH"] = "Collect temperature probes"
        app.launch()

        app.buttons["speak-task"].tap()
        let field = app.textFields["task-title"]
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        XCTAssertEqual(field.value as? String, "Collect temperature probes")
        app.buttons["Cancel"].tap()
        XCTAssertFalse(app.buttons["start-Collect temperature probes"].exists)

        app.buttons["speak-task"].tap()
        XCTAssertTrue(app.buttons["save-task"].waitForExistence(timeout: 5))
        field.tap()
        field.typeText(" from the kitchen")
        app.buttons["save-task"].tap()
        XCTAssertTrue(app.buttons["start-Collect temperature probes from the kitchen"].waitForExistence(timeout: 5))
        let screenshot = XCTAttachment(screenshot: app.screenshot())
        screenshot.name = "Today after voice capture"
        screenshot.lifetime = .keepAlways
        add(screenshot)
    }

    func testImportedTranscriptStaysOutOfTaskList() {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        app.launchEnvironment["CRONICLE_TEST_CLIP_TRANSCRIPT"] = "Check the calendar."
        continueAfterFailure = false
        app.launch()

        app.buttons["transcribe-clip"].tap()
        app.buttons["choose-clip"].tap()
        let transcript = app.staticTexts["clip-transcript"]
        XCTAssertTrue(transcript.waitForExistence(timeout: 5), app.debugDescription)
        XCTAssertEqual(transcript.label, "Check the calendar.")
        app.buttons["Done"].tap()
        XCTAssertFalse(app.buttons["start-Check the calendar."].exists)
    }

    func testVoiceUnavailableKeepsTypingAvailable() {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        app.launchEnvironment["CRONICLE_TEST_SPEECH"] = ""
        app.launch()

        app.buttons["speak-task"].tap()
        let field = app.textFields["task-title"]
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["Voice access is unavailable. You can still type this task."].exists)
        field.tap()
        field.typeText("Check calendar")
        app.buttons["save-task"].tap()
        XCTAssertTrue(app.buttons["start-Check calendar"].waitForExistence(timeout: 5))
    }

    func testAmbientListeningIsVisibleWithoutSetupAndRecordingCanBeDiscarded() {
        let app = ambientApp()
        let entry = app.buttons["ambient-helper"]
        XCTAssertTrue(app.navigationBars["Today"].waitForExistence(timeout: 5))
        XCTAssertTrue(entry.isHittable)
        XCTAssertEqual(entry.label, "Ambient Listening")
        let screenshot = XCTAttachment(screenshot: app.screenshot())
        screenshot.name = "Ambient Listening on Today"
        screenshot.lifetime = .keepAlways
        add(screenshot)

        entry.tap()
        XCTAssertTrue(app.navigationBars["Ambient Listening"].waitForExistence(timeout: 5))
        let microphoneOff = app.staticTexts["Microphone off"]
        XCTAssertTrue(microphoneOff.exists)
        let start = app.buttons["ambient-start"]
        XCTAssertTrue(start.isEnabled)
        XCTAssertFalse(app.buttons["ambient-stop"].exists)

        start.tap()
        let stop = app.buttons["ambient-stop"]
        XCTAssertTrue(stop.waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["Listening…"].exists)
        stop.tap()
        let send = app.buttons["ambient-send"]
        XCTAssertTrue(send.waitForExistence(timeout: 5))
        app.buttons["Discard recording"].tap()
        XCTAssertTrue(microphoneOff.waitForExistence(timeout: 5))
        XCTAssertFalse(send.exists)

        app.buttons["Cancel"].tap()
        XCTAssertTrue(entry.waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["start-Gather supplies"].exists)
        XCTAssertFalse(app.buttons["start-Check calendar"].exists)
    }

    func testAmbientAppliesOnlySelectedProposalAcrossRelaunch() {
        let app = ambientApp()
        openAmbientReview(in: app)

        let first = app.switches["ambient-proposal-0"]
        let second = app.switches["ambient-proposal-1"]
        XCTAssertTrue(first.waitForExistence(timeout: 5))
        XCTAssertTrue(first.label.contains("Gather supplies"))
        XCTAssertTrue(second.label.contains("Check calendar"))
        XCTAssertEqual(first.value as? String, "0")
        XCTAssertEqual(second.value as? String, "0")
        let apply = app.buttons["ambient-apply"]
        XCTAssertFalse(apply.isEnabled)
        selectAmbientProposal(first)
        XCTAssertEqual(second.value as? String, "0")
        XCTAssertTrue(apply.isEnabled)
        apply.tap()

        let added = app.buttons["start-Gather supplies"]
        XCTAssertTrue(added.waitForExistence(timeout: 5))
        XCTAssertFalse(app.navigationBars["Review proposals"].exists)
        XCTAssertFalse(app.buttons["start-Check calendar"].exists)
        app.terminate()
        app.launch()
        XCTAssertTrue(added.waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["start-Check calendar"].exists)
    }

    func testBackgroundStopsAmbientUntilUserStartsAgain() {
        let app = ambientApp()
        app.buttons["ambient-helper"].tap()
        app.buttons["ambient-start"].tap()
        XCTAssertTrue(app.buttons["ambient-stop"].waitForExistence(timeout: 5))

        let settings = XCUIApplication(bundleIdentifier: "com.apple.Preferences")
        settings.activate()
        XCTAssertTrue(settings.wait(for: .runningForeground, timeout: 10))
        app.activate()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 10))
        XCTAssertTrue(app.buttons["ambient-send"].waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["ambient-stop"].exists)
        app.buttons["Discard recording"].tap()
        XCTAssertTrue(app.buttons["ambient-start"].waitForExistence(timeout: 5))
    }

    func testRelaunchDuringRecordingRequiresExplicitStart() {
        let app = ambientApp()
        app.buttons["ambient-helper"].tap()
        app.buttons["ambient-start"].tap()
        XCTAssertTrue(app.buttons["ambient-stop"].waitForExistence(timeout: 5))
        app.terminate()
        app.launch()
        app.buttons["ambient-helper"].tap()
        XCTAssertTrue(app.buttons["ambient-start"].waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["ambient-stop"].exists)
        XCTAssertFalse(app.buttons["ambient-send"].exists)
    }

    func testCancelAmbientReviewDiscardsSelection() {
        let app = ambientApp()
        openAmbientReview(in: app)

        let proposal = app.switches["ambient-proposal-0"]
        XCTAssertTrue(proposal.waitForExistence(timeout: 5))
        selectAmbientProposal(proposal)
        app.buttons["Cancel"].tap()

        XCTAssertTrue(app.buttons["ambient-helper"].waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["start-Gather supplies"].exists)
        XCTAssertFalse(app.buttons["start-Check calendar"].exists)
    }

    private func selectAmbientProposal(_ row: XCUIElement) {
        // The accessibility row spans the form, but only its nested switch toggles selection.
        row.switches.firstMatch.tap()
        XCTAssertEqual(row.value as? String, "1")
    }

    func testEditedProposalRequiresSelectionAndAppliesOnlyTheCorrection() {
        let app = ambientApp()
        openAmbientReview(in: app)
        let first = app.switches["ambient-proposal-0"]
        selectAmbientProposal(first)
        app.buttons["edit-proposal-0"].tap()
        let title = app.textFields["edit-proposal-title"]
        XCTAssertTrue(title.waitForExistence(timeout: 5))
        title.coordinate(withNormalizedOffset: CGVector(dx: 0.95, dy: 0.5)).tap()
        title.typeText(" today\n")
        app.buttons["use-proposal-edit"].tap()
        XCTAssertTrue(first.waitForExistence(timeout: 5))
        XCTAssertTrue(first.label.contains("Gather supplies today"))
        XCTAssertFalse(app.buttons["ambient-apply"].isEnabled)
        selectAmbientProposal(first)
        app.buttons["ambient-apply"].tap()
        XCTAssertTrue(app.buttons["start-Gather supplies today"].waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["start-Gather supplies"].exists)
    }

    func testDirectTaskSavesAfterSendAndSurvivesRelaunch() {
        let app = ambientApp(directTask: true)
        sendAmbientClip(in: app)
        XCTAssertTrue(app.staticTexts["Saved · Gather supplies"].waitForExistence(timeout: 5))
        app.buttons["Done"].tap()
        app.terminate()
        app.launch()
        XCTAssertTrue(app.buttons["start-Gather supplies"].waitForExistence(timeout: 5))
    }

    private func ambientApp(directTask: Bool = false) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchEnvironment["CRONICLE_TEST_LEDGER"] = UUID().uuidString
        if directTask { app.launchEnvironment["CRONICLE_TEST_DIRECT_TASK"] = "1" }
        app.launchEnvironment["CRONICLE_TEST_AUDIO"] = Data([
            0, 0, 0, 12, 102, 116, 121, 112, 77, 52, 65, 32,
        ]).base64EncodedString()
        app.launch()
        return app
    }

    private func openAmbientReview(in app: XCUIApplication) {
        sendAmbientClip(in: app)
        XCTAssertTrue(app.navigationBars["Review proposals"].waitForExistence(timeout: 5))
    }

    private func sendAmbientClip(in app: XCUIApplication) {
        app.buttons["ambient-helper"].tap()
        let start = app.buttons["ambient-start"]
        XCTAssertTrue(start.waitForExistence(timeout: 5))
        start.tap()
        let stop = app.buttons["ambient-stop"]
        XCTAssertTrue(stop.waitForExistence(timeout: 5))
        stop.tap()
        let send = app.buttons["ambient-send"]
        XCTAssertTrue(send.waitForExistence(timeout: 5))
        send.tap()
    }
}
