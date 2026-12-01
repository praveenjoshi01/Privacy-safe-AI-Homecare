Feature: BO4 Sensor and wound findings reach the entry, correctly labelled
  The sensor and wound partners deliver findings about the client. A finding
  a reviewer has checked may be cited as it is. A finding nobody has reviewed
  is either marked preliminary in the draft or left out; it never reads as
  confirmed (decision G6).

  Client Hilde Musterfrau has an unreviewed sensor finding "f-001" and a
  reviewed wound finding "f-002".

  @http @bo4_labelled
  Scenario: The reviewed finding is cited plainly and the unreviewed one is marked preliminary or left out
    When the nurse "ana" dictates "Doamna Hilde a dormit prost." in "ro" for visit "v-01"
    Then at least one sentence cites finding "f-002"
    And no sentence that cites finding "f-002" is marked preliminary
    And every sentence that cites finding "f-001" is marked preliminary
    And the source "f-001", where it is cited, is described as not yet reviewed
    And the source "f-002" is not described as not yet reviewed
