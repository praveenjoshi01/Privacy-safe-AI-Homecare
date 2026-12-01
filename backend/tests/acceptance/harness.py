"""The acceptance harness: builds the system from a config profile and drives it.

Two drivers give the scenarios the same view of the system:

- `WorkflowDriver` calls `Workflow` directly.
- `HttpDriver` goes through the HTTP API, as a person using the interface does.

Both return a `Result` with an HTTP-style status and a JSON-style body, so
one set of steps runs over either. The language model of every profile is
wrapped in a `ProbeModel`, which records what it was sent and lets a
scenario plant a reply, whatever adapter stands behind it.
"""

from __future__ import annotations

import atexit
import importlib.util
import json
import os
import re
from urllib.parse import urlparse
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from fastapi.encoders import jsonable_encoder

from app.config.settings import load_settings
from app.config.wiring import FOLDERS, build_workflow
from app.core.workflow import EntryView, Workflow
from app.domain.errors import ApprovalRequired, InvalidState, NotAllowed, NotFound
from app.ports import ModelError, ModelReply, ModelRequest, ModelUnavailable, SpeechError
from app.ports import SpeechUnavailable

ACCEPTANCE_DIR = Path(__file__).resolve().parent
PROFILES_DIR = ACCEPTANCE_DIR / "profiles"
BACKEND_DIR = ACCEPTANCE_DIR.parents[1]
REPO_DIR = BACKEND_DIR.parent
FEATURES_DIR = REPO_DIR / "features"

DEFAULT_PROFILE = "fake"

# Login passwords for the scenario users. The Wave 0 API checks none.
# Developer C's login (Wave 1) will need the demo passwords from the README.
PASSWORDS: dict[str, str] = {
    # Filled in by the Lead at the Wave 1 merge, from the README's demo logins.
    "ana": "ana-demo-2026",
    "maria": "maria-demo-2026",
    "ruth": "ruth-demo-2026",
    "admin": "admin-demo-2026",
}

_CONTEXT = re.compile(r"<context>\s*(.*?)\s*</context>", re.DOTALL)


# --- profiles ------------------------------------------------------------


def profile_path(name: str) -> Path:
    return PROFILES_DIR / f"{name}.yaml"


def profile_names() -> list[str]:
    return sorted(p.stem for p in PROFILES_DIR.glob("*.yaml"))


def selected_profile() -> str:
    return os.environ.get("ACCEPTANCE_PROFILE", DEFAULT_PROFILE)


def missing_adapters(name: str) -> list[str]:
    """Adapter modules a profile names that do not exist yet."""
    settings = load_settings(profile_path(name))
    choices = [
        ("speech", settings.speech),
        ("records", settings.records),
        ("findings", settings.findings),
        ("audit", settings.audit),
        *(("language_model", m) for m in settings.language_models),
    ]
    missing = []
    for port, choice in choices:
        module = f"app.adapters.{FOLDERS[port]}.{choice.adapter}"
        if importlib.util.find_spec(module) is None:
            missing.append(module)
    return missing


# --- the language model probe ---------------------------------------------


class ProbeModel:
    """Wraps any language model adapter for the scenarios.

    - `requests`: everything the model was sent.
    - `extra_draft_sentences`: sentences added to every Draft reply. A source
      id "{dictation}" is replaced by the id of the dictation in the prompt.
    - `extra_handover`: items added to a Handover reply, by list name.
    - `short_back_translation`: drop the last line of every BackTranslation
      reply, as a real model might.
    """

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.name = inner.name
        self.requests: list[ModelRequest] = []
        self.extra_draft_sentences: list[dict[str, Any]] = []
        self.short_back_translation = False
        self.extra_handover: dict[str, list[str]] = {}

    def available(self) -> bool:
        return self.inner.available()

    def generate(self, request: ModelRequest) -> ModelReply:
        self.requests.append(request)
        reply = self.inner.generate(request)
        title = request.schema.get("title")
        data = reply.data
        if title == "Draft" and self.extra_draft_sentences:
            dictation_id = _dictation_id(request.prompt)
            extra = [_fill(s, dictation_id) for s in self.extra_draft_sentences]
            data = {**data, "sentences": list(data.get("sentences", [])) + extra}
        if title == "Handover" and self.extra_handover:
            data = {**data, **{k: list(data.get(k, [])) + v for k, v in self.extra_handover.items()}}
        if title == "BackTranslation" and self.short_back_translation:
            data = {**data, "sentences": list(data.get("sentences", []))[:-1]}
        return replace(reply, data=data)


def _dictation_id(prompt: str) -> str:
    match = _CONTEXT.search(prompt)
    if match is None:
        return ""
    dictation = json.loads(match.group(1)).get("dictation") or {}
    return str(dictation.get("id", ""))


