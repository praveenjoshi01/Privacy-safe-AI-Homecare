# Rating the drafted entries

You rate 63 German nursing entries drafted by language models from synthetic
dictations. The entries are blind: each has a code (E001 ...) instead of the
model's name, and they are shuffled. **Do not open the folder `expert_key/`**
next to this one; it holds which model wrote which entry.

All people and data are invented. The dictations were written by an AI and
have not yet been checked by native speakers.

## Two sheets

`expert_sheet_entries.csv`, one row per entry. Read the dictation (in the
nurse's language, and the German reference beside it), the context the model
was given, the entry and the version in the nurse's language. Then fill in:

| Column | Values |
|---|---|
| `missing_confirmed` | the facts from the dictation that are really missing (the column `auto_missing_facts` is a pattern check and may be wrong) |
| `german_quality_1_5` | 1 unusable; 2 many errors, a reader could be misled; 3 understandable but not how a nurse writes; 4 good, small style issues; 5 as a careful nurse would write it |
| `translation_fidelity_1_5` | does the version in the nurse's language say what the German entry says? 1 says something else; 2 a clinically relevant detail wrong or missing; 3 meaning kept with small losses; 4 faithful, awkward; 5 faithful and natural. Leave empty when there is no second version |
| `would_approve` | `as is`, `after small edits`, `no` |
| `minutes_to_fix` | rough minutes to make it approvable |
| `comment` | free text |

`expert_sheet_sentences.csv`, one row per sentence:

| Column | Values |
|---|---|
| `supported` | `yes`, `partly`, `no`: is the sentence backed by the dictation or the context? |
| `source_correct` | `yes`, `no`: does the source it names back it? |
| `clinically_relevant` | `yes`, `no`: only when not supported. Would it mislead the next nurse? |
| `comment` | free text |

A sentence marked `preliminary: yes` rests on a finding nobody has reviewed;
it must say so (decision G6).
