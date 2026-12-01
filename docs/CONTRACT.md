# Contract: the interfaces between the parts

Status: draft, open for the contract check at the start of Wave 1. After that check it is frozen, and changes go through the Lead.

The code is the source of truth. This document explains it; where they differ, tell the Lead.

## 1. Layers and the import rule

| Layer | Folder | May import |
|---|---|---|
| Domain | `backend/app/domain/` | Standard library only |
| Ports | `backend/app/ports/` | Domain |
| Core | `backend/app/core/` | Domain, ports, other core modules |
| Adapters | `backend/app/adapters/` | Domain, ports, any third-party library |
| Config | `backend/app/config/` | Everything; the only place that loads adapters |
| API | `backend/app/api/` | Core (through `Workflow`), domain, config. Never an adapter |

`backend/tests/unit/test_dependency_rule.py` fails the build when this is broken.

## 2. Domain types

Defined in `backend/app/domain/models.py`. All are frozen dataclasses; change one with `dataclasses.replace`.

| Type | Meaning | Notes |
|---|---|---|
| `User` | Nurse, reviewer or admin | `language` is what they dictate and read in |
| `Client` | The person cared for | |
| `Visit` | One home visit by one nurse | |
| `Finding` | A sensor or wound finding | `origin` is called `source` in the partner format; `reviewed` is a shortcut for the review status |
| `CareTask` | An open task for a client | |
| `Dictation` | What the nurse said, as text | In the spoken language |
| `Sentence` | One sentence of an entry | `sources` must not be empty; `preliminary` is set by the source check |
| `SourceRef` | Pointer to a source | `kind` is one of `dictation`, `finding`, `entry`, `task`, `nurse` |
| `Entry` | A nursing entry | `status` is `draft`, `approved` or `discarded`; `back_translation` has one item per sentence |
| `Handover` | Summary for the next nurse | Built from approved entries only |
| `Context` | Everything known when a draft is written | `source_ids()` lists what a sentence may cite |
| `AuditRecord` | Who did what, when | |

Errors, in `backend/app/domain/errors.py`: `NotFound`, `NotAllowed`, `InvalidState`, `ApprovalRequired`.

## 3. The five ports

Defined in `backend/app/ports/`. Every adapter has a `name` attribute.

### SpeechToText

```python
def transcribe(self, audio: bytes, language: str | None = None) -> Transcript
```

Returns text in the spoken language plus the language code. Does not translate.

### LanguageModel

```python
def generate(self, request: ModelRequest) -> dict
```

`ModelRequest` has `system`, `prompt` and `schema` (a JSON Schema with a `title`). The reply must match the schema; the adapter is responsible for that, by whatever means its model offers, and raises `ModelError` when it cannot. Three schemas exist today: `Draft`, `BackTranslation`, `Handover`.

Prompts carry their input as a JSON block between `<context>` and `</context>`. Names in it are already replaced by placeholders such as `[[PERSON_1]]`; an adapter must pass them through unchanged.

### RecordStore

Lookups, entries and handovers; see the file for the full list. Three rules every adapter enforces itself:

1. Saving an entry as `approved` without `approved_by` and `approved_at` raises `ApprovalRequired`.
2. Saving over an entry that is already `approved` or `discarded` raises `InvalidState`.
3. Saving a non-approved entry that carries an approver raises `InvalidState`.

`list_entries` returns newest first.

### FindingSource

```python
def findings_for(self, client_id: str, since: date | None = None) -> list[Finding]
```

### AuditLog

```python
def record(self, record: AuditRecord) -> None
def list(self) -> list[AuditRecord]
```

Append only.

## 4. Adding an adapter

1. Create `backend/app/adapters/<folder>/<name>.py`. Folders: `speech`, `llm`, `records`, `findings`, `audit`.
2. Give it a function `build(options: dict)` that returns the adapter.
3. Name it in `backend/config.yaml`. `options` from that file are passed to `build`.

Nothing else changes. Each folder has a `fake.py` to copy from. Secrets come from environment variables (loaded from `.env`), never from `config.yaml`.

