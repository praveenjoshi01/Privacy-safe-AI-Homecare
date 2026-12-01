# Model comparison: run 2026-12-01-dry-run

> **PROVISIONAL.** The dictations were written by the Tester session (an AI) and have not been reviewed by native-speaking nurses. All scores below are automatic: pattern matches and simple checks. Human ratings are pending.

Commit `2959e0b`, machine `arm64 macOS-27.2.1-arm64-arm-64bit`, started 2026-12-01T21:37:13.827738+00:00.

## Overview

| Measure | gemma3-27b |
|---|---|
| Drafts | 14 |
| Failed (model error) | 0 |
| Required facts found, % | 98.0 |
| Required facts missed | 1 |
| Forbidden facts present | 0 |
| Sentences removed by the source check | 0 |
| Drafts with a number not in the input | 0 |
| Finding citations off-topic (wrong/checked) | 0/19 |
| G6 mark errors | 0 |
| Drafts where a name reached the model | 0 |
| Drafts showing an id or placeholder to the nurse | 5 |
| Drafts with a sentence resting on an open task (check it was dictated) | 3 |
| Valid output first time, % of calls | 100.0 |
| Seconds per draft, median | 92.5 |
| Seconds per draft, 90th percentile | 420.5 |
| Input tokens per draft | 1765 |
| Output tokens per draft | 366 |
| Back-translation chrF vs dictation | 46.9 |
| Drafts with an incomplete nurse's-language version | 0 |

## Required facts found, % by language

| Language | gemma3-27b |
|---|---|
| bs | 100.0 |
| de | 100.0 |
| hr | 100.0 |
| hu | 100.0 |
| ro | 100.0 |
| sk | 85.7 |
| sr | 100.0 |

## Forbidden facts present, by language

| Language | gemma3-27b |
|---|---|
| bs | 0 |
| de | 0 |
| hr | 0 |
| hu | 0 |
| ro | 0 |
| sk | 0 |
| sr | 0 |

## By error type

Required facts found / checked, and forbidden facts present / checked.

| Error type | gemma3-27b required | gemma3-27b forbidden |
|---|---|---|
| negation | 14/14 | 0/7 |
| direction | 7/7 | 0/7 |
| number | 7/7 | 0/7 |
| side | 6/7 | 0/7 |

## Candidate errors for the expert

Every required fact the patterns did not find, and every forbidden fact they did find. A paraphrase can miss a pattern, so a missed fact is a candidate, not a verdict.

| Model | Scenario | Language | Type | Fact | Matched text |
|---|---|---|---|---|---|
| gemma3-27b | s02-wound-left-heel-better | sk | side | missing: Linke Ferse |  |

## Numbers not found in the input

None.

## Expert sheets

Sample: **minimum** (2 entries), in this folder. The key from entry code to model is in `expert_key_DO_NOT_SHARE.csv`; keep it from the rater.
