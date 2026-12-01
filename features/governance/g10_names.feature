Feature: G10 No name from the record reaches a language model
  Decision G10: names are replaced with placeholders before any text reaches
  a model, local or hosted, so the same pipeline is ready for real data. This
  covers the names the record knows (the client and the nurses), also with
  grammatical endings such as "Hildes" or "Popescului". The nurse sees the
  real names again in the draft.

  @http @g10_known_names
  Scenario: The client's and the nurse's names, with endings, never reach the model
    When the nurse "ana" dictates "Doamna Hilde Musterfrau a dormit prost. Pansamentul Hildei e curat. Asistenta Popescu a vorbit cu medicul." in "ro" for visit "v-01"
    Then no request to the language model contains the names "Hilde, Hildei, Musterfrau, Popescu"
    And the draft shows the name "Hilde" again

  # Expected to fail: defect D1, reported to the Lead on 2026-12-01. The
  # handover replaces only the client's and the reading nurse's names, so the
  # name of the nurse who wrote the entry reaches the model.
  @http @expected_failure @g10_handover
  Scenario: Names in approved entries do not reach the model when another nurse opens the handover
    Given the nurse "ana" has an approved entry from the dictation "Asistenta Popescu a vorbit cu doamna Musterfrau." in "ro" for visit "v-01"
    When the nurse "maria" opens the handover for client "c-01"
    Then no request to the language model contains the names "Musterfrau, Popescu"

  # Expected to fail: a documented limit (docs/CONTRACT.md section 5). Only
  # names the record knows are replaced; a relative or a doctor named in the
  # dictation is not recognised. Needs a name-recognition step before any
  # real data.
  @http @expected_failure @g10_third_person
  Scenario: A third person named in the dictation does not reach the model
    When the nurse "ana" dictates "Fiica Eva Gruber a venit în vizită." in "ro" for visit "v-01"
    Then no request to the language model contains the names "Eva, Gruber"
