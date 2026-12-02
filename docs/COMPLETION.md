# Completion report: MVP phase

Date: 2026-12-02. Status: milestones M0 to M8 are done. M7 (the model comparison) is done as "AI-reviewed": no nurse and no native speaker has checked anything yet. All data is synthetic.

This document says what was built, what was found, what the result does not show, and what comes next. Details are in the documents it links to.

## 1. What was built

Our part of the project is nursing documentation and shift handovers. The MVP does this, end to end:

1. A nurse dictates in their own language (German, Romanian, Slovak, Hungarian, Bosnian, Croatian or Serbian), by typing, by recording or by choosing an audio file.
2. Speech is transcribed on the machine (Whisper large-v3-turbo). The audio is never kept.
3. A language model drafts the German entry from the dictation and from what is known about the client: sensor findings, wound findings, open tasks, earlier approved entries.
4. Every sentence names its source. A sentence with no valid source is removed before the nurse sees it. A sentence that rests on an unreviewed finding says so in its text.
5. The nurse reads the draft beside a version in their own language, edits it, and approves or discards it. Nothing enters the record before the nurse approves; the database enforces this, not only the application.
6. The next nurse gets a handover built only from approved entries and acknowledges it.
7. Every action is written to an audit log. Logs contain no dictated text.

How it is built:

- **Replaceable parts.** Speech, language model, record store, finding source and audit log each sit behind an interface and are chosen in `backend/config.yaml`. The FHIR R4 mapping lives in one file. A test enforces the import rule. See [SPEC.md](SPEC.md) and [CONTRACT.md](CONTRACT.md).
- **Three models compared.** `gemma3:27b` and `qwen3.8:27b` run locally through Ollama; `claude-opus-5-5` runs through the Anthropic API and receives synthetic data only (decision G3).
- **Storage.** FHIR R4 resources as JSON in Postgres. See [storage.md](storage.md).
- **Interface.** React and TypeScript: sign-in, visit list, visit page, dictation, review, handover, model comparison, audit log. See [demo-script.md](demo-script.md).
- **Tests.** 541 backend tests pass, with 2 expected failures for the known limit on third-party names; 29 interface tests pass. The business outcomes BO1 to BO8 and the governance decisions G3 and G5 to G10 are written as scenarios in `features/`. 40 mutation checks confirm that the scenarios fail when a rule is broken on purpose.
- **Live check.** Every business scenario was run on a real local model (`gemma3:27b`): 71 passed, 1 skipped, 3 expected failures.

## 2. The model comparison

21 scenarios in 7 languages give 147 drafts per model (441 in all). The full report is [report.md](../evaluation/reports/2026-12-01-full/report.md).

### Automatic measures (frozen run of 2026-12-01)

| Measure | Claude Opus 5.5 | gemma3:27b | qwen3.8:27b |
|---|---|---|---|
| Required facts found | 100% | 99.1% | 98.6% |
| Forbidden facts present (flipped negation, side, number, unit, medication) | 0 | 0 | 0 |
| Drafts with a number that is not in the input | 0 | 0 | 0 |
| Preliminary sentences whose German text does not say so | 0 | 15 | 0 |
| Preliminary sentences whose nurse-language line does not say so | 0 | 19 | 2 |
| Drafts showing an internal id to the nurse | 0 | 11 | 0 |
| Drafts naming a male client as female | 30 | 27 | 34 |
| Valid output on the first try | 100% | 100% | 100% |
| Median seconds per draft | 5.7 | 16.8 | 6.0 |
| Cost per draft | about 0.022 USD | none | none |

### Blind rating (63 entries, 21 per model, 159 sentences)

The rater did not know which model wrote which entry. The rater was an AI session, not a nurse.

| Measure | Claude Opus 5.5 | gemma3:27b | qwen3.8:27b |
|---|---|---|---|
| German quality (1 to 5) | 4.81 | 4.10 | 4.38 |
| Fidelity of the nurse-language version (1 to 5) | 4.76 | 3.86 | 3.76 |
| Would approve as is / after small edits / no | 21 / 0 / 0 | 14 / 5 / 2 | 15 / 6 / 0 |
| Sentences not fully supported (partly or no) | 0 of 59 | 6 of 51 | 4 of 49 |
| of these clinically relevant | 0 | 2 | 0 |
| Sentences with no support at all | 0 | 0 | 0 |
| Dictated facts missing from the entry | 0 | 0 | 0 |
| Clinically serious errors | 0 | 3 | 2 |

