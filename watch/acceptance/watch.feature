Feature: Cronicle on Apple Watch
  Use the microphone deliberately, see what to do next, and share feedback on request.

  @xctest:testVoiceModeSwitchKeepsMicrophoneOff
  Scenario: Switching voice modes does not open the microphone
    Given I open Voice
    When I switch from Push-to-Talk to Ambient with the onscreen selector
    Then the selected mode is visible and the microphone remains off

  @xctest:testHeldTalkStopsWhenReleased
  Scenario: Push-to-Talk ends on release
    Given I am in Push-to-Talk with simulated microphone access
    When I hold the talk control and release it
    Then the clip is ready to review and the microphone is off

  @xctest:testAmbientSpokenClipAppliesOnlyApprovedTask
  Scenario: Review a stopped synthetic voice clip before saving
    Given a generated audio clip and a fixture response for two proposed tasks
    When I start and stop Ambient and send the clip for review
    And I approve the first task and close review
    Then only the approved task is present after relaunch

  @xctest:testDirectTaskSavesAfterSendAndSurvivesRelaunch
  Scenario: AUTO saves a synthetic direct task after Send
    Given a generated audio clip and a direct-task fixture for gathering supplies
    When I start and stop Ambient and send the clip with AUTO selected
    Then the Watch shows the saved title and the task survives relaunch

  @xctest:testTesterFeedbackIsPreviewedBeforeSharing
  Scenario: Review Markdown feedback before sharing
    Given I have drafted a note about the app
    When I preview it
    Then I see my observation and can share it
    And the preview excludes my task ledger

  @xctest:testFocusBriefStartsNextTask
  Scenario: Start work and inspect recorded time
    Given the Watch ledger has one ready task
    When I start it from Focus Brief
    Then the timer is visible and Focus Brief has a recorded-time summary

  @xctest:testFocusBriefSwitchesRunningTimer
  Scenario: Switch tasks without discarding elapsed time
    Given I am timing one task and have another ready
    When I switch to the second task from Focus Brief
    Then the new timer is running and the previous task retains its time

  @xctest:testTimerAndCompletionSurviveRelaunch
  Scenario: Keep timers and completed work across launches
    Given I start a task timer
    When I relaunch, stop the timer, complete the task, and relaunch again
    Then the completed task is present and the timer is off

  @hardware
  Scenario: Select a mode with the Digital Crown
    Given Voice is open on a physical Watch
    When I rotate the Crown one detent while the mic is off
    Then I feel a tick and the selection changes without opening the mic
    And with double-pinch enabled in settings it offers the same mode change

  @hardware
  Scenario: Observe the real microphone boundaries
    Given I have granted microphone access on a physical Watch
    When I hold and release Push-to-Talk, then start and stop Ambient with my wrist down
    Then the Watch gives distinct haptics at actual start and stop
    And speech after stop is absent from the recorded clip

  @hardware
  Scenario: Read and share with accessibility enabled
    Given VoiceOver and a large text size are enabled on a physical Watch
    When I read Focus Brief and preview a feedback note
    Then my current work, next task, and counts fit or scroll in reading order
    And the system sheet opens only when I choose Share Markdown

  @provider @hardware
  Scenario: Extract intended work from ordinary speech
    Given a configured processing service and an explicitly started Ambient session
    When I say I will gather supplies and an unrelated speaker offers to call a shop
    Then the review proposes gathering supplies and excludes the unrelated offer

  @xctest:testOpenAIConnectionIsAvailableBeforeRecording
  Scenario: Open voice pairing before starting the microphone
    Given the user has opened the Watch voice screen
    Then the microphone is off
    When the user selects Connect voice
    Then the user can enter a Hermes invitation or choose manual gateway setup
    And the Watch requires connection details before it can verify the gateway

  @xctest:testOpenAIGatewaySavesOnlyAVerifiedReceiptAndCanForgetIt
  Scenario: Save and forget gateway access without recording
    Given the user enters a gateway address and access code
    When the gateway response lacks its verification marker
    Then the Watch shows the connection error without saving the code
    When the gateway confirms verification
    Then the Watch saves the code
    And the user can forget it while the microphone is off

  @xctest:testWatchPairsWithOneInvitationBeforeRecording
  Scenario: Pair the Watch with one host invitation
    Given the host displays a Watch pairing invitation
    When the user enters the invitation in Connect voice and chooses Pair Watch
    Then the Watch verifies and remembers the connection without sending a clip
    And the user can forget the saved credential
