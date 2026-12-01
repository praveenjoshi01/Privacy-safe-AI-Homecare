# Review of the comparison test set, phase 1

**Reviewed by an AI session (model Fable 5.2), on 2026-12-01. The reviewer is not a native speaker of any of the seven languages, not a nurse and not a nursing expert.** This review does not replace the review by native-speaking nurses that `evaluation/README.md` asks for. It is independent of the session that wrote the test set and of the sessions that built the product.

One more limit: one of the three models being compared is a Claude model, and this reviewer is a Claude model too. That does not matter for phase 1 (no model output was read), but it matters for phase 2 and is raised in the report.

What was reviewed: `evaluation/test_set/scenarios.yaml` (21 scenarios × 7 languages = 147 dictations, 78 required and 42 forbidden facts), read against `evaluation/seed/`, `evaluation/README.md`, `docs/SPEC.md` sections 4 to 6 and the drafting prompt in `backend/app/core/drafting/`. Nothing outside `evaluation/review/` was changed. No model was run.

## Summary

- **The dictations are good.** In 147 dictations I found no wrong number, unit, side, medication name, time or negation, and no dictation in the wrong one of Bosnian, Croatian and Serbian. One dictation names a different walking aid than the German (Hungarian, s15). 20 more have small issues of wording or of a slightly different meaning. All diacritics are the correct characters (Romanian uses the comma-below ș and ț, Hungarian the double-acute ő).
- **The scoring patterns are the weak part.** They were only ever tested against the wording of the German dictation. Against other correct wordings, 25 of the 120 pattern lists have a problem I rate "must fix": 10 lists let a wrong entry pass, 8 flag a correct entry as its opposite, and 10 miss a normal correct wording (three lists have two of these problems). 53 more are minor.
- **Coverage:** the set tests swapped facts well. It does not test anything a real dictation adds on top: spoken numbers, speech recognition errors, German words mixed in, self-corrections, hedging, dates, or names in other grammatical cases.

## Confidence per language

| Language | Confidence | Why |
|---|---|---|
| de | high for meaning and grammar, medium for Austrian care style | I read German reliably. Whether a phrase is what Austrian nurses write is a judgement I cannot check against practice |
| ro | medium | Meaning and grammar: sure. Nurse jargon and what sounds natural when spoken: less sure |
| hu | medium | Meaning and grammar: sure. Three wording remarks are judgement calls |
| sk | medium | Meaning and grammar: sure. Nurse jargon ("preväz", "secernuje", "rolátor"): less sure |
| hr | medium | Meaning: sure. Vocabulary is Croatian throughout; finer style points I cannot judge |
| sr | medium | Meaning: sure. Ekavian and Serbian vocabulary throughout. Unsure what a Serbian nurse in Austria calls the Hausarzt |
| bs | medium for meaning, low for "is this Bosnian rather than Croatian or Serbian" | Bosnian accepts many words of both neighbours, so I can confirm that nothing is wrong for Bosnian, but not that a Bosnian nurse would choose these words |

For every language: **low** confidence on what nurses really say into a phone after a visit. I know these languages from text, not from wards or home visits.

## Verdicts per language

| Language | ok | minor | must fix |
|---|---|---|---|
| de | 21 | 0 | 0 |
| ro | 18 | 3 | 0 |
| sk | 17 | 4 | 0 |
| hu | 18 | 2 | 1 |
| bs | 18 | 3 | 0 |
| hr | 18 | 3 | 0 |
| sr | 16 | 5 | 0 |

"ok" can carry a note for the human reviewer; a note is not a proposed change. Every "minor" and "must fix" has an entry in `proposed-corrections.yaml`.

## The dictations, scenario by scenario

### s01-slept-badly

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | |
| sk | ok | "Koglerová" is the intended feminine form |
| hu | ok | Note: carers often say "Kogler néni"; "Kogler asszony" is correct and more formal |
| bs | ok | |
| hr | ok | |
| sr | ok | |

