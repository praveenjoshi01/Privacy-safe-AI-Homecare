"""Milestone M2, checked independently of Developer A's own tests.

"Synthetic clients load as valid FHIR R4 and read back unchanged."

1. Load: `data/synthetic` is loaded into the test database through the
   configured Postgres store, in a schema of our own (`m2`).
2. Valid FHIR R4: every stored resource is read with plain SQL and checked
   two ways, neither of which is the library Developer A uses
   (`fhir.resources`):
   a. `fhirclient` 4.4.0 (SMART on FHIR), whose models are generated from
      FHIR 4.0.1. It refuses wrong types, missing required elements and
      unknown elements.
   b. Hand checks from the R4 specification (hl7.org/fhir/R4): ele-1 (no
      empty values), id and date/dateTime/instant formats, required value
      set bindings for the codes we use, extension shape, well-formed
      narrative XHTML, references that resolve, and Composition rules
      cmp-1 and cmp-2.
   References to findings (`Observation/<id>`) do not resolve inside the
   store, by design: findings stay in the partner files (docs/storage.md).
   They are checked against the data set's findings.json instead.
   Not checked: terminology in extensible or preferred bindings, FHIRPath
   invariants other than the ones named, and profiles. The official HL7
   validator needs Java, which is not installed.
3. Read back unchanged: everything the store returns equals the data set
   as `app.domain.seed` reads it from the files.
"""

from __future__ import annotations

import importlib
import re
from dataclasses import replace
from typing import Any
from xml.etree import ElementTree as ET

import pytest

from app.adapters.common import repo_path
from app.config.settings import AdapterChoice
from app.config.wiring import load_adapter
from app.domain.models import EntryStatus, TaskStatus
from app.domain.seed import load_seed
from tests.acceptance.harness import TEST_DATABASE, check_test_database, load_settings, profile_path

pytestmark = pytest.mark.postgres

SCHEMA = "m2"
DSN = f"postgresql://localhost:5432/{TEST_DATABASE}?options=-csearch_path%3D{SCHEMA}"
SEED = "data/synthetic"
TABLES = ["patient", "practitioner", "practitioner_role", "encounter", "task", "entry",
          "entry_provenance", "handover"]

# Required bindings in R4 for the codes our resources carry.
REQUIRED_CODES = {
    ("Composition", "status"): {"preliminary", "final", "amended", "entered-in-error"},
    ("Composition", "attester.mode"): {"personal", "professional", "legal", "official"},
    ("Encounter", "status"): {"planned", "arrived", "triaged", "in-progress", "onleave",
                              "finished", "cancelled", "entered-in-error", "unknown"},
    ("Task", "status"): {"draft", "requested", "received", "accepted", "rejected", "ready",
                         "cancelled", "in-progress", "on-hold", "failed", "completed",
                         "entered-in-error"},
    ("Task", "intent"): {"unknown", "proposal", "plan", "order", "original-order",
                         "reflex-order", "filler-order", "instance-order", "option"},
    ("Provenance", "entity.role"): {"derivation", "revision", "quotation", "source", "removal"},
    ("Patient", "gender"): {"male", "female", "other", "unknown"},
}
NARRATIVE_STATUS = {"generated", "extensions", "additional", "empty"}

ID = re.compile(r"[A-Za-z0-9\-.]{1,64}")
DATE = re.compile(r"([0-9]([0-9]([0-9][1-9]|[1-9]0)|[1-9]00)|[1-9]000)(-(0[1-9]|1[0-2])(-(0[1-9]|[1-2][0-9]|3[0-1]))?)?")
DATETIME = re.compile(
    r"([0-9]([0-9]([0-9][1-9]|[1-9]0)|[1-9]00)|[1-9]000)(-(0[1-9]|1[0-2])(-(0[1-9]|[1-2][0-9]|3[0-1])"
    r"(T([01][0-9]|2[0-3]):[0-5][0-9]:([0-5][0-9]|60)(\.[0-9]+)?(Z|(\+|-)((0[0-9]|1[0-3]):[0-5][0-9]|14:00)))?)?)?"
)
INSTANT = re.compile(
    r"([0-9]([0-9]([0-9][1-9]|[1-9]0)|[1-9]00)|[1-9]000)-(0[1-9]|1[0-2])-(0[1-9]|[1-2][0-9]|3[0-1])"
    r"T([01][0-9]|2[0-3]):[0-5][0-9]:([0-5][0-9]|60)(\.[0-9]+)?(Z|(\+|-)((0[0-9]|1[0-3]):[0-5][0-9]|14:00))"
)
# Element name -> R4 type, for the date-like elements our resources use.
DATE_ELEMENTS = {"birthDate": DATE, "date": DATETIME, "time": DATETIME, "start": DATETIME,
                 "end": DATETIME, "authoredOn": DATETIME, "lastModified": DATETIME,
                 "recorded": INSTANT}
