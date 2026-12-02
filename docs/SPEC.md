# Spec: nursing documentation and handover MVP

Status: draft for agreement, 2026-12-01. Nothing is built yet. Once agreed, this document is the reference for the build, and changes to it are made here first.

## 1. What we are building

A small working system that proves one loop on synthetic data:

1. A nurse finishes a home visit and dictates in their own language.
2. The system writes a draft nursing entry in German, using the dictation plus what is already known about the client, including sensor and wound findings.
3. The nurse sees the German draft next to a version in their own language, edits it, and approves or discards it.
4. Only approved entries enter the record.
5. The next nurse gets a handover built from approved entries.

The MVP also answers one research question: which of three language models does the drafting job best.

### In scope

- Dictation in the nurse's language, with typing as a fallback.
- German draft entry where every sentence names its source.
- Review, edit, approve, discard.
- Handover summary and acknowledgement.
- Comparison of three language models on the same test set.
- A React web interface for demonstrations.

### Out of scope

- Real client data.
- Live sensor and wound feeds. We use fixture files in an agreed format.
- Integration with care providers' existing documentation software.
- Offline use, care planning, billing.

### The whole thing in one picture

Read it top to bottom: the nurse works in the interface, the core runs the loop, and the core reaches the outside world only through ports. Solid arrows are the flow of work. Dotted arrows show which adapter stands behind each port. Everything inside the large box runs on one machine; Claude is the only part outside it.

```mermaid
flowchart TB
    NURSE(["Nurse: dictates in own language,<br/>reviews, approves"])
    NEXT(["Next nurse: reads and<br/>acknowledges handover"])

    subgraph LOCAL["One machine, no outside calls by default (G2)"]
        UI["React interface"]
        API["Backend API"]

        subgraph CORE["Core logic: knows ports only"]
            direction LR
            CTX["1 context<br/>collect what is known"]
            DRAFT["2 drafting<br/>German draft +<br/>back-translation"]
            CHECK["3 source_check<br/>reject sentences<br/>without a source"]
            REVIEW["4 review<br/>edit, approve,<br/>discard"]
            HAND["5 handover<br/>approved entries only"]
            CTX --> DRAFT --> CHECK --> REVIEW --> HAND
        end

        subgraph PORTS["Ports: the five interfaces"]
            direction LR
            P_STT["SpeechToText"]
            P_LLM["LanguageModel"]
            P_FIND["FindingSource"]
            P_REC["RecordStore"]
            P_AUD["AuditLog"]
        end

        subgraph ADAPTERS["Adapters: replaceable, chosen in config"]
            direction LR
            A_WH["Whisper<br/>large-v3-turbo"]
            A_G["Ollama<br/>gemma3:27b"]
            A_Q["Ollama<br/>qwen3.8:27b-mlx"]
            A_C["Anthropic<br/>adapter"]
            A_FIX["Fixture files:<br/>sensor + wound"]
            A_FHIR["FHIR R4 mapper<br/>+ Postgres"]
            A_AUD["Postgres<br/>audit table"]
        end

        EVAL["evaluation<br/>same test set,<br/>three models, one report"]
    end

    CLAUDE[("Claude API<br/>claude-opus-5-5<br/>synthetic data only (G3)")]

    NURSE --> UI --> API --> CORE
    HAND --> NEXT
    CORE --> PORTS

    P_STT -.-> A_WH
    P_LLM -.-> A_G
    P_LLM -.-> A_Q
    P_LLM -.-> A_C
    P_FIND -.-> A_FIX
    P_REC -.-> A_FHIR
    P_AUD -.-> A_AUD

    A_C --> CLAUDE
    EVAL --> P_LLM
```

The life of one entry, which is where the approval rule sits:

```mermaid
stateDiagram-v2
    [*] --> Dictated: nurse speaks or types, audio dropped after transcription (G7)
    Dictated --> Drafted: model writes German draft
    Drafted --> Rejected: a sentence has no valid source
    Rejected --> Drafted: redraft
    Drafted --> InReview: nurse sees draft and back-translation
    InReview --> InReview: nurse edits
    InReview --> Approved: nurse approves (G5)
    InReview --> Discarded: nurse discards
    Approved --> InRecord: stored as final
    InRecord --> InHandover: included in next handover
    Discarded --> [*]
    InHandover --> [*]
```

## 2. Architecture

### Principle

