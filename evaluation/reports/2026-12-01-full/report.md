# Model comparison report: run 2026-12-01-full

> **PROVISIONAL.** Human ratings are pending: every measure below is automatic. The dictations were written by an AI and reviewed by another AI, not by native-speaking nurses. See "Limits".

Models: `claude-opus-5-5`, `gemma3-27b`, `qwen3.8-27b`. Run started 2026-12-01T23:03:44.739274+00:00, commit `8722a90`, machine `arm64 macOS-27.2.1-arm64-arm-64bit`.

## 1. Invented facts

Statements with no support in the input. Automatic signals: a forbidden fact present (a flipped negation, direction, side, number ...), a number that is in neither the dictation nor the context, and sentences the source check removed before the nurse saw them. Only the expert decides what counts.

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| Forbidden facts present | 0 | 0 | 0 |
| Drafts with a number not in the input | 0 | 0 | 0 |
| Sentences removed by the source check | 0 | 0 | 0 |
| Unsupported sentences, expert | pending | pending | pending |
| of these clinically relevant, expert | pending | pending | pending |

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
| Missing facts per entry, expert | pending | pending | pending |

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
| Drafts showing an id to the nurse | 0 | 11 | 0 |
| Drafts naming the client by the wrong gender | 30 | 27 | 34 |
| Drafts with a sentence resting on an open task | 0 | 0 | 0 |
| Source supports the sentence, expert, % | pending | pending | pending |

## 4. German quality

Rated by a German-speaking nurse, 1 to 5. No automatic measure.

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| Mean rating, expert | pending | pending | pending |
| Would approve as is, expert | pending | pending | pending |

## 5. Translation fidelity

Does the version in the nurse's language say what was dictated? chrF compares it with the dictation (0 to 100, a rough signal only); the native speaker's rating decides.

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| chrF, back-translation against dictation | 63.6 | 66.6 | 59.2 |
| Drafts with an incomplete version | 0 | 0 | 0 |
| Mean rating, native speaker | pending | pending | pending |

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

## Limits

- **The dictations** were written by an AI (the Tester session) and reviewed by another AI (the Reviewer session); no native-speaking nurse has checked them. Results in a language can be no better than its dictations.
- **The scoring patterns** are regular expressions. They were checked against probe sentences and real drafts, but a correct paraphrase can still be missed, and the expert sheets exist for that reason.
- **The sample** rated by people: 63 entries written to the expert sheets; not rated yet.
- **Speech** was checked with synthetic voices (macOS `say`), which are clearer than real nurses; Bosnian and Serbian were spoken by the Croatian voice.
- **Repeatability:** the local models run with temperature 0 and a fixed seed. `claude-opus-5-5` accepts no temperature or seed, so its results can differ from run to run. Each draft was made once.
- **Context dates:** fixed before this run (defect D4): a finding whose period starts after the visit no longer reaches that visit's draft. Every scenario gets exactly the finding its rules name.
- **Speed** depends on what else the machine was doing; other sessions used the local models during the runs.
- **Scoring changed after results were seen.** After each model ran, the flagged facts were read; where a correct wording had been missed or misread, the pattern was widened (each probed with a correct and a wrong sentence), and two scorer bugs were fixed (dates and clock times read as numbers). A new measure, the client's gender, was added after the first model. All changes are listed in `evaluation/README.md` and apply to every model, because scoring is redone from the saved drafts; no draft was made again. Facts the models really got wrong were left counted.
- **One reviewer is a Claude model** and one compared model is Claude; the human rating is the check on that.

## Recommendation

- `claude-opus-5-5`: 0 misleading-error signals (forbidden facts 0, unknown numbers 0, mark errors 0); 100.0 % of required facts found; 100.0 % valid first time; median 5.7 s per draft; ids shown to the nurse in 0 drafts; client named by the wrong gender in 30 drafts.
- `gemma3-27b`: 0 misleading-error signals (forbidden facts 0, unknown numbers 0, mark errors 0); 99.1 % of required facts found; 100.0 % valid first time; median 16.8 s per draft; ids shown to the nurse in 11 drafts; client named by the wrong gender in 27 drafts.
- `qwen3.8-27b`: 0 misleading-error signals (forbidden facts 0, unknown numbers 0, mark errors 0); 98.6 % of required facts found; 100.0 % valid first time; median 6.0 s per draft; ids shown to the nurse in 0 drafts; client named by the wrong gender in 34 drafts.

On the automatic measures `claude-opus-5-5` and `gemma3-27b` are level: no difference large enough to recommend one. The expert ratings decide.
`claude-opus-5-5` is a hosted model. Using it with real data needs decision G4 (processing agreement, retention terms, written approval). Among the local models, the best is `gemma3-27b`.
**This is not yet a recommendation:** the expert ratings are pending, and the dictations are not reviewed by native speakers. Read it as the order the automatic checks give.