XHTML = "{http://www.w3.org/1999/xhtml}"


@pytest.fixture(scope="module")
def loaded() -> dict[str, Any]:
    psycopg = pytest.importorskip("psycopg")
    try:
        conn = psycopg.connect(DSN, connect_timeout=3)
    except psycopg.OperationalError as exc:
        pytest.skip(f"the test database is not reachable: {exc}")
    with conn:
        conn.execute(f"drop schema if exists {SCHEMA} cascade")
        conn.execute(f"create schema {SCHEMA}")
    choice = AdapterChoice("postgres_fhir_r4", {"seed": SEED, "reset": True, "dsn": DSN})
    check_test_database(replace(load_settings(profile_path("fake")), records=choice))
    store = load_adapter("records", choice)
    rows: dict[str, list[dict[str, Any]]] = {}
    with psycopg.connect(DSN) as conn:
        for table in TABLES:
            rows[table] = [r[0] for r in conn.execute(f"select resource from {table} order by resource ->> 'id'")]
    return {"store": store, "rows": rows, "seed": load_seed(repo_path(SEED))}


def _resources(loaded: dict[str, Any]) -> list[dict[str, Any]]:
    return [r for table in TABLES for r in loaded["rows"][table]]


def test_every_record_of_the_data_set_is_stored(loaded: dict[str, Any]) -> None:
    seed, rows = loaded["seed"], loaded["rows"]
    assert len(rows["patient"]) == len(seed.clients)
    assert len(rows["practitioner"]) == len(seed.users)
    assert len(rows["practitioner_role"]) == len(seed.users)
    assert len(rows["encounter"]) == len(seed.visits)
    assert len(rows["task"]) == len(seed.tasks)
    assert len(rows["entry"]) == len(seed.entries)
    assert len(rows["entry_provenance"]) == len(seed.entries)


def test_every_resource_parses_with_a_second_r4_library(loaded: dict[str, Any]) -> None:
    errors = []
    for resource in _resources(loaded):
        kind = resource["resourceType"]
        module = importlib.import_module(f"fhirclient.models.{kind.lower()}")
        try:
            getattr(module, kind)(resource, strict=True)
        except Exception as exc:  # FHIRValidationError lists every problem
            errors.append(f"{kind}/{resource.get('id')}: {exc}")
    assert not errors, "\n".join(errors[:20])


