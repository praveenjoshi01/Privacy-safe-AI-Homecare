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

**`reset: true` only works on a database whose name contains `test`**; on any other it raises an error. Only `make seed` (the command below) empties the demo database, because it says so explicitly. The unit tests of this lane use their own database `homecare_test_records` (`RECORDS_TEST_DATABASE_URL`), so they never collide with the Tester's runs on `homecare_test`.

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
| `handover` | `Composition` of type `handover` | `patient_id`, `created_at` |

Every table has the whole resource in a `resource jsonb` column. Findings are not stored; they stay in the partner files (`docs/finding-format.md`). Audit records arrive in Wave 2.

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

Statuses: draft is `preliminary`, approved is `final`, discarded is `entered-in-error`. Nothing but `TRUNCATE` (used only by `reset`) removes an entry.

A tester can check it with SQL in `homecare_test`, for example:

```sql
-- refused by entry_approval_complete
insert into entry (id, patient_id, encounter_id, author_id, status, created_at, resource)
values ('x-1', 'c-01', 'v-01', 'n-01', 'final', now(), '{}');
```

Postgres evaluates check constraints in name order, and a `BEFORE` trigger runs before any check. So a row that breaks several rules reports the first by name: `entry_approval_complete`, then `entry_approver_is_author`, then `entry_approver_only_when_final`, then `entry_resource_matches_columns`, then `entry_status_known`. A hand-written row must also keep `resource` consistent with the columns (status, approver, time), or `entry_resource_matches_columns` fires. The tests in `backend/tests/unit/records/test_postgres_store.py` write raw SQL like this.

Other raw-SQL facts a tester can rely on: `update entry set status = 'final' where id = ...` on a draft with no approver fails with `entry_approval_complete`; any `update` or `delete` of a `final` or `entered-in-error` entry fails with SQLSTATE `HC001` (`HC002` for delete); `truncate` is the one way to remove entries, and `reset` is the only code that does it.

## The audit table (decision G8)

| Name | Kind | Refuses |
|---|---|---|
| `audit_event` | table: `seq` (order of writing), `recorded`, `who`, `action`, `what`, `resource` (an `AuditEvent`) | |
| `audit_event_append_only` | trigger, SQLSTATE `HC003` | `UPDATE` and `DELETE` of any row |
| `audit_event_no_truncate` | trigger, SQLSTATE `HC003` | `TRUNCATE` |
| `audit_event_resource_matches_columns` | check | a row whose JSON disagrees with `who`, `action`, `what` or `recorded` |

The log is read in order of `seq`, which is the order of writing. The adapter's `reset: true` (test databases only) switches off `audit_event_no_truncate` for the one statement that empties the log and switches it on again; nothing else bypasses the triggers.

A Postgres audit record: `who` is a user id, `action` one of `read`, `create`, `update`, `approve`, `discard`, `acknowledge`, `what` as in `docs/CONTRACT.md` section 7. In the `AuditEvent` the action is the code in `subtype`, the actor is `agent[0].who`, the target is `entity[0].what.identifier.value`, the time is `recorded`.

## How our types map to FHIR

| Our type | Resource | Notes |
|---|---|---|
| `Client` | `Patient` | |
| `User` | `Practitioner` + `PractitionerRole` | login name in `identifier`, full name in `name.text`, language in `communication`, role in the `PractitionerRole` code |
| `Visit` | `Encounter` | class `HH` (home health); status `finished` when it has an end, else `planned` |
| `CareTask` | `Task` | open is `requested`, done is `completed` |
| `AuditRecord` | `AuditEvent` | action in `subtype` (`AuditEvent.action` only has create/read/update/delete/execute) |
| `Entry` | `Composition` | `status` as above; the nurse who approved is `attester` (mode `legal`) with the time; **one `section` per sentence**, in order, so sections need not be contiguous |
| sentence sources, model | `Provenance` | one `entity` (role `source`) per cited source with the sentence index in an extension; the model is an `agent` |
| `Handover` | `Composition` | one `section` per item; the nurse who acknowledged is `attester` (mode `professional`) |

Things FHIR has no field for go into extensions under `https://homecare-mvp.example/fhir/StructureDefinition/` (a placeholder base address): the exact sentence text, the `preliminary` flag, the transcript and its language, the dictation id, the back-translation lines and their language, the model name. The extension holds the exact value; the readable `text.div` of a section is for people and is never read back. A dictation has no FHIR resource of its own, so a source of kind `dictation` is a reference by `identifier`. Two encodings worth knowing: an empty text is left out (FHIR forbids an empty string) and reads back as empty; an empty back-translation line is the code `empty`.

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
- Handover rules (an unapproved entry never appears in stored handover data; an acknowledged handover is frozen) come in Wave 3.
- A connection is opened per call. Fine for the MVP; a pool is the first thing to add under load.
