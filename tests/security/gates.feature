Feature: Security checks report execution failures and protect secret values
  Scenario: A synthetic test key enters a proposed change
    Given a disposable Git repository with a documented synthetic test key
    When the release scanner checks its history
    Then the gate fails with a finding and its output conceals the key
  Scenario: A repository has a clean history
    Given a disposable Git repository containing public text
    When the release scanner checks its history
    Then the gate passes
  Scenario: The revision range is unavailable
    Given a disposable Git repository containing public text
    When the release scanner is given an unknown revision
    Then the gate reports an execution error