def _walk(value: Any, path: str = "") -> Any:
    yield path, value
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _walk(item, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for item in value:
            yield from _walk(item, path)


def _at(resource: dict[str, Any], dotted: str) -> list[Any]:
    values: list[Any] = [resource]
    for key in dotted.split("."):
        found = []
        for value in values:
            item = value.get(key) if isinstance(value, dict) else None
            if isinstance(item, list):
                found.extend(item)
            elif item is not None:
                found.append(item)
        values = found
    return values


def _hand_check(resource: dict[str, Any], known: set[str]) -> list[str]:
    kind, rid = resource["resourceType"], resource.get("id", "")
    where = f"{kind}/{rid}"
    problems = []
    if not ID.fullmatch(rid):
        problems.append(f"{where}: id does not match the R4 id pattern")
    for path, value in _walk(resource):
        name = path.rsplit(".", 1)[-1]
        if value is None or value == "" or value == [] or value == {}:
            problems.append(f"{where}: empty value at {path} (ele-1)")
        if isinstance(value, str) and value != value.strip() and name not in ("div", "valueString"):
            problems.append(f"{where}: leading or trailing white space at {path}")
        if name in DATE_ELEMENTS and isinstance(value, str):
            if not DATE_ELEMENTS[name].fullmatch(value):
                problems.append(f"{where}: {path}={value!r} is not a valid R4 {name} value")
        if name == "reference" and isinstance(value, str):
            if not re.fullmatch(r"[A-Za-z]+/[A-Za-z0-9\-.]{1,64}", value):
                problems.append(f"{where}: reference {value!r} is not a relative literal reference")
            elif value not in known:
                problems.append(f"{where}: reference {value!r} does not resolve")
        if name == "extension":
            for ext in value if isinstance(value, list) else [value]:
                url = ext.get("url", "")
                if not re.match(r"https?://", url):
                    problems.append(f"{where}: extension url {url!r} is not absolute")
                values = [k for k in ext if k.startswith("value")]
                if len(values) + (1 if "extension" in ext else 0) != 1:
                    problems.append(f"{where}: extension {url} needs exactly one value or nested extensions")
        if name == "text" and isinstance(value, dict) and "div" in value:
            if value.get("status") not in NARRATIVE_STATUS:
                problems.append(f"{where}: narrative status {value.get('status')!r} at {path}")
            try:
                div = ET.fromstring(value["div"])
            except ET.ParseError as exc:
                problems.append(f"{where}: narrative at {path} is not well-formed XHTML: {exc}")
            else:
                if div.tag != XHTML + "div":
                    problems.append(f"{where}: narrative at {path} is not an XHTML div")
    for (rkind, dotted), allowed in REQUIRED_CODES.items():
        if rkind == kind:
            for code in _at(resource, dotted):
                if code not in allowed:
                    problems.append(f"{where}: {dotted}={code!r} is outside its required R4 value set")
    if kind == "Composition":
        for i, section in enumerate(resource.get("section", [])):
            if not (section.get("text") or section.get("entry") or section.get("section")):
                problems.append(f"{where}: section {i} has no text, entry or section (cmp-1)")
            if section.get("emptyReason") and section.get("entry"):
                problems.append(f"{where}: section {i} has entries and an emptyReason (cmp-2)")
        legal = [a for a in resource.get("attester", []) if a.get("mode") == "legal"]
        if resource["status"] == "final" and not (legal and legal[0].get("party") and legal[0].get("time")):
            problems.append(f"{where}: final entry without a legal attester, party and time")
        if resource["status"] == "preliminary" and legal:
            problems.append(f"{where}: preliminary entry with a legal attester")
    return problems


def test_every_resource_passes_the_hand_checks_from_the_r4_specification(loaded: dict[str, Any]) -> None:
    resources = _resources(loaded)
    known = {f"{r['resourceType']}/{r['id']}" for r in resources}
    # Findings are not stored; they are known from the partner file.
    known |= {f"Observation/{f.id}" for f in loaded["seed"].findings}
    problems = [p for r in resources for p in _hand_check(r, known)]
    assert not problems, "\n".join(problems[:30])


def test_the_data_set_reads_back_unchanged(loaded: dict[str, Any]) -> None:
    store, seed = loaded["store"], loaded["seed"]
    for user in seed.users:
        assert store.get_user(user.id) == user
        assert store.find_user_by_name(user.name) == user
    for client in seed.clients:
        assert store.get_client(client.id) == client
    for visit in seed.visits:
        assert store.get_visit(visit.id) == visit
    for nurse in {v.nurse_id for v in seed.visits}:
        expected = sorted((v for v in seed.visits if v.nurse_id == nurse), key=lambda v: v.started_at)
        assert [v.id for v in store.list_visits(nurse)] == [v.id for v in expected]
    for task in seed.tasks:
        assert store.get_task(task.id) == task
    for client in seed.clients:
        open_tasks = {t.id for t in seed.tasks if t.client_id == client.id and t.status is TaskStatus.OPEN}
        assert {t.id for t in store.list_open_tasks(client.id)} == open_tasks
    for entry in seed.entries:
        assert store.get_entry(entry.id) == entry, f"entry {entry.id} reads back changed"
    for client in seed.clients:
        approved = [e for e in seed.entries if e.client_id == client.id and e.status is EntryStatus.APPROVED]
        expected = sorted(approved, key=lambda e: e.approved_at or e.created_at, reverse=True)
        assert store.list_entries(client.id, EntryStatus.APPROVED) == expected
