# Storage: Postgres with FHIR R4 JSON

Owner: Developer A. This describes the record store adapter `postgres_fhir_r4` (`backend/app/adapters/records/`).

## Files

| File | Job |
|---|---|
| `fhir_r4.py` | The FHIR mapper. The only module that knows FHIR. Pure functions: domain type to FHIR resource (a dict) and back. A later R5 mapper sits beside it as `fhir_r5.py` |
| `postgres_fhir_r4.py` | The store: the `RecordStore` port on top of Postgres, plus loading a data set |
| `schema_r4.sql` | Tables, constraints and triggers. Run at every start; safe to run again |
| `connection.py` | Which database to use (`dsn`, `dsn_env`, `database`) and the guard on `reset` |
| `seed.py` | Command line: load a data set |

The audit log is `adapters/audit/postgres.py` with `adapters/audit/schema.sql`. It keeps each record as an `AuditEvent` (the mapper is `audit_to_fhir` in `fhir_r4.py`).

## Using it

```yaml
# backend/config.yaml
records:
  adapter: postgres_fhir_r4
  options: {seed: data/synthetic}      # reset: true empties the store at start-up
```

The connection string is `DATABASE_URL` (see `.env.example`); without it, the local database `homecare`. Options for both Postgres adapters: `dsn` (a connection string), `dsn_env` (name of the variable that holds it), `database` (another database on the same server, e.g. `homecare_test`). The seed is loaded only when the store is empty, or always when `reset: true`.

**`reset: true` only works on a database whose name contains `test`**; on any other it raises an error. Only `make seed` (the command below) empties the demo database, because it says so explicitly. **What `reset` does:** it drops the store's own tables (with everything that depends on them) and creates them again from `schema_r4.sql`, so it works whatever version of the tables is there. It does not use `truncate`, which fails when an older or newer schema has a table pointing at ours. The audit adapter's `reset` does the same for `audit_event`. Only tables with our names are dropped. A table of someone else's that points at ours would lose that reference through the `cascade`, so keep the test database for the tests.

**Tests have their own schema.** The unit tests of this lane run in the schema `records_unit` of the test database `homecare_test` (set through `search_path` in the connection string; see `backend/tests/unit/records/pg_support.py`), as the Tester's suite does in `acceptance`. The schema is dropped and created once per run, so two sessions can run `make test` at the same time. `RECORDS_TEST_DATABASE_URL` can name another database; the schema stays.

Load the demo data, emptying the store first:

```
cd backend && uv run python -m app.adapters.records.seed
```

Options: `--seed data/scenario` for the small test set, `--dsn-env TEST_DATABASE_URL` for another database.

## Tables

| Table | Holds | Extra columns |
|---|---|---|
| `patient` | `Patient`, one per client | |
| `practitioner` | `Practitioner`, one per user | `login_name` |
| `practitioner_role` | `PractitionerRole`: the user's role | |
| `encounter` | `Encounter`, one per visit | `patient_id`, `practitioner_id`, `started_at` |
| `task` | `Task`, one per care task | `patient_id`, `status` |
| `entry` | `Composition` of type `nursing-entry` | `patient_id`, `encounter_id`, `author_id`, `status`, `created_at`, `approved_by`, `approved_at` |
| `entry_provenance` | `Provenance` of an entry: the source of each sentence and the model | `entry_id` |
| `handover` | `Composition` of type `handover` | `patient_id`, `created_at`, `acknowledged_by`, `acknowledged_at` |
| `handover_entry` | Which entries a handover is built from, in order | `handover_id`, `position`, `entry_id` |

Every table has the whole resource in a `resource jsonb` column. Findings are not stored; they stay in the partner files (`docs/finding-format.md`). Audit records are in their own table (below).

## The approval rule in the database (decision G5)

All of it is in `entry` and its triggers. The store checks nothing in Python before writing; it passes the entry to the database and turns the database's refusal into a domain error. A direct SQL write meets the same rule.

