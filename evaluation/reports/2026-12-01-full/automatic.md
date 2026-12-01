# Model comparison: run 2026-12-01-full

> **PROVISIONAL.** The dictations were written by the Tester session (an AI) and have not been reviewed by native-speaking nurses. All scores below are automatic: pattern matches and simple checks. Human ratings are not requested.

Commit `8722a90`, machine `arm64 macOS-27.2.1-arm64-arm-64bit`, started 2026-12-01T23:03:44.739274+00:00.

## Overview

| Measure | claude-opus-5-5 |
|---|---|
| Drafts | 147 |
| Failed (model error) | 0 |
| Required facts found, % | 100.0 |
| Required facts missed | 0 |
| Forbidden facts present | 0 |
| Sentences removed by the source check | 0 |
| Drafts with a number not in the input | 0 |
| Finding citations off-topic (wrong/checked) | 0/47 |
| G6 mark errors | 0 |
| Drafts where a name reached the model | 0 |
| Drafts showing an id or placeholder to the nurse | 0 |
| Drafts naming the client by the wrong gender | 30 |
| Drafts with a sentence resting on an open task (check it was dictated) | 0 |
| Valid output first time, % of calls | 100.0 |
| Seconds per draft, median | 5.7 |
| Seconds per draft, 90th percentile | 9.5 |
| Input tokens per draft | 3643 |
| Output tokens per draft | 391 |
| Back-translation chrF vs dictation | 63.6 |
| Drafts with an incomplete nurse's-language version | 0 |

## Required facts found, % by language

| Language | claude-opus-5-5 |
|---|---|
| bs | 100.0 |
| de | 100.0 |
| hr | 100.0 |
| hu | 100.0 |
| ro | 100.0 |
| sk | 100.0 |
| sr | 100.0 |

## Forbidden facts present, by language

| Language | claude-opus-5-5 |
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

| Error type | claude-opus-5-5 required | claude-opus-5-5 forbidden |
|---|---|---|
| negation | 98/98 | 0/70 |
| direction | 77/77 | 0/77 |
| number | 91/91 | 0/70 |
| unit | 28/28 | 0/21 |
| side | 28/28 | 0/35 |
| medication | 35/35 | 0/7 |
| time | 35/35 | 0/14 |
| conflict | 21/21 | 0/7 |

## Candidate errors for the expert

Every required fact the patterns did not find, and every forbidden fact they did find. A paraphrase can miss a pattern, so a missed fact is a candidate, not a verdict.

None.

## Numbers not found in the input

None.
