# Contract: the interfaces between the parts

Status: **frozen, version 1, 2026-12-01**, after the contract check by all four sessions. A change now goes through the Lead and is announced to every session. Section 9 lists what the check changed.

The code is the source of truth. This document explains it; where they differ, tell the Lead.

## 1. Layers and the import rule

| Layer | Folder | May import |
|---|---|---|
| Domain | `backend/app/domain/` | Standard library only |
| Ports | `backend/app/ports/` | Domain |
| Core | `backend/app/core/` | Domain, ports, other core modules |
| Adapters | `backend/app/adapters/` | Domain, ports, `adapters/common.py`, any third-party library |
| Config | `backend/app/config/` | Everything; the only place that loads adapters |
| API | `backend/app/api/` | Core (through `Workflow`), domain, ports (for error types), config. Never an adapter |

`backend/tests/unit/test_dependency_rule.py` fails the build when this is broken.

Two rules for all code:

- **Logging:** only through the standard `logging` module, with logger names under `app.`. `app.config.logging_setup` pins the HTTP and model client libraries to WARNING, because at debug level they log prompts. A log line holds ids, names of models, counts and timings. It never holds dictation, entry, transcript or prompt text, and never a person's name (decision G9).
- **Heavy libraries:** imported inside the function or adapter that needs them, not at the top of a module, so the tests run without them.

## 2. Domain types

Defined in `backend/app/domain/models.py`. All are frozen dataclasses; change one with `dataclasses.replace`.

- Every datetime carries a timezone.
- Every id matches `[A-Za-z0-9.-]{1,64}`, so it is a valid FHIR id as it is.

| Type | Meaning | Notes |
|---|---|---|
| `User` | Nurse, reviewer or admin | `name` is the login name; `display_name` is the full name; `language` is the profile language |
| `Client` | The person cared for | `gender` (female, male, other, unknown) is FHIR's administrative gender. Added after the comparison found models guessing it (defect D5) |
| `Visit` | One home visit by one nurse | |
| `Finding` | A sensor or wound finding | `origin` is called `source` in the partner format; `reviewed` is a shortcut for the review status |
| `CareTask` | A task for a client | |
| `Dictation` | What the nurse said, as text | In the spoken language. Not stored on its own: its id and text live on the entry |
| `Sentence` | One sentence of an entry | `sources` is never empty in a stored entry; `preliminary` is set by the source check |
| `SourceRef` | Pointer to a source | `kind` is one of `dictation`, `finding`, `entry`, `task`, `nurse` |
| `Entry` | A nursing entry | `status` is `draft`, `approved` or `discarded`. `dictation_id` and `transcript` are what a `dictation` source points at. `back_translation` has one item per sentence |
| `Handover` | Summary for the next nurse | Built from approved entries only |
| `Context` | Everything known when a draft is written | `source_ids()` lists what a sentence may cite |
| `AuditRecord` | Who did what, when | See section 7 |

Errors, in `backend/app/domain/errors.py`: `NotFound`, `NotAllowed`, `InvalidState`, `ApprovalRequired`.

### Rules about entries that the types alone do not show

| Rule | Where it is enforced |
|---|---|
| A sentence that cites an unreviewed finding is `preliminary` (G6). The mark is a flag, not wording; the interface shows it, and the handover lists such sentences under "watch" | `core/source_check` |
| A line the nurse edits or adds is sourced to the nurse and is no longer preliminary: the nurse has taken it over | `Workflow.edit_entry` |
| The nurse's reading language is the language they dictated in; if that was German, their profile language; if that is German too, there is no second version | `Workflow` |
| An entry that has a reading language cannot be approved unless there is exactly one translated line per sentence (rule 2 of the spec) | `Workflow.approve_entry` |
| A sentence must sit in a section of the entry template | `core/source_check`, `Workflow.edit_entry` |
| The dictation language must be one of `data/languages.yaml` | `Workflow` |

## 3. The five ports

Defined in `backend/app/ports/`. Every adapter has a `name` attribute.

### SpeechToText

```python
def available(self) -> bool
def transcribe(self, audio: bytes, language: str | None = None) -> Transcript
```

- `audio` is the file exactly as the browser recorded it. The adapter accepts webm/opus, ogg, mp4 and wav and works out the format from the bytes. Nobody converts it on the way.
- Returns text in the spoken language plus the language code. Does not translate.
- The audio is never kept. A temporary file, if one is needed, is removed before returning, also on failure.
- Raises `SpeechUnavailable` or `SpeechError`.

