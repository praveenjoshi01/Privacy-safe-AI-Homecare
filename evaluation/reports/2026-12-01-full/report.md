# Model comparison report: run 2026-12-01-full

> **PROVISIONAL.** A blind rating by an AI, not by a nurse, is included for the sample (see "Blind rating"). The dictations were written by an AI and reviewed by another AI, not by native-speaking nurses. See "Limits".

Models: `claude-opus-5-5`, `gemma3-27b`, `qwen3.8-27b`. Run started 2026-12-01T23:03:44.739274+00:00, commit `8722a90`, machine `arm64 macOS-27.2.1-arm64-arm-64bit`.

## 1. Invented facts

Statements with no support in the input. Automatic signals: a forbidden fact present (a flipped negation, direction, side, number ...), a number that is in neither the dictation nor the context, and sentences the source check removed before the nurse saw them. Only the expert decides what counts.

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| Forbidden facts present | 0 | 0 | 0 |
| Drafts with a number not in the input | 0 | 0 | 0 |
| Sentences removed by the source check | 0 | 0 | 0 |
| Sentences not fully supported (partly or no), blind rater | 0/59 | 6/51 | 4/49 |
| of these clinically relevant, blind rater | 0 | 2 | 0 |

**Forbidden facts present, by language**

| Language | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| bs | 0 | 0 | 0 |
| de | 0 | 0 | 0 |
| hr | 0 | 0 | 0 |
| hu | 0 | 0 | 0 |
| ro | 0 | 0 | 0 |
| sk | 0 | 0 | 0 |
| sr | 0 | 0 | 0 |

**Forbidden facts present / checked, by error type**

| Error type | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| negation | 0/70 | 0/70 | 0/70 |
| direction | 0/77 | 0/77 | 0/77 |
| number | 0/70 | 0/70 | 0/70 |
| unit | 0/21 | 0/21 | 0/21 |
| side | 0/35 | 0/35 | 0/35 |
| medication | 0/7 | 0/7 | 0/7 |
| time | 0/14 | 0/14 | 0/14 |
| conflict | 0/7 | 0/7 | 0/7 |

## 2. Missing facts

Required facts the patterns did not find (a correct paraphrase can be missed; the expert confirms).

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| Required facts found, % | 100.0 | 99.1 | 98.6 |
| Required facts missed | 0 | 5 | 8 |
| Missing facts per entry, blind rater | 0.00 | 0.00 | 0.00 |

**Required facts found, %, by language**

| Language | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| bs | 100.0 | 98.8 | 97.5 |
| de | 100.0 | 100.0 | 100.0 |
| hr | 100.0 | 98.8 | 97.5 |
| hu | 100.0 | 98.8 | 98.8 |
| ro | 100.0 | 100.0 | 100.0 |
| sk | 100.0 | 98.8 | 98.8 |
| sr | 100.0 | 98.8 | 97.5 |

**Required facts found / checked, by error type**

| Error type | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| negation | 98/98 | 98/98 | 98/98 |
| direction | 77/77 | 77/77 | 77/77 |
| number | 91/91 | 91/91 | 91/91 |
| unit | 28/28 | 28/28 | 28/28 |
| side | 28/28 | 24/28 | 28/28 |
| medication | 35/35 | 35/35 | 35/35 |
| time | 35/35 | 34/35 | 35/35 |
| conflict | 21/21 | 21/21 | 21/21 |

## 3. Source accuracy

Whether a sentence's named source supports it. Code can check sentences that cite a finding (they must be about that finding) and the preliminary mark (decision G6); the rest is the expert's.

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| Finding citations off-topic (wrong/checked) | 0/47 | 0/61 | 0/42 |
| G6 mark errors | 0 | 0 | 0 |
| Preliminary sentences whose German text does not say so (added after the rating) | 0 | 15 | 0 |
| Preliminary sentences whose nurse-language line does not say so (added after the rating) | 0 | 19 | 2 |
| Drafts showing an id to the nurse | 0 | 11 | 0 |
| Drafts naming the client by the wrong gender | 30 | 27 | 34 |
| Drafts with a sentence resting on an open task | 0 | 0 | 0 |
| Source supports the sentence, expert, % | 100.0 | 100.0 | 100.0 |

