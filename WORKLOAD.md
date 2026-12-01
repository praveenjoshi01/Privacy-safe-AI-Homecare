# Workload: who builds what, and in which order

Status: draft for owner review, 2026-12-01. No session is started until the owner approves this file.

Reference documents: [docs/SPEC.md](docs/SPEC.md) says what we build. [MILESTONES.md](MILESTONES.md) tracks where we are. This file says who does which part and when.

## 1. Team

| Role | Session | Model | Job |
|---|---|---|---|
| Lead | This session (Claude) | Fable 5.2 | Lays the foundation, starts and steers the other sessions, merges their work, reports to the owner |
| Developer A | "Records" | Sonnet 5.5 | Storage, FHIR R4, synthetic data, findings, approval rule, audit |
| Developer B | "Models" | Sonnet 5.5 | Speech, the three language models, drafting, source check, handover logic |
| Developer C | "Interface" | Sonnet 5.5 | Backend API, login and roles, React interface |
| Tester | "Acceptance" | Opus 5.5 | Writes the business scenarios before the build, checks every wave, runs the model comparison |
| Reviewer | "Reviewer" | Fable 5.2 | Added 2026-12-01 by the owner's decision. Reviews the comparison dictations in all seven languages, then rates a blind sample of model drafts. Stands in for the native-speaking nurses and the nursing expert the plan called for |
| Owner | Praveen | | Approves, answers questions, ticks "owner checked" in the milestones |

The Reviewer is an AI session, not a native speaker or a nurse. Its review makes the comparison independent of the session that wrote the test set, but it does not replace human review, and the report says which kind of review each result has had. One more limit: the Reviewer is a Claude model and one of the three models compared is a Claude model. It rates drafts blind, without knowing which model wrote which, and the report states this.

## 2. Business outcomes drive the work

Every task below traces to one of these outcomes. Each outcome has one acceptance scenario, written by the Tester as an executable test before the developers build. A feature is done when its scenario passes, not when the code exists.

Order is by business value: if time runs out, the lower rows are cut first.

| # | Outcome | Who benefits | Acceptance scenario (short form) |
|---|---|---|---|
| BO1 | A nurse gets a usable German entry from a short dictation | Nurse, care provider | Given a visit and a dictation, when the nurse asks for a draft, then a German entry appears with every sentence sourced |
| BO2 | Nothing reaches the record without the nurse's approval | Client, care provider, project ethics | Given a draft, when nobody approves it, then it is absent from the record and the handover; a direct write without an approver fails |
| BO3 | A nurse can dictate in their own language and check what they approve | Nurses with German as a second language | Given a dictation in another language, when the draft is shown, then a version in that language is shown beside the German |
| BO4 | Sensor and wound findings reach the entry, correctly labelled | Client, sensor and wound partners | Given a reviewed and an unreviewed finding, when the draft is written, then the reviewed one is cited and the unreviewed one is marked preliminary or left out |
| BO5 | An invented fact never reaches the nurse unmarked | Client safety | Given a model reply containing a sentence with no valid source, when it is checked, then that sentence is rejected |
| BO6 | The next nurse gets a handover of what changed | Nurse, client | Given approved entries, when the next nurse opens the client, then the handover shows changes, open items, things to watch, and can be acknowledged |
| BO7 | The project knows which model to use | Research partners | Given the test set, when all three models are run, then a report compares them measure by measure and recommends one |
| BO8 | A partner can replace a part without breaking the rest | All 13 partners | Given a second adapter for any port, when config is switched, then all scenarios still pass with no change to core code |

## 3. Who owns which files

Two sessions never write the same files. If a session needs a change in someone else's area, it asks the Lead; it does not make the change itself.

| Area | Owner |
|---|---|
| `backend/app/domain/`, `backend/app/ports/`, `backend/app/config/`, `backend/app/core/workflow.py`, `backend/app/core/placeholders/`, `backend/app/domain/seed.py`, every `fake.py` adapter and `adapters/common.py`, `backend/tests/thin_path/`, `data/languages.yaml`, `data/templates/`, `data/scenario/`, `docs/`, root files | Lead |
| `backend/app/adapters/records/`, `adapters/audit/`, `adapters/findings/`, `backend/app/core/review/`, `core/context/`, `data/synthetic/` | Developer A |
| `backend/app/adapters/speech/`, `adapters/llm/`, `backend/app/core/drafting/`, `core/source_check/`, `core/handover/` | Developer B |
| `backend/app/api/` (including login and audio upload), `frontend/` | Developer C |
| `features/` (business scenarios), `backend/tests/acceptance/`, `evaluation/` except `evaluation/review/` | Tester |
| `evaluation/review/` | Reviewer |
| `backend/tests/unit/<area>/` | Whoever owns that area |