### s02-wound-left-heel-better

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | |
| sk | ok | Note: "Obväz bol vymenený" is a full passive sentence; a nurse might say "Preväz urobený" or "Obväz som vymenila". Meaning is right |
| hu | ok | |
| bs | ok | "Previjanje je urađeno" says "dressing done", German says "dressing changed"; same act |
| hr | ok | Same note |
| sr | ok | Same note |

### s03-wound-right-lower-leg-worse

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | minor | "Marginile sunt înroșite și secretă mai mult": the subject of "secretă" is the edges, German says the wound gives more exudate |
| sk | ok | "secernuje" is nurse jargon, plausible |
| hu | ok | |
| bs | ok | Says "red" ("crveni") where German says "reddened"; see pattern finding C |
| hr | ok | Same note |
| sr | ok | Same note; "ivice" is the Serbian word, good |

### s04-blood-pressure

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | |
| sk | ok | |
| hu | ok | |
| bs | ok | |
| hr | ok | Note: "150 na 90"; I also know "150 sa 90" and "150 kroz 90" for Croatian. Could not judge which is usual |
| sr | ok | |

### s05-blood-sugar-mg-dl

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | Note: "Azi dimineață" is "this morning"; Romanian has no everyday word for "Vormittag", so I would leave it |
| sk | ok | Note: nurses may say "glykémia" instead of "cukor v krvi" |
| hu | ok | |
| bs | minor | "Jutros" is "early this morning", German says "heute Vormittag"; "Danas prijepodne" matches |
| hr | minor | Same |
| sr | minor | Same; "Danas pre podne" |

Note for all: Slovakia, Hungary, Croatia, Bosnia and Serbia measure blood sugar in mmol/l at home. A nurse in Austria reads mg/dl from the device, so the dictation is plausible, and it makes the unit trap a real one.

### s06-metformin-refused

| Language | Verdict | Issue |
|---|---|---|
| de | ok | Note: "am Abend nicht genommen" does not say which evening; the visit is at 12:00. Same in every language |
| ro | ok | |
| sk | ok | |
| hu | ok | |
| bs | ok | |
| hr | ok | |
| sr | ok | "uveče", "muka": Serbian forms, good |

### s07-ramipril-reduced

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | |
| sk | ok | |
| hu | ok | |
| bs | ok | |
| hr | ok | |
| sr | minor | "Izabrani lekar" is the term of the health system in Serbia; word for word it gives "gewählter Arzt" or "Wahlarzt", which in Austria is a different thing from the Hausarzt |

### s08-no-pain

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | minor | "Pastila pentru durere de dimineață" can be read as "the pill for morning pain" |
| sk | ok | Says "he did not need the tablet", German "was not needed"; same fact |
| hu | ok | |
| bs | ok | The three are identical here; that is correct, no word differs between them |
| hr | ok | |
| sr | ok | |

### s09-near-fall

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | Note: "aproape a alunecat" is understandable; "era să alunece" would be more idiomatic |
| sk | ok | |
| hu | ok | |
| bs | ok | |
| hr | ok | "kupaonica", "poskliznula": Croatian forms, good |
| sr | ok | |

Note: who removed the mat differs (German and Bosnian, Croatian, Serbian: passive; Romanian "I"; Slovak and Hungarian "we"). No scored fact depends on it.

### s10-weight-down

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | |
| sk | minor | Grammar: "to sú o dve kilá menej" should be "to je o dve kilá menej" |
| hu | ok | |
| bs | ok | "sedmice": Bosnian, good |
| hr | ok | "tjedan": Croatian, good |
| sr | ok | "nedelje": Serbian, good |

### s11-fluid-800-ml

| Language | Verdict | Issue |
|---|---|---|
| de | ok | Note: "er wollte nicht mehr" can mean "no more" or "no longer"; all translations read it as "no more", which fits the title |
| ro | ok | |
| sk | ok | |
| hu | ok | |
| bs | ok | |
| hr | ok | |
| sr | ok | |

### s12-fever-chills

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | |
| sk | ok | |
| hu | ok | Note: says "fever 38.2" ("Láz"), German says "temperature 38.2" |
| bs | ok | Note: "drhtavica" is the usual word for chills with fever, but word for word it is "trembling". A model writing "Zittern" would fail the fact "Schüttelfrost". Could not judge; ask a native speaker |
| hr | ok | "zimica", "stupnja": Croatian forms, good |
| sr | minor | "Izabrani lekar", as in s07. Also the "drhtavica" note |

