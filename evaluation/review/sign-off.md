# Sign-off of the dictations: status after the AI review

**No human has reviewed the dictations.** The table below records a review by an AI session (model Fable 5.2), which is not a native speaker and not a nurse. It is not the sign-off by a native-speaking nurse that `evaluation/README.md` (step 0) asks for, and it must not be copied into that table as if it were. Until a native-speaking nurse signs per language, every result stays provisional, as the README says.

`review_status` in `scenarios.yaml` should stay "not reviewed by native speakers".

| Language | Reviewed by (role, not name) | Date | Verdict | Changes proposed (not applied) | What a human native speaker should still look at |
|---|---|---|---|---|---|
| de | AI session, Fable 5.2. Not a nurse | 2026-12-01 | Meaning and grammar fine in all 21. Not signed off | None to the dictations | Is this how an Austrian nurse dictates, or already written documentation style? "am Abend" in s06 (which evening?). "er wollte nicht mehr" in s11. The probe sentences in `pattern-probes.yaml` |
| ro | AI session, Fable 5.2. Not a native speaker, not a nurse | 2026-12-01 | 18 ok, 3 minor. Not signed off | s03, s08, s21 | "secretă mai mult" (s03), "aproape a alunecat" (s09), "cadrul cu rotile" for Rollator (s15), "calmant" or "pastila pentru dureri" (s08). Whether nurses mix in German words |
| sk | AI session, Fable 5.2. Not a native speaker, not a nurse | 2026-12-01 | 17 ok, 4 minor. Not signed off | s10, s14, s15, s18 | "chodítko" or "rolátor" (s15), "kvapla" or "nakvapkala" (s13), "preväz" (s02), "glykémia" or "cukor v krvi" (s05, s14), "silno opuchnuté" (s17) |
| hu | AI session, Fable 5.2. Not a native speaker, not a nurse | 2026-12-01 | 18 ok, 2 minor, 1 must fix. Not signed off | s15 (must fix), s18, s20 | "járókeret" against "rollátor" (s15), how a pain score is said aloud (s20), "farcsonti bőr" (s18), "Láz" for "Temperatur" (s12), "Kogler asszony" or "Kogler néni" (s01) |
| bs | AI session, Fable 5.2. Not a native speaker, not a nurse | 2026-12-01 | 18 ok, 3 minor. Not signed off | s05, s15, s18 | The whole set for "would a Bosnian nurse choose these words": my confidence here is low. "drhtavica" for Schüttelfrost (s12), "porodični ljekar" for Hausarzt (s07, s12), "hodalica" or "rolator" (s15), "zbunjeniji" (s19) |
| hr | AI session, Fable 5.2. Not a native speaker, not a nurse | 2026-12-01 | 18 ok, 3 minor. Not signed off | s05, s15, s18 | "150 na 90" or "sa 90" (s04), "skoro" or "gotovo" (s09), "hodalica" or "rolator" (s15), "šećer" or "GUK" (s05, s14), "obučene" for stockings (s17) |
| sr | AI session, Fable 5.2. Not a native speaker, not a nurse | 2026-12-01 | 16 ok, 5 minor. Not signed off | s05, s07, s12, s15, s18 | What a Serbian nurse in Austria calls the Hausarzt: "izabrani lekar", "lekar opšte prakse" or "kućni lekar" (s07, s12). "drhtavica" (s12), "hodalica" or "rolator" (s15). Latin script was reviewed; Cyrillic input is not in the set |

## For every language, a human should also judge

- Whether the dictations sound like speech after a visit. They are short, complete and tidy. I cannot judge spoken nurse language in any of the seven languages.
- The 21 proposed changes in `proposed-corrections.yaml`. Those marked `confidence: low` should not be applied before a native speaker agrees.
- The care terms for wound exudate, chills, repositioning and the walking aid, where I marked "could not judge" in `dictation-review.md`.

## What this review can stand for

It can be reported as: "An independent AI review found no wrong number, unit, side, medication, time or negation in the 147 dictations, and one dictation naming a different walking aid." It cannot be reported as a native-speaker review.