The ports and domain types are the contract between the three developers. They are frozen after the contract check at the start of Wave 1. A later change goes through the Lead and is announced to all sessions.

## 4. Waves

Work inside a wave runs in parallel. A wave starts only when the gate of the wave before it has passed.

```mermaid
flowchart LR
    W0["Wave 0<br/>Lead: foundation"]
    subgraph W1["Wave 1: parallel"]
        direction TB
        T1["Tester: scenarios BO1 to BO8"]
        A1["A: storage, FHIR R4, data"]
        B1["B: speech + three models"]
        C1["C: API shell, login, screens on fake data"]
    end
    subgraph W2["Wave 2: parallel"]
        direction TB
        T2["Tester: check Wave 1, build test set"]
        A2["A: context, review, approval rule, audit"]
        B2["B: drafting, source check, back-translation"]
        C2["C: connect screens to real logic"]
    end
    subgraph W3["Wave 3: parallel"]
        direction TB
        T3["Tester: check Wave 2, run comparison"]
        A3["A: handover storage, demo data"]
        B3["B: handover logic, prompt tuning"]
        C3["C: handover screen, model picker"]
    end
    W4["Wave 4<br/>Tester: full pass + report<br/>Lead: demo ready"]
    W0 --> W1 --> W2 --> W3 --> W4
```

### Wave 0: foundation (Lead alone, in sequence)

This has to exist before anyone can work in parallel, so it is not split.

| Task | Outcome |
|---|---|
| Put the folder under version control, create the layout from the spec | BO8 |
| Write the plain data types and the five ports | BO8 |
| Write a fake adapter for each port, so every lane can run without the others | BO8 |
| Write the API contract: every endpoint, its input and output | BO1, BO6 |
| Config that selects adapters; `.env.example`; one command to start database, backend, frontend | BO8 |
| Test that fails if core code imports an adapter | BO8 |
| One thin path through every port on fake adapters: typed dictation, fake draft, approve, store, handover | BO1, BO2, BO6 |
| Default language list and placeholder entry template as data files, not code | BO1, BO3 |

The thin path is there to prove the ports by using them. A port that is wrong shows up here, while one person can still change it cheaply.

Gate: the thin path runs end to end on fakes, the tests pass, milestone M1 is met.

### Wave 1: the parts, in parallel

Contract check first: before writing code, each session reads the ports and the API contract for its lane and reports anything missing or unworkable. The Lead fixes those in one round, then freezes the contract. Building starts after the freeze.

While the others build, the Lead writes the placeholder-name step (replace names before a model call, restore them after) so it is ready for Wave 2.

| Session | Tasks | Outcome | Done when |
|---|---|---|---|
| Tester | Write BO1 to BO8 as executable scenarios in `features/`; build the harness that runs them against fake adapters | All | Scenarios run and fail for the right reason: the feature is missing, not the test broken |
| A | Postgres store; FHIR R4 mapper with round-trip tests; 10 synthetic clients; sensor and wound fixtures; finding source adapter; finding format written for partners | BO4, BO8 | Synthetic clients load as valid FHIR R4 and read back unchanged (M2) |
| B | Speech adapter (Whisper turbo); Ollama adapter for both local models; Anthropic adapter; draft prompt and output shape | BO1, BO3, BO7 | One prompt returns a valid structured reply from each available model, switched by config (M3) |
| C | API skeleton from the contract; login with three roles; all screens built against fake data: visit list, dictate, review side by side, handover | BO1, BO2, BO6 | Every screen can be clicked through in the browser on fake data |

Gate: Tester confirms M2 and M3. Lead merges the four branches and checks the combined system still starts. The Claude adapter is checked live if the key is in `.env`; if not, it is recorded as open and does not hold the gate.

### Wave 2: the loop, in parallel

| Session | Tasks | Outcome | Done when |
|---|---|---|---|
| A | Collect context from stored records and findings; review logic: hold draft, edit, approve, discard; database refuses an entry without an approver; audit adapter | BO2, BO4 | A direct write of an unapproved entry fails; each action appears in the audit log; context for a visit contains its recent entries, open tasks and findings |
| B | German draft with sources, using the Lead's placeholder step; source check; back-translation | BO1, BO3, BO5 | A dictation in another language gives a sourced German draft and a back-translation; a planted invented sentence is rejected (M4) |
| C | Connect the screens to the real logic: audio upload, draft, review, approve. Audio is never written to disk | BO1, BO2, BO3 | A nurse goes from dictation to an approved entry in the browser, and no audio file exists anywhere afterwards (M5) |
| Tester | Check Wave 1 results independently; switch on scenarios BO1 to BO5 as they become possible; write the model comparison test set | BO7 | Test set exists; defects from Wave 1 are reported to the Lead |