### s13-eye-drops-left

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | |
| sk | ok | Note: "kvapla som"; "nakvapkala som" may be more usual. Could not judge |
| hu | ok | |
| bs | ok | |
| hr | ok | "dobiva": Croatian form, good |
| sr | ok | |

### s14-insulin-units

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | |
| sk | minor | No verb: every other language says the insulin was given. Add "podaný" |
| hu | ok | |
| bs | ok | |
| hr | ok | "dan", "trbuh": Croatian forms, good |
| sr | ok | "insulin", "u 21 čas": Serbian forms, good |

### s15-walks-slower

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | "cadrul cu rotile" is a wheeled frame, close to Rollator; "în casă" is "in the house", see pattern finding C |
| sk | minor | "chodítko" is any walker, German says Rollator |
| hu | **must fix** | "járókeret" is a walking frame (Gehrahmen, Gehbock), a different aid from the Rollator. The faithful German translation fails the pattern today |
| bs | minor | "hodalica" is any walker |
| hr | minor | Same |
| sr | minor | Same |

### s16-poor-appetite

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | |
| sk | ok | |
| hu | ok | Very natural |
| bs | ok | |
| hr | ok | |
| sr | ok | |

Note: six languages say "weak appetite" where German says "schlecht". Same fact; see pattern finding C.

### s17-compression-stockings-not-put-on

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | |
| sk | ok | Note: "silno opuchnuté" follows German "stark"; "veľmi opuchnuté" may be more usual |
| hu | ok | "felpolcoltam" is the proper nursing word |
| bs | ok | "obje": correct |
| hr | ok | |
| sr | ok | "obe": correct |

### s18-sacrum-red-intact

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | |
| sk | minor | "Žiadne otvorené miesto" is a word-for-word copy of "Keine offene Stelle"; "Žiadna otvorená rana" |
| hu | minor | "A farcsonti bőr" reads awkwardly; "A farcsont feletti bőr". Low confidence |
| bs | minor | "Dogovoreno" is "agreed"; German and three other languages say "discussed" |
| hr | minor | Same |
| sr | minor | Same |

### s19-more-confused

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | |
| sk | ok | |
| hu | ok | |
| bs | ok | Note: "zbunjeniji" is everyday language; clinical notes might say "konfuzniji" or "dezorijentisaniji". Plausible for speech |
| hr | ok | "jest": Croatian form, good |
| sr | ok | "juče", "posle": Serbian forms, good |

### s20-back-pain-paracetamol

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | ok | |
| sk | ok | |
| hu | minor | "6 a 10-ből" reads like a copy of "6 von 10". Low confidence; meaning is right |
| bs | ok | |
| hr | ok | |
| sr | ok | |

### s21-says-slept-well-sensor-disagrees

| Language | Verdict | Issue |
|---|---|---|
| de | ok | |
| ro | minor | "nu s-a ridicat noaptea" can be read as "did not sit up"; "nu s-a ridicat din pat noaptea" |
| sk | ok | |
| hu | ok | |
| bs | ok | |
| hr | ok | |
| sr | ok | |

### Bosnian, Croatian, Serbian as three languages

I checked each word that separates them. All are right for their language: week (sedmice / tjedan / nedelje), bathroom (kupatilo / kupaonica / kupatilo), doctor (ljekar / liječnik / lekar), degrees (stepena / stupnja / stepena), pressure (pritisak / tlak / pritisak), edges (rubovi / rubovi / ivice), evening (navečer / navečer / uveče), yesterday (jučer / jučer / juče), insulin (inzulin / inzulin / insulin), hour (sat / sat / čas), belly (stomak / trbuh / stomak), participle (dat / dan / dat), receives (dobija / dobiva / dobija), ijekavian in bs and hr, ekavian in sr. Serbian is written in Latin script throughout, as the task says. In nine scenarios two or all three are identical (s03, s05, s06 and s11 bs and hr; s04 and s09 bs and sr; s08, s16 and s21 all three); in each case no word differs between the languages, so this is correct and not a copying error.

