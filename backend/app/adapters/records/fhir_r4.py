"""FHIR R4 mapper: our plain domain types to FHIR resources (as JSON dicts) and back.

This is the only module that knows FHIR. A later R5 mapper sits beside it
(`fhir_r5.py`) with the same function names; the store picks one.

Every function is pure and imports nothing outside the standard library and
the domain, so the round-trip tests run without a database or a FHIR library.
`validate()` is the one exception: it imports `fhir.resources` on demand.

Where FHIR has no field for something we keep, it goes into an extension
under `EXT`. The extension is the exact value, so a round trip loses nothing.
Narrative text (`div`) is written for people to read and is never read back.
"""

from __future__ import annotations

from datetime import date, datetime
from html import escape
from typing import Any

from app.domain.models import (
    AuditRecord,
    CareTask,
    Client,
    Entry,
    EntryStatus,
    Gender,
    Handover,
    Role,
    Sentence,
    SourceKind,
    SourceRef,
    TaskStatus,
    User,
    Visit,
)

BASE = "https://homecare-mvp.example/fhir"
EXT = f"{BASE}/StructureDefinition"
SYSTEM_LOGIN = f"{BASE}/login-name"
SYSTEM_ROLE = f"{BASE}/CodeSystem/role"
SYSTEM_DOC_TYPE = f"{BASE}/CodeSystem/document-type"
SYSTEM_DICTATION = f"{BASE}/dictation"
SYSTEM_FINDING = f"{BASE}/finding"  # findings live in the partner files, not on this server
SYSTEM_PARTICIPANT = "http://terminology.hl7.org/CodeSystem/provenance-participant-type"
SYSTEM_LANG = "urn:ietf:bcp:47"
ACT_CODE = "http://terminology.hl7.org/CodeSystem/v3-ActCode"
XHTML = "http://www.w3.org/1999/xhtml"

# Composition.status for each entry status. The database check uses the same words.
ENTRY_TO_FHIR_STATUS = {
    EntryStatus.DRAFT: "preliminary",
    EntryStatus.APPROVED: "final",
    EntryStatus.DISCARDED: "entered-in-error",
}
FHIR_TO_ENTRY_STATUS = {v: k for k, v in ENTRY_TO_FHIR_STATUS.items()}

TASK_OPEN = "requested"  # Task.status of an open CareTask

SOURCE_TO_RESOURCE = {
    SourceKind.FINDING: "Observation",
    SourceKind.ENTRY: "Composition",
    SourceKind.TASK: "Task",
    SourceKind.NURSE: "Practitioner",
}
RESOURCE_TO_SOURCE = {v: k for k, v in SOURCE_TO_RESOURCE.items()}


# --- small helpers ----------------------------------------------------------


def _ref(resource_type: str, resource_id: str) -> dict[str, str]:
    return {"reference": f"{resource_type}/{resource_id}"}


def _ref_id(reference: dict[str, Any], resource_type: str) -> str:
    prefix = f"{resource_type}/"
    text = reference["reference"]
    if not text.startswith(prefix):
        raise ValueError(f"expected a {resource_type} reference, got '{text}'")
    return text[len(prefix) :]


def _ext(name: str, **value: Any) -> dict[str, Any]:
    return {"url": f"{EXT}/{name}", **value}


def _text_ext(name: str, value: str) -> list[dict[str, Any]]:
    """An extension carrying text; none at all when the text is empty (FHIR forbids
    an empty string, and an extension without a value is invalid)."""
    return [_ext(name, valueString=value)] if value else []


def _text_of(extensions: dict[str, dict[str, Any]], name: str) -> str:
    return extensions[name]["valueString"] if name in extensions else ""