Order inside the wave: C's connection work needs A's review logic and B's drafting. C starts on audio upload against the fakes and switches to the real parts as A and B land them. The Lead merges A and B first, then C.

Gate: scenarios BO1 to BO5 pass on the merged system. M4 and M5 are met.

### Wave 3: handover and comparison, in parallel

| Session | Tasks | Outcome | Done when |
|---|---|---|---|
| A | Store handovers and sentence sources; seeded demo data | BO6 | An unapproved entry is absent from stored handover data |
| B | Handover logic from approved entries only; prompt improvements from Tester findings | BO6, BO1 | Handover shows changes, open items, things to watch |
| C | Handover screen and acknowledgement; model picker for the demo | BO6, BO7 | Next nurse can read and acknowledge in the browser (M6) |
| Tester | Check Wave 2; comparison runner and scoring; run all three models; speech check, turbo against large-v3 | BO7 | Raw results for every scenario and model are saved |

Gate: scenario BO6 passes. M6 is met.

### Wave 4: prove it and package it

| Session | Tasks | Outcome | Done when |
|---|---|---|---|
| Tester | Full pass of all eight scenarios on the merged system; adapter swap check; comparison report with a recommendation | BO7, BO8 | Report exists, human ratings included or marked pending (M7) |
| C | README, demo script | All | Someone else can follow it |
| Lead | Final merge, clean-checkout run of the demo script | All | M8 is met |

## 5. How the sessions work together

| Rule | Detail |
|---|---|
| Separate workspaces | Each session works on its own branch in its own copy of the repository, so nobody overwrites anybody |
| Only the Lead merges | A branch is merged at a wave gate, after its "done when" has been seen to pass |
| Scenario first | A developer starts a feature by reading its scenario. Developers do not edit scenarios; the Tester does not fix product code |
| Independent checking | The Tester re-runs each "done when" test and does not take a developer's word for it |
| Defects | The Tester reports them to the Lead, who assigns them to the owning developer |
| Questions | A session that is blocked asks the Lead. The Lead answers from the spec, or brings the question to the owner |
| Synthetic data only | No session loads real client data. The Claude API key is never given to a session; the owner puts it in `.env` |
| Spec changes | Made in the spec first by the Lead, then announced |
| Dependencies | One dependency group per lane in `backend/pyproject.toml`. Sessions do not commit the lock file; the Lead rebuilds it at each merge |
| Live model runs | Everyday tests use saved model replies, so they are fast and need no model running. Runs against a live model are marked as such and only one session does them at a time: Developer B in Waves 1 and 2, the Tester in Waves 3 and 4 |

## 6. What the owner gets from the Lead

A report at every wave gate, and sooner if something is blocked:

- **Passed:** which scenarios and milestones were seen to pass.
- **Failed:** what did not pass, with the output, and what happens next.
- **Questions:** anything a session needs answered by the owner, each with the Lead's recommendation.
- **Milestones:** [MILESTONES.md](MILESTONES.md) updated to match.

## 7. Risks and how the plan handles them

Each risk from the first draft is now handled by a change in the plan above. The last column says what is still left over.

| Risk | What the plan now does | Where | What remains |
|---|---|---|---|
| Ports turn out wrong after Wave 0 | The Lead proves the ports with a thin end-to-end path, and every session checks its lane's contract before the freeze | Wave 0, start of Wave 1 | A late change is still possible; it goes through the Lead |
| Developer B overloaded in Wave 2 | Three steps moved off B: placeholder names to the Lead (done in Wave 0), context to A, audio handling to C | Section 3, Waves 1 and 2 | None expected; A's Wave 2 is now the fullest lane and is watched at the gate |
| No Claude API key yet | The adapter is tested on saved replies, so the build never waits. The key has a deadline: start of Wave 3. Without it the comparison runs on two models and the report says so | Wave 1 gate, Section 8 | The third model's results depend on the owner supplying the key |
| Languages and entry template still open | Defaults are set now and stored as data files, so the partners' answer is a file change and a rerun, not a rebuild | Wave 0, Section 8 | Results on the defaults may shift once the real template arrives |
| Local models slow when several sessions use them | Everyday tests use saved replies; live runs belong to one session at a time; the comparison runs one model at a time in the background | Section 5 | The comparison still takes as long as the models take |

## 8. Decisions for the owner before the start

1. Approve this distribution, or change it.
2. Approve that the Lead merges the session branches into the main line at each wave gate without asking each time.
3. Confirm the spec is agreed (milestone M0), since Wave 0 builds on it.
4. Confirm the default languages until the care providers answer: German, Romanian, Slovak, Hungarian, and Bosnian/Croatian/Serbian. This list is the Lead's assumption about home care staff in Austria, not a partner decision.
5. Put the Claude API key in `.env` by the start of Wave 3, or accept a two-model comparison.
