Feature: Continuous readiness
  Background:
    Given an isolated executable Cronicle ledger with synthetic data

  @unittest:test_routines_keep_opportunities_and_recurring_work_out_of_the_task_queue
  Scenario: Charge when convenient without reminders
    Given an opportunistic top-up routine and a recurring workday check
    When I record a top-up twice with the same occurrence ID
    And explicitly finish today's workday check
    Then the top-up has no scheduled review
    And the workday check becomes due after one day
    And neither routine creates tasks or reminders

  @unittest:test_event_driven_routine_reopens_on_change_with_calendar_fallback
  Scenario: Reopen a review when something changes
    Given an event-driven maintenance routine with a six-calendar-month fallback
    When I finish a refresh on August 31
    Then the fallback is the last day of the following February
    When I record a change after the refresh
    Then the routine becomes due
    And replaying the change ID with different data is rejected

  @unittest:test_environment_comparison_preserves_readings_and_handoff_replays
  Scenario: Preserve conflicting readings across a handoff
    Given two different baseline measurements at different locations
    When I record a change in settings and a follow-up measurement
    And export and import the ledger into a fresh store
    Then the report shows both baseline measurements and the follow-up
    And preserves the source, location, unit and provenance for each reading
    And importing the same handoff again inserts no records