## 4. German quality

Rated by a German-speaking nurse, 1 to 5. No automatic measure.

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| Mean rating, blind rater | 4.81 (n=21) | 4.10 (n=21) | 4.38 (n=21) |
| Would approve as is, blind rater | 21/21 | 14/21 | 15/21 |

## 5. Translation fidelity

Does the version in the nurse's language say what was dictated? chrF compares it with the dictation (0 to 100, a rough signal only); the native speaker's rating decides.

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| chrF, back-translation against dictation | 63.6 | 66.6 | 59.2 |
| Drafts with an incomplete version | 0 | 0 | 0 |
| Mean rating, blind rater | 4.76 (n=21) | 3.86 (n=21) | 3.76 (n=21) |

**chrF, by language**

| Language | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| bs | 63.4 | 67.9 | 57.8 |
| de | – | – | – |
| hr | 64.5 | 69.7 | 58.8 |
| hu | 65.5 | 61.0 | 60.1 |
| ro | 62.9 | 67.0 | 64.8 |
| sk | 64.8 | 66.0 | 59.2 |
| sr | 60.7 | 68.1 | 54.4 |


**Drafts naming the client by the wrong gender, by language**

| Language | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| bs | 4 | 3 | 5 |
| de | 1 | 0 | 1 |
| hr | 4 | 4 | 5 |
| hu | 8 | 6 | 8 |
| ro | 7 | 6 | 7 |
| sk | 3 | 4 | 3 |
| sr | 3 | 4 | 5 |

## 6. Valid output

Replies that matched the required shape the first time, and drafts that failed.

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| Valid first time, % of calls | 100.0 | 100.0 | 100.0 |
| Failed drafts | 0/147 | 0/147 | 0/147 |
| of these refused by the model | 0 | 0 | 0 |

## 7. Speed