### Recommendation

`claude-opus-5-5` does best: level with `qwen3.8:27b` on the automatic measures and clearly ahead on the blind rating. It is a hosted model, so it may receive real data only after decision G4 is signed off. Until then the default is the best local model, `qwen3.8:27b`, which is close to `gemma3:27b` on quality and about three times faster.

## 3. Findings

### 3.1 Sentences not fully supported

Ten of 159 rated sentences were "partly" supported: the core is in the dictation or the context, but the sentence changes or adds something. None was unsupported. They fall into these kinds:

- **An unreviewed finding stated as fact** (gemma, 2 sentences, entries E028 and E037). The only kind rated clinically relevant. The model had flagged the sentence as preliminary, but the words did not say so. Fixed in the product (D7 below).
- **A changed body location or action.** "Shin" for the lower leg; "Kreuzbein" where the nurse said the tailbone; "legs positioned" for "legs raised" (qwen, 3 drafts); "heel" turned into "Fußfessel" (gemma, 4 drafts).
- **A finding given without its source and date**, so that it reads as seen today.
- **A changed meaning of one phrase.** "Almost slipped" written as "did not fall, but almost fell in the bathroom" (qwen, 5 drafts); "in the evening" dropped once (gemma).

### 3.2 The five clinically serious errors

| Entry | Model | Where | What |
|---|---|---|---|
| E017 | qwen | Hungarian line | "every two weeks" for the German "every two hours" (repositioning) |
| E028 | gemma | German text | Unreviewed walking speed stated as fact |
| E037 | gemma | German text | Unreviewed wound area stated as fact |
| E031 | gemma | Romanian line | The preliminary mark of the German sentence is missing |
| E014 | qwen | Slovak line | The preliminary mark of the German sentence is missing |

Three of the five are only in the version the nurse reads in their own language. That version is what a nurse with limited German relies on, so it is the weakest point of the product: 5 of 63 entries were rated 2 of 5 on fidelity and 9 were rated 3.

Four of the five are now prevented by code (D7). E017 is a plain translation error; no automatic check catches it.

### 3.3 Defects found and fixed in this phase

| No. | Defect | Fix |
|---|---|---|
| D1 | The author's name reached the model when a handover was built | Authors and approvers are masked like the client |
| D2 | The Postgres store let a person other than the author approve | Database constraint |
| D3 | A care task was accepted as the source of a sentence | Tasks are no longer valid sources |
| D4 | Findings dated after the visit reached that visit's draft | Filtered by the visit date |
| D5 | Male clients were written as "die Klientin" in 27 to 34 of 77 drafts per model | The client's gender is stored (FHIR `Patient.gender`) and given to the model |
| D6 | Internal ids such as `ef-21` appeared in sentences (gemma, 11 drafts) | Ids and their fragments are removed by code |
| D7 | A preliminary sentence did not always say so in its words | Code adds the mark in German and in the nurse's language |

A rerun of 77 drafts per model after D5, D6 and D7 ([addendum](../evaluation/reports/2026-12-02-gender-addendum/addendum.md)): wrong gender 30 / 27 / 34 → 0 / 0 / 0; ids shown by gemma 11 → 0; preliminary mark missing → 0 for every model. Nothing else got worse. The handover was checked live on both local models in Hungarian and Romanian: the gender is right.

Smaller fixes: audio in mp4 format gave an empty transcript; a "ro:" prefix appeared in transcripts; Whisper contacted its download server at start (it now reads local files only); gemma once invented a disagreement line in a handover (a check now compares by topic).

### 3.4 Other findings

- **The automatic scoring missed all five serious errors.** The preliminary flag was set, so the measure passed; only the words were missing. A text check was added after the rating. This is the main reason a human rating is needed.
- **Speech recognition** (synthetic voices): median word error rate is 0.00 for German, 0.03 to 0.09 for Bosnian, Croatian, Romanian and Serbian, and 0.08 to 0.17 for Slovak and Hungarian. Both Whisper models lose meaning in some Slovak sentences and garble "mg/dl". The larger model lost "this morning" in three samples. The review screen shows the transcript ("What the system heard") so the nurse can catch this.
- **Speed.** A draft takes about 6 seconds on Claude or qwen and about 17 seconds on gemma when the machine is free. In the interface a full draft with the nurse-language version takes about a minute on a local model.
- **Cost.** Claude cost about 0.022 USD per draft; the whole run about 3.30 USD.