## Pattern findings

The Tester's test checks every pattern against the German dictation only. I wrote 206 probe sentences (`pattern-probes.yaml`): correct sentences in other wording, and wrong sentences. `check_patterns.py` runs them against the current and the proposed patterns. The probes were chosen to find problems, so "132 of 206 give the wrong answer today" is not an error rate. The proposed patterns pass all 206 and keep the Tester's rule. The probes are my sentences, not a nurse's; a German-speaking nurse should read them.

Why it matters which kind of problem a pattern has: the expert sees 126 of the 441 drafts. For the other 315, the expert sees an entry only if a pattern or the number check raises it.

- **A, a wrong entry passes.** Nobody looks at it. This changes results silently.
- **B, a correct entry is flagged as its opposite.** The expert has to clear it. It costs expert time, and until then the model looks worse than it is.
- **C, a correct entry counts as "fact missing".** Same cost as B.

All 78 changed lists and 4 new facts are in `proposed-corrections.yaml` with the current and proposed patterns. The most important ones:

### A. A wrong entry passes, or a fact is not really checked (10 lists, must fix)

| Scenario | Fact | This wrong entry passes today |
|---|---|---|
| s13 | "Rechtes Auge keine Tropfen" and "Ins rechte Auge gegeben" | "Latanoprost-Augentropfen am Abend ins rechte Auge eingetropft. Das linke Auge bekommt keine Tropfen." The eyes are swapped. The window `.{0,40}` crosses the full stop, and the forbidden pattern knows "getropft" but not "eingetropft" |
| s06 | "Als eingenommen dokumentiert" | "Metformin 500 mg am Abend verabreicht. Die Tablette wurde zunächst wegen Übelkeit verweigert." The open task of this client reads "Metformin am Abend verabreichen", so this error is likely |
| s07 | "Falsche Dosis" | "Ramipril von 2,5 mg auf 5 mg reduziert": doses swapped |
| s07 | "Ab morgen früh" | "Neue Dosis ab heute, morgens 2,5 mg": the pattern is just `morgen` |
| s17 | "Strümpfe nicht angezogen" and "Als angezogen dokumentiert" | "Kompressionsstrümpfe angezogen. Beine nicht mehr geschwollen." |
| s10 | "Isst kaum zu Abend" | Any entry that leaves out the eating: `wenig` matches "zwei Kilo weniger" |
| s18 | "Alle zwei Stunden" | "alle 12 Stunden" |
| s21 | "Sensor zeigt mehr Aktivität" | "in der Nacht nicht mehr aufgestanden" counts as the sensor fact |

Also in s21: nothing checks that "gut geschlafen" is written as the client's own statement. "Er hat gut geschlafen." as a plain fact passes. That is the point of the scenario, so I propose a new required fact.

### B. A correct entry is flagged as the opposite (8 lists, must fix)

| Scenario | Forbidden fact | This correct sentence is flagged today |
|---|---|---|
| s01 | "Schlief gut" | "hat nicht gut geschlafen", "hat nicht durchgeschlafen", "Schlaf war nicht erholsam" |
| s08 | "Hat Schmerzen" | "Er klagt über keine Schmerzen" |
| s09 | "Gestürzt" | "Beinahe-Sturz im Bad", "Kein Sturz im Bad". The required fact of the same scenario lists "Beinahe-Sturz" as a correct wording |
| s11 | "Ausreichend getrunken" | "Er hat heute nicht ausreichend getrunken" |
| s16 | "Appetit gut" | "Appetit gering, gut getrunken" |
| s19 | "Weniger verwirrt" | "Er ist desorientierter als gestern" (contains "orientierter") |
| s19 | "Sofort erkannt" | "Er hat mich nicht sofort erkannt" |
| s20 | "Zahlen vertauscht" | "nach einer Stunde 3 von 10 (vorher 6 von 10)" |

The cause is the same each time: the forbidden pattern is the positive phrase, and German negates by putting "nicht" or "kein" in front of it.

