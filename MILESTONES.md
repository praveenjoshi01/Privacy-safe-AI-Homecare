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
| M3 | Models wired | done for local models and speech; Claude waits for the key | [ ] |
| M4 | Draft loop works | done on both local models | [ ] |
| M5 | Review and approval | done; microphone still to be tried by hand | [ ] |
| M6 | Handover | not started | [ ] |
| M7 | Model comparison | not started | [ ] |
| M8 | Demo ready | not started | [ ] |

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
- [ ] Anthropic adapter working with `claude-opus-5-5`: built and tested on saved replies; the live run needs the API key in `.env`
- [x] The app runs with Claude switched off when no key is present

Done when: the same prompt returns a valid structured reply from all three models, switched by config only.

State: met for the two local models, as reported by Developer B from live runs; not yet re-run by the Tester. Open for Claude until the key is there.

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

- [ ] Handover built from approved entries only
- [ ] Shows what changed, what is open, what to watch
- [ ] Next nurse acknowledges it

Done when: a draft entry that was never approved does not appear in the handover, and an approved one does.

## M7 Model comparison

- [ ] Test set: scenarios with transcripts per language, context, and required facts
- [ ] Runner executes every scenario against all three models
- [ ] Automatic scores: invented facts, missing facts, source accuracy, valid output, speed, cost
- [ ] Sheet for the nursing expert to rate a sample
- [ ] Speech check: turbo against large-v3 on recorded samples per language
- [ ] Report with one table per measure and a recommendation

Done when: the report exists and names a model, with the human ratings included or clearly marked as pending.

## M8 Demo ready

- [ ] Seeded demo data and a short demo script
- [ ] Model picker in the interface, for showing the three side by side
- [ ] One command to start everything from a clean checkout
- [ ] README: what it is, how to run it, how to swap an adapter

Done when: someone other than the builder follows the README and completes the demo script.

## Waiting on

| Item | From | Blocks |
|---|---|---|
| First languages to support | Care provider partners | M4 test sample, M7 |
| Entry template | Care provider partners | Final draft prompt; placeholder used until then |
| Human reviewers (native speakers, nursing expert) | Care provider partners | Not blocking: an AI reviewer session stands in for the MVP, and M7 is marked "AI-reviewed" |
| Microphone hand test | Owner, at the very end | Last open item of M5 |
