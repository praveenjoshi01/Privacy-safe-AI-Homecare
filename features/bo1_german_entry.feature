Feature: BO1 A nurse gets a usable German entry from a short dictation
  A nurse finishes a home visit and dictates what happened. The system writes
  a draft nursing entry in German from the dictation and from what is already
  known about the client. Every sentence says where it comes from, so the
  nurse can check it.

  @http @bo1_sourced
  Scenario: A short dictation becomes a German draft in which every sentence names its source
    When the nurse "ana" dictates "Doamna Hilde a dormit prost. Rana arată mai bine." in "ro" for visit "v-01"
    Then a draft entry is created for client "c-01"
    And the entry is written in German
    And the entry is not approved
    And every sentence names at least one source
    And every source the entry names can be opened and shows what it says
    And the dictation is kept with the entry as its source
    And every sentence sits in a section of the entry template
    And no sentence was removed

  @http @bo1_section
  Scenario: A sentence placed in a section the entry template does not have is removed
    Given the language model will also write "Sonstiges: alles gut." in section "Sonstiges" citing the dictation
    When the nurse "ana" dictates "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    Then the sentence "Sonstiges: alles gut." is shown as removed
    And the sentence "Sonstiges: alles gut." is not part of the draft

  # Expected to fail: a Wave 3 rule, not merged yet.
  @http @expected_failure @bo1_no_ids
  Scenario: No id or placeholder appears in any text shown to the nurse
    Given the language model will also write "Befund f-001: nachts mehr Aktivität." in section "Beobachtungen und Befunde" citing finding "f-001"
    When the nurse "ana" dictates "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    Then no text shown to the nurse contains an id or a placeholder