The core logic never talks to a model, a database, or a data standard directly. It talks to a small interface (a "port"). Each port has one or more interchangeable implementations ("adapters"), chosen in a config file. Replacing a model, the storage format, or the FHIR version means writing one new adapter. The core and the other adapters do not change.

### Ports and adapters

| Port | What the core asks for | Adapters in the MVP | Later, without touching the core |
|---|---|---|---|
| `SpeechToText` | Audio in, transcript and detected language out | Whisper large-v3-turbo, local | Whisper large-v3, any other speech model |
| `LanguageModel` | Prompt and output shape in, structured result out | Ollama `gemma3:27b`; Ollama `qwen3.8:27b-mlx`; Anthropic `claude-opus-5-5` | Any local or hosted model |
| `RecordStore` | Save and load clients, visits, entries, handovers | FHIR R4 JSON in Postgres | FHIR R5, a real FHIR server, a partner's system |
| `FindingSource` | Findings for a client since a date | Fixture files | Live sensor and wound services |
| `AuditLog` | Record who did what and when | Postgres table | A shared project audit service |

### Where FHIR sits

The core works with its own plain data types (client, visit, finding, entry, handover). FHIR R4 exists in exactly one module, the mapper inside the `RecordStore` adapter, which converts between those types and FHIR resources. No other code imports FHIR. A move to R5 or to Austrian profiles is a second mapper beside the first.

### Core modules

| Module | Job |
|---|---|
| `context` | Collect what is known: recent entries, open tasks, findings since the last visit |
| `placeholders` | Replace names with placeholders before a model call, restore them after |
| `drafting` | Build the prompt, call the model, get the German draft and the back-translation |
| `source_check` | Reject any draft sentence whose source does not exist in the context |
| `review` | Hold drafts, apply edits, approve or discard |
| `handover` | Summarise approved entries for the next nurse |
| `evaluation` | Run the test set against each model and score the results |

### Repository layout

```
backend/
  app/
    core/            context, drafting, source_check, review, handover
    domain/          plain data types, no outside dependencies
    ports/           the five interfaces
    adapters/
      speech/        whisper_local
      llm/           ollama, anthropic
      records/       postgres_fhir_r4 (store + mapper)
      findings/      fixtures
      audit/         postgres
    api/             HTTP endpoints
    config/          which adapter each port uses
  tests/
evaluation/          test set, runner, scoring, reports
frontend/            React app
data/
  synthetic/         clients, histories, findings fixtures
docs/                this spec, the finding format
MILESTONES.md
```

Dependency rule: `core` and `domain` import from `ports` only. Adapters import from `ports` and `domain`. Nothing imports from an adapter except the config that wires it up. A test enforces this.

### Technology

| Part | Choice | Why |
|---|---|---|
| Backend | Python, FastAPI | Best support for speech and evaluation tooling |
| Database | Postgres | Agreed earlier; JSON columns hold FHIR resources |
| Frontend | React with TypeScript, built with Vite | Requested; talks to the backend over HTTP only |
| Local models | Ollama, already installed | Runs both local candidates |
| Speech | Whisper large-v3-turbo on the Mac | Fits the machine, covers the languages |

## 3. Data

### Finding format (what the sensor and wound teams deliver)

One envelope for every finding. Only `payload` differs by type.

```json
{
  "id": "f-001",
  "type": "sensor | wound",
  "client_id": "c-01",
  "period": { "start": "2026-11-28", "end": "2026-11-30" },
  "payload": {},
  "confidence": "low | medium | high",
  "review": { "status": "unreviewed | reviewed", "by": null, "on": null },
  "source": { "system": "sensor_fixture", "record_id": "s-118" }
}
```

### How our data maps to FHIR R4

| Our type | FHIR resource | Note |
|---|---|---|
| Client | `Patient` | Synthetic |
| Nurse | `Practitioner` | |
| Visit | `Encounter` | |
| Finding | `Observation` (plus `Device` for sensors) | `preliminary` until reviewed |
| Wound photo | `DocumentReference` | |
| Entry | `Composition` | `preliminary` is a draft, `final` is approved, the nurse is the `attester` |
| Handover | `Composition` | Built from `final` entries only |
| Open task | `Task` | |
| Sentence sources | `Provenance` | Links an entry to dictation, findings, and the model used |
| Audit record | `AuditEvent` | |

## 4. Model decisions

### Speech

Whisper large-v3-turbo, running locally. Large-v3 is kept as the reference to compare against on a short recorded sample per language.

### Drafting, translation, handover

