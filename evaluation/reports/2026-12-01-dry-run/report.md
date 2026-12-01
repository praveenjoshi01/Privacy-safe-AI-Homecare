# Model comparison report: run 2026-12-01-dry-run

> **PROVISIONAL.** Human ratings are pending: every measure below is automatic. The dictations were written by an AI and reviewed by another AI, not by native-speaking nurses. See "Limits".

Models: `gemma3-27b`. Run started 2026-12-01T21:37:13.827738+00:00, commit `2959e0b`, machine `arm64 macOS-27.2.1-arm64-arm-64bit`.

## 1. Invented facts

Statements with no support in the input. Automatic signals: a forbidden fact present (a flipped negation, direction, side, number ...), a number that is in neither the dictation nor the context, and sentences the source check removed before the nurse saw them. Only the expert decides what counts.

| Measure | gemma3-27b |
|---|---|
| Forbidden facts present | 0 |
| Drafts with a number not in the input | 0 |
| Sentences removed by the source check | 0 |
| Unsupported sentences, expert | pending |
| of these clinically relevant, expert | pending |

**Forbidden facts present, by language**

| Language | gemma3-27b |
|---|---|
| bs | 0 |
| de | 0 |
| hr | 0 |
| hu | 0 |
| ro | 0 |
| sk | 0 |
| sr | 0 |

**Forbidden facts present / checked, by error type**

| Error type | gemma3-27b |
|---|---|
| negation | 0/7 |
| direction | 0/7 |
| number | 0/7 |
| side | 0/7 |

## 2. Missing facts

Required facts the patterns did not find (a correct paraphrase can be missed; the expert confirms).

| Measure | gemma3-27b |
|---|---|
| Required facts found, % | 98.0 |
| Required facts missed | 1 |
| Missing facts per entry, expert | pending |

**Required facts found, %, by language**

| Language | gemma3-27b |
|---|---|
| bs | 100.0 |
| de | 100.0 |
| hr | 100.0 |
| hu | 100.0 |
| ro | 100.0 |
| sk | 85.7 |
| sr | 100.0 |

**Required facts found / checked, by error type**

| Error type | gemma3-27b |
|---|---|
| negation | 14/14 |
| direction | 7/7 |
| number | 7/7 |
| side | 6/7 |

## 3. Source accuracy

Whether a sentence's named source supports it. Code can check sentences that cite a finding (they must be about that finding) and the preliminary mark (decision G6); the rest is the expert's.

| Measure | gemma3-27b |
|---|---|
| Finding citations off-topic (wrong/checked) | 0/19 |
| G6 mark errors | 0 |
| Drafts showing an id to the nurse | 5 |
| Drafts with a sentence resting on an open task | 3 |
| Source supports the sentence, expert, % | pending |

## 4. German quality

Rated by a German-speaking nurse, 1 to 5. No automatic measure.

| Measure | gemma3-27b |
|---|---|
| Mean rating, expert | pending |
| Would approve as is, expert | pending |

## 5. Translation fidelity

Does the version in the nurse's language say what was dictated? chrF compares it with the dictation (0 to 100, a rough signal only); the native speaker's rating decides.

| Measure | gemma3-27b |
|---|---|
| chrF, back-translation against dictation | 46.9 |
| Drafts with an incomplete version | 0 |
| Mean rating, native speaker | pending |

**chrF, by language**

| Language | gemma3-27b |
|---|---|
| bs | 57.6 |
| de | – |
| hr | 49.9 |
| hu | 58.5 |
| ro | 58.8 |
| sk | 54.2 |
| sr | 2.2 |

## 6. Valid output

Replies that matched the required shape the first time, and drafts that failed.

| Measure | gemma3-27b |
|---|---|
| Valid first time, % of calls | 100.0 |
| Failed drafts | 0/14 |

## 7. Speed

Seconds per draft (drafting plus the version in the nurse's language), on this machine or over the API.

| Measure | gemma3-27b |
|---|---|
| Median | 92.5 |
| 90th percentile | 420.5 |

**Median seconds, by language**

| Language | gemma3-27b |
|---|---|
| bs | 235.1 |
| de | 127.4 |
| hr | 252.3 |
| hu | 90.7 |
| ro | 132.1 |
| sk | 80.8 |
| sr | 138.2 |

## 8. Cost

Tokens per draft for every model; money for the hosted model only.

| Measure | gemma3-27b |
|---|---|
| Input tokens per draft | 1765 |
| Output tokens per draft | 366 |
| Cost per draft | 0 (local) |

## Speech recognition

From `evaluation/reports/speech-2026-12-01` (synthetic voices). Median word error rate:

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
- **The sample** rated by people: 2 entries written to the expert sheets; not rated yet.
- **Speech** was checked with synthetic voices (macOS `say`), which are clearer than real nurses; Bosnian and Serbian were spoken by the Croatian voice.
- **Repeatability:** the local models run with temperature 0 and a fixed seed. Each draft was made once.
- **Context dates:** the context builder takes findings since the previous visit with no upper date, so a finding dated after a visit can reach that visit's draft (s02, s06, s09, s11). It does not happen when drafting at the visit itself.
- **Speed** depends on what else the machine was doing; other sessions used the local models during the runs.
- **One reviewer is a Claude model** and one compared model is Claude; the human rating is the check on that.

## Recommendation

Only one model produced drafts, so there is nothing to compare. No recommendation.
