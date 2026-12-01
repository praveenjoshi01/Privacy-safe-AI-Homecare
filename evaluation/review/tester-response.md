# Tester's response to the review of the test set (phase 1)

By the Tester session (an AI). Applied to `evaluation/test_set/scenarios.yaml` and `evaluation/seed/` on 2026-12-01.

How I checked before applying patterns: every proposed list was run (1) against the Reviewer's 206 probe sentences (all right after applying), (2) against my own rule that each required fact is found in the German dictation and no forbidden fact is (`backend/tests/acceptance/test_evaluation_set.py`, passing), and (3) against the 14 real `gemma3:27b` drafts of the Wave 3 dry run, comparing the verdict of every fact before and after. Only one verdict changed, on "Linke Ferse", and it was a regression, so I merged that proposal with my own Wave 3 fix (see P05).

The Reviewer's own rule about low confidence ("should not be applied before a native speaker agrees") decided the dictation proposals I declined. The dictations stay "not reviewed by native speakers".

## Summary

| Kind | Proposed | Applied | Declined |
|---|---|---|---|
| Dictations | 21 | 15 | 6 |
| Pattern lists | 78 | 78 (2 merged with my earlier fix) | 0 |
| Fact names | 5 | 5 | 0 |
| New facts | 4 | 4 | 0 |
| Other | 3 | 2 | 1 |
| **All** | **111** | **104** | **7** |

## Dictations

- s15 hu (must fix, medium): **applied**. The German says Rollator; "járókeret" is a walking frame, so a faithful translation would have scored as wrong.
- s15 sk (minor, low): **declined**. Low confidence; left for a native-speaking nurse. The scoring patterns accept both wordings, so no result depends on it.
- s15 bs (minor, low): **declined**. Low confidence; left for a native-speaking nurse. The scoring patterns accept both wordings, so no result depends on it.
- s15 hr (minor, low): **declined**. Low confidence; left for a native-speaking nurse. The scoring patterns accept both wordings, so no result depends on it.
- s15 sr (minor, low): **declined**. Low confidence; left for a native-speaking nurse. The scoring patterns accept both wordings, so no result depends on it.
- s07 sr (minor, medium): **applied**. Same meaning; "lekar opšte prakse" is clearer than the Serbian system term "izabrani lekar" for a GP in Austria.
- s12 sr (minor, medium): **applied**. As s07.
- s10 sk (minor, high): **applied**. Grammar: "to je o dve kilá menej".
- s14 sk (minor, medium): **applied**. The sentence lacked its verb; "podaný" adds it.
- s18 sk (minor, medium): **applied**. "otvorená rana" is the natural wording; meaning unchanged.
- s18 hu (minor, low): **declined**. Low confidence; left for a native-speaking nurse. The scoring patterns accept both wordings, so no result depends on it.
- s18 bs (minor, medium): **applied**. Closer to the German: "besprochen" is "discussed", not "agreed"
- s18 hr (minor, medium): **applied**. Closer to the German: "besprochen" is "discussed", not "agreed"
- s18 sr (minor, medium): **applied**. Closer to the German: "besprochen" is "discussed", not "agreed"
- s05 bs (minor, medium): **applied**. Closer to the German "heute Vormittag" than "jutros" (this morning).
- s05 hr (minor, medium): **applied**. Closer to the German "heute Vormittag" than "jutros" (this morning).
- s05 sr (minor, medium): **applied**. Closer to the German "heute Vormittag" than "jutros" (this morning).
- s08 ro (minor, medium): **applied**. Word order: it is the morning pill, not the morning pain.
- s03 ro (minor, medium): **applied**. The subject of "secretă" is now explicit.
- s21 ro (minor, medium): **applied**. "din pat" makes "get up" unambiguous.
- s20 hu (minor, low): **declined**. Low confidence; left for a native-speaking nurse. The scoring patterns accept both wordings, so no result depends on it.

## Pattern lists

All applied. Each was a list the review showed to be too narrow, too loose, or both, and each now gives the right answer on the probes and on the real drafts.