| Name | Kind | Refuses | Domain error |
|---|---|---|---|
| `entry_approval_complete` | check on `entry` | status `final` without `approved_by` and `approved_at` | `ApprovalRequired` |
| `entry_approver_is_author` | check on `entry` | an approver who is not the entry's `author_id` (rule 4) | `InvalidState` |
| `entry_approver_only_when_final` | check on `entry` | an approver on a `preliminary` or `entered-in-error` entry | `InvalidState` |
| `entry_resource_matches_columns` | check on `entry` | a row whose JSON disagrees with its columns (status, approver, time) | not mapped (a bug, not a user error) |
| `entry_status_known` | check on `entry` | any status but `preliminary`, `final`, `entered-in-error` | not mapped |
| `entry_frozen` | trigger on `entry`, error code `HC001` | any change to a `final` or `entered-in-error` entry | `InvalidState` |
| `entry_frozen`, delete branch | same trigger, error code `HC002` | deleting any entry | `InvalidState` |
| `entry_provenance_frozen` | trigger on `entry_provenance`, `HC001` | changing the sources of a `final` or `entered-in-error` entry | `InvalidState` |
| foreign keys | on `entry` | an unknown client, visit or author | `NotFound` |

Statuses: draft is `preliminary`, approved is `final`, discarded is `entered-in-error`. Nothing but dropping the table (done only by `reset`, test databases only) removes an entry.

A tester can check it with SQL in `homecare_test`, for example:

```sql
-- refused by entry_approval_complete
insert into entry (id, patient_id, encounter_id, author_id, status, created_at, resource)
values ('x-1', 'c-01', 'v-01', 'n-01', 'final', now(), '{}');
```

Postgres evaluates check constraints in name order, and a `BEFORE` trigger runs before any check. So a row that breaks several rules reports the first by name: `entry_approval_complete`, then `entry_approver_is_author`, then `entry_approver_only_when_final`, then `entry_resource_matches_columns`, then `entry_status_known`. A hand-written row must also keep `resource` consistent with the columns (status, approver, time), or `entry_resource_matches_columns` fires. The tests in `backend/tests/unit/records/test_postgres_store.py` write raw SQL like this.

Other raw-SQL facts a tester can rely on: `update entry set status = 'final' where id = ...` on a draft with no approver fails with `entry_approval_complete`; any `update` or `delete` of a `final` or `entered-in-error` entry fails with SQLSTATE `HC001` (`HC002` for delete); dropping the table is the one way to remove entries, and `reset` is the only code that does it.

## The handover rules in the database (Wave 3)

These are rules 5 and 6 of the `RecordStore` port (`docs/CONTRACT.md` section 3); the fake store enforces the same two, so both stores agree. Rules 1 to 4 are the approval rule above.

A handover is written once, together with the entries it is built from. Afterwards the only change the database accepts is its acknowledgement, and only once. The store passes everything to the database and turns its refusals into `InvalidState`.

| Name | Kind | Refuses |
|---|---|---|
| `handover_entry_approved` | trigger on `handover_entry`, SQLSTATE `HC005` | linking an entry that is not `final` (a draft, a discarded one, or one that does not exist), or one of another client |
| `handover_entries_match_resource` | constraint trigger on `handover`, checked at commit, `HC006` | a handover whose FHIR JSON lists other entries than the ones linked in `handover_entry`. This closes the way around the first rule: an unapproved entry named only in the JSON |
| `handover_entry_immutable` | trigger on `handover_entry`, `HC004` | changing or deleting a link |
| `handover_frozen` | trigger on `handover`, `HC004` | deleting a handover; any update of an acknowledged handover; any update that is not the acknowledgement (new text, other entries, other time, or no acknowledgement at all) |
| `handover_acknowledgement_complete` | check on `handover` | `acknowledged_by` without `acknowledged_at`, or the reverse |
| `handover_resource_matches_columns` | check on `handover` | a row whose JSON disagrees with its columns |
| foreign keys | `handover.patient_id`, `acknowledged_by`, `handover_entry.entry_id` | unknown client, nurse or entry |

Since an approved entry is itself frozen (`entry_frozen`), a handover can never come to list an entry that later stops being approved.

In raw SQL a handover is inserted in this order, in one transaction: the `handover` row, then its `handover_entry` rows. Acknowledging is `update handover set acknowledged_by = ..., acknowledged_at = ..., resource = <the same JSON with an attester added> where id = ...`.

## The audit table (decision G8)

| Name | Kind | Refuses |
|---|---|---|
| `audit_event` | table: `seq` (order of writing), `recorded`, `who`, `action`, `what`, `resource` (an `AuditEvent`) | |
| `audit_event_append_only` | trigger, SQLSTATE `HC003` | `UPDATE` and `DELETE` of any row |
| `audit_event_no_truncate` | trigger, SQLSTATE `HC003` | `TRUNCATE` |
| `audit_event_resource_matches_columns` | check | a row whose JSON disagrees with `who`, `action`, `what` or `recorded` |

