Feature: Ambient recording when switching away from Cronicle on iPhone
  @xctest:testBackgroundStopsAmbientUntilUserStartsAgain
  Scenario: Recording stays stopped after returning from another app
    Given I have started an Ambient recording
    When another app takes the foreground and I return to Cronicle
    Then the recording is ready to review and the microphone is stopped
    And discarding the recording offers an explicit new start
