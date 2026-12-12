Feature: Distribute an internal beta without moving main
  Scenario Outline: A reviewed candidate tag can select its exact unmerged source
    Given an unmerged commit tagged "<tag>"
    When I resolve it for "<product>" with the pinned commit
    Then the selected Apple version is "1.2.3"
    And main is still at its original commit
    Examples:
      | tag                    | product |
      | watch-beta-v1.2.3-b2   | watch   |
      | iphone-beta-v1.2.3-b14 | iphone  |

  Scenario: A moved tag fails the request
    Given an unmerged commit tagged "iphone-beta-v1.2.3-b14"
    When I resolve it for "iphone" with another commit
    Then beta selection is denied

  Scenario: An unmerged beta cannot publish a stable container
    Given an unmerged commit tagged "v1.2.3"
    When the stable tag ancestry check evaluates that commit
    Then the stable publish job refuses the tag