def _ext_map(resource: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {e["url"].rsplit("/", 1)[-1]: e for e in resource.get("extension", [])}


def _narrative(text: str) -> dict[str, str]:
    return {"status": "generated", "div": f'<div xmlns="{XHTML}">{escape(text)}</div>'}


def _moment(value: str) -> datetime:
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        raise ValueError(f"'{value}' has no timezone")
    return moment


def _iso(moment: datetime) -> str:
    if moment.tzinfo is None:
        raise ValueError("every datetime must carry a timezone")
    return moment.isoformat()


# --- Patient ---------------------------------------------------------------


def client_to_fhir(client: Client) -> dict[str, Any]:
    return {
        "resourceType": "Patient",
        "id": client.id,
        "active": True,
        "name": [{"use": "official", "family": client.family_name, "given": [client.given_name]}],
        "birthDate": client.birth_date.isoformat(),
        # Our four values are exactly FHIR's administrative-gender codes.
        "gender": client.gender.value,
    }


def client_from_fhir(resource: dict[str, Any]) -> Client:
    name = resource["name"][0]
    return Client(
        id=resource["id"],
        given_name=name["given"][0],
        family_name=name["family"],
        birth_date=date.fromisoformat(resource["birthDate"]),
        # Rows stored before the field existed have no gender.
        gender=Gender(resource.get("gender", "unknown")),
    )


# --- Practitioner and PractitionerRole -------------------------------------


def user_to_fhir(user: User) -> tuple[dict[str, Any], dict[str, Any]]:
    """A user is a Practitioner (who) plus a PractitionerRole (what they may do)."""
    practitioner: dict[str, Any] = {
        "resourceType": "Practitioner",
        "id": user.id,
        "active": True,
        "identifier": [{"system": SYSTEM_LOGIN, "value": user.name}],
        "communication": [{"coding": [{"system": SYSTEM_LANG, "code": user.language}]}],
    }
    if user.display_name:
        practitioner["name"] = [{"text": user.display_name}]
    role = {
        "resourceType": "PractitionerRole",
        "id": user.id,
        "active": True,
        "practitioner": _ref("Practitioner", user.id),
        "code": [{"coding": [{"system": SYSTEM_ROLE, "code": user.role.value}]}],
    }
    return practitioner, role


def user_from_fhir(practitioner: dict[str, Any], role: dict[str, Any]) -> User:
    return User(
        id=practitioner["id"],
        name=practitioner["identifier"][0]["value"],
        role=Role(role["code"][0]["coding"][0]["code"]),
        language=practitioner["communication"][0]["coding"][0]["code"],
        display_name=(practitioner.get("name") or [{}])[0].get("text", ""),
    )


# --- Encounter -------------------------------------------------------------


def visit_to_fhir(visit: Visit) -> dict[str, Any]:
    period: dict[str, str] = {"start": _iso(visit.started_at)}
    if visit.ended_at is not None:
        period["end"] = _iso(visit.ended_at)
    return {
        "resourceType": "Encounter",
        "id": visit.id,
        "status": "finished" if visit.ended_at is not None else "planned",
        "class": {"system": ACT_CODE, "code": "HH", "display": "home health"},
        "subject": _ref("Patient", visit.client_id),
        "participant": [{"individual": _ref("Practitioner", visit.nurse_id)}],
        "period": period,
    }


def visit_from_fhir(resource: dict[str, Any]) -> Visit:
    period = resource["period"]
    return Visit(
        id=resource["id"],
        client_id=_ref_id(resource["subject"], "Patient"),
        nurse_id=_ref_id(resource["participant"][0]["individual"], "Practitioner"),
        started_at=_moment(period["start"]),
        ended_at=_moment(period["end"]) if "end" in period else None,
    )


# --- Task ------------------------------------------------------------------


def task_to_fhir(task: CareTask) -> dict[str, Any]:
    return {
        "resourceType": "Task",
        "id": task.id,
        "status": TASK_OPEN if task.status is TaskStatus.OPEN else "completed",
        "intent": "order",
        "description": task.description,
        "for": _ref("Patient", task.client_id),
    }


def task_from_fhir(resource: dict[str, Any]) -> CareTask:
    return CareTask(
        id=resource["id"],
        client_id=_ref_id(resource["for"], "Patient"),
        description=resource["description"],
        status=TaskStatus.OPEN if resource["status"] == TASK_OPEN else TaskStatus.DONE,
    )


# --- Composition (entry) and Provenance (sentence sources) -----------------


def entry_to_fhir(entry: Entry) -> tuple[dict[str, Any], dict[str, Any]]:
    """An entry is a Composition (one section per sentence) plus a Provenance.

    The Provenance lists, for each sentence in order, the sources it cites.
    """
    extensions = [
        *_text_ext("entry-dictation-id", entry.dictation_id),
        *_text_ext("entry-transcript", entry.transcript),
        _ext("entry-transcript-language", valueCode=entry.transcript_language),
        *_text_ext("entry-model", entry.model),
    ]
    if entry.back_translation_language is not None:
        extensions.append(
            _ext("entry-back-translation-language", valueCode=entry.back_translation_language)
        )
    if entry.back_translation:
        extensions.append(
            _ext(
                "entry-back-translation",
                # an empty line cannot be an empty string in FHIR, so it is a code
                extension=[
                    {"url": "line", "valueString": t} if t else {"url": "line", "valueCode": "empty"}
                    for t in entry.back_translation
                ],
            )
        )
    composition: dict[str, Any] = {
        "resourceType": "Composition",
        "id": entry.id,
        "language": entry.language,
        "extension": extensions,
        "status": ENTRY_TO_FHIR_STATUS[entry.status],
        "type": {"coding": [{"system": SYSTEM_DOC_TYPE, "code": "nursing-entry"}]},
        "subject": _ref("Patient", entry.client_id),
        "encounter": _ref("Encounter", entry.visit_id),
        "date": _iso(entry.created_at),
        "author": [_ref("Practitioner", entry.author_id)],
        "title": "Pflegeeintrag",
    }
    if any(not s.text for s in entry.sentences):
        raise ValueError("a sentence cannot be empty")
    if entry.sentences:  # FHIR does not allow an empty list
        composition["section"] = [
            {
                "title": s.section,
                "extension": [
                    _ext("sentence-text", valueString=s.text),
                    _ext("sentence-preliminary", valueBoolean=s.preliminary),
                ],
                "text": _narrative(s.text),
            }
            for s in entry.sentences
        ]
    if entry.approved_by is not None and entry.approved_at is not None:
        composition["attester"] = [
            {
                "mode": "legal",
                "time": _iso(entry.approved_at),
                "party": _ref("Practitioner", entry.approved_by),
            }
        ]
    return composition, _provenance(entry)


def _provenance(entry: Entry) -> dict[str, Any]:
    agent: list[dict[str, Any]] = [
        {
            "type": {"coding": [{"system": SYSTEM_PARTICIPANT, "code": "author"}]},
            "who": _ref("Practitioner", entry.author_id),
        }
    ]
    if entry.model:
        agent.append(
            {
                "type": {"coding": [{"system": SYSTEM_PARTICIPANT, "code": "assembler"}]},
                "who": {"display": entry.model},
            }
        )
    sources = []
    for index, sentence in enumerate(entry.sentences):
        for source in sentence.sources:
            sources.append(
                {
                    "role": "source",
                    "what": _source_to_ref(source),
                    "extension": [_ext("sentence-index", valueInteger=index)],
                }
            )
    provenance: dict[str, Any] = {
        "resourceType": "Provenance",
        "id": entry.id,
        "target": [_ref("Composition", entry.id)],
        "recorded": _iso(entry.created_at),
        "agent": agent,
    }
    if sources:
        provenance["entity"] = sources
    return provenance


def _source_to_ref(source: SourceRef) -> dict[str, Any]:
    # No resource exists on this server for a dictation or a finding, so these
    # are references by identifier. The rest are resources we store.
    if source.kind is SourceKind.DICTATION:
        return {"identifier": {"system": SYSTEM_DICTATION, "value": source.id}}
    if source.kind is SourceKind.FINDING:
        return {"identifier": {"system": SYSTEM_FINDING, "value": source.id}}
    return _ref(SOURCE_TO_RESOURCE[source.kind], source.id)


def _source_from_ref(reference: dict[str, Any]) -> SourceRef:
    if "identifier" in reference:
        identifier = reference["identifier"]
        kind = SourceKind.FINDING if identifier["system"] == SYSTEM_FINDING else SourceKind.DICTATION
        return SourceRef(kind, identifier["value"])
    resource_type, _, resource_id = reference["reference"].partition("/")
    return SourceRef(RESOURCE_TO_SOURCE[resource_type], resource_id)


def entry_from_fhir(composition: dict[str, Any], provenance: dict[str, Any]) -> Entry:
    ext = _ext_map(composition)
    sentences: list[list[SourceRef]] = [[] for _ in composition.get("section", [])]
    for entity in provenance.get("entity", []):
        index = _ext_map(entity)["sentence-index"]["valueInteger"]
        sentences[index].append(_source_from_ref(entity["what"]))

    built = []
    for section, sources in zip(composition.get("section", []), sentences, strict=True):
        section_ext = _ext_map(section)
        built.append(
            Sentence(
                section=section["title"],
                text=section_ext["sentence-text"]["valueString"],
                sources=tuple(sources),
                preliminary=section_ext["sentence-preliminary"]["valueBoolean"],
            )
        )

    attester = (composition.get("attester") or [None])[0]
    back = ext.get("entry-back-translation")
    return Entry(
        id=composition["id"],
        visit_id=_ref_id(composition["encounter"], "Encounter"),
        client_id=_ref_id(composition["subject"], "Patient"),
        author_id=_ref_id(composition["author"][0], "Practitioner"),
        status=FHIR_TO_ENTRY_STATUS[composition["status"]],
        sentences=tuple(built),
        created_at=_moment(composition["date"]),
        language=composition["language"],
        dictation_id=_text_of(ext, "entry-dictation-id"),
        transcript=_text_of(ext, "entry-transcript"),
        transcript_language=ext["entry-transcript-language"]["valueCode"],
        back_translation=tuple(i.get("valueString", "") for i in back["extension"]) if back else (),
        back_translation_language=(
            ext["entry-back-translation-language"]["valueCode"]
            if "entry-back-translation-language" in ext
            else None
        ),
        model=_text_of(ext, "entry-model"),
        approved_by=_ref_id(attester["party"], "Practitioner") if attester else None,
        approved_at=_moment(attester["time"]) if attester else None,
    )


# --- Composition (handover) -------------------------------------------------

_HANDOVER_GROUPS = ("changes", "open_items", "watch_items")


def handover_to_fhir(handover: Handover) -> dict[str, Any]:
    sections: list[dict[str, Any]] = []
    if handover.entry_ids:
        sections.append(
            {
                "title": "entries",
                "entry": [_ref("Composition", entry_id) for entry_id in handover.entry_ids],
            }
        )
    for group in _HANDOVER_GROUPS:
        for item in getattr(handover, group):
            sections.append(
                {
                    "title": group,
                    "extension": [_ext("handover-item", valueString=item)],
                    "text": _narrative(item),
                }
            )
    composition: dict[str, Any] = {
        "resourceType": "Composition",
        "id": handover.id,
        "status": "final",
        "type": {"coding": [{"system": SYSTEM_DOC_TYPE, "code": "handover"}]},
        "subject": _ref("Patient", handover.client_id),
        "date": _iso(handover.created_at),
        "author": [{"display": "homecare-docs"}],
        "title": "Übergabe",
    }
    if sections:
        composition["section"] = sections
    if handover.acknowledged_by is not None and handover.acknowledged_at is not None:
        composition["attester"] = [
            {
                "mode": "professional",
                "time": _iso(handover.acknowledged_at),
                "party": _ref("Practitioner", handover.acknowledged_by),
            }
        ]
    return composition


def handover_from_fhir(resource: dict[str, Any]) -> Handover:
    groups: dict[str, list[str]] = {g: [] for g in _HANDOVER_GROUPS}
    entry_ids: tuple[str, ...] = ()
    for section in resource.get("section", []):
        if section["title"] == "entries":
            entry_ids = tuple(_ref_id(e, "Composition") for e in section.get("entry", []))
        else:
            groups[section["title"]].append(_ext_map(section)["handover-item"]["valueString"])
    attester = (resource.get("attester") or [None])[0]
    return Handover(
        id=resource["id"],
        client_id=_ref_id(resource["subject"], "Patient"),
        created_at=_moment(resource["date"]),
        entry_ids=entry_ids,
        changes=tuple(groups["changes"]),
        open_items=tuple(groups["open_items"]),
        watch_items=tuple(groups["watch_items"]),
        acknowledged_by=_ref_id(attester["party"], "Practitioner") if attester else None,
        acknowledged_at=_moment(attester["time"]) if attester else None,
    )


# --- AuditEvent ---------------------------------------------------------------

SYSTEM_AUDIT_ACTION = f"{BASE}/CodeSystem/audit-action"
SYSTEM_AUDIT_TARGET = f"{BASE}/audit-target"
# AuditEvent.action allows only create, read, update, delete, execute. Our finer
# action goes in `subtype`; this is the closest of the five.
AUDIT_ACTION = {"create": "C", "read": "R", "delete": "D"}


def audit_to_fhir(record: AuditRecord) -> dict[str, Any]:
    return {
        "resourceType": "AuditEvent",
        "type": {
            "system": "http://dicom.nema.org/resources/ontology/DCM",
            "code": "110100",
            "display": "Application Activity",
        },
        "subtype": [{"system": SYSTEM_AUDIT_ACTION, "code": record.action}],
        "action": AUDIT_ACTION.get(record.action, "U"),
        "recorded": _iso(record.when),
        "outcome": "0",
        "agent": [{"who": _ref("Practitioner", record.who), "requestor": True}],
        "source": {"observer": {"display": "homecare-docs"}},
        "entity": [{"what": {"identifier": {"system": SYSTEM_AUDIT_TARGET, "value": record.what}}}],
    }


def audit_from_fhir(resource: dict[str, Any]) -> AuditRecord:
    return AuditRecord(
        who=_ref_id(resource["agent"][0]["who"], "Practitioner"),
        action=resource["subtype"][0]["code"],
        what=resource["entity"][0]["what"]["identifier"]["value"],
        when=_moment(resource["recorded"]),
    )


# --- validation (tests and the seed command only) ---------------------------


def validate(resource: dict[str, Any]) -> None:
    """Check a resource against the FHIR models. Raises on anything invalid.

    Uses the R4B models of `fhir.resources`; see docs/storage.md for what
    that does and does not prove. Imported on demand because it is heavy.
    """
    import importlib

    resource_type = resource["resourceType"]
    module = importlib.import_module(f"fhir.resources.R4B.{resource_type.lower()}")
    getattr(module, resource_type).model_validate(resource)
