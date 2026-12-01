# Nursing documentation and handover MVP

Part of a research project on privacy-safe AI for home care in Austria. A nurse dictates after a visit, the system drafts the German entry from what is already known, and nothing enters the record before the nurse approves it.

Synthetic data only. No real client data belongs in this repository or on a machine running it.

## Documents

| File | What it is |
|---|---|
| [docs/SPEC.md](docs/SPEC.md) | What we build: architecture, model decisions, data governance |
| [docs/CONTRACT.md](docs/CONTRACT.md) | The interfaces between the parts, and the HTTP API |
| [WORKLOAD.md](WORKLOAD.md) | Who builds what, in which order |
| [MILESTONES.md](MILESTONES.md) | Where we are |

## Run it

Needs `uv`, `pnpm` and Postgres 17 (`brew install postgresql@17`, then `make db-start` and `make db-create`). The default config runs on in-memory stand-ins and needs no database.

```bash
make setup
```

```bash
make dev
```

Then open http://localhost:5173. The backend answers at http://127.0.0.1:8000/health.

```bash
make test
```

## Demo logins

Synthetic users only. These passwords are for the demo; the salted hashes live in `backend/app/api/users.yaml`.

| User | Role | Password |
|---|---|---|
| `ana` | Nurse (dictates in Romanian) | `ana-demo-2026` |
| `maria` | Nurse (German) | `maria-demo-2026` |
| `ruth` | Reviewer | `ruth-demo-2026` |
| `admin` | Admin (audit log) | `admin-demo-2026` |

Frontend tests: `cd frontend && pnpm test`.

In dev mode React renders every page twice, so each read shows up twice in the audit log. A production build does not do this.

### Running the demo

```bash
make db-start   # Postgres
make seed       # load the synthetic data, empties the demo database first
make demo       # real parts: Postgres, Whisper, local models
```

Then open http://localhost:5173. The step-by-step walk-through is in [docs/demo-script.md](docs/demo-script.md). To swap an adapter, add a module under `backend/app/adapters/<folder>/` with a `build(options)` function and name it in `backend/config.yaml` (or `config.demo.yaml`). The steps are in [docs/CONTRACT.md](docs/CONTRACT.md) section 4.

### Trying the microphone by hand

1. Run `make db-start`, `make seed` and `make demo`, open http://localhost:5173 and sign in as `ana`.
2. Open a visit, choose "Record audio", press "Start recording" (allow the microphone), speak for 10 to 20 seconds, then press "Stop recording".
3. Press "Create draft from audio" and wait about a minute and a half. The draft appears for review. No audio file is stored anywhere. "or choose an audio file" sends a file the same way.

## Replace a part

Each outside dependency sits behind a port. To swap one, add a module under `backend/app/adapters/<folder>/` with a `build(options)` function and name it in `backend/config.yaml`. Details in [docs/CONTRACT.md](docs/CONTRACT.md).
