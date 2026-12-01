Feature: G9 Application logs hold ids and timings, never text or names
  Decision G9: a log line holds ids, model names, counts and timings. It never
  holds dictation, entry, transcript or prompt text, and never a person's
  name. This covers everything the application writes to its logs and to
  the console.

  @http @g9_no_text
  Scenario: A whole visit, from dictation to acknowledged handover, logs no text and no names
    Given everything the application logs is captured, down to debug level
    When the nurse "ana" dictates "Doamna Hilde a dormit prost. Rana arată mai bine." in "ro" for visit "v-01"
    And the nurse "ana" approves the entry
    And the nurse "maria" opens the handover for client "c-01"
    And "maria" acknowledges the handover
    Then no log line and no console output contains the dictation, an entry sentence, a translated line or a person's name