The log is read in order of `seq`, which is the order of writing. The adapter's `reset: true` (test databases only) drops the table and creates it again from `schema.sql`; nothing else bypasses the triggers.

A Postgres audit record: `who` is a user id, `action` one of `read`, `create`, `update`, `approve`, `discard`, `acknowledge`, `what` as in `docs/CONTRACT.md` section 7. In the `AuditEvent` the action is the code in `subtype`, the actor is `agent[0].who`, the target is `entity[0].what.identifier.value`, the time is `recorded`.

## How our types map to FHIR

| Our type | Resource | Notes |
|---|---|---|
| `Client` | `Patient` | `Patient.gender` holds the client's gender: `female`, `male`, `other` or `unknown`, which are exactly FHIR's administrative-gender codes. The draft prompt needs it, because the name is masked and a model otherwise guesses (defect D5). A row stored before the field existed has no `gender` in its JSON and reads back as `unknown`; nothing is rewritten. Loading the data again (`make seed`) gives every client a gender |
| `User` | `Practitioner` + `PractitionerRole` | login name in `identifier`, full name in `name.text`, language in `communication`, role in the `PractitionerRole` code |
| `Visit` | `Encounter` | class `HH` (home health); status `finished` when it has an end, else `planned` |
| `CareTask` | `Task` | open is `requested`, done is `completed` |
| `AuditRecord` | `AuditEvent` | action in `subtype` (`AuditEvent.action` only has create/read/update/delete/execute) |
| `Entry` | `Composition` | `status` as above; the nurse who approved is `attester` (mode `legal`) with the time; **one `section` per sentence**, in order, so sections need not be contiguous |
| sentence sources, model | `Provenance` | one `entity` (role `source`) per cited source with the sentence index in an extension; the nurse is an `agent` of type `author` and the model one of type `assembler`, both from the HL7 `provenance-participant-type` code system |
| `Handover` | `Composition` | one `section` per item; the nurse who acknowledged is `attester` (mode `professional`) |

Things FHIR has no field for go into extensions under `https://homecare-mvp.example/fhir/StructureDefinition/` (a placeholder base address): the exact sentence text, the `preliminary` flag, the transcript and its language, the dictation id, the back-translation lines and their language, the model name. The extension holds the exact value; the readable `text.div` of a section is for people and is never read back. A dictation and a finding have no resource on this server (findings stay in the partner files), so a source of kind `dictation` or `finding` is a reference by `identifier`, with the systems `.../dictation` and `.../finding`; an entry, task or nurse is a reference to a resource we store. Two encodings worth knowing: an empty text is left out (FHIR forbids an empty string) and reads back as empty; an empty back-translation line is the code `empty`.

## Migrating rows stored before Wave 3

Wave 3 changed how a `Provenance` is written (findings by identifier, a standard code system for the agent type) and added the handover columns and links.

- **Schema:** nothing to do. The schema file adds the new handover columns, links and constraints to an existing database when the store starts, and fills the new columns and links of existing handovers from their JSON. This backfill was written but not exercised on rows: the demo database had no handovers when it was upgraded.
- **Existing entries:** an approved entry is frozen, so its old `Provenance` cannot be rewritten. The old form is still **read** correctly (`Observation/<id>` is understood as a finding), so nothing breaks. To get the new form, load the data again: `make seed` for the demo database, and a test database is emptied by `reset: true` anyway. Re-seeding is the migration for the demo; data entered in the demo is lost, which is acceptable for synthetic data.

## Moving to FHIR R5 or to Austrian profiles

The design keeps FHIR in one module so that this is a bounded job.