### LanguageModel

```python
def available(self) -> bool
def generate(self, request: ModelRequest) -> ModelReply
```

- `ModelRequest` has `system`, `prompt` and `schema` (a JSON Schema with a `title`). Three schemas exist: `Draft`, `BackTranslation`, `Handover`.
- `ModelReply` has `data` (matches the schema) and `info`, a `CallInfo` with `model`, `seconds`, `attempts`, `first_reply_valid`, `input_tokens`, `output_tokens` and `raw_text`. Every adapter fills it; the evaluation depends on it.
- Getting valid structured output is the adapter's job, by whatever its model offers. It raises `ModelError` when the model answers but not validly, and `ModelUnavailable` when it cannot be reached.
- `available()` is cheap and never calls the model. `build()` never raises for a missing key or a server that is down, so the app always starts.
- Every adapter accepts the options `temperature` and `seed` where its model supports them, so the evaluation can make runs repeatable.
- Prompts carry their input as a JSON block between `<context>` and `</context>`. Names in it are already replaced by placeholders such as `[[PERSON_1]]`; an adapter passes them through unchanged.

### RecordStore

Lookups, entries and handovers; see the file for the full list. Three rules every adapter enforces itself:

1. Saving an entry as `approved` without `approved_by` and `approved_at` raises `ApprovalRequired`.
2. Saving over an entry that is already `approved` or `discarded` raises `InvalidState`.
3. Saving a non-approved entry that carries an approver raises `InvalidState`.
4. Saving an entry as `approved` with an approver who is not its author raises `InvalidState`. (Added at the Wave 1 gate.)
5. Saving a handover that lists anything but approved entries of its own client raises `InvalidState`. (Added at the Wave 3 gate.)
6. Saving over an existing handover raises `InvalidState`, unless the only change is to acknowledge it, once. (Added at the Wave 3 gate.)

Ordering: visits oldest first; entries newest first, by approval time when approved, otherwise creation time.

Passwords are not kept in the record store. Login is the API's business (section 6).

Saving an entry and writing its audit record are two separate calls. A crash between them can leave an approval without its audit line. Accepted for the MVP; noted against decision G8.

### FindingSource

```python
def findings_for(self, client_id: str, since: date | None = None) -> list[Finding]
```

Read only. Findings come from files in the partner format and are not copied into the record store. The review status arrives with the finding; nothing in this system changes it.

### AuditLog

```python
def record(self, record: AuditRecord) -> None
def list(self) -> list[AuditRecord]
```

Append only, returned oldest first.

## 4. Adding an adapter

1. Create `backend/app/adapters/<folder>/<name>.py`. Folders: `speech`, `llm`, `records`, `findings`, `audit`.
2. Give it a function `build(options: dict)` that returns the adapter.
3. Name it in `backend/config.yaml`. `options` from that file are passed to `build`.

Nothing else changes. Each folder has a `fake.py` to copy from. Secrets come from environment variables (loaded from `.env`), never from `config.yaml`.

A language model entry in the config also has a `name`. Several entries may use the same adapter with different options, for example two Ollama models. The default config keeps running on fakes; real adapters are added beside them.

### Data sets and the `seed` option

One format for every data set, read by `app.domain.seed.load_seed(folder)`:

| File | Content |
|---|---|
| `record.json` | `users`, `clients`, `visits`, `tasks`, `entries` (approved entries only) |
| `findings.json` | A list of findings in the partner envelope format |

| Folder | What | Owner |
|---|---|---|
| `data/scenario/` | Small fixed set the tests rely on. Ids are stable | Lead |
| `data/synthetic/` | 10 clients with histories, for the demo | Developer A |

Every records and findings adapter accepts the option `seed` (a folder, relative to the repository root) and loads that data set; without it, the scenario set. A store that keeps data between runs also accepts `reset: true`, which empties it before loading. `app.adapters.common` has the helpers. This is what lets the same scenarios run against any adapter.

Both data sets contain the four users `ana`, `maria` (nurses), `ruth` (reviewer) and `admin`.

### Dependencies

`backend/pyproject.toml` has one dependency group per lane: `records`, `models`, `interface`, `acceptance`. Add to your own group only. Do not commit changes to `backend/uv.lock`; the Lead rebuilds it at each merge.

## 5. Core modules and their owners

