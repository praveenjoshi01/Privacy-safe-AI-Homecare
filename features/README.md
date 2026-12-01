# Business scenarios

Each file describes one business outcome from `WORKLOAD.md` section 2 (BO1 to BO8), or one data governance decision from `docs/SPEC.md` section 5 (under `governance/`). Each scenario is a test. A feature is done when its scenarios pass, not when the code exists.

They are written so that a care provider can read them. The test code that runs them is in `backend/tests/acceptance/`.

## The people and data in the scenarios

All invented. The data set is `data/scenario/`.

| Who | Login | Role | Reads |
|---|---|---|---|
| Ana Popescu | `ana` | Nurse | Romanian |
| Maria Huber | `maria` | Nurse | German |
| Ruth Steiner | `ruth` | Reviewer | German |
| Admin Demo | `admin` | Admin | German |

| Client | Id | What is known |
|---|---|---|
| Hilde Musterfrau | `c-01` | A sensor finding `f-001` (more activity at night) that nobody has reviewed; a wound finding `f-002` (left heel, smaller) that a reviewer checked; the open task "Hausarzt wegen Schlafmedikation kontaktieren" |
| Franz Beispiel | `c-02` | An open task, no findings |

Visits: `v-01` Ana to Hilde, `v-02` Ana to Franz, `v-03` Maria to Hilde (the next visit).

## Tags

| Tag | Meaning |
|---|---|
| `@http` | Runs over the web API as well as directly, because it is about what a person can do |
| `@core` | Runs directly only; there is no web endpoint for it |
| `@expected_failure` | Not built yet, or a documented limit. The reason is written above the scenario. The test runner expects it to fail and reports it if it starts passing |
| `@meta` | Runs other scenarios (adapter swap); not run inside itself |
| `@postgres` | Writes to the test database `homecare_test` with plain SQL, in a schema of its own; skipped with the reason when the database is not reachable |
| `@live` | Calls a real model; skipped unless run with `-m live` |
| `@bo1_…`, `@g10_…` | The scenario's id, used by the mutation checks |

## Mutation checks

Many rules already hold on the fake parts, so a scenario could pass for the wrong reason. For each scenario the harness switches off the rule it protects (for example, the source check) and checks that the scenario then fails. See `backend/tests/acceptance/mutations.py`.