| Part | Changes? |
|---|---|
| `fhir_r4.py` | Stays as it is for R4. For R5 a second module `fhir_r5.py` with the same function names (`client_to_fhir`, `entry_from_fhir`, ...). The differences that matter to us are few: for example `Encounter.class` becomes a list and `Encounter.period` moves into `actualPeriod`, `Task.intent` and `Composition.status` keep their meaning, and `Provenance` and `AuditEvent` change shape somewhat (the R5 `AuditEvent` has a different `agent` and `entity` structure). Check each against the R5 specification when it is done |
| `postgres_fhir_r4.py` | Needs a second, thin store module (or a parameter naming the mapper) that calls the R5 mapper. The SQL does not change, except that the checks that read the JSON (`entry_resource_matches_columns`, `handover_resource_matches_columns`, `audit_event_resource_matches_columns`, `handover_entries_match_resource`) read paths such as `attester` and `section`, which are the same in R5 for `Composition`; the `AuditEvent` check would change with its shape |
| `schema_r4.sql`, audit `schema.sql` | Reused. The rules are about status, approver and links, not about the FHIR version |
| `core/`, `domain/`, `ports/`, the API, the fake adapters, the finding fixtures | **Do not change.** They never see FHIR |
| Tests | The round-trip tests are parametrised by mapper; the same test file runs against `fhir_r5`. `validate()` needs the R5 models, which `fhir.resources` 8 ships |
| Austrian profiles (for example from the Austrian ELGA implementation guides, or `ehealth.gv.at`) | Not a new store. A profile adds constraints and identifiers to the same resources: a new mapper module (or a profile layer over `fhir_r4.py`) that sets the profile URL in `meta.profile`, uses the profile's identifier systems and code systems instead of our placeholder `homecare-mvp.example` ones, and replaces our extensions where the profile has a field for the same thing. Validation against the profile needs the official validator (Java), which we do not use now |

In short: a new mapper module and, for the version change, a one-line choice of mapper in the store. Nothing outside `adapters/records/` and `adapters/audit/` is touched.

## The demo story in the data

`data/synthetic` is built (by `generate.py`, deterministic) to give a demonstration a clear story:

- Every client has a gender, taken from the given name in `generate.py` (five female, five male).
- **c-01 Gertrude Hofer** has findings dated 2026-12-01, the day before her open visit: one reviewed (a wound) and one unreviewed (a sensor). A draft for that visit can cite one plainly and mark the other preliminary. An earlier entry already carries a preliminary sentence.
- **c-01, c-05 Margarete Pichler and c-09 Rosa Egger** each have an unreviewed finding cited in one of their latest entries, and open tasks. After one new entry, their handover has something under "changes" (the new entry), "open items" (the open tasks) and "watch" (the preliminary sentence). A test (`test_two_clients_give_a_handover_something_to_say_under_every_heading`) keeps this true.
- **Maria** (`n-02`) has an open visit on 2026-12-02 (14:00, `v-01-98` and `v-09-98`, no entry yet) with c-01 and c-09, who are Ana's clients, so she can open their handover from her own visit list. Ana's visits with them (`v-01-99`, `v-09-99`) are earlier that day. For Maria's visit the previous visit is Ana's of the same day, so a draft for it sees no findings since then; the story about findings is Ana's.
- Every client has a fresh finding for the open visit, and a history of four to six approved entries.

## What "valid FHIR R4" means here

Validated with the `fhir.resources` library, **structurally**: every resource must parse against the model of its type (field names, types, cardinality, required fields, patterns such as the id and dateTime formats). Not checked: profiles, terminology bindings, invariants written in FHIRPath, and our extension URLs (they are not defined by a published profile). The official validator is a Java program and is not used.

Which models:

- The tests (`fhir_r4.validate`) use the **R4B** models of `fhir.resources` 8.4, because that is what the version compatible with our pydantic provides.
- As a one-off check, on 2026-12-01 all 188 resources of the synthetic data set were also parsed with `fhir.resources` 6.4.0, which holds the **R4 (4.0.1)** models, in a scratch environment with pydantic 1. All passed.
- The field names of the nine resources we use or plan to use (`Patient`, `Practitioner`, `PractitionerRole`, `Encounter`, `Task`, `Composition`, `Provenance`, `AuditEvent`, `Observation`) are identical in the two model sets. Cardinalities and bindings were not compared.

So: our resources are valid against R4 as far as structural validation can tell, and the R4B tests in the build are an equal check for these resources.

## Known limits

- A save of an entry and its audit record are two calls; see `docs/CONTRACT.md` section 3.
- `core/review` writes the audit record only after the change is saved, and writes none for a refused action.
- `core/context` takes findings whose period ends on or after the day the client's previous visit started (all findings when there is no earlier visit), the five newest approved entries, and the open tasks.
- A handover that lists an entry that does not exist is refused with `InvalidState` (rule 5), also by the fake store.
- A connection is opened per call. Fine for the MVP; a pool is the first thing to add under load.