A language model entry in the config also has a `name`. Several entries may use the same adapter with different options, for example two Ollama models.

## 5. Core modules and their owners

| Module | Function | Owner | State after Wave 0 |
|---|---|---|---|
| `core/workflow.py` | `Workflow`: one method per use case | Lead | Working |
| `core/placeholders` | `Masker.mask`, `unmask`, `leaks` | Lead | Working |
| `core/context` | `build_context(store, findings, visit, dictation)` | Developer A | Skeleton |
| `core/review` | `save_draft`, `edit_draft`, `approve`, `discard` | Developer A | Skeleton |
| `core/drafting` | `draft_sentences`, `back_translate` | Developer B | Skeleton, placeholder prompts |
| `core/source_check` | `check(sentences, context, nurse_id)` | Developer B | Skeleton |
| `core/handover` | `build_handover`, `acknowledge` | Developer B | Skeleton, placeholder prompt |

"Skeleton" means it runs on the fake adapters and passes the thin-path test. Owners may rewrite the inside freely. The function names and signatures above are what `Workflow` calls, so a change to them goes through the Lead.

## 6. HTTP API

The frontend calls these under `/api`, which the dev server forwards to the backend. JSON in and out. Dates and times are ISO 8601.

Every endpoint except `/health` and `/auth/login` needs the header `Authorization: Bearer <token>`.

| Method and path | Who | Body | Returns |
|---|---|---|---|
| `GET /health` | Anyone | | `{status, adapters}` |
| `POST /auth/login` | Anyone | `{username, password}` | `{token, user}` |
| `GET /me` | Any role | | `User` |
| `GET /models` | Any role | | `{models: [name], default}` |
| `GET /languages` | Any role | | `{languages: [{code, name}]}` |
| `GET /visits` | Nurse | | `[{visit, client}]`, the nurse's own visits |
| `GET /visits/{id}/context` | Nurse | | `Context` |
| `POST /visits/{id}/dictation` | Nurse | `{text, language, model?}` | 201 `{entry, rejected}` |
| `POST /visits/{id}/dictation/audio` | Nurse | Form: `audio` file, `language?`, `model?` | 201 `{entry, rejected}` |
| `GET /entries/{id}` | Author; anyone once approved | | `Entry` |
| `PATCH /entries/{id}` | Author | `{sentences: [{section, text}]}` | `Entry` |
| `POST /entries/{id}/approve` | Author | | `Entry` |
| `POST /entries/{id}/discard` | Author | | `Entry` |
| `GET /clients/{id}/handover` | Nurse | | `Handover` |
| `POST /handovers/{id}/acknowledge` | Nurse | | `Handover` |
| `GET /audit` | Admin | | `[AuditRecord]` |

`rejected` is a list of `{text, section, reason}`: sentences the source check removed. They are shown to the nurse as removed, never as part of the draft.

`PATCH /entries/{id}` replaces the whole sentence list. A line sent back unchanged keeps its sources. A changed or new line is sourced to the nurse.

Errors are `{error, detail}`:

| Status | When |
|---|---|
| 401 | No valid token |
| 403 | The role or person may not do this |
| 404 | Unknown id |
| 409 | Wrong state, e.g. approving twice or editing an approved entry |

### Known gaps, on purpose

| Gap | Who closes it | When |
|---|---|---|
| Login checks no password; the token is a fixed prefix plus the user id | Developer C | Wave 1 |
| Audio is held in memory for the call and never stored, so there is nothing to delete yet | Developer C | Wave 2, with real audio handling |
| No endpoint for a reviewer to mark a finding reviewed; review status comes with the finding | Lead decides after the contract check | Wave 1 |
| Reading an approved entry is open to every logged-in role | Lead decides after the contract check | Wave 1 |

## 7. Data files

| File | Content | Status |
|---|---|---|
| `data/languages.yaml` | Languages a nurse can dictate and read in | Default list, the Lead's assumption |
| `data/templates/entry_template.de.yaml` | Sections of an entry | Placeholder until the care providers supply theirs |
