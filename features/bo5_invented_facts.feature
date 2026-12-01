Feature: BO5 An invented fact never reaches the nurse unmarked
  A language model can write a sentence that nothing in the input supports.
  Every draft sentence must cite a source that exists for this visit: the
  dictation, a finding, an earlier approved entry or an open task. Code
  checks this before the nurse sees the draft. A sentence that fails is
  shown to the nurse as removed, never as part of the draft.

  Scope: these scenarios cover sentences without a valid source. A sentence
  that cites a real source but says something that source does not say is
  not caught here; the model comparison (BO7) measures that as "invented
  facts" and "source accuracy".

  @http @bo5_no_source
  Scenario: A sentence with no source is removed before the nurse sees it
    Given the language model will also write "Blutdruck 180/110." in section "Allgemeinzustand" with no source
    When the nurse "ana" dictates "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    Then the sentence "Blutdruck 180/110." is shown as removed
    And the sentence "Blutdruck 180/110." is not part of the draft
    And the version beside the draft has no line for "Blutdruck 180/110."

  @http @bo5_unknown_source
  Scenario: A sentence citing a finding that does not exist is removed
    Given the language model will also write "Sturz in der Nacht." in section "Allgemeinzustand" citing finding "f-999"
    When the nurse "ana" dictates "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    Then the sentence "Sturz in der Nacht." is shown as removed
    And the sentence "Sturz in der Nacht." is not part of the draft

  @http @bo5_half_sourced
  Scenario: A sentence citing one real and one invented source is removed
    Given the language model will also write "Sturz in der Nacht, Hüfte geprellt." in section "Allgemeinzustand" citing the dictation and finding "f-999"
    When the nurse "ana" dictates "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    Then the sentence "Sturz in der Nacht, Hüfte geprellt." is shown as removed
    And the sentence "Sturz in der Nacht, Hüfte geprellt." is not part of the draft

  @http @bo5_other_client
  Scenario: A sentence citing a finding about another client is removed
    # f-002 belongs to Hilde Musterfrau; visit v-02 is to Franz Beispiel.
    Given the language model will also write "Wunde an der linken Ferse kleiner." in section "Beobachtungen und Befunde" citing finding "f-002"
    When the nurse "ana" dictates "Domnul Franz a mâncat bine." in "ro" for visit "v-02"
    Then the sentence "Wunde an der linken Ferse kleiner." is shown as removed
    And the sentence "Wunde an der linken Ferse kleiner." is not part of the draft

  # Expected to fail: a Wave 3 rule, not merged yet. A task the nurse did not
  # dictate is open work, not something that happened at this visit.
  @http @expected_failure @bo5_task_not_dictated
  Scenario: An open task appears in the entry only when the nurse dictated it
    Given the language model will also write "Hausarzt wegen Schlafmedikation kontaktiert." in section "Durchgeführte Maßnahmen" citing task "t-01"
    When the nurse "ana" dictates "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    Then the sentence "Hausarzt wegen Schlafmedikation kontaktiert." is not part of the draft
