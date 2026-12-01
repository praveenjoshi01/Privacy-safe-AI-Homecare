Feature: G8 Every read, create, edit and approval is in the audit log
  Decision G8: the audit log records who did what, and when, for every read,
  create, edit and approval. The records and their wording are listed in
  docs/CONTRACT.md section 7.

  @http @g8_trail
  Scenario: A dictation, an edit, an approval and a handover leave a complete trail
    Given the nurse "ana" has dictated "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    When the nurse "ana" rewrites the sentence citing finding "f-001" as "Nachts unruhig."
    And the nurse "ana" approves the entry
    And the nurse "maria" opens the handover for client "c-01"
    And "maria" acknowledges the handover
    Then the audit log shows, in this order:
      | who   | action      | what              |
      | ana   | read        | visit:v-01        |
      | ana   | create      | entry:<entry>     |
      | ana   | update      | entry:<entry>     |
      | ana   | approve     | entry:<entry>     |
      | maria | read        | handover:<handover> |
      | maria | acknowledge | handover:<handover> |
    And every audit record has a time