| Module | Functions | Owner |
|---|---|---|
| `core/workflow.py` | `Workflow`: one method per use case | Lead |
| `core/placeholders` | `Masker.mask`, `unmask`, `leaks`, `placeholders` | Lead |
| `core/context` | `build_context(store, findings, visit, dictation)` | Developer A |
| `core/review` | `save_draft`, `edit_draft`, `approve`, `discard` | Developer A |
| `core/drafting` | `draft_sentences(...) -> Drafted`, `back_translate(...) -> Translated`, `wrap_context` | Developer B |
| `core/source_check` | `check(sentences, context, sections, nurse_id)` | Developer B |
| `core/handover` | `build_handover`, `acknowledge` | Developer B |

All of these run on the fake adapters today. Owners may rewrite the inside freely. The function names and signatures are what `Workflow` calls, so a change to them goes through the Lead.

`Workflow` methods: `adapters`, `model_list`, `find_user`, `get_user`, `visits_for`, `visit_context`, `draft_from_audio`, `draft_from_text`, `preview_draft`, `get_entry`, `entries_for`, `edit_entry`, `approve_entry`, `discard_entry`, `handover_for`, `acknowledge_handover`, `audit_records`.

`preview_draft` runs exactly the drafting path of the product but saves and logs nothing. It exists for the evaluation. `EntryView.calls` carries the `CallInfo` of each model call made for a draft; the API does not return it.

### What the name replacement does and does not do

`Masker` replaces the names the record knows: the client, the acting user, and whoever wrote or approved the earlier entries that are sent along as context. That includes short grammatical endings such as "Hildes" or "Popescului". It does not recognise a third person mentioned in a dictation, such as a relative or a doctor. With synthetic data this is harmless. It is an open point in the spec before any real data.

## 6. HTTP API

The frontend calls these under `/api`, which the dev server forwards to the backend. JSON in and out. Dates and times are ISO 8601.

Every endpoint except `/health` and `/auth/login` needs the header `Authorization: Bearer <token>`.

| Method and path | Who | Body | Returns |
|---|---|---|---|
| `GET /health` | Anyone | | `{status, adapters}` |
| `POST /auth/login` | Anyone | `{username, password}` | `{token, user}` |
| `POST /auth/logout` | Any role | | `{}` |
| `GET /me` | Any role | | `User` |
| `GET /users/{id}` | Any role | | `{id, name, role}`, to show a name for an id. (Added in Wave 3.) |
| `GET /models` | Any role | | `{models: [{name, available}], default}` |
| `GET /languages` | Any role | | `{languages: [{code, name}]}` |
| `GET /template` | Any role | | `{sections: [title]}` |
| `GET /visits` | Nurse | | `[{visit, client, entries: [{id, status, author_id}]}]`, the nurse's own visits |
| `GET /visits/{id}/context` | Nurse | | `Context` |
| `POST /visits/{id}/dictation` | Nurse | `{text, language, model?}` | 201 `EntryView` |
| `POST /visits/{id}/dictation/audio` | Nurse | Form: `audio` file, `language?`, `model?` | 201 `EntryView` |
| `GET /entries?visit_id=&status=` | Nurse | | `[Entry]`, the nurse's own, newest first |
| `GET /entries/{id}` | Author; nurses and reviewers once approved | | `EntryView` |
| `PATCH /entries/{id}` | Author | `{sentences: [{section, text}]}` | `EntryView` |
| `POST /entries/{id}/approve` | Author | | `EntryView` |
| `POST /entries/{id}/discard` | Author | | `EntryView` |
| `GET /clients/{id}/handover` | Nurse | | `Handover` |
| `POST /handovers/{id}/acknowledge` | Nurse | | `Handover` |
| `GET /audit` | Admin | | `[AuditRecord]` |

`EntryView` is `{entry, client, sources, rejected}`:

- `sources` is a list of `{kind, id, label, text}`, one per distinct source cited in the entry, already resolved to something a person can read.
- `rejected` is a list of `{text, section, reason}`: sentences the source check removed. It is filled only in the reply to a dictation. They are shown as removed, never as part of the draft.

`PATCH /entries/{id}` replaces the whole sentence list and redoes the version in the nurse's language. A line sent back unchanged keeps its sources.

`GET /clients/{id}/handover` returns the same handover, with the same id, until the approved entries change.

### Login

The API owns login. User names and salted password hashes live in a file inside `backend/app/api/`, matched to the record store's users by login name. Tokens are random, held in memory, and expire. The demo passwords are documented in the README. The skeleton on `main` still checks no password; Developer C replaces it.

