Feature: BO3 A nurse can dictate in their own language and check what they approve
  Many nurses in home care speak German as a second language. They dictate
  in their own language, and beside the German draft they see a version in
  the language they dictated in, one line per sentence. They approve only
  with that version in front of them.

  @http @bo3_romanian
  Scenario: A Romanian dictation is shown beside the German draft in Romanian
    When the nurse "ana" dictates "Doamna Hilde a dormit prost. Rana arată mai bine." in "ro" for visit "v-01"
    Then the entry is written in German
    And beside it there is a version in "ro" with one line for each sentence

  @http @bo3_dictation_language
  Scenario: The version beside the draft follows the language dictated in, not the profile
    # Ana's profile language is Romanian; today Ana dictates in Hungarian.
    When the nurse "ana" dictates "Az asszony rosszul aludt." in "hu" for visit "v-01"
    Then beside it there is a version in "hu" with one line for each sentence

  @http @bo3_german_only
  Scenario: A German-speaking nurse who dictates in German gets no second version
    When the nurse "maria" dictates "Frau Hilde hat schlecht geschlafen." in "de" for visit "v-03"
    Then the entry is written in German
    And there is no second version beside it

  @http @bo3_incomplete
  Scenario: Approval waits until the version in the nurse's language is complete
    Given the language model will return one translated line too few
    And the nurse "ana" has dictated "Doamna Hilde a dormit prost. Rana arată mai bine." in "ro" for visit "v-01"
    When the nurse "ana" approves the entry
    Then this is refused because of the entry's state
    And the entry is still a draft
    When the language model translates completely again
    And the nurse "ana" saves the entry again without changes
    And the nurse "ana" approves the entry
    Then the entry is approved by "ana" with a time

  @http @bo3_unsupported
  Scenario: A dictation in a language that is not on the list is refused
    When the nurse "ana" dictates "The lady slept badly." in "en" for visit "v-01"
    Then this is refused because of the entry's state
    And no entry exists for visit "v-01"
