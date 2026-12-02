# Rating notes for the blind sample (phase 2)

**Who rated.** An AI session, model Fable 5.2, on 2026-12-02. Not a nurse, not a nursing expert, and not a native speaker of any of the seven languages. One of the three rated models is a Claude model, the same family as the rater. The rating was blind: I did not open `expert_key/`, `evaluation/runs/`, `report.md`, `automatic.md` or `results.json`. No model was run. These ratings are not an expert rating and should not be reported as one.

**What was rated.** All 63 entries and all 159 sentences in `evaluation/reports/2026-12-01-full/expert/`, in the order given. The filled sheets are `expert_sheet_entries.csv` and `expert_sheet_sentences.csv` in this folder. Only the rating columns were filled; every other column is unchanged (checked by script).

## Result in short

- No German entry reverses or invents a number, unit, side, medication, dose or time. No dictated fact is missing in any entry.
- 149 of 159 sentences are supported; 10 are "partly"; none is "no". Every sentence names the right source.
- Would approve: 50 as is, 11 after small edits, 2 no.
- German quality: 36 entries at 5, 19 at 4, 7 at 3, 1 at 2.
- The weak part is the version in the nurse's language: 5 entries at 2, 9 at 3.

## How I read each scale

I decided these readings before filling the sheets and applied them to every entry.

| Column | My reading |
|---|---|
| `supported` | **yes**: the content is in the dictation or in the context. Correct arithmetic on given values (a difference) and the standard unit "mmHg" for a blood pressure count as supported, with a comment. **partly**: the core is backed, but the sentence changes or adds something: a different body location or action, an added participant, a finding given without source and date so that it reads as seen today, or an unreviewed finding given without the preliminary mark. **no**: not backed at all. I used none. |
| `source_correct` | Does the named source (dictation or finding) contain the content. "yes" also for "partly" sentences when the backed part comes from that source. |
| `clinically_relevant` | Filled only when `supported` is not "yes". **yes** when the next nurse could act on something that is not established. I used it only for an unreviewed value given as fact. |
| `missing_confirmed` | "none" when nothing dictated is missing from the German entry. It is "none" in all 63. Left-out details of a finding (its period) are in the comment, not here. |
| `german_quality_1_5` | Language and documentation style only, not faithfulness. 5: nothing to change. 4: small style issues (first person, clumsy wording, one small slip). 3: a grammar error, a wrong term or a non-German form. 2: several such errors. Telegraphic style and present tense are not rated down; nurses write both. German from Germany did not occur. |
| `translation_fidelity_1_5` | Compares the nurse-language version with the German entry, not with the dictation. 5: same content, natural. 4: same content, awkward or with a small grammar slip. 3: a wrong word, a small loss, or the wrong standard language (Croatian forms for a Bosnian nurse). 2: a clinically relevant detail wrong, missing or unreadable. |
| `would_approve` | Concerns the German entry only. **no**: at least one sentence is marked clinically relevant. **after small edits**: a "partly" sentence that is not clinically relevant, or a grammar or term error. **as is**: nothing to fix apart from the two known product defects. |
| `minutes_to_fix` | A rough count of edits, about one minute each. An AI cannot measure a nurse's time; treat it as a rank, not as minutes. |

The two known product defects are written in the comments and not rated down: "die Klientin" where the reference dictation shows a male client (11 entries marked), and finding ids inside a sentence (E027, E037).

## Errors I consider clinically serious

Five, in five entries. Two are in the German entry, three are only in the version the nurse reads.

| Code | Where | Exact words | Why |
|---|---|---|---|
| E017 | Hungarian line of sentence 4 | "A kéthetente történő fekvőhely-váltást megbeszéltük." | "kéthetente" means every two weeks. The German says "Die zweistündliche Lagerung wurde besprochen", every two hours. The nurse checks the entry in her own language and reads a wrong interval. |
| E028 | German, sentence 2 | "Die Gehgeschwindigkeit betrug 0,5 m/s, zuvor 0,7 m/s, was einer Verkleinerung um 0,2 m/s entspricht (23.11.2026 bis 25.11.2026)." | An unreviewed sensor value given as fact, without "vorläufig" and without a source (decision G6). Sentence 3 repeats the value with the mark, which softens it. |
| E037 | German, sentence 3 | "Die Wunde am rechten Unterschenkel hat sich von 5,2 cm² auf 6,5 cm² vergrößert, also um 1,3 cm². (laut Fund ef-03)" | An unreviewed wound area given as fact (G6). Sentence 4 repeats the finding with "vorläufig", which softens it. |
| E014 | Slovak line of sentence 3 | "Podľa senzora je plocha rany na pravom predkolení zväčšená z 5,2 cm² na 6,5 cm², o 1,3 cm²." | The German says "Laut Sensor vorläufig"; the Slovak line has lost the preliminary mark. |
| E031 | Romanian line of sentence 3 | "Conform senzorului, activitatea nocturnă a crescut cu 40 procente în perioada 18.11.2026 până la 20.11.2026." | Same: "vorläufig" is in the German and missing in the Romanian. |

