# Addendum: the client's gender, ids and the preliminary mark after D5, D6 and D7

> **ADDENDUM**, not part of the headline results. The tables of the frozen run (`evaluation/runs/2026-12-01-full`) stay as they are. This reruns only the drafts below on the product with the fix, to show its effect. Automatic measures only; same provisional status as the report.

Rerun `evaluation/runs/2026-12-02-gender-addendum`, commit `71c317f`, started 2026-12-02T06:02:50.124939+00:00.

- Fixes included, all on main at 8503115 or later and merged here as 71c317f before the rerun started: D5 (the client's gender reaches the model; the evaluation seed now carries it), D6 (ids and their fragments removed from sentences), D7 (a preliminary sentence says so in its German text and in its translated line; merged on main as 0d2f42d).
- Drafts rerun: the 11 male-client scenarios (s02, s04, s06, s08, s10, s11, s13, s15, s17, s19, s21) in all seven languages on all three models (77 each), plus the 4 gemma drafts outside them that had shown an id (s03 ro, sk, bs; s18 ro). gemma's other 7 id drafts are s21, already in the 77.
- The seed's gender field was in the working tree, not yet committed, when the rerun started; it is in the commit that adds this addendum.
- Two patterns were widened after this rerun (evaluation/README.md): new correct wordings ('nicht Metformin ... eingenommen', 'den der Klient nicht mehr wollte') had been counted as errors. Before and after are scored with the same patterns; the frozen run's numbers did not change.
- Speed is not comparable with the frozen run: both local models were loaded at once and Claude ran at the same time, so qwen and gemma were about twice as slow. Input tokens rise by about 470 to 620 per draft because the prompt now carries the gender and the marker rules.
- The two runner processes overlapped, so Claude's manifest entry was restored by hand (see manifest.json).

## `claude-opus-5-5` (77 drafts)

| Measure | Before (frozen run) | After the fix |
|---|---|---|
| Drafts naming the client by the wrong gender | 30 | 0 |
| Required facts found, % | 100.0 | 100.0 |
| Required facts missed | 0 | 0 |
| Forbidden facts present | 0 | 0 |
| Drafts with a number not in the input | 0 | 0 |
| G6 mark errors | 0 | 0 |
| Preliminary sentences whose German text does not say so | 0 | 0 |
| Preliminary sentences whose nurse-language line does not say so | 0 | 0 |
| Drafts showing an id to the nurse | 0 | 0 |
| Drafts where a name reached the model | 0 | 0 |
| Failed drafts | 0 | 0 |
| Valid output first time, % of calls | 100.0 | 100.0 |
| Seconds per draft, median | 5.4 | 5.9 |
| Input tokens per draft | 3628 | 4249 |
| Back-translation chrF vs dictation | 60.9 | 59.3 |
| Drafts with an incomplete nurse's-language version | 0 | 0 |

## `gemma3-27b` (81 drafts)

| Measure | Before (frozen run) | After the fix |
|---|---|---|
| Drafts naming the client by the wrong gender | 27 | 0 |
| Required facts found, % | 98.2 | 98.2 |
| Required facts missed | 5 | 5 |
| Forbidden facts present | 0 | 0 |
| Drafts with a number not in the input | 0 | 0 |
| G6 mark errors | 0 | 0 |
| Preliminary sentences whose German text does not say so | 9 | 0 |
| Preliminary sentences whose nurse-language line does not say so | 9 | 0 |
| Drafts showing an id to the nurse | 11 | 0 |
| Drafts where a name reached the model | 0 | 0 |
| Failed drafts | 0 | 0 |
| Valid output first time, % of calls | 100.0 | 100.0 |
| Seconds per draft, median | 16.6 | 34.7 |
| Input tokens per draft | 2100 | 2567 |
| Back-translation chrF vs dictation | 66.8 | 68.3 |
| Drafts with an incomplete nurse's-language version | 0 | 0 |

## `qwen3.8-27b` (77 drafts)

| Measure | Before (frozen run) | After the fix |
|---|---|---|
| Drafts naming the client by the wrong gender | 34 | 0 |
| Required facts found, % | 98.9 | 98.9 |
| Required facts missed | 3 | 3 |
| Forbidden facts present | 0 | 0 |
| Drafts with a number not in the input | 0 | 0 |
| G6 mark errors | 0 | 0 |
| Preliminary sentences whose German text does not say so | 0 | 0 |
| Preliminary sentences whose nurse-language line does not say so | 1 | 0 |
| Drafts showing an id to the nurse | 0 | 0 |
| Drafts where a name reached the model | 0 | 0 |
| Failed drafts | 0 | 0 |
| Valid output first time, % of calls | 100.0 | 100.0 |
| Seconds per draft, median | 5.5 | 11.8 |
| Input tokens per draft | 2109 | 2569 |
| Back-translation chrF vs dictation | 59.4 | 59.4 |
| Drafts with an incomplete nurse's-language version | 0 | 0 |