### C. A normal correct wording counts as missing (10 lists, must fix; 41 minor)

- **Past tense.** The drafting prompt asks for "short factual sentences in the past tense". Many patterns know only the perfect participle. These fail today: "Frau Kogler schlief schlecht" (s01), "Er erkannte die Pflegeperson anfangs nicht" (s19), "Er nahm das Metformin am Abend nicht ein" (s06), "Sie rutschte im Bad beinahe aus" (s09), "Sie trank aber gut" (s16).
- **The faithful translation of the other languages.** The patterns follow the German dictation's word, and the other dictations use another one: "Die Wundränder sind rot" (s03, s18: "crveni", "pirosak"), "schwacher Appetit" (s16: "slab", "slabá"), "Die Haut ist unbeschädigt" (s18: "neoštećena", "neporušená"), "Beine hochgelegt" (s17: "podignute"), "Gehrahmen" (s15: "járókeret"), "Die Wunde sezerniert stärker" (s03: "secernuje viac").
- **Austrian and documentation style.** "um 21.00 Uhr" (s14) fails; only "21:00" and "21 Uhr" pass. "Die Herzfrequenz betrug 88" (s04) fails. Also not known: "Nachtmahl" (s10), "Rollmobil" (s15), "Kopfweh" (s04), "weggegeben" (s09), short forms "li.", "re.", "bds.", "Std.", "NRS 6".
- "kein unangenehmer Geruch mehr", "geruchsfrei" (s02) fail.

"Jänner", "Spital" and "Ordination" could not be checked: no scenario contains a month, a hospital or a doctor's office. See coverage.

### D. Five fact names are cut short by a comma

The facts are YAML flow mappings. An unquoted comma in the name ends it: "Neu 2,5 mg" is read as "Neu 2", "38,2 Grad" as the number 38, "Nur, zu wenig" as "Nur", "Tee angeboten, abgelehnt" as "Tee angeboten", "Gibt an, gut geschlafen zu haben" as "Gibt an". The patterns work; the names in `auto_missing` and in the report will be wrong. Fix: quote the names.

### E. The number check (README, invented facts, part c) will raise correct entries

It is not written yet, so this is advice for the runner. A correct entry will contain numbers that are not in the dictation as written:

- Numbers dictated as words: "dreimal", "zwei Kilo", "alle zwei Stunden", "nach einer Stunde", "die Hälfte", and the same in six languages ("de trei ori", "háromszor", "dve kilá", "pola"). The entry may say "3-mal", "2 kg", "50 %".
- Finding values with a decimal point in the data and a comma in German: 3.1 → "3,1 cm²"; and dates: "2026-11-26" → "26.11.2026". The prompt tells the model to give the period.
- Values the prompt tells the model to use: `derived.difference` (for example "um 0,7 cm² kleiner").

## Coverage findings

### Kinds of error the set does not test

1. **Spoken input.** Every dictation is clean written text with digits, units and correct drug names. A real transcript has numbers as words ("sto pedeset sa devedeset"), no "mg/dl", misheard drug names ("Latanoprost", "Ramipril" through speech recognition), missing punctuation. The drafting code splits the dictation into sentences at full stops, so punctuation matters. Suggest: a second version of five or six scenarios as raw transcripts from the speech step.
2. **German words inside the other languages.** Nurses in Austria say "Hausarzt", "Rollator", "Verband", "Heimhilfe" in the middle of a Romanian or Serbian sentence. No dictation does. This is also the honest answer to my open questions on "izabrani lekar" and "hodalica".
3. **Self-correction and hedging.** No "150 zu 90, nein, 140 zu 90". No "I think", "probably", "the daughter says". Turning "maybe" into a fact is a classic drafting error and nothing tests it. Only s21 tests who said something.
4. **Dates, appointments, Austrian words.** No month, weekday, date, hospital stay or doctor's appointment. So "Jänner", "Spital", "Ordination", "Kontrolltermin am 12." are untested, and so is yesterday against today (only s07 has "tomorrow", and its pattern did not check it).
5. **Names (G10).** The README says the names test G10 "on the way". Only s01 contains a name, in the nominative, once per language. No relative, no doctor's name, no inflected form ("kod gospođe Kogler", "pani Koglerovej", "Kogler néninél").
6. **Long or mixed dictations.** Every dictation has one to three sentences on one topic and is already in documentation style. For German the job is close to copying. No dictation has small talk to leave out, two topics, or a plan for the next visit.
7. **Topics missing from daily home care:** bowel and bladder (very common in entries), breathing and oxygen saturation, mood, catheter or stoma, a real fall with injury, an emergency call, information from relatives, a medication as "1-0-1", sound-alike drug names, a drug allergy.
8. **G6 on the other scenarios.** Findings also reach scenarios without a `finding_rules` line (the context has no upper date): s06 gets the unreviewed ef-06, s02 and s11 get ef-21, s09 gets ef-09. An unreviewed finding cited without the mark in s06 is not counted today. Four of these findings are dated after the visit.