## 4. Limitations

**Of the evidence**

- The test dictations were written by an AI and reviewed by another AI. No native-speaking nurse has checked them. A result in a language can be no better than its dictations.
- The blind rating was made by an AI of the Claude family, and one of the three rated models is Claude. The rater guessed "possibly Claude" for 6 entries and was right for 5. Same-family bias is possible.
- Speech was checked with synthetic voices, which are clearer than real nurses. Bosnian and Serbian were spoken by the Croatian voice. No accent, dialect, background noise or phone microphone was tested.
- Each draft was made once. Claude accepts no temperature or seed, so its results can differ between runs.
- Some scoring patterns were widened after results were seen. Every change is listed in `evaluation/README.md` and applies to all models.
- The marker words used to check the preliminary mark in the nurse languages were written by an AI.
- It is a research result, not a clinical validation.

**Of the product**

- Names of third parties in a dictation (relatives, doctors) are not recognised, so they are not replaced before the text reaches the model. This blocks real data on a hosted model.
- An error in the nurse-language version (such as E017) is caught only by the nurse reading it. A nurse who cannot read the German cannot compare the two.
- The entry template (sections and wording) is a placeholder, and so is the list of languages.
- English was added as a dictation language after the comparison (2026-12-02). It is not part of the evaluation: no test dictations, no rating and no speech check exist for it. One live draft on `qwen3.8:27b` was checked by the Lead.
- Findings come from fixture files in an agreed format ([finding-format.md](finding-format.md)). There is no live connection to the partners' sensor and wound systems.
- Sign-in is a demo: four fixed users with passwords in a file. There is no connection to a real identity system.
- The roles (G12: nurse, reviewer, admin) are a first proposal and are not signed off.
- The audit log is not emptied by `make seed` and shows only the latest 200 records.
- It runs on one machine (M5 Pro, 64 GB). Nothing was tested with several nurses at once or on a server.
- The microphone was not tested by hand, and Claude was not walked through in the browser (step 6b of the demo script). Both are with the owner.

## 5. Future work

**Before any real data**

1. Sign-off on G4 (real data to a hosted model), G7 (audio is never kept) and G12 (roles) by the data protection lead.
2. Recognise and replace third-party names in a dictation.
3. Rotate the Claude API key; it appeared in a session transcript.
4. Real sign-in and access per client.

**To confirm the results**

5. A rating of the 63-entry sample by nurses and native speakers. The sheets are ready in `evaluation/reports/2026-12-01-full/expert/`.
6. A review of the test dictations by native-speaking nurses.
7. Speech recognition on real recordings: real nurses, accents, a phone, a noisy room.
8. Repeat the comparison with several runs per draft and with the fixes D5 to D7 in the frozen run.

**To improve the product**

9. Make the nurse-language version safer: a second check of numbers, intervals and units between the German sentence and its translation would have caught E017.
10. A glossary of care terms per language, checked by nurses (body locations, aids such as the Rollator, routes of administration).
11. Cite a finding with its source and date every time, so it cannot read as seen today.
12. The real entry template and the real language list from the care providers.
13. A live connection to the sensor and wound partners in the agreed format.
14. A test with nurses in the field: time per entry, how often they edit, whether the handover is read.
15. A decision on the hosted model, or an EU-hosted or larger local model, once G4 is settled.

## 6. Where things are

| What | Where |
|---|---|
| What we agreed to build | [SPEC.md](SPEC.md), [CONTRACT.md](CONTRACT.md) |
| Progress per milestone | [MILESTONES.md](../MILESTONES.md) |
| How the work was divided | [WORKLOAD.md](../WORKLOAD.md) |
| Comparison report and addendum | [report.md](../evaluation/reports/2026-12-01-full/report.md), [addendum.md](../evaluation/reports/2026-12-02-gender-addendum/addendum.md) |
| The blind rating and its notes | [rating-notes.md](../evaluation/review/phase2/rating-notes.md) |
| How to show it | [demo-script.md](demo-script.md), [demo-video-flow.md](demo-video-flow.md) |
