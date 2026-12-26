Feature: A versioned container must identify itself before publication
  Scenario: The intended tag is one patch ahead of the CLI
    Given the release checkout reports its current CLI version
    When release preparation is requested for the following patch
    Then preparation fails and identifies the requested and actual versions

  Scenario: The intended tag matches the checkout
    Given the release checkout reports its current CLI version
    When release preparation is requested for that version
    Then preparation succeeds and includes the intended version in the notes

  Scenario: The tag workflow blocks a mismatch before registry access
    Given the release checkout reports its current CLI version
    When the tag workflow evaluates the following patch before registry login or push
    Then preparation fails and identifies the requested and actual versions

  Scenario: A CLI and chat release omits Apple distribution
    Given the release checkout reports its current CLI version
    When the CLI and chat publication step runs against a recording GitHub CLI
    Then the release contains the pinned chat bootstrap and no Apple assets

  Scenario: The nutrition server release can publish while mobile QA is pending
    Given the release checkout reports its current CLI version
    Then its tag publishes the tested image independently of mobile builds
