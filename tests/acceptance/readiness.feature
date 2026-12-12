Feature: Prepare for an activity and preserve the resource ledger

  @unittest:test_readiness_waiver_and_transition_leave_stock_intact
  Scenario: Start when required preparation is sufficient
    Given a user plans to vacuum and mop before welcoming guests
    And polishing is optional and the supply count is four cleaning pads
    When the user completes vacuuming and waives mopping with evidence
    And the user begins welcoming guests
    Then the plan is participating and polishing is still pending
    And the supply count is unchanged

  @unittest:test_stock_replays_and_absolute_observations
  Scenario: Replay a confirmed stock event and reconcile a count
    Given a user records 1.25 litres of cleaner
    When the user confirms consuming 0.25 litres and the same event is retried
    And the user reports an absolute balance of 1 litre
    Then only one consumption event exists
    And the balance is 1 litre

  @unittest:test_digital_stock_uses_reported_balance_with_unknown_reset
  Scenario: Record a digital balance with an unknown reset date
    When the user reports having one usage reset available
    Then the reported balance is one reset
    And the replenishment date is unknown