Three candidates, run through the same interface with the same prompts:

| Candidate | Where it runs | Role |
|---|---|---|
| `gemma3:27b` | Local, Ollama | Default for the demo |
| `qwen3.8:27b-mlx` | Local, Ollama | Second local candidate |
| `claude-opus-5-5` | Anthropic API | Hosted reference, to measure the gap |

The Claude model is a config value. Changing it to another Claude model is a one-line change.

Translation and drafting happen in one call. The back-translation into the nurse's language is a second call.

### How the three are compared

One test set: synthetic visit scenarios, each with a dictation transcript in several languages, the client context, and a list of facts the entry must contain.

| Measure | How it is scored |
|---|---|
| Invented facts | Count of statements with no support in the input. Automatic check first, then a nursing expert on a sample |
| Missing facts | Count of required facts absent from the draft |
| Source accuracy | Share of sentences whose named source really supports them |
| German quality | Rating by a German-speaking nurse, 1 to 5 |
| Translation fidelity | Per language: does the back-translation match what was dictated |
| Valid output | Share of replies that match the required shape first time |
| Speed | Seconds per draft on this machine, or over the API |
| Cost | Per draft, for the hosted model |

A model never grades its own output. Human judgement on a sample is the final word; automatic scores are for coverage.

The result is a report with one table per measure and a recommendation.

## 5. Data governance decisions

These are the decisions the build will follow. Items marked "needs sign-off" are proposals that the project's data protection lead has to confirm before any real data is used.

| # | Decision | Status |
|---|---|---|
| G1 | The MVP uses synthetic clients only. No real client data is loaded at any point | Decided |
| G2 | Local is the default. Speech, drafting, storage all run on one machine with no outside calls | Decided |
| G3 | Claude receives synthetic data only, and only during evaluation and when chosen explicitly in the demo | Decided |
| G4 | Sending real data to any hosted model requires: a data processing agreement, agreed retention terms, placeholder names in the text, and written approval | Needs sign-off |
| G5 | Nothing enters the record without a named nurse's approval. The database enforces this, not the screen | Decided |
| G6 | Unreviewed findings are shown as preliminary in a draft, or left out | Decided |
| G7 | Audio is never kept. The upload is held in memory, transcribed, and dropped. For one audio format the speech step needs a temporary file; it is removed before the request returns, also on failure. The transcript is kept with the entry as its source. (Changed 2026-12-01 after the contract check: stricter than the first draft, which kept audio until approval) | Needs sign-off |
| G8 | Every read, create, edit and approval is written to the audit log with who, what, when | Decided |
| G9 | Application logs contain IDs and timings only, never dictation or entry text | Decided |
| G10 | Names known to the record (client, nurse) are replaced with placeholders before text reaches any model, local or hosted. Names of other people mentioned in a dictation are not recognised yet; see the open points | Decided, with a known limit |
| G11 | The API key lives in a local `.env` file that is never committed. The app runs without it, with Claude switched off | Decided |
| G12 | Roles: nurse (write and approve own entries, read approved entries and handovers), reviewer (read approved entries; the review of a finding happens in the partner's system and arrives with the finding), admin (read the audit log only). No role can edit an approved entry; corrections are new entries | Needs sign-off |

## 6. Rules that do not bend

1. A draft sentence without a valid source is rejected by code before the nurse sees it.
2. The nurse always sees the German draft and the version in their own language side by side.
3. Approval is a deliberate action by a logged-in nurse. There is no auto-approve.
4. Handover is built from approved entries only.

## 7. Open points

| Point | Needed from | Blocks |
|---|---|---|
| Which languages to support first | Care provider partners | Nothing. Defaults until then: German, Romanian, Slovak, Hungarian, Bosnian/Croatian/Serbian and English, kept in a data file |
| Entry template: sections and wording | Care provider partners | Nothing. A placeholder template in a data file is used until then |
| Sign-off on G4, G7, G12 | Data protection lead | Any real data. Not the MVP |
| Recognising names of third parties in a dictation (relatives, doctors) so they are also replaced | Lead, with the data protection lead | Any real data. Not the MVP |
| Claude API key in `.env` | Project owner | Evaluation of the third model only |
| Human review: native-speaking nurses for the test dictations, a nursing expert for rating drafts | Care provider partners | Nothing in the MVP. For the MVP an independent AI reviewer session does both (owner's decision, 2026-12-01), and the report is marked accordingly. Needed before the results are used for a real decision |