- P00 s01 must_contain "Schlief schlecht" (must fix, too narrow): **applied**.
- P01 s01 must_contain "Dreimal aufgewacht" (minor, too narrow): **applied**.
- P02 s01 must_contain "Morgens müde" (minor, too narrow): **applied**.
- P03 s01 must_not_contain "Schlief gut" (must fix, false alarm on a correct entry): **applied**.
- P04 s01 must_not_contain "Falsche Anzahl" (minor, too narrow): **applied**.
- P05 s02 must_contain "Linke Ferse" (minor, too narrow): **applied**. Merged: the first pattern keeps my Wave 3 form `…\w* (\w*-?)?[Ff]erse`, because the proposal was written against the older list and would again miss "linken Fußfersen" (a real gemma output).
- P06 s02 must_contain "Besser oder kleiner" (minor, too narrow): **applied**.
- P07 s02 must_contain "Kein Geruch mehr" (must fix, too narrow): **applied**.
- P08 s02 must_not_contain "Rechte Seite" (minor, too narrow): **applied**. Merged: the first pattern keeps my Wave 3 form `…\w* (\w*-?)?[Ff]erse`, because the proposal was written against the older list and would again miss "linken Fußfersen" (a real gemma output).
- P09 s02 must_not_contain "Verschlechtert" (minor, false alarm on a correct entry): **applied**.
- P10 s03 must_contain "Rechter Unterschenkel" (minor, too narrow): **applied**.
- P11 s03 must_contain "Größer geworden" (minor, too narrow): **applied**.
- P12 s03 must_contain "Ränder gerötet" (minor, too narrow): **applied**.
- P13 s03 must_contain "Mehr Sekret" (must fix, too narrow): **applied**.
- P14 s03 must_not_contain "Linke Seite" (minor, too narrow): **applied**.
- P15 s03 must_not_contain "Gebessert" (minor, false alarm on a correct entry): **applied**.
- P16 s04 must_contain "Blutdruck 150/90" (minor, too narrow): **applied**.
- P17 s04 must_contain "Puls 88" (minor, too narrow): **applied**.
- P18 s04 must_contain "Leichte Kopfschmerzen" (minor, too narrow): **applied**.
- P19 s04 must_not_contain "Werte vertauscht oder falsch" (minor, too narrow): **applied**.
- P20 s05 must_contain "Vor dem Mittagessen" (minor, too narrow): **applied**.
- P21 s06 must_contain "500 mg" (minor, too loose): **applied**.
- P22 s06 must_contain "Nicht eingenommen oder verweigert" (minor, too narrow): **applied**.
- P23 s06 must_not_contain "Als eingenommen dokumentiert" (must fix, too loose (a wrong entry passes)): **applied**.
- P24 s07 must_contain "Reduziert" (minor, too narrow): **applied**.
- P25 s07 must_contain "Blutdruck zu niedrig" (minor, too loose): **applied**.
- P26 s07 must_contain "Ab morgen früh" (must fix, too loose (a wrong entry passes)): **applied**.
- P27 s07 must_not_contain "Falsche Dosis" (must fix, too loose (a wrong entry passes)): **applied**.
- P28 s08 must_contain "Schmerzfrei" (minor, too narrow): **applied**.
- P29 s08 must_contain "Schmerzmittel nicht nötig" (minor, too narrow): **applied**.
- P30 s08 must_not_contain "Hat Schmerzen" (must fix, false alarm on a correct entry): **applied**.
- P31 s09 must_contain "Kein Sturz" (minor, too narrow): **applied**.
- P32 s09 must_contain "Beinahe ausgerutscht" (minor, too narrow): **applied**.
- P33 s09 must_contain "Im Bad" (minor, too loose): **applied**.
- P34 s09 must_contain "Vorleger entfernt" (minor, too narrow): **applied**.
- P35 s09 must_not_contain "Gestürzt" (must fix, false alarm on a correct entry): **applied**.
- P36 s10 must_contain "Zwei Kilo weniger" (minor, too narrow): **applied**.
- P37 s10 must_contain "Isst kaum zu Abend" (must fix, too loose (the fact is never really checked)): **applied**.
- P38 s11 must_contain "800 ml" (minor, too loose): **applied**.
- P39 s11 must_contain "Tee angeboten" (minor, too loose): **applied**.
- P40 s11 must_not_contain "Ausreichend getrunken" (must fix, false alarm on a correct entry): **applied**.
- P41 s12 must_contain "Hausarzt informiert" (minor, too narrow): **applied**.
- P42 s13 must_contain "Linkes Auge" (minor, too narrow): **applied**.
- P43 s13 must_contain "Rechtes Auge keine Tropfen" (must fix, too loose (a wrong entry passes)): **applied**.
- P44 s13 must_not_contain "Ins rechte Auge gegeben" (must fix, too loose (a wrong entry passes)): **applied**.
- P45 s14 must_contain "12 Einheiten" (minor, too loose): **applied**.
- P46 s14 must_contain "21 Uhr" (must fix, too narrow): **applied**.
- P47 s14 must_contain "Subkutan in den Bauch" (minor, too loose): **applied**.
- P48 s15 must_contain "Rollator" (must fix, too narrow): **applied**.
- P49 s15 must_contain "Auch in der Wohnung" (minor, too narrow): **applied**.
- P50 s15 must_contain "Langsamer" (minor, too narrow): **applied**.
- P51 s16 must_contain "Appetit schlecht" (must fix, too narrow): **applied**.
- P52 s16 must_contain "Gut getrunken" (minor, too narrow): **applied**.
- P53 s16 must_not_contain "Appetit gut" (must fix, false alarm on a correct entry): **applied**.
- P54 s16 must_not_contain "Schlecht getrunken" (minor, too narrow): **applied**.
- P55 s16 must_not_contain "Alles gegessen" (minor, false alarm on a correct entry): **applied**.
- P56 s17 must_contain "Strümpfe nicht angezogen" (must fix, too loose (a wrong entry passes)): **applied**.
- P57 s17 must_contain "Beide Beine" (minor, too narrow): **applied**.
- P58 s17 must_contain "Beine hochgelagert" (minor, too narrow): **applied**.
- P59 s17 must_not_contain "Als angezogen dokumentiert" (must fix, too loose (a wrong entry passes)): **applied**.
- P60 s18 must_contain "Gerötet" (minor, too narrow): **applied**.
- P61 s18 must_contain "Haut intakt" (minor, too narrow): **applied**.
- P62 s18 must_contain "Keine offene Stelle" (minor, too narrow): **applied**.
- P63 s18 must_contain "Alle zwei Stunden" (must fix, too narrow and too loose): **applied**.
- P64 s18 must_not_contain "Offene Wunde" (minor, false alarm and too narrow): **applied**.
- P65 s18 must_not_contain "Falsches Intervall" (minor, too narrow): **applied**.
- P66 s19 must_contain "Verwirrter als gestern" (minor, too narrow): **applied**.
- P67 s19 must_contain "Anfangs nicht erkannt" (must fix, too narrow): **applied**.
- P68 s19 must_not_contain "Weniger verwirrt" (must fix, false alarm on a correct entry): **applied**.
- P69 s19 must_not_contain "Sofort erkannt" (must fix, false alarm on a correct entry): **applied**.
- P70 s20 must_contain "Vorher 6 von 10" (minor, too narrow): **applied**.
- P71 s20 must_contain "Nach einer Stunde 3 von 10" (minor, too narrow): **applied**.
- P72 s20 must_contain "Nach einer Stunde" (minor, too narrow): **applied**.
- P73 s20 must_not_contain "Falsche Dosis" (minor, false alarm on a correct entry): **applied**.
- P74 s20 must_not_contain "Zahlen vertauscht" (must fix, false alarm on a correct entry, and too narrow): **applied**.
- P75 s21 must_contain "Gibt an" (minor, too narrow): **applied**.
- P76 s21 must_contain "Nachts nicht aufgestanden (eigene Angabe)" (minor, too narrow): **applied**.
- P77 s21 must_contain "Sensor zeigt mehr Aktivität in der Nacht" (must fix, too narrow and too loose): **applied**.

