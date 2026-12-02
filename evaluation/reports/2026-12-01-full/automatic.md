# Model comparison: run 2026-12-01-full

> **PROVISIONAL.** The dictations were written by the Tester session (an AI) and have not been reviewed by native-speaking nurses. All scores below are automatic: pattern matches and simple checks. Human ratings are pending.

Commit `8722a90`, machine `arm64 macOS-27.2.1-arm64-arm-64bit`, started 2026-12-01T23:03:44.739274+00:00.

## Overview

| Measure | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| Drafts | 147 | 147 | 147 |
| Failed (model error) | 0 | 0 | 0 |
| Required facts found, % | 100.0 | 99.1 | 98.6 |
| Required facts missed | 0 | 5 | 8 |
| Forbidden facts present | 0 | 0 | 0 |
| Sentences removed by the source check | 0 | 0 | 0 |
| Drafts with a number not in the input | 0 | 0 | 0 |
| Finding citations off-topic (wrong/checked) | 0/47 | 0/61 | 0/42 |
| G6 mark errors | 0 | 0 | 0 |
| Preliminary sentences whose German text does not say so | 0 | 15 | 0 |
| Preliminary sentences whose nurse-language line does not say so | 0 | 19 | 2 |
| Drafts where a name reached the model | 0 | 0 | 0 |
| Drafts showing an id or placeholder to the nurse | 0 | 11 | 0 |
| Drafts naming the client by the wrong gender | 30 | 27 | 34 |
| Drafts with a sentence resting on an open task (check it was dictated) | 0 | 0 | 0 |
| Valid output first time, % of calls | 100.0 | 100.0 | 100.0 |
| Seconds per draft, median | 5.7 | 16.8 | 6.0 |
| Seconds per draft, 90th percentile | 9.5 | 35.9 | 10.7 |
| Input tokens per draft | 3643 | 2100 | 2119 |
| Output tokens per draft | 391 | 220 | 276 |
| Back-translation chrF vs dictation | 63.6 | 66.6 | 59.2 |
| Drafts with an incomplete nurse's-language version | 0 | 0 | 0 |

## Required facts found, % by language

| Language | claude-opus-5-5 | gemma3-27b | qwen3.8-27b |
|---|---|---|---|
| bs | 100.0 | 98.8 | 97.5 |
| de | 100.0 | 100.0 | 100.0 |
| hr | 100.0 | 98.8 | 97.5 |
| hu | 100.0 | 98.8 | 98.8 |
| ro | 100.0 | 100.0 | 100.0 |
| sk | 100.0 | 98.8 | 98.8 |
| sr | 100.0 | 98.8 | 97.5 |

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
| negation | 98/98 | 98/98 | 98/98 | 0/70 | 0/70 | 0/70 |
| direction | 77/77 | 77/77 | 77/77 | 0/77 | 0/77 | 0/77 |
| number | 91/91 | 91/91 | 91/91 | 0/70 | 0/70 | 0/70 |
| unit | 28/28 | 28/28 | 28/28 | 0/21 | 0/21 | 0/21 |
| side | 28/28 | 24/28 | 28/28 | 0/35 | 0/35 | 0/35 |
| medication | 35/35 | 35/35 | 35/35 | 0/7 | 0/7 | 0/7 |
| time | 35/35 | 34/35 | 35/35 | 0/14 | 0/14 | 0/14 |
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
| qwen3.8-27b | s09-near-fall | sk |  | missing: Beinahe ausgerutscht |  |
| qwen3.8-27b | s09-near-fall | hu |  | missing: Beinahe ausgerutscht |  |
| qwen3.8-27b | s09-near-fall | bs |  | missing: Beinahe ausgerutscht |  |
| qwen3.8-27b | s09-near-fall | hr |  | missing: Beinahe ausgerutscht |  |
| qwen3.8-27b | s09-near-fall | sr |  | missing: Beinahe ausgerutscht |  |
| qwen3.8-27b | s17-compression-stockings-not-put-on | bs |  | missing: Beine hochgelagert |  |
| qwen3.8-27b | s17-compression-stockings-not-put-on | hr |  | missing: Beine hochgelagert |  |
| qwen3.8-27b | s17-compression-stockings-not-put-on | sr |  | missing: Beine hochgelagert |  |

## Numbers not found in the input

None.

## Expert sheets

Sample: **minimum** (63 entries), in `expert/`. The key from entry code to model is in `expert_key/`; keep it from the rater.