### Audio

The uploaded audio is held in memory for the one request, handed to the speech port, and dropped. The API never writes it to disk and keeps no reference to it, and it refuses uploads over 50 MB. The speech adapter may write a temporary file for a format it cannot read from memory, and removes it before returning. Nothing is left to delete later (decision G7).

The transcript of what was understood is part of the entry (`entry.transcript`) and is shown to the nurse beside the draft, so a speech recognition error can be seen.

### Errors

Every error, including 401 and validation errors, is `{error, detail}`.

| Status | `error` | When |
|---|---|---|
| 401 | `Unauthorized` | No valid token, or wrong user name or password |
| 403 | `NotAllowed` | The role or person may not do this |
| 404 | `NotFound` | Unknown id |
| 409 | `InvalidState`, `ApprovalRequired` | Wrong state, e.g. approving twice, editing an approved entry, approving without the nurse's-language version |
| 422 | `ValidationError`, `SpeechError` | The request body is malformed, or the audio could not be transcribed |
| 502 | `ModelError` | The model answered but not validly |
| 503 | `ModelUnavailable`, `SpeechUnavailable` | The model or speech recognition cannot be reached |

## 7. Audit records

`AuditRecord(who, action, what, when)`. `who` is a user id.

| Action | `what` | Written when |
|---|---|---|
| `read` | `visits:<user id>` | A nurse lists their visits |
| `read` | `visit:<id>` | A visit's context is read, including for a draft |
| `read` | `entries:<user id>` | A nurse lists their entries |
| `read` | `entry:<id>` | An entry is read |
| `read` | `handover:<id>` | A handover is read |
| `create` | `entry:<id>` | A draft is saved |
| `update` | `entry:<id>` | A draft is edited |
| `approve` | `entry:<id>` | An entry is approved |
| `discard` | `entry:<id>` | A draft is discarded |
| `acknowledge` | `handover:<id>` | A handover is acknowledged |

## 8. Data files

| File | Content | Status |
|---|---|---|
| `data/languages.yaml` | Languages a nurse can dictate and read in | Default list, the Lead's assumption |
| `data/templates/entry_template.de.yaml` | Sections of an entry | Placeholder until the care providers supply theirs |
| `data/scenario/` | Fixed test data set | Lead |
| `data/synthetic/` | Demo data set | Developer A, Wave 1 |

## 9. What the contract check changed

| Raised by | Gap | Decision |
|---|---|---|
| A, C | No place for passwords | The API owns login, with its own file of hashes. No password in the record store or the domain |
| T, A | No way to load the same data into different adapters | One data set format, a `seed` option on every records and findings adapter, a fixed scenario set |
| T, A, C | The dictation id was not kept | `Entry.dictation_id` added |
| T, B | No measurements from a model call | `generate` returns `ModelReply` with `CallInfo` |
| B | No way to say a model or speech is unavailable | `available()`, `ModelUnavailable`, `SpeechError`, `SpeechUnavailable`; `/models` reports availability |
| T | Back-translation language disagreed with outcome BO3 | The dictation language first, then the profile language |
| T | Approval worked without the nurse's-language version | Approval is refused until it is complete |
| C | A screen could not show what a source says, or the client | Every entry endpoint returns `EntryView` |
| C | No way back to a draft | `GET /entries`, and entries on the visit list |
| C, B | Audio format unspecified | The speech adapter accepts what browsers record; nobody converts |
| C, T | Audio storage and deletion | Audio is never stored. Stricter than the first draft of G7 |
| C, T | Error shapes differed; model errors were 500 | One error shape; 502 and 503 for model and speech |
| T, B | Names with endings reached the model | `Masker` covers endings; third-party names are a documented limit |
| T | A sentence in an unknown section was accepted | Rejected by the source check |
| T | Audit `what` values and order undefined | Section 7 |
| T | No rule for logs | Section 1 |
| C, A | Who reads approved entries; reviewer marking findings | Nurses and reviewers read approved entries; admin sees the audit log only. Marking a finding reviewed is out of the MVP |
| A | Context ignored "since the last visit" | `RecordStore.list_visits_for_client` added; Developer A applies it in `core/context` |
| T | Evaluation needs the product's drafting path without saving | `Workflow.preview_draft` |
| B, T | Dependencies and the lock file | One group per lane; the Lead rebuilds the lock file |
