Feature: G7 No audio is kept
  Decision G7, as tightened at the contract freeze: the recording lives in
  memory for one request and is never stored. The transcript stays with the
  entry as its source. A speech adapter that needs a temporary file removes
  it before it returns.

  @http @g7_no_audio
  Scenario: After a spoken dictation no copy of the recording exists anywhere
    Given a spoken dictation has been recorded
    When the nurse "ana" sends the recording for visit "v-01"
    Then a draft entry is created for client "c-01"
    And the transcript is kept with the entry
    And no file holding the recording exists in the temporary folder or the project