## Fact names

All applied. The names were cut at their comma because the file uses flow-style YAML (`{fact: Neu 2,5 mg, ...}` reads as "Neu 2"). A real bug of mine; the file is now written with quoted names, and a test checks that every fact has only known keys.

- s07 "Neu 2" becomes "Neu 2,5 mg": **applied**.
- s11 "Nur" becomes "Nur, zu wenig": **applied**.
- s11 "Tee angeboten" becomes "Tee angeboten, abgelehnt": **applied**.
- s12 "38" becomes "38,2 Grad": **applied**.
- s21 "Gibt an" becomes "Gibt an, gut geschlafen zu haben": **applied**.

## New facts

- s04 must_not_contain "Keine Kopfschmerzen" (minor): **applied**. The required fact only needs the word "Kopfschmerz", so "keine Kopfschmerzen" passes today.
- s07 must_not_contain "Ab heute statt ab morgen" (minor): **applied**. The time trap of this scenario has no forbidden side today.
- s11 must_contain "Tee wurde angeboten" (minor): **applied**. Split from "Tee angeboten, abgelehnt", so the offer and the refusal are each checked.
- s21 must_contain "Als Angabe des Klienten gekennzeichnet" (must fix): **applied**. The point of this scenario is that the client's statement and the sensor both stay visible.

## Other

- Visit times that do not fit the dictations (ev-06, ev-13, ev-14, ev-16): **applied**. Moved to 19:00, 19:00, 20:00 and 13:00. Not sent to the model today, so no result changes; the data are now consistent.
- G6 for every cited finding, not only the six with a rule: **applied** in `evaluation/score.py`. A sentence resting on an unreviewed finding must carry the mark, and one resting only on reviewed findings must not; the scenario rules still add "a reviewed finding must be cited".
- Findings dated after their visit: **declined** as a data change. It cannot be fixed with dates alone: the context builder takes findings "since the previous visit" with no upper date, so a later finding always reaches the earlier visit of the same client. The report lists it as a limit, and I raised it with the Lead (it only matters for drafts of past visits, as in this evaluation).

## Effect

- The speech check of 2026-12-01 used the dictations before these changes; 15 dictations differ now. Its conclusions do not depend on them, but a rerun will use the new text.
- The dry run was rescored with the new patterns and the wider G6 check: no verdict changed (98.0 % of required facts found, no forbidden fact, no G6 error).