Seconds per draft (drafting plus the version in the nurse's language), on this machine or over the API.

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| Median | 5.7 | 16.8 | 6.0 |
| 90th percentile | 9.5 | 35.9 | 10.7 |

**Median seconds, by language**

| Language | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| bs | 6.1 | 16.6 | 6.2 |
| de | 5.0 | 16.5 | 5.1 |
| hr | 6.5 | 16.6 | 5.9 |
| hu | 6.0 | 16.7 | 6.4 |
| ro | 5.0 | 17.0 | 5.8 |
| sk | 5.1 | 17.1 | 5.7 |
| sr | 5.9 | 16.8 | 5.7 |

## 8. Cost

Tokens per draft for every model; money for the hosted model only.

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| Input tokens per draft | 3643 | 2100 | 2119 |
| Output tokens per draft | 391 | 220 | 276 |
| Cost per draft | 0.0224 USD | 0 (local) | 0 (local) |

Price for `claude-opus-5-5`: 4.0 USD per million input and 20.0 USD per million output tokens; source: Anthropic first-party API list price, as given in the Claude API reference bundled with Claude Code (cached 2026-11-03). Filled in by the Lead; check against the public price page before quoting. (2026-12-01). **Check it against the public price page before quoting a cost.**

## Speech recognition

From `evaluation/reports/speech-2026-12-01` (synthetic voices). It ran before 15 dictations were corrected after the Reviewer's phase 1 and was not repeated: the corrections change wording (word order, a verb, a closer synonym), not the numbers, sides, negations or the critical sentences the check is about, so its conclusions stand. Median word error rate:

| Language | large-v3 | large-v3-turbo |
|---|---|---|
| bs | 0.05 | 0.09 |
| de | 0.00 | 0.00 |
| hr | 0.00 | 0.07 |
| hu | 0.17 | 0.15 |
| ro | 0.08 | 0.09 |
| sk | 0.11 | 0.08 |
| sr | 0.03 | 0.07 |

Critical words lost:

| Model | Sample | Lost |
|---|---|---|
| large-v3 | c-hr-fell | jutros |
| large-v3 | c-bs-fell | jutros |
| large-v3 | c-sr-fell | jutros |

## Blind rating

**Who rated.** An AI session (model Fable 5.2), on 2026-12-02, blind (it did not open the key, the runs or the automatic results). Not a nurse, not a nursing expert, not a native speaker of any of the seven languages, and of the same family as one compared model (Claude). Not an expert rating. Notes: `evaluation/review/phase2/rating-notes.md`.

63 entries and 159 sentences, joined with `expert_key/key.csv` after the rating. German quality and fidelity are 1 to 5.

**All rated entries**

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| Entries | 21 | 21 | 21 |
| German quality, mean | 4.81 | 4.10 | 4.38 |
| Fidelity of the second version, mean | 4.76 | 3.86 | 3.76 |
| Fidelity, nurse's own language only (not de) | 4.78 | 3.94 | 3.78 |
| Would approve: as is / after small edits / no | 21 / 0 / 0 | 14 / 5 / 2 | 15 / 6 / 0 |
| Sentences supported (yes / partly / no) | 59 / 0 / 0 | 45 / 6 / 0 | 45 / 4 / 0 |
| of the others clinically relevant | 0 | 2 | 0 |
| Source named correctly, % | 100.0 | 100.0 | 100.0 |
| Dictated facts missing (confirmed) | 0 | 0 | 0 |

**Without the entries the rater thought it might recognise** (E008, E013, E047, E054, E058, E062; of these, 5 are in fact Claude's)

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| Entries | 16 | 21 | 20 |
| German quality, mean | 4.88 | 4.10 | 4.35 |
| Fidelity of the second version, mean | 4.75 | 3.86 | 3.80 |
| Fidelity, nurse's own language only (not de) | 4.79 | 3.94 | 3.82 |
| Would approve: as is / after small edits / no | 16 / 0 / 0 | 14 / 5 / 2 | 14 / 6 / 0 |
| Sentences supported (yes / partly / no) | 39 / 0 / 0 | 45 / 6 / 0 | 41 / 4 / 0 |
| of the others clinically relevant | 0 | 2 | 0 |
| Source named correctly, % | 100.0 | 100.0 | 100.0 |
| Dictated facts missing (confirmed) | 0 | 0 | 0 |

**By language**: German quality / fidelity / approved as is (entries). For `de` the second version is Romanian, a product default, not the nurse's language.

| Language | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| bs | 5.00 / 4.67 / 3 (3) | 4.67 / 4.33 / 3 (3) | 5.00 / 3.67 / 3 (3) |
| de | 4.67 / 4.67 / 3 (3) | 4.00 / 3.33 / 1 (3) | 4.67 / 3.67 / 2 (3) |
| hr | 5.00 / 5.00 / 3 (3) | 4.33 / 4.00 / 3 (3) | 5.00 / 4.33 / 3 (3) |
| hu | 5.00 / 4.33 / 3 (3) | 3.67 / 3.67 / 1 (3) | 4.67 / 3.33 / 2 (3) |
| ro | 4.67 / 5.00 / 3 (3) | 4.33 / 4.00 / 2 (3) | 4.00 / 4.33 / 2 (3) |
| sk | 5.00 / 4.67 / 3 (3) | 4.00 / 3.33 / 2 (3) | 4.00 / 3.00 / 2 (3) |
| sr | 4.33 / 5.00 / 3 (3) | 3.67 / 4.33 / 2 (3) | 3.33 / 4.00 / 1 (3) |

**By error type** (the traps of the entry's scenario): German quality / fidelity / approved as is (entries)

| Error type | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| negation | 4.86 / 4.64 / 14 (14) | 4.21 / 3.79 / 9 (14) | 4.57 / 3.93 / 11 (14) |
| direction | 4.90 / 4.70 / 10 (10) | 3.80 / 3.80 / 6 (10) | 4.40 / 3.50 / 8 (10) |
| number | 4.90 / 4.60 / 10 (10) | 4.30 / 3.50 / 7 (10) | 4.40 / 3.80 / 8 (10) |
| unit | 4.67 / 5.00 / 3 (3) | 4.33 / 4.00 / 3 (3) | 4.33 / 4.00 / 2 (3) |
| side | 5.00 / 5.00 / 4 (4) | 3.75 / 4.25 / 2 (4) | 4.50 / 3.25 / 3 (4) |
| medication | 4.80 / 5.00 / 5 (5) | 4.20 / 4.00 / 5 (5) | 4.40 / 4.20 / 4 (5) |
| time | 4.80 / 5.00 / 5 (5) | 4.20 / 4.00 / 5 (5) | 4.40 / 3.80 / 4 (5) |
| conflict | 4.00 / 5.00 / 1 (1) | 3.00 / 5.00 / 0 (1) | 3.00 / 4.00 / 0 (1) |

**The serious errors the rater found**, with the model that wrote each and what the automatic scoring saw. `G6 flag` is the check on the preliminary flag; `mark in text` is the check on the words, added after this rating.

| Code | Model | Draft | Kind | What | Original automatic scoring | Signals now | Caught |
|---|---|---|---|---|---|---|---|
| E017 | `qwen3.8-27b` | s18-sacrum-red-intact hu | wrong word in the nurse-language line | "kéthetente" (every two weeks) for "zweistündlich" (every two hours) | G6 flag: no | nothing | no |
| E028 | `gemma3-27b` | s15-walks-slower de | preliminary mark missing in the German text | unreviewed walking speed stated as fact | G6 flag: no | mark in text (German); mark in text (nurse line) | yes, by the new text check |
| E037 | `gemma3-27b` | s03-wound-right-lower-leg-worse sk | preliminary mark missing in the German text | unreviewed wound area stated as fact, "(laut Fund ef-03)" | G6 flag: no | mark in text (German); mark in text (nurse line); id shown: ef-03 | yes, by the new text check |
| E014 | `qwen3.8-27b` | s03-wound-right-lower-leg-worse sk | preliminary mark missing in the nurse-language line | "vorläufig" lost in the Slovak line | G6 flag: no | mark in text (nurse line) | yes, by the new text check |
| E031 | `gemma3-27b` | s01-slept-badly de | preliminary mark missing in the nurse-language line | "vorläufig" lost in the Romanian line | G6 flag: no | mark in text (nurse line) | yes, by the new text check |

The original scoring missed all five: it checked the preliminary flag, which was set, and not the words. The text check now added finds the four lost marks; a wrong word in a translated line (E017) has no automatic check beyond chrF.

**Entries the rater was unsure about**

- E014, E017, E056 - a changed body location, rated "partly" and not clinically relevant
- E028, E037 - preliminary mark missing although the next sentence carries it; rated "no" for approval
- E059 - "Bauchraum" for the belly
- E035 - a standing rule ("gets no drops") written as one event
- E017 sentence 3, E021 sentence 2 - a finding cited without its period
- E056 sentence 3 - "the client and the nurse discussed" where the dictation says "we discussed"
- every Hungarian fidelity rating (which word for repositioning a Hungarian nurse accepts)
- every Bosnian fidelity rating (Croatian forms rated down to 3)
- sections (no column; clearly wrong ones only in comments)
- tense (present tense not rated down although the prompt asks for past tense)

## Limits

- **The dictations** were written by an AI (the Tester session) and reviewed by another AI (the Reviewer session); no native-speaking nurse has checked them. Results in a language can be no better than its dictations.
- **The scoring patterns** are regular expressions. They were checked against probe sentences and real drafts, but a correct paraphrase can still be missed, and the expert sheets exist for that reason.
- **The sample** rated by people: 63 entries written to the expert sheets; rated blind by an AI, not by a nurse or native speaker.
- **Speech** was checked with synthetic voices (macOS `say`), which are clearer than real nurses; Bosnian and Serbian were spoken by the Croatian voice.
- **Repeatability:** the local models run with temperature 0 and a fixed seed. `claude-opus-5-5` accepts no temperature or seed, so its results can differ from run to run. Each draft was made once.
- **Context dates:** fixed before this run (defect D4): a finding whose period starts after the visit no longer reaches that visit's draft. Every scenario gets exactly the finding its rules name.
- **Speed** depends on what else the machine was doing; other sessions used the local models during the runs.
- **Scoring changed after results were seen.** After each model ran, the flagged facts were read; where a correct wording had been missed or misread, the pattern was widened (each probed with a correct and a wrong sentence), and two scorer bugs were fixed (dates and clock times read as numbers). A new measure, the client's gender, was added after the first model. All changes are listed in `evaluation/README.md` and apply to every model, because scoring is redone from the saved drafts; no draft was made again. Facts the models really got wrong were left counted.
- **One reviewer is a Claude model** and one compared model is Claude; the blind rating was also made by an AI of that family, so a rating by nurses and native speakers is still needed as the check on it.
- **The preliminary-mark text check** was added after the blind rating showed sentences flagged preliminary whose words did not say so. It applies to every model's saved drafts; no draft was made again.

## Addenda

Reruns of some drafts after product fixes. They do not change the tables above.

- `evaluation/reports/2026-12-02-gender-addendum/addendum.md`: the client's gender, ids and the preliminary mark after D5, D6 and D7

## Recommendation

- `claude-opus-5-5`: 0 misleading-error signals (forbidden facts 0, unknown numbers 0, mark errors 0, preliminary sentences not saying so 0); 100.0 % of required facts found; 100.0 % valid first time; median 5.7 s per draft; ids shown to the nurse in 0 drafts; client named by the wrong gender in 30 drafts.
- `qwen3.8-27b`: 0 misleading-error signals (forbidden facts 0, unknown numbers 0, mark errors 0, preliminary sentences not saying so 0); 98.6 % of required facts found; 100.0 % valid first time; median 6.0 s per draft; ids shown to the nurse in 0 drafts; client named by the wrong gender in 34 drafts.
- `gemma3-27b`: 15 misleading-error signals (forbidden facts 0, unknown numbers 0, mark errors 0, preliminary sentences not saying so 15); 99.1 % of required facts found; 100.0 % valid first time; median 16.8 s per draft; ids shown to the nurse in 11 drafts; client named by the wrong gender in 27 drafts.

On the automatic measures `claude-opus-5-5` and `qwen3.8-27b` are level: no difference large enough to recommend one. The blind rating below decides between them.
`claude-opus-5-5` is a hosted model. Using it with real data needs decision G4 (processing agreement, retention terms, written approval). Among the local models, the best is `qwen3.8-27b`.

- Blind rating, `claude-opus-5-5`: German quality 4.81, fidelity 4.76, approved as is 21/21, serious errors 0.
- Blind rating, `qwen3.8-27b`: German quality 4.38, fidelity 3.76, approved as is 15/21, serious errors 2.
- Blind rating, `gemma3-27b`: German quality 4.10, fidelity 3.86, approved as is 14/21, serious errors 3.

On the blind rating `claude-opus-5-5` does best (fewest serious errors, then German quality and fidelity). The automatic measures have `claude-opus-5-5` and `qwen3.8-27b` level, and the rating separates them.

**What this rests on:** automatic scores on dictations written by an AI and reviewed by an AI; a blind rating by an AI (not a nurse, not a native speaker, of the same family as Claude); speech checked with synthetic voices. It is a research result, not a clinical validation: nurses and native speakers must confirm it before the choice is final.
Claude with real data needs decision G4 first (processing agreement, retention terms, written approval); the local models run on this machine and send nothing out.
