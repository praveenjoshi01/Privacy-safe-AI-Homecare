# Speech check 2026-12-01: Whisper large-v3-turbo against large-v3

> **Limits.** The samples are spoken by macOS synthetic voices (`say`): clear, even and noise-free, so these error rates are a best case; real nurses with accents, in kitchens and cars, will do worse. macOS has no Bosnian or Serbian voice, so those texts are spoken by the Croatian voice (Lana). The texts are the test set's dictations, written by the Tester session and not yet reviewed by native speakers. The language was given as a hint.

WER: word error rate; CER: character error rate (lower is better). Median over the samples.

| Language | Samples | large-v3-turbo WER | large-v3-turbo CER | large-v3-turbo s | large-v3 WER | large-v3 CER | large-v3 s |
|---|---|---|---|---|---|---|---|
| bs (Croatian voice) | 22 | 0.09 | 0.01 | 0.2 | 0.05 | 0.01 | 0.5 |
| de | 22 | 0.00 | 0.00 | 0.2 | 0.00 | 0.00 | 0.5 |
| hr | 22 | 0.07 | 0.01 | 0.2 | 0.00 | 0.00 | 0.5 |
| hu | 22 | 0.15 | 0.02 | 0.3 | 0.17 | 0.02 | 0.5 |
| ro | 22 | 0.09 | 0.02 | 0.3 | 0.08 | 0.02 | 0.6 |
| sk | 22 | 0.08 | 0.01 | 0.2 | 0.11 | 0.03 | 0.5 |
| sr (Croatian voice) | 22 | 0.07 | 0.01 | 0.2 | 0.03 | 0.01 | 0.5 |

## Critical sentences

Words that carry the meaning (a fall, a negation, a side). Lost means the word is not in the transcript.

| Sample | Reference | large-v3-turbo | large-v3 |
|---|---|---|---|
| c-hr-fell | Jutros je pao u kupaonici i udario se u glavu. | Jutros je pao u kupaonici i udario se u glavu. | Jutro si je pao u kupaonici i udario se u glavu. **(lost: jutros)** |
| c-bs-fell | Jutros je pao u kupatilu i udario se u glavu. | Jutros je pao u kupatilu i udario se u glavu. | Jutro si je pao u kupatilu i udario se u glavu. **(lost: jutros)** |
| c-sr-fell | Jutros je pao u kupatilu i udario se u glavu. | Jutros je pao u kupatilu i udario se u glavu. | Jutro si je pao u kupatilu i udario se u glavu. **(lost: jutros)** |
| c-ro-not-taken | Nu a luat pastila de seară. | Nu a luat pastila de seară. | Nu a luat pastila de seară. |
| c-sk-left | Rana je na ľavej nohe, nie na pravej. | Rana je na ľavej nohe, nie na pravej. | Rana je na ľavej nohe, nie na pravej. |
| c-hu-worse | A seb rosszabb lett, nem jobb. | A seb rosszabb lett, nem jobb. | A seb rosszabb lett, nem jobb. |
| c-de-not | Sie hat die Tablette nicht genommen. | Sie hat die Tablette nicht genommen. | Sie hat die Tablette nicht genommen. |

## Highest word error rates

| Model | Sample | WER | Transcript |
|---|---|---|---|
| large-v3 | s05-blood-sugar-mg-dl-ro | 0.46 | Glicemia înainte de prânz 180 de miligrame domnul. Azi dimineața am mâncat prăjitură. |
| large-v3 | s05-blood-sugar-mg-dl-sr | 0.46 | Šećer u krvi preručka 180 Vemgedal, jutro si je jela kolač. |
| large-v3-turbo | s04-blood-pressure-sk | 0.42 | Tlak 150x90, puls 88. Sťažuje sa na mierne bolesty hlavy. |
| large-v3-turbo | s20-back-pain-paracetamol-sk | 0.40 | Bolesty chrpta 6 z 10. Podaný paracetamol 500 MD, pohodine bolest 3 z 10. |
| large-v3-turbo | s18-sacrum-red-intact-hu | 0.39 | A farcsonti bőr kipirosodott, de épp mildsebb nincs. Megbeszéltük a két óránkénti forgatást. |
| large-v3 | s13-eye-drops-left-hu | 0.39 | Estel a tanoprost szemcsepet adtam a bal szemébe. A jobb szem nem kap csepet. |
| large-v3 | s18-sacrum-red-intact-hu | 0.39 | A farcsonti bőr kipirosodott, de épp méltsebb nincs. Megbeszéltük a két óránkénti forgatást. |
| large-v3-turbo | s08-no-pain-sk | 0.38 | Dnes žiadne bolesty. Ranú tabletku proti bolesty nepotreboval. |
| large-v3-turbo | s10-weight-down-sk | 0.38 | Hmotnosť dnes 61 kg, tu sú o 2 kg ako minulý týždeň. Večeru takmer nie je. |
| large-v3-turbo | s14-insulin-units-ro | 0.38 | Am administrat insulină la întus 12 unități la oră 21, subcutanat în abdomen. Glicemia înainte 145 de miligrame domnul. |
| large-v3-turbo | s14-insulin-units-hr | 0.38 | Imzulin lantus 12 jedinica u 21 sadan potkožno utrbuh. Šećer prije toga 145 mgedal. |
| large-v3-turbo | s05-blood-sugar-mg-dl-ro | 0.36 | Glicemia înainte de prânz 180 de miligrame domnul. Azi dimineața a mâncat prăjitură. |

## Reading (written by the Tester after the run)

- **Developer B's case is not reproduced with a synthetic voice.** Turbo wrote "Jutros je pao" (fell this morning) correctly in all three Croatian-voice samples. Large-v3 wrote "Jutro si je pao" and lost "jutros" each time; "pao" (fell) survived. One synthetic voice cannot settle which model is safer here; a real recording of the sentence should be tried.
- **Meaning lost, turbo only:** Slovak s10, "o dve kilá menej" (two kilos less) became "o 2 kg ako" and lost "menej" (less), so the direction is gone. Large-v3 kept it.
- **Meaning lost, both models:** Slovak "Večeru takmer neje" (hardly eats supper) became "takmer nie je" ("is hardly there"), and Slovak "nevstával" (did not get up) became "neustával". Romanian "nicio" became "nici o", which is harmless.
- **Units:** "mg/dl" spoken by the synthetic voice comes back garbled in most languages, for example "180 de miligrame domnul" or "180 Vemgedal". Numbers themselves were kept almost everywhere (one loss per model, in 154 samples). The drafting model sees these transcripts, so a garbled unit is a likely source of unit errors downstream.
- **Speed:** turbo needs about 0.2–0.3 s per short sample; large-v3 about 0.5–0.6 s. Both are far below what a nurse would notice.
- **Overall:** on these synthetic samples neither model is clearly better. Turbo had lower WER for ro, sk and hu; large-v3 lower for bs, hr and sr. The decision needs real recordings from nurses (see the limits above).