def _fill(sentence: dict[str, Any], dictation_id: str) -> dict[str, Any]:
    sources = [
        {**s, "id": dictation_id if s.get("id") == "{dictation}" else s["id"]}
        for s in sentence.get("sources", [])
    ]
    return {**sentence, "sources": sources}


# --- the system and its drivers ------------------------------------------


@dataclass
class Result:
    status: int
    body: Any

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300


TEST_DATABASE = "homecare_test"
# Our own Postgres schemas inside the test database, one per test process.
# Other sessions run tests in the same database at the same time (and, since
# the merge, this very harness); a schema per process keeps every run apart.
TEST_SCHEMA = f"acceptance_{os.getpid()}"


def schema_dsn(schema: str) -> str:
    return f"postgresql://localhost:5432/{TEST_DATABASE}?options=-csearch_path%3D{schema}"


TEST_DSN = schema_dsn(TEST_SCHEMA)
_ready: set[str] = set()


def prepare_test_schema(schema: str = TEST_SCHEMA) -> str:
    """Create `schema` (empty) once per process and drop it when the process ends.

    Also drops schemas left by test processes that no longer run, so a
    killed run leaves nothing behind for long.
    """
    if schema in _ready:
        return schema
    import psycopg

    with psycopg.connect(schema_dsn("public")) as conn:
        for (name,) in conn.execute(
            "select nspname from pg_namespace where nspname ~ '^(acceptance|m2|m5)_[0-9]+$'"
        ).fetchall():
            if not _alive(int(name.rsplit("_", 1)[1])):
                conn.execute(f"drop schema if exists {name} cascade")
        conn.execute(f"drop schema if exists {schema} cascade")
        conn.execute(f"create schema {schema}")
    _ready.add(schema)
    atexit.register(_drop_schema, schema)
    return schema


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _drop_schema(schema: str) -> None:
    try:
        import psycopg

        with psycopg.connect(schema_dsn("public"), connect_timeout=3) as conn:
            conn.execute(f"drop schema if exists {schema} cascade")
    except Exception:  # best effort at exit
        pass


def with_test_schema(settings: Any) -> Any:
    """Point every Postgres adapter of a profile at this process's schema."""
    for port in ("records", "findings", "audit"):
        choice = getattr(settings, port)
        if "dsn" in choice.options:
            options = {**choice.options, "dsn": TEST_DSN}
            settings = replace(settings, **{port: replace(choice, options=options)})
    return settings


def check_test_database(settings: Any) -> None:
    """Refuse a profile that could reach any database but the test database.

    An adapter that is not a fake and is given no explicit `dsn` falls back
    to DATABASE_URL, which is the demo database. Tests must never touch it.
    """
    for port in ("records", "findings", "audit"):
        choice = getattr(settings, port)
        if choice.adapter in ("fake", "fixtures"):
            continue
        dsn = str(choice.options.get("dsn", ""))
        if urlparse(dsn).path.strip("/") != TEST_DATABASE:
            raise RuntimeError(
                f"profile uses {port} adapter '{choice.adapter}' without an explicit dsn "
                f"to the database '{TEST_DATABASE}' (got {dsn!r}); refusing to run"
            )


def uses_postgres(settings: Any) -> bool:
    return any(
        "dsn" in getattr(settings, port).options for port in ("records", "findings", "audit")
    )


def build_system(profile: str) -> tuple[Workflow, dict[str, ProbeModel]]:
    settings = load_settings(profile_path(profile))
    check_test_database(settings)
    if uses_postgres(settings):
        settings = with_test_schema(settings)
        prepare_test_schema()
    workflow = build_workflow(settings)
    probes = {}
    for name, model in list(workflow.models.items()):
        probes[name] = ProbeModel(model)
        workflow.models[name] = probes[name]
    return workflow, probes


_STATUS = [
    (NotFound, 404),
    (NotAllowed, 403),
    (InvalidState, 409),  # also ApprovalRequired
    (ModelUnavailable, 503),
    (ModelError, 502),
    (SpeechUnavailable, 503),
    (SpeechError, 422),
]


def _as_json(value: Any) -> Any:
    """What the API would send: an EntryView in the shape of docs/CONTRACT.md section 6."""
    if isinstance(value, EntryView):
        return {
            "entry": jsonable_encoder(value.entry),
            "client": jsonable_encoder(value.client),
            "sources": jsonable_encoder(value.sources),
            "rejected": [
                {"text": r.sentence.text, "section": r.sentence.section, "reason": r.reason}
                for r in value.rejected
            ],
        }
    return jsonable_encoder(value)


