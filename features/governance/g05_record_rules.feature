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

  @core @g5_author_approves
  Scenario: Only the author can be the approver of an entry
    Given the nurse "ana" has dictated "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    When the entry is written straight into the record as approved by "maria"
    Then the record refuses it because of the entry's state
    And the entry is still a draft without an approver

  # These go around the application and write to the database with plain
  # SQL, as docs/storage.md describes. They run on the test database only.
  # Not a mutation check: switching a database constraint off would mean
  # changing Developer A's schema.
  @core @postgres @g5_database
  Scenario Outline: The database itself refuses <what>, even when the application is bypassed
    Given the Postgres record store on the test database, loaded with the scenario set
    When <sql> is sent to the database with plain SQL
    Then the database refuses it with <refusal>

    Examples:
      | what                                         | sql                                                          | refusal                           |
      | an approved entry without an approver        | an approved entry without an approver                        | the check entry_approval_complete |
      | an approved entry approved by someone else   | an approved entry approved by "n-02" for an entry by "n-01"  | a refusal                         |
      | an approver on a draft                       | a draft entry with an approver                               | the check entry_approver_only_when_final |
      | a change to an approved entry                | a change to the text of an approved entry                    | the error code HC001              |
      | deleting an entry                            | a delete of an entry                                         | the error code HC002              |

  # Expected to fail: Wave 3 store rules (Developer A), not merged yet.
  @core @expected_failure @g5_handover_approved_only
  Scenario: A stored handover can reference approved entries only
    Given the nurse "ana" has dictated "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    When a handover that lists the draft is written straight into the record
    Then the record refuses it

  @core @expected_failure @g5_handover_frozen
  Scenario: An acknowledged handover cannot be changed
    Given the nurse "ana" has an approved entry from the dictation "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    When the nurse "maria" opens the handover for client "c-01"
    And "maria" acknowledges the handover
    And the acknowledged handover is written straight into the record with other text
    Then the record refuses it
    And the stored handover still has its acknowledged text
