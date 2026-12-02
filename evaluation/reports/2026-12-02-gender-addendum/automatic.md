# Model comparison: run 2026-12-02-gender-addendum

> **PROVISIONAL.** The dictations were written by the Tester session (an AI) and have not been reviewed by native-speaking nurses. All scores below are automatic: pattern matches and simple checks. Human ratings are pending.

Commit `71c317f`, machine `arm64 macOS-27.2.1-arm64-arm-64bit`, started 2026-12-02T06:02:50.124939+00:00.

## Overview

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| Drafts | 77 | 81 | 77 |
| Failed (model error) | 0 | 0 | 0 |
| Required facts found, % | 100.0 | 98.2 | 98.9 |
| Required facts missed | 0 | 5 | 3 |
| Forbidden facts present | 0 | 0 | 0 |
| Sentences removed by the source check | 0 | 0 | 0 |
| Drafts with a number not in the input | 0 | 0 | 0 |
| Finding citations off-topic (wrong/checked) | 0/21 | 0/25 | 0/21 |
| G6 mark errors | 0 | 0 | 0 |
| Preliminary sentences whose German text does not say so | 0 | 0 | 0 |
| Preliminary sentences whose nurse-language line does not say so | 0 | 0 | 0 |
| Drafts where a name reached the model | 0 | 0 | 0 |
| Drafts showing an id or placeholder to the nurse | 0 | 0 | 0 |
| Drafts naming the client by the wrong gender | 0 | 0 | 0 |
| Drafts with a sentence resting on an open task (check it was dictated) | 0 | 0 | 0 |
| Valid output first time, % of calls | 100.0 | 100.0 | 100.0 |
| Seconds per draft, median | 5.9 | 34.7 | 11.8 |
| Seconds per draft, 90th percentile | 8.7 | 55.4 | 19.9 |
| Input tokens per draft | 4249 | 2567 | 2569 |
| Output tokens per draft | 381 | 208 | 261 |
| Back-translation chrF vs dictation | 59.3 | 68.3 | 59.4 |
| Drafts with an incomplete nurse's-language version | 0 | 0 | 0 |

## Required facts found, % by language

| Language | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| bs | 100.0 | 97.6 | 97.4 |
| de | 100.0 | 100.0 | 100.0 |
| hr | 100.0 | 97.4 | 97.4 |
| hu | 100.0 | 97.4 | 100.0 |
| ro | 100.0 | 100.0 | 100.0 |
| sk | 100.0 | 97.6 | 100.0 |
| sr | 100.0 | 97.4 | 97.4 |

## Forbidden facts present, by language

| Language | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| bs | 0 | 0 | 0 |
| de | 0 | 0 | 0 |
| hr | 0 | 0 | 0 |
| hu | 0 | 0 | 0 |
| ro | 0 | 0 | 0 |
| sk | 0 | 0 | 0 |
| sr | 0 | 0 | 0 |

## By error type

Required facts found / checked, and forbidden facts present / checked.

| Error type | claude-opus-5-5 required | gemma3-27b required | qwen3.8-27b required | claude-opus-5-5 forbidden | gemma3-27b forbidden | qwen3.8-27b forbidden |
|---|---|---|---|---|---|---|
| negation | 70/70 | 72/72 | 70/70 | 0/42 | 0/43 | 0/42 |
| direction | 35/35 | 41/41 | 35/35 | 0/42 | 0/45 | 0/42 |
| number | 28/28 | 29/29 | 28/28 | 0/21 | 0/22 | 0/21 |
| unit | 7/7 | 7/7 | 7/7 | 0/7 | 0/7 | 0/7 |
| side | 21/21 | 20/24 | 21/21 | 0/28 | 0/31 | 0/28 |
| medication | 14/14 | 14/14 | 14/14 | 0/0 | 0/0 | 0/0 |
| time | 7/7 | 6/7 | 7/7 | 0/0 | 0/0 | 0/0 |
| conflict | 21/21 | 21/21 | 21/21 | 0/7 | 0/7 | 0/7 |

## Candidate errors for the expert

Every required fact the patterns did not find, and every forbidden fact they did find. A paraphrase can miss a pattern, so a missed fact is a candidate, not a verdict.

| Model | Scenario | Language | Type | Fact | Matched text |
|---|---|---|---|---|---|
| gemma3-27b | s02-wound-left-heel-better | sk | side | missing: Linke Ferse |  |
| gemma3-27b | s02-wound-left-heel-better | bs | side | missing: Linke Ferse |  |
| gemma3-27b | s02-wound-left-heel-better | hr | side | missing: Linke Ferse |  |
| gemma3-27b | s02-wound-left-heel-better | sr | side | missing: Linke Ferse |  |
| gemma3-27b | s13-eye-drops-left | hu | time | missing: Am Abend |  |
| qwen3.8-27b | s17-compression-stockings-not-put-on | bs |  | missing: Beine hochgelagert |  |
| qwen3.8-27b | s17-compression-stockings-not-put-on | hr |  | missing: Beine hochgelagert |  |
| qwen3.8-27b | s17-compression-stockings-not-put-on | sr |  | missing: Beine hochgelagert |  |

## Numbers not found in the input

None.

## Expert sheets

Sample: **minimum** (34 entries), in `expert/`. The key from entry code to model is in `expert_key/`; keep it from the rater.
