# Milestones

How to read this: each milestone has a "done when" test that either passes or does not. A box is ticked only after the test has been run and seen to pass. Claude updates this file as work lands; the project owner ticks the "owner checked" box after looking.

Status: `not started` · `in progress` · `done` · `blocked`

Last updated: 2026-12-01

| # | Milestone | Status | Owner checked |
|---|---|---|---|
| M0 | Spec agreed | done | [ ] |
| M1 | Skeleton runs | done | [ ] |
| W1 | Wave 1 contract check | done: contract frozen at version 1 | |
| M2 | Data in place | done, confirmed independently by the Tester | [ ] |
| M3 | Models wired | done: all three models and speech run live | [ ] |
| M4 | Draft loop works | done on both local models | [ ] |
| M5 | Review and approval | done; microphone still to be tried by hand | [ ] |
| M6 | Handover | done | [ ] |
| M7 | Model comparison | done (AI-reviewed): report and recommendation 2026-12-02; human ratings pending | [x] |
| M8 | Demo ready | done from a fresh clone; microphone and the Claude step in the browser are for the owner | [ ] |

## M0 Spec agreed

- [x] Spec written: [docs/SPEC.md](docs/SPEC.md)
- [x] Owner has read it and agreed, or sent changes (2026-12-01)
- [x] Work distribution written: [WORKLOAD.md](WORKLOAD.md)
- [x] Owner has approved the work distribution (2026-12-01)

Done when: the owner says go.

## M1 Skeleton runs

- [x] Repository layout as in the spec, under version control
- [x] The five ports defined, each with a fake adapter for tests
- [x] Config file selects the adapter for each port
- [x] Postgres running locally: version 17 via Homebrew, databases `homecare` and `homecare_test` (2026-12-01)
- [x] Backend starts and answers a health check
- [x] React app starts and shows the health check result (seen in the browser, 2026-12-01)
- [x] Test that fails if core code imports an adapter
- [x] Thin path through every port on fake adapters: 24 tests pass
- [x] Contract written: [docs/CONTRACT.md](docs/CONTRACT.md)
- [x] Default languages and placeholder entry template as data files

Done when: one command starts database, backend and frontend, and the tests pass.

State: met. `make dev` starts backend and frontend, Postgres runs as a background service, and the tests pass. The app does not use the database yet; that is Developer A's Wave 1 work.

## M2 Data in place

- [x] Plain data types for client, visit, finding, entry, handover
- [x] FHIR R4 mapper, with round-trip tests (our type to FHIR and back gives the same thing)
- [x] 10 synthetic clients with visit histories (58 visits, 46 approved entries, 24 findings)
- [x] Sensor and wound fixture files in the agreed finding format
- [x] Finding format written up for the partner teams: [docs/finding-format.md](docs/finding-format.md)

Done when: the synthetic clients load into Postgres as valid FHIR R4 and read back unchanged.

State: the Lead ran the test for this on the merged main line and it passed against the real `homecare_test` database (2026-12-01). Validation is structural, against the R4B models of the library; Developer A also parsed all 188 resources once with the true R4 models. Details in [docs/storage.md](docs/storage.md). The Tester confirmed it independently on 2026-12-01 with a second library (`fhirclient`, built from FHIR 4.0.1) and hand checks from the R4 specification. Not checked: profiles, extensible bindings, the official HL7 validator.

## M3 Models wired

- [x] Speech adapter: Whisper large-v3-turbo transcribes a recorded sample (a German test clip, transcribed exactly)
- [x] Ollama adapter working with `gemma3:27b` (valid structured reply, live)
- [x] Ollama adapter working with `qwen3.8:27b-mlx` (valid structured reply, live)
- [x] Anthropic adapter working with `claude-opus-5-5`: live draft on synthetic data, valid first time, 9 seconds (2026-12-01). The first live call failed; the adapter now uses structured output instead of a forced tool call
- [x] The app runs with Claude switched off when no key is present

Done when: the same prompt returns a valid structured reply from all three models, switched by config only.

State: met for all three models. The Tester re-ran the draft path live on `gemma3:27b`; the Lead ran `qwen3.8:27b` and Claude live.

## M4 Draft loop works

- [x] Context collected for a visit: recent entries, open tasks, findings
- [x] Names replaced with placeholders before the model call, restored after
- [x] German draft with a source on every sentence
- [x] Source check rejects sentences with missing or invalid sources
- [x] Unreviewed findings marked preliminary
- [x] Back-translation into the nurse's language

