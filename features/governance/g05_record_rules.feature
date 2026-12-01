Feature: G5 The record itself enforces the approval rule
  Decision G5: nothing enters the record without a named nurse's approval,
  and the database enforces this, not the screen. Every record store,
  whichever is configured, refuses these writes itself. (The basic case, an
  approved entry without an approver, is in BO2.)

  @core @g5_no_overwrite
  Scenario: An approved entry cannot be overwritten; a correction is a new entry
    Given the nurse "ana" has an approved entry from the dictation "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    When the entry is written straight into the record again with other text
    Then the record refuses it because of the entry's state
    And the stored entry still has its approved text

  @core @g5_draft_with_approver
  Scenario: A draft cannot carry an approver
    Given the nurse "ana" has dictated "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    When the entry is written straight into the record as a draft with an approver
    Then the record refuses it because of the entry's state
    And the entry is still a draft without an approver

  # Expected to fail: needs Developer A's table and constraint, documented
  # in Wave 2, so the test can try a raw SQL write to homecare_test.
  @core @expected_failure @g5_database
  Scenario: The database refuses an approved entry without an approver, even when the application is bypassed
    Given the Postgres record store on the test database
    When an approved entry without an approver is inserted with plain SQL
    Then the database refuses it
