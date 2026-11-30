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

  @unittest:test_withdrawn_commitment_leaves_reports_and_stays_closed
  Scenario: A withdrawn commitment stays closed
    Given an accepted paid audit that I later withdraw
    When reports run and an older handoff is imported
    Then it is in no open list, keeps its scope and pay, and stays withdrawn

  @unittest:test_unknown_and_estimated_intervals_are_never_counted_as_worked
  Scenario: Unknown and estimated time are never counted as worked
    Given a reported duration with an unknown start and an estimate
    When they are imported
    Then recorded time stays zero and both are kept as labeled entries

  @unittest:test_intervals_round_trip_and_reimport_is_idempotent
  Scenario: Time intervals move between hosts without duplication
    Given two recorded intervals
    When I export and import them twice into another ledger
    Then the other ledger holds exactly those two intervals

  @unittest:test_chronicle_entries_are_done_work_only
  Scenario: The calendar chronicle shows only work that was done
    Given recorded time, unknown-time work, an estimate and a planned commitment
    When I list the day's chronicle
    Then only the done work appears, each marked with a check and a stable id

  @unittest:test_moved_asset_keeps_one_row_and_manifests_stay_consistent
  Scenario: Moving equipment changes one row and updates readiness
    Given an interface packed in a backpack pocket
    When I move it to the recording desk
    Then it still has one row, the backpack is blocked and the desk is ready

  @unittest:test_good_vault_passes_and_computes_readiness
  Scenario: Readiness and whereabouts come from the inventory
    Given registers of places and things and a packing manifest
    When the notes are checked
    Then each thing has its full location, totals add up and readiness is ready

  @unittest:test_bad_vault_reports_every_problem_code
  Scenario: Inconsistent notes are reported, not silently accepted
    Given notes with duplicates, unknown references, stale checkpoints and unfinished updates
    When the notes are checked
    Then every problem is named with its note

  @unittest:test_migrate_apply_is_idempotent_and_reversible
  Scenario: Migrating old notes is safe and reversible
    Given dated checkpoints and prose notes
    When I apply the migration twice and then roll it back
    Then the second apply changes nothing and the rollback restores every byte