Done when: a dictated sample in a non-German language produces a sourced German draft and a back-translation, and a planted invented fact is rejected.

State: met. The Lead ran a Romanian dictation with four negations on the demo setup (`qwen3.8-27b`, 43 seconds): every negation survived, the sensor finding was marked preliminary, nothing was rejected. Developer B ran 7 dictations in 6 languages on both local models; all kept their meaning by B's own reading. Known limits: an invented sentence that cites the dictation still passes the source check, and only names known to the record are masked.

## M5 Review and approval

- [x] Screen: dictate or type, see draft and back-translation side by side, sources visible
- [x] Edit, approve, discard
- [x] Database refuses an entry without an approver
- [x] Audit log records read, create, edit, approve
- [x] Audio never written to disk: none exists after a draft, an approval or a discard
- [x] Login with nurse, reviewer, admin roles

Done when: a nurse can go from dictation to an approved entry in the browser, and an attempt to write an unapproved entry straight to the record fails.

State: met for typed dictation and for an uploaded audio file. The Lead did the typed path in the browser on the demo setup: Romanian dictation, German and Romanian side by side, approval, 13 audit records in Postgres, no audio file left anywhere. Raw SQL writes of an unapproved entry are refused by the database. Open: recording with a real microphone has not been tried by anyone; see the README for how.

## M6 Handover

- [x] Handover built from approved entries only
- [x] Shows what changed, what is open, what to watch
- [x] Next nurse acknowledges it

Done when: a draft entry that was never approved does not appear in the handover, and an approved one does.

State: met. The Lead ran it on the demo setup: the handover was built from 5 approved entries including the new one, an unapproved draft stayed out, reloading returned the same handover, and a second acknowledgement was refused. The handover also listed a disagreement between the nurse's observation and a wound measurement under "watch". The database refuses a handover that lists an unapproved entry and any change to an acknowledged one. Known weakness: on `gemma3:27b` Developer B saw one invented "disagreement" line that the checks let through.

## M7 Model comparison

- [x] Test set: 21 scenarios in 7 languages with context, required and forbidden facts. Reviewed by an AI reviewer session, not by native speakers: 1 dictation must be fixed, 20 minor, and 25 of 120 scoring pattern lists need fixing before the full run
- [x] Runner executes every scenario against all three models: 441 drafts, run `2026-12-01-full`; a rerun of 77 drafts per model after the gender, id and preliminary-mark fixes is in `evaluation/reports/2026-12-02-gender-addendum/`
- [x] Automatic scores: invented facts, missing facts, source accuracy, valid output, speed, cost
- [x] Sheet for the nursing expert to rate a sample: 63 entries, rated blind by an AI reviewer session; a rating by nurses and native speakers is still pending
- [x] Speech check: turbo against large-v3 on synthetic voices in each language. Neither is clearly better; both lose meaning in some Slovak sentences and garble "mg/dl". Real recordings are still needed
- [x] Report with one table per measure and a recommendation: Claude Opus 5.5 does best (needs decision G4 before real data); the best local model is `qwen3.8-27b`

Done when: the report exists and names a model, with the human ratings included or clearly marked as pending.

## M8 Demo ready

- [x] Seeded demo data and a short demo script
- [x] Model picker in the interface, for showing the three side by side
- [x] One command to start everything from a clean checkout
- [x] README: what it is, how to run it, how to swap an adapter

Done when: someone other than the builder follows the README and completes the demo script.

State: met on 2026-12-01. The Lead cloned the repository fresh from GitHub, followed the README (`make setup`, `make seed`, `make demo`) and walked [docs/demo-script.md](docs/demo-script.md) in the browser: ana signs in, types a Romanian dictation, gets the German draft with the Romanian version and a preliminary mark in under 20 seconds, approves; maria opens her own visit for the same client, reads the handover built from the approved entries, acknowledges; the admin sees it all in the audit log. The audio path was done by uploading a synthetic Romanian clip: transcribed, drafted, and no audio file left anywhere. Developer C walked the edit, discard and compare-models steps. Not walked by anyone: recording with a real microphone, and the Claude step in the browser (Claude was verified live through the same drafting path, without the browser).

## Waiting on

| Item | From | Blocks |
|---|---|---|
| First languages to support | Care provider partners | M4 test sample, M7 |
| Entry template | Care provider partners | Final draft prompt; placeholder used until then |
| Human reviewers (native speakers, nursing expert) | Care provider partners | Not blocking: an AI reviewer session stands in for the MVP, and M7 is marked "AI-reviewed" |
| Microphone hand test | Owner, at the very end | Last open item of M5 |
