Feature: Keep commitments and state across sessions and hosts
  A commitment made in one session reappears, intact, in the next one,
  and a handoff carries every record between hosts without silent loss.

  @unittest:test_commitment_survives_overnight_with_every_field
  Scenario: A Saturday commitment appears in Sunday's report
    Given on Saturday I accept paid work for Sunday with a client, pay, estimate and restrictions
    When a new session asks for Sunday's daily report
    Then the commitment is listed first as due today
    And the client, scope, pay, estimate and restrictions are unchanged

  @unittest:test_commitment_without_due_and_lifecycle
  Scenario: An unscheduled commitment stays visible until fulfilled
    Given a tentative commitment without a date
    When I ask for open commitments
    Then it is listed as unscheduled
    And it can be fulfilled only after its task is complete

  @unittest:test_handoff_round_trip_is_lossless_and_idempotent
  Scenario: A handoff moves to another host without loss or duplicates
    Given tasks, a dependency, a commitment and a work record
    When I export them and import the handoff into an empty ledger twice
    Then the second import changes nothing
    And exporting the new ledger yields the same records

  @unittest:test_import_reports_conflict_and_keeps_local
  Scenario: An older handoff does not overwrite newer local changes
    Given I changed a commitment after exporting it
    When I import the earlier handoff
    Then the commitment is reported as a conflict and my change is kept

  @unittest:test_import_rejects_bad_payload_without_writing
  Scenario: A damaged handoff is rejected before anything is written
    Given a handoff with invalid JSON, a missing or mismatched manifest, a bad identifier or an unknown version
    When I import it
    Then the import fails with an explanation and the ledger is unchanged

  @unittest:test_chat_fixture_imports
  Scenario: A chat assistant's handoff restores into the executable ledger
    Given a handoff written by a chat assistant without tools
    When I import it into Cronicle
    Then its commitment, dependency and pay are restored and verified

  @unittest:test_notes_ledger_with_frontmatter_imports
  Scenario: A ledger kept in a notes service restores into Cronicle
    Given a chat assistant kept the ledger in a Basic Memory note with frontmatter
    When I import that note into Cronicle
    Then the commitment, reported time and tasks are restored and verified
