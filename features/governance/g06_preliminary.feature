Feature: G6 Unreviewed findings are marked preliminary
  Decision G6: a sentence that rests on a finding nobody has reviewed is
  marked preliminary. The mark is a flag on the sentence that the screen
  shows. When the nurse rewrites such a line, the nurse has taken it over: the line
  is sourced to the nurse and is no longer preliminary. Untouched lines keep
  their sources and their mark.

  @http @g6_takeover
  Scenario: A preliminary line the nurse rewrites is taken over by the nurse; untouched lines keep their mark
    Given the nurse "ana" has dictated "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    And the draft has a preliminary sentence citing finding "f-001"
    When the nurse "ana" rewrites the sentence citing finding "f-001" as "Nachts unruhig, mit der Tochter besprochen."
    Then the sentence "Nachts unruhig, mit der Tochter besprochen." is sourced to the nurse "ana"
    And the sentence "Nachts unruhig, mit der Tochter besprochen." is not marked preliminary
    And every other sentence keeps its sources and its mark
