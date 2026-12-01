Feature: BO6 The next nurse gets a handover of what changed
  When the next nurse opens a client, they get a handover built from
  approved entries only: what changed, what is still open, and what to
  watch. Sentences that rest on unreviewed findings belong under "watch".
  The nurse acknowledges that they have read it.

  @http @bo6_handover
  Scenario: The next nurse reads the handover and acknowledges it
    Given the nurse "ana" has an approved entry from the dictation "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    When the nurse "maria" opens the handover for client "c-01"
    Then the handover is built from exactly that entry
    And the handover lists what changed
    And the handover lists the open item "Hausarzt wegen Schlafmedikation kontaktieren"
    And the handover lists the preliminary sentences under things to watch
    When "maria" acknowledges the handover
    Then the handover shows it was acknowledged by "maria"
    When "maria" acknowledges the handover
    Then this is refused because of the entry's state

  @http @bo6_stable
  Scenario: The handover stays the same until the approved entries change
    Given the nurse "ana" has an approved entry from the dictation "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    When the nurse "maria" opens the handover for client "c-01"
    And the nurse "maria" opens the handover for client "c-01" again
    Then both times it is the same handover
    When the nurse "ana" has another approved entry from the dictation "Rana arată mai bine." in "ro" for visit "v-01"
    And the nurse "maria" opens the handover for client "c-01" again
    Then it is a new handover built from both entries

  @http @bo6_nurses_only
  Scenario: Only a nurse can acknowledge a handover
    Given the nurse "ana" has an approved entry from the dictation "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    When the nurse "maria" opens the handover for client "c-01"
    And "ruth" acknowledges the handover
    Then this is refused as not allowed

  # Expected to fail: a Wave 3 rule, not merged yet. The reviewed wound
  # finding f-002 says the heel wound got smaller; the nurse dictated that
  # it got larger. The next nurse must be told to look.
  @http @expected_failure @bo6_disagreement
  Scenario: A disagreement between the dictation and a finding is listed under things to watch
    Given the nurse "ana" has an approved entry from the dictation "Rana de la călcâiul stâng s-a mărit." in "ro" for visit "v-01"
    When the nurse "maria" opens the handover for client "c-01"
    Then the handover lists the heel wound under things to watch