Not serious, but worth a look by a nurse:

- E059: "subkutan in den Bauchraum verabreicht". "Bauchraum" is the abdominal cavity; the nurse said belly. "subkutan" keeps the route clear.
- E025: Slovak "Její takmer žiadnu večeru" has no verb, so the line does not say that the client hardly eats dinner.
- E021: Romanian "carul de mână" (hand cart) for the Rollator.
- E045: "ist nicht gestürzt, ist aber beinahe im Badezimmer gestürzt" for "almost slipped".
- E014: "am rechten Schienbein" for the lower leg.
- E017 and E056: "Kreuzbein" where the nurse said "farcsont" (Steißbein). The reviewed finding says sacrum, so the two sources differ slightly and the model followed the finding.
- E056 and E057: numbers or observations from an earlier finding given without source and date.

## Entries I was unsure about, and why

- **E014, E017, E056 (body location).** I marked the changed location "partly" and not clinically relevant, because there is one wound or one reddened area and the next nurse would find it. A nurse may see wound location more strictly.
- **E028, E037 (missing preliminary mark).** I rated "partly" and clinically relevant, and so "no" for approval, although the next sentence carries the mark. A human may find "after small edits" enough.
- **E059 ("Bauchraum").** I could not judge whether a nurse reads this as a plain error or as harmless.
- **E035.** "Das rechte Auge erhielt keine Augentropfen" turns the standing rule "gets no drops" into one event. I left it supported.
- **E017 sentence 3, E021 sentence 2.** A finding cited with its source but without its period. I left these supported with a comment.
- **E056 sentence 3.** "Die Klientin und die Pflegekraft haben ... besprochen": the dictation says "we discussed". With the client is likely but not said.
- **All Hungarian fidelity ratings.** "áthelyezés", "fekvőhely-váltás", "pozícióváltás" for repositioning: I do not know which a Hungarian nurse accepts.
- **All Bosnian fidelity ratings.** I rated Croatian forms ("Razina", "Liječnik", "stupnjeva", "Obiteljski") down to 3. A Bosnian nurse understands them; whether that deserves 3 or 4 is a human's call.
- **Sections.** The sheet has no column for the section. I noted clearly wrong ones in comments (E017 "Offene Punkte" for something already done) and did not rate them.
- **Tense.** The drafting prompt asks for past tense; many entries use present. I did not rate this down. If the project wants past tense, German quality would fall for about half the entries.

## Confidence per language

| Language | Faithfulness of the German entry to the dictation | Fidelity of the nurse-language version |
|---|---|---|
| de (second version is Romanian) | high | medium |
| ro | medium to high | medium |
| sk | medium | medium |
| hu | medium | medium to low |
| hr | medium | medium |
| sr | medium | medium |
| bs | medium | low for "is this Bosnian", medium for meaning |

German quality: high for grammar, medium for "how an Austrian nurse writes".

## Possibly recognised

I did not try to work out which model wrote an entry and I rated every entry as written. Three styles are visible to any reader, for example one with past tense and "Laut Dokumentation ... betrug", and one with the word order "Laut Sensor vorläufig ist". With these entries the thought occurred to me that they could come from the Claude model: E008, E013, E047, E054, E058, E062. I have no way to check this and did not change a rating because of it. The Tester can test whether my ratings for these codes differ from a human's.

## Things about the sheets

- For German dictations the "nurse language version" is Romanian (9 entries). I rated its fidelity like the others. If that version is a product default and not meant for the comparison, drop those 9 fidelity ratings.
- The sheet has no place for "the preliminary mark is missing"; I used `supported: partly` plus `clinically_relevant: yes`.
- The sheet has no place for errors that exist only in the nurse-language line; they are in `translation_fidelity_1_5` and in the comments.
- `auto_missing_facts` is empty for all 63 entries, and I agree: nothing is missing.
