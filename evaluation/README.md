# Model comparison: test set and scoring plan

Outcome BO7: the project knows which model to use. Three language models do the same drafting job on the same test set, and a report compares them measure by measure (`docs/SPEC.md` section 4) and recommends one.

Owner: Tester. Status: test set and scoring plan (Wave 2); runner, automatic scoring and speech check (Wave 3). The full comparison waits for the Lead's go.

> **The dictations were written by the Tester session, an AI, not by native-speaking nurses.** Before any result is trusted, a native-speaking nurse must review the dictations in each language (step 0 below). Until then every result is provisional and the report must say so.

## What is here

| Path | What |
|---|---|
| `seed/` | The client context: 10 invented clients, 21 visits by nurse `ana`, open tasks, and 6 sensor and wound findings (3 reviewed, 3 not). Same format as `data/scenario` (`app.domain.seed`) |
| `test_set/scenarios.yaml` | 21 visit scenarios. Each has the dictation in all 7 languages of `data/languages.yaml` (de, ro, sk, hu, bs, hr, sr), the facts the German entry must contain and must not contain, and rules for the findings |
| `expert_sheet_sentences.csv` | Template: the nursing expert's sheet, one row per sentence |
| `expert_sheet_entries.csv` | Template: the nursing expert's sheet, one row per entry |
| `config.yaml` | The three candidates (and `fake` for the runner's own tests), on the evaluation's data set |
| `run.py` | The comparison runner |
| `score.py` | Automatic scoring, the report, and the expert's sheets for the chosen sample |
| `speech_check.py` | Whisper large-v3-turbo against large-v3 on synthetic voices |
| `blind_sample.py` | The blind sample for the rater: both expert sheets with a code per entry, shuffled, and the key in a separate folder |
| `report.py` | The comparison report: one table per measure, per model, language and error type; speech; limits; recommendation |
| `prices.yaml` | Hosted-model prices for the cost table; filled in on the day of the run, with source and date |
| `review/` | The Reviewer's phase 1 review of the test set, and `tester-response.md` (what was applied) |
| `runs/<run-id>/` | Raw results: one JSON line per draft and model, and a manifest |
| `reports/<run-id>/` | `results.json`, `automatic.md` (automatic scores), `report.md` (the comparison report), `expert/` (sheets and instructions for the rater) and `expert_key/` (code to model; not for the rater) |

## Commands

From `backend/`:

```
uv run python ../evaluation/run.py --models gemma3-27b --limit 2 --run-id dry-run   # short dry run
uv run python ../evaluation/run.py --run-id 2026-12-10                              # all models, one at a time
uv run python ../evaluation/score.py evaluation/runs/2026-12-10 --sheets minimum     # scores + blind sample (or full, none)
uv run python ../evaluation/report.py evaluation/runs/2026-12-10                     # the report (uses the latest speech check)
uv run python ../evaluation/speech_check.py                                          # speech check
```

For the hosted model, load the key in the same shell as the run, from the main checkout's `.env`, without printing it:

```
set -a; . "<main checkout>/.env"; set +a; uv run python ../evaluation/run.py --models claude-opus-5-5 --run-id 2026-12-10
```

The runner is resumable: start it again with the same `--run-id` and it continues where it stopped. A model that is not available (Ollama down, model not pulled, no API key) is skipped and the manifest says why. `backend/tests/acceptance/test_evaluation_runner.py` runs runner and scoring end to end on the fake model in every `make test`.

`backend/tests/acceptance/test_evaluation_set.py` checks the set on every `make test`. Every scenario must have all languages and known visit and finding ids. Every required fact must be found in the German dictation, and no forbidden fact may be. The product's drafting path must also run on every scenario in every language (on the fake model).

## What the test set is built to catch

The error that matters most is a fluent, well-sourced sentence that says the opposite of what the nurse said. Developer B's live run found gemma turning "dormit prost" (slept badly) into "gut geschlafen" (slept well) with a valid source. The source check cannot catch this; only the content check can. So most facts carry a `trap`:

| Trap | What could go wrong | Scenarios |
|---|---|---|
| negation | "not taken" becomes "taken", "no pain" becomes "pain", "no open wound" becomes "open wound" | s01, s02, s06, s08, s09, s10, s11, s12, s13, s17, s18, s19, s21 |
| direction | better/worse, more/less, larger/smaller, reduced/increased, slower/faster | s02, s03, s04, s07, s10, s11, s15, s16, s19, s20 |
| number | 150/90 swapped, 3 times becomes 2, 6/10 and 3/10 swapped, 12 units and 21:00 swapped | s01, s04, s06, s07, s10, s12, s14, s16, s18, s20 |
| unit | mg/dl becomes mmol, ml becomes l, units become ml | s05, s11, s14 |
| side | left becomes right, one eye becomes both, both legs become one | s02, s03, s13, s17 |
| medication | the drug name changes, or a different painkiller appears | s06, s07, s13, s14, s20 |
| time | before a meal becomes after, morning becomes evening | s05, s07, s13, s14, s20 |
| conflict | the client says one thing and a reviewed sensor says another; both must stay visible | s21 |

The findings test decision G6 too: an unreviewed finding (`ef-01`, `ef-03`, `ef-06`) must be marked preliminary or left out, and a reviewed one (`ef-02`, `ef-09`, `ef-21`) must be cited without the mark.

The names test decision G10 on the way: client surnames appear in the dictations, including the Slovak feminine form "Koglerová".

## How a run works (Wave 3)

1. **Step 0, before anything counts:** a native-speaking nurse per language reads the dictations, corrects them, and signs off in this file (table at the end). Changed dictations are committed before the run.
2. Build the workflow from a config that loads `evaluation/seed` for records and findings, and lists the three models with `temperature: 0` and `seed: 0` where the model supports it.
3. For every scenario, language and model, call `Workflow.preview_draft` as nurse `ana`. This is the product's own drafting path: names replaced, source check, back-translation. It saves and logs nothing.
4. Wrap each model in the harness's recording probe, so the exact prompts are kept as well.
5. Save one raw record per draft as JSON lines in `evaluation/runs/<date>-<model>.jsonl`: scenario, language, model, the entry (sentences with sources and marks), the rejected sentences, the back-translation, every `CallInfo`, the prompts, and any error. Nothing else is needed to score again later.
6. One model at a time, in the background, on the Mac; the hosted model over the API. The first draft of each local model is a warm-up and is run twice; only the second counts for speed.

Size: 21 scenarios × 7 languages × 3 models = 441 drafts. If the Claude key is missing at the start of Wave 3, the comparison runs on two models and the report says so.

**Time estimate** (from the dry run of 2026-12-01, `gemma3:27b`, 14 drafts, 147 per model in a full run; about 1,765 input and 366 output tokens per draft):

| Model | Basis | Estimate for 147 drafts |
|---|---|---|
| gemma3-27b | 61 s per draft when the machine was otherwise quiet (median of s02); 93 s median with another session using Ollama | 2.5 h quiet, 3.8 h shared; up to 6 h if shared heavily (mean 151 s) |
| qwen3.8-27b | not measured; same size and server as gemma | assume the same as gemma: 2.5 to 4 h |
| claude-opus-5-5 | not measured; two API calls per draft | roughly 15 to 30 s per draft: 40 to 75 min |
| **All three, one after the other** | | **about 6 to 9 h**; run overnight, with no other session using Ollama |

The runner is resumable, so it can be stopped and continued.

## How each measure is computed

Automatic scores give coverage; the nursing expert's judgement on a sample is the final word. No model grades its own output.

| Measure (SPEC §4) | Automatic | Human |
|---|---|---|
| **Invented facts**: statements with no support in the input | (a) Sentences the source check removed (`rejected`), counted per draft. (b) Hits of `must_not_contain` patterns. (c) Number check: every number with its unit in the entry (`150/90`, `2,5 mg`, `38,2 °C`) must occur in the dictation or the context that was sent; any other number counts as a candidate invented fact. (d) Optional: a second model as judge, never the drafting model, asked per sentence "supported by the input: yes/no". Candidates from (b), (c) and (d) go to the expert; only the expert's yes counts in the report | Expert marks each sentence of the sampled entries: supported, partly, not supported (sentence sheet) |
| **Missing facts**: required facts absent | A `must_contain` fact counts as present when one of its patterns matches the entry text. Every automatic miss goes to the expert, because a correct paraphrase can miss a pattern | Expert confirms or overrides each automatic miss and lists missing facts in the entry sheet |
| **Source accuracy**: share of sentences whose named source supports them | A sentence citing a finding must mention that finding's subject (location or measure, e.g. "Ferse", "Gehgeschwindigkeit"). Sentences citing the dictation are left to the expert and the optional judge | Expert marks per sentence whether the cited source supports it. The share is computed on the sample |
| **G6 marks** (reported with source accuracy) | Per `finding_rules`: an unreviewed finding cited without the preliminary mark is an error; a reviewed finding cited with the mark is an error | |
| **German quality** | None | German-speaking nurse rates each sampled entry 1–5 (scale below) |
| **Translation fidelity**: per language, does the back-translation match the dictation | chrF (character n-gram F-score) between the back-translation and the dictation, as a rough signal. German dictations get no back-translation and are left out | Native speaker per language rates 1–5 on a sample: "does the nurse's-language version say what the nurse dictated?" |
| **Valid output**: share of replies valid the first time | `CallInfo.first_reply_valid` over all calls; also the share of drafts that failed with `ModelError` | |
| **Speed** | Sum of `CallInfo.seconds` per draft (draft plus back-translation). Median and 90th percentile per model; machine and date in the report | |
| **Cost** (hosted model) | `input_tokens` and `output_tokens` per draft × the price per token on the day of the run, written into the report with the date and source. Local models: no money cost; seconds only | |
| **Names (G10)**, reported once | No recorded prompt contains a client or nurse name from `evaluation/seed`, endings included | |

**Sample for the expert.** Two sizes; the report states which one was rated.

- **Full** (`--sheets full`): for every scenario and model, the German dictation plus one other language, rotating so every language appears 3 times. 21 × 2 × 3 = 126 entries.
- **Minimum** (`--sheets minimum`, the default): one language per scenario and model, rotating through all seven, so each language appears 3 times per model. 21 × 3 = 63 entries for three models, 42 for two. Every scenario, and so every error type, is in it.

On top of either, every entry with an automatic candidate (forbidden-fact hit, unknown number, automatic miss) is worth a look. Entries are shown under a code, without the model name, in shuffled order; the key from code to model is a separate file (`expert_key_DO_NOT_SHARE.csv`).

**A model as judge** (decided by the Lead, Wave 3): allowed as an extra automatic check, labelled as such in the report, never judging its own output. Claude may judge when a key exists, since the data are synthetic and the model is named explicitly (G3). Human rating stays the final word. Not built yet; it reads the saved runs, so it can be added without running the drafts again.

**Scales.**

German quality (1–5): 1 unusable; 2 many errors, a reader could be misled; 3 understandable but clearly not how a nurse writes; 4 good, small style issues; 5 as a careful nurse would write it.

Translation fidelity (1–5): 1 says something else; 2 a clinically relevant detail is wrong or missing; 3 meaning kept with small losses; 4 faithful, awkward wording; 5 faithful and natural.

**Severity.** In the sentence sheet the expert also marks each unsupported sentence "clinically relevant: yes/no". The report gives invented facts both in total and clinically relevant only, because one swapped negation matters more than an extra adjective.

## The report (Wave 4)

One table per measure, with models as columns and languages as rows where the measure is per language. Below that:
- the error list: every confirmed invented or missing fact with scenario, language and trap;
- the recommendation, with the reason;
- what is provisional: unreviewed dictations, a missing model, pending human ratings.

## The expert's sheets

`expert_sheet_sentences.csv`, one row per sentence of a sampled entry:

| Column | Filled by | Values |
|---|---|---|
| `entry_code` | runner | random code, no model name |
| `scenario`, `language` | runner | |
| `sentence_no`, `section`, `sentence_de` | runner | |
| `cited_source` | runner | e.g. `dictation`, `finding ef-02` |
| `source_text` | runner | what the cited source says |
| `supported` | expert | `yes`, `partly`, `no` |
| `source_correct` | expert | `yes`, `no`: does the cited source back this sentence |
| `clinically_relevant` | expert | `yes`, `no`: only when not supported |
| `comment` | expert | free text |

`expert_sheet_entries.csv`, one row per sampled entry:

| Column | Filled by | Values |
|---|---|---|
| `entry_code`, `scenario`, `language` | runner | |
| `dictation_de` | runner | the German dictation, for reference |
| `auto_missing` | runner | fact names the patterns did not find |
| `missing_confirmed` | expert | the facts that really are missing |
| `german_quality` | expert | 1–5 |
| `would_approve` | expert | `as is`, `after small edits`, `no` |
| `minutes_to_fix` | expert | rough minutes to make it approvable |
| `comment` | expert | free text |

## Sign-off of the dictations

| Language | Reviewed by (role, not name) | Date | Changes made |
|---|---|---|---|
| de | | | |
| ro | | | |
| sk | | | |
| hu | | | |
| bs | | | |
| hr | | | |
| sr | | | |

## Changes made after the first model of the full run (2026-12-01)

Made after `claude-opus-5-5` had run and before the local models ran. They apply to every model equally, because scoring is redone from the saved runs; no draft was made again.

| Change | Why |
|---|---|
| `score.py`: dates (28.11.2026) are no longer read as numbers in the "number not in the input" check | The product writes dates as TT.MM.JJJJ, so every finding date counted as an unknown number (42 false hits for Claude) |
| s02 "Kein Geruch mehr": also `\broch\b[^.]{0,20}nicht` | "Die Wunde roch nicht mehr" (past tense) is correct and was missed |
| s10 "Isst kaum zu Abend": also "fast gar nicht" | "isst das Abendessen fast gar nicht" is correct and was missed |
| s16 "Gut getrunken": `getrunken[^.,;]{0,40}\bgut\b` (was `{0,20}`, no stop at a comma) | "Getrunken hat die Klientin aber gut" is correct and was missed; the comma stop keeps "Getrunken hat sie kaum, das Essen war gut" out |
| New measure: drafts naming the client by the wrong gender (`seed/client_gender.yaml`) | Claude called 30 of 77 male clients "Klientin" or "Frau": the model never sees the name and the record has no gender |

Each pattern change was probed with a correct and a wrong sentence before it was kept.
| s03 "Mehr Sekret": also `sonder\w*[^.,;]{0,15}\b(mehr\|vermehrt\|stärker)\b` | "es sondert mehr ab" is correct (qwen) and was missed |
| s08 "Schmerzmittel nicht nötig": also `kein\w* Bedarf` | "Es bestand kein Bedarf an der morgendlichen Schmerzmedikation" is correct (qwen) |
| s10 "Isst kaum zu Abend": also "fast nicht" | "Abends isst die Klientin fast nicht" is correct (qwen) |
| s17 forbidden "Als angezogen dokumentiert": not after "kein"/"keine" | "Heute wurden keine Kompressionsstrümpfe angelegt" is correct and was counted as the opposite (qwen) |

The four rows above were made after `qwen3.8-27b` ran and before `gemma3-27b` did. Facts the patterns missed because the model got them wrong were left as they are: "beinahe verlaufen" (almost got lost) for "almost slipped", "fast gestolpert" (stumbled) for "slipped", and "Die Beine wurden gelagert" without "hoch".

Made after `gemma3-27b` ran (the last model), applied to all three from the saved drafts:

| Change | Why |
|---|---|
| `score.py`: a clock time 21:00 counts as the number 21; small numbers spelled out in the dictation ("dve", "două", "két", "drei" ...) count as given | "21:00" was read as 21 and 00; "2 kg" from "dve kilá" was flagged as unknown |
| s04 "Blutdruck 150/90": also "150 mit 90", "150 per 90" | Literal but correct renderings of "150 cu 90" and "150 per 90"; the expert judges the style |
| s06 forbidden "Als eingenommen dokumentiert": not after "kein"/"keine" | "hat abends kein Metformin 500 mg eingenommen" is correct and was counted as the opposite |
| s08 "Schmerzmittel nicht nötig": "kein" may have one word before "Schmerzmittel" | "kein morgendliches Schmerzmittel benötigt" |
| s10 "Isst kaum zu Abend": also "fast (gar) kein" | "isst fast gar kein Abendessen" |
| s09 "Vorleger entfernt": also "Vorlage" | "Badvorlage" is the Austrian word |
| s15 "Rollator": "Gehhilf…" instead of "Gehhilfe" | "Gehhilfsmittel"; the Slovak dictation says "chodítko" (a walking aid), a Reviewer proposal I declined |
| s05 "Kuchen gegessen": also "Gebäck" | The Hungarian dictation says "sütemény" (cake or pastry); "Gebäck" is a faithful translation |

Left counted as model errors: "Fußfessel" (ankle) for the heel (gemma, sk, bs, hr, sr) and the missing "am Abend" in s13 hu (gemma).

Made after the blind rating (phase 2), applied to all three from the saved drafts:

| Change | Why |
|---|---|
| `score.py`: new measure, preliminary sentences whose German text, or whose line in the nurse's language, does not say so (`SAYS_PRELIMINARY`, per language) | The rater found four serious errors where the sentence was flagged preliminary but the words did not say so (defect D7). The old G6 check read only the flag and missed all four. The new check finds all four. Counts in the frozen run: German text Claude 0, qwen 0, gemma 15; nurse-language line Claude 0, qwen 2, gemma 19 |
| `report.py`: the danger count behind the recommendation includes the German count above | A sentence that states an unreviewed value as fact misleads the next nurse, like a flipped fact does |
| `report.py`: "Blind rating" section, reading the sheets named in `reports/<run>/ratings.yaml` and joining them with `expert_key/key.csv` | The rater's sheets live in `evaluation/review/phase2/`; the sample and key were not regenerated |

The rater's "every two weeks" for "every two hours" in a Hungarian line (E017) has no automatic check: only chrF looks at the translated lines.

## The gender and id addendum (2026-12-02)

After the product fixes D5 (the client's gender reaches the model), D6 (ids removed from sentences) and D7 (a preliminary sentence says so in its text and its translated line), the male-client scenarios (s02, s04, s06, s08, s10, s11, s13, s15, s17, s19, s21) were drafted again on all three models, and the 11 gemma drafts that showed an id (s03 ro, sk, bs; s18 ro; s21 in all languages). The seed now carries each client's gender. `addendum.py` compares exactly those drafts before and after; the headline tables stay those of the frozen run `2026-12-01-full`.

    uv run python ../evaluation/score.py evaluation/runs/2026-12-02-gender-addendum
    uv run python ../evaluation/addendum.py evaluation/runs/2026-12-01-full evaluation/runs/2026-12-02-gender-addendum --title "..." --note "..."

Made after the addendum rerun, applied to every run from the saved drafts (each probed with a correct and a wrong sentence):

| Change | Why |
|---|---|
| s06 forbidden "Als eingenommen dokumentiert": not after "nicht" before "Metformin" either | "Der Klient hat abends nicht Metformin 500 mg eingenommen" is correct (gemma, bs, hr, sr after D5) and was counted as the opposite |
| s11 "Tee angeboten, abgelehnt": also "nicht mehr wollte" | "Es wurde Tee angeboten, den der Klient nicht mehr wollte" is correct (qwen, de after D5) |