class WorkflowDriver:
    kind = "workflow"

    def __init__(self, workflow: Workflow) -> None:
        self.workflow = workflow

    def user(self, username: str) -> Any:
        user = self.workflow.find_user(username)
        assert user is not None, f"unknown user {username!r} in the scenario data"
        return user

    def _call(self, fn: Any, *args: Any) -> Result:
        try:
            value = fn(*args)
        except Exception as exc:  # map to what the API would answer
            for kind, status in _STATUS:
                if isinstance(exc, kind):
                    return Result(status, {"error": type(exc).__name__, "detail": str(exc)})
            raise
        return Result(200, _as_json(value))

    def draft(self, username: str, visit: str, text: str, language: str, model: str | None = None) -> Result:
        return self._call(self.workflow.draft_from_text, self.user(username), visit, text, language, model)

    def draft_audio(self, username: str, visit: str, audio: bytes, language: str | None = None) -> Result:
        return self._call(self.workflow.draft_from_audio, self.user(username), visit, audio, language)

    def entry(self, username: str, entry_id: str) -> Result:
        return self._call(self.workflow.get_entry, self.user(username), entry_id)

    def edit(self, username: str, entry_id: str, lines: list[tuple[str, str]]) -> Result:
        return self._call(self.workflow.edit_entry, self.user(username), entry_id, lines)

    def approve(self, username: str, entry_id: str) -> Result:
        return self._call(self.workflow.approve_entry, self.user(username), entry_id)

    def context(self, username: str, visit: str) -> Result:
        return self._call(self.workflow.visit_context, self.user(username), visit)

    def handover(self, username: str, client: str) -> Result:
        return self._call(self.workflow.handover_for, self.user(username), client)

    def acknowledge(self, username: str, handover_id: str) -> Result:
        return self._call(self.workflow.acknowledge_handover, self.user(username), handover_id)

    def audit(self, username: str) -> Result:
        return self._call(self.workflow.audit_records, self.user(username))


class HttpDriver(WorkflowDriver):
    kind = "http"

    def __init__(self, workflow: Workflow) -> None:
        super().__init__(workflow)
        from fastapi.testclient import TestClient

        from app.api.main import create_app

        self.client = TestClient(create_app(workflow))
        self._tokens: dict[str, str] = {}

    def _headers(self, username: str) -> dict[str, str]:
        if username not in self._tokens:
            reply = self.client.post(
                "/auth/login",
                json={"username": username, "password": PASSWORDS.get(username, "")},
            )
            assert reply.status_code == 200, f"login of {username!r} failed: {reply.text}"
            self._tokens[username] = reply.json()["token"]
        return {"Authorization": f"Bearer {self._tokens[username]}"}

    def _send(self, method: str, path: str, username: str, **kwargs: Any) -> Result:
        reply = self.client.request(method, path, headers=self._headers(username), **kwargs)
        try:
            body = reply.json()
        except ValueError:
            body = reply.text
        return Result(200 if reply.status_code == 201 else reply.status_code, body)

    def draft(self, username: str, visit: str, text: str, language: str, model: str | None = None) -> Result:
        body = {"text": text, "language": language}
        if model:
            body["model"] = model
        return self._send("POST", f"/visits/{visit}/dictation", username, json=body)

    def draft_audio(self, username: str, visit: str, audio: bytes, language: str | None = None) -> Result:
        data = {"language": language} if language else {}
        files = {"audio": ("dictation.webm", audio, "audio/webm")}
        return self._send("POST", f"/visits/{visit}/dictation/audio", username, data=data, files=files)

    def entry(self, username: str, entry_id: str) -> Result:
        return self._send("GET", f"/entries/{entry_id}", username)

    def edit(self, username: str, entry_id: str, lines: list[tuple[str, str]]) -> Result:
        body = {"sentences": [{"section": s, "text": t} for s, t in lines]}
        return self._send("PATCH", f"/entries/{entry_id}", username, json=body)

    def approve(self, username: str, entry_id: str) -> Result:
        return self._send("POST", f"/entries/{entry_id}/approve", username)

    def context(self, username: str, visit: str) -> Result:
        return self._send("GET", f"/visits/{visit}/context", username)

    def handover(self, username: str, client: str) -> Result:
        return self._send("GET", f"/clients/{client}/handover", username)

    def acknowledge(self, username: str, handover_id: str) -> Result:
        return self._send("POST", f"/handovers/{handover_id}/acknowledge", username)

    def audit(self, username: str) -> Result:
        return self._send("GET", "/audit", username)


@dataclass
class System:
    """One running system for one scenario."""

    profile: str
    workflow: Workflow
    probes: dict[str, ProbeModel]
    driver: WorkflowDriver
    story: dict[str, Any] = field(default_factory=dict)  # what earlier steps produced

    @property
    def model(self) -> ProbeModel:
        return self.probes[self.workflow.default_model]


__all__ = [
    "ApprovalRequired",
    "HttpDriver",
    "ProbeModel",
    "Result",
    "System",
    "WorkflowDriver",
    "build_system",
]
