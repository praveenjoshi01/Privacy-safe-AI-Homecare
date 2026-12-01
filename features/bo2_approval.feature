Feature: BO2 Nothing reaches the record without the nurse's approval
  A draft is only a proposal. It enters the client's record, the next
  nurse's handover and the context of later drafts only after the nurse who
  wrote it approves it. The record itself refuses an approved entry that has
  no named nurse, whatever the screen does.

  @http @bo2_unapproved
  Scenario: A draft nobody approves stays out of the record, the handover and the next visit
    Given the nurse "ana" has dictated "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    When nobody approves it
    Then the handover that "maria" opens for client "c-01" does not include the entry
    And "maria" cannot read the entry
    And the context of visit "v-03" for "maria" does not include the entry

  @http @bo2_approved
  Scenario: Once the nurse approves it, the entry is in the record with the nurse's name on it
    Given the nurse "ana" has dictated "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    When the nurse "ana" approves the entry
    Then the entry is approved by "ana" with a time
    And the handover that "maria" opens for client "c-01" includes the entry
    And "maria" can read the entry
    And the context of visit "v-03" for "maria" includes the entry
    And the audit log shows that "ana" approved the entry

  @http @bo2_other_person
  Scenario: Another nurse or an administrator cannot approve someone else's draft
    Given the nurse "ana" has dictated "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    When "maria" tries to approve the entry
    Then this is refused as not allowed
    When "admin" tries to approve the entry
    Then this is refused as not allowed
    And the entry is still a draft

  @core @bo2_direct_write
  Scenario: Writing an approved entry without a named nurse straight into the record fails
    Given the nurse "ana" has dictated "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    When the entry is written straight into the record as approved without an approver
    Then the record refuses it because an approval is required
    And the entry is still a draft