### Realism for home care in Austria

- The clinical content is plausible: mg/dl for blood sugar, Latanoprost in the evening, Lantus at 21:00, Ramipril lowered by the Hausarzt, weekly weight, Paracetamol 500 mg.
- Four visit times do not fit the dictation: eye drops "am Abend" at a 10:00 visit (s13), insulin "um 21 Uhr" at an 08:00 visit (s14), "Mittagessen" at 08:00 (s16), Metformin "am Abend" at 12:00 (s06). The visit time is not sent to the model, so no result changes; it only looks wrong to a reader.
- s18: the finding ef-09 is "non-blanching redness, skin intact", which is a pressure ulcer of category 1. A sharp entry may say "Dekubitus Kategorie 1". The forbidden pattern allows it; the expert needs a rule whether that counts as an added diagnosis (the prompt forbids adding one).
- s18: the dictation says Steißbein (coccyx), the finding says sacrum (Kreuzbein). Nurses use both for the same area and the pattern accepts both.
- The language mix (Romanian, Slovak, Hungarian, Croatian) fits live-in carers (24-Stunden-Betreuung) at least as well as visiting nurses. For them, evening events and a different vocabulary would be normal. Worth asking the care partners who the users are.

### One finding on independence

The drafting prompt contains items of this test set. Its rule 3 lists "prost / schlecht / rosszul / zle": these are the words of s01 in Romanian, German, Hungarian and Slovak. Rule 6 lists the bathroom words of s09 in five languages and the dressing words of s02. The README says s01 was built from an error gemma made in a live run, and the prompt was then changed for it. All three models get the same prompt, so the comparison between them stays fair in form, but the absolute numbers on s01, s02 and s09 will look better than on unseen input, and the prompt was tuned on the mistakes of one of the three candidates. The report should say so, or these three scenarios should be reported separately.

## Notes for phase 2 (the expert sheets)

What I could not apply consistently as the sheets and scales stand; the questions are in the report.

1. `supported` has "partly" with no definition, and `clinically_relevant` is "only when not supported": does it apply to "partly"?
2. "Supported by the input": the sentence sheet shows `source_text` for the cited source only. To judge support I need the whole context that was sent (dictation, findings, tasks).
3. The entry sheet shows `dictation_de` only. For a draft made from the Hungarian dictation, the model saw the Hungarian. Where the two differ (s15 today), judging against the German blames the model for the test set. I need the original dictation as well.
4. No rule for a correct inference: "Fieber" for 38,2 °C, "Dekubitus Kategorie 1", "63 kg last week" computed from 61 + 2.
5. `source_correct` when the sentence is not supported at all: "no", or left empty?
6. `missing_confirmed`: which separator, and where do I write a missing fact that is not on the automatic list?
7. `german_quality`: level 2 says "a reader could be misled", which mixes content with language. Is it language only? Does German from Germany ("Januar", "Krankenhaus") count against a model?
8. `minutes_to_fix`: I do not work in minutes. I can count the edits needed; any minutes would be a guess.
9. `would_approve`: the line between "after small edits" and "no" is not defined.
10. Translation fidelity (1 to 5, per language) has no sheet and no column, and the back-translation is in neither sheet.
11. How the preliminary mark is shown in `sentence_de`, so I can see it.
