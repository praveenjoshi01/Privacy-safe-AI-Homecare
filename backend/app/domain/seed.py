"""Read a data set from a folder of JSON files.

One format for every data set: the small scenario set the tests use
(`data/scenario/`) and the larger synthetic set (`data/synthetic/`). Any
record store or finding source can be loaded from either, which is what
lets the same scenarios run against different adapters.

Folder layout:
    record.json     users, clients, visits, tasks, entries
    findings.json   a list of findings in the partner envelope format
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from app.domain.models import (
    CareTask,
    Client,
    Confidence,
    Entry,
    EntryStatus,
    Finding,
    FindingType,
    Gender,
    Origin,
    Period,
    Review,
    ReviewStatus,
    Role,
    Sentence,
    SourceKind,
    SourceRef,
    TaskStatus,
    User,
    Visit,
)


@dataclass(frozen=True)
class SeedData:
    users: tuple[User, ...] = ()
    clients: tuple[Client, ...] = ()
    visits: tuple[Visit, ...] = ()
    tasks: tuple[CareTask, ...] = ()
    entries: tuple[Entry, ...] = ()  # approved entries only
    findings: tuple[Finding, ...] = ()


def load_seed(folder: str | Path) -> SeedData:
    folder = Path(folder)
    record = _read(folder / "record.json", {})
    findings = _read(folder / "findings.json", [])
    return SeedData(
        users=tuple(_user(r) for r in record.get("users", [])),
        clients=tuple(_client(r) for r in record.get("clients", [])),
        visits=tuple(_visit(r) for r in record.get("visits", [])),
        tasks=tuple(_task(r) for r in record.get("tasks", [])),
        entries=tuple(_entry(r) for r in record.get("entries", [])),
        findings=tuple(finding_from_envelope(r) for r in findings),
    )


# --- the partner envelope for findings ------------------------------------


def finding_from_envelope(raw: dict[str, Any]) -> Finding:
    review = raw.get("review") or {}
    source = raw["source"]
    return Finding(
        id=raw["id"],
        type=FindingType(raw["type"]),
        client_id=raw["client_id"],
        period=Period(
            date.fromisoformat(raw["period"]["start"]), date.fromisoformat(raw["period"]["end"])
        ),
        payload=dict(raw.get("payload") or {}),
        confidence=Confidence(raw["confidence"]),
        review=Review(
            status=ReviewStatus(review.get("status", "unreviewed")),
            by=review.get("by"),
            on=date.fromisoformat(review["on"]) if review.get("on") else None,
        ),
        origin=Origin(source["system"], source["record_id"]),
    )


def finding_to_envelope(finding: Finding) -> dict[str, Any]:
    return {
        "id": finding.id,
        "type": finding.type.value,
        "client_id": finding.client_id,
        "period": {
            "start": finding.period.start.isoformat(),
            "end": finding.period.end.isoformat(),
        },
        "payload": dict(finding.payload),
        "confidence": finding.confidence.value,
        "review": {
            "status": finding.review.status.value,
            "by": finding.review.by,
            "on": finding.review.on.isoformat() if finding.review.on else None,
        },
        "source": {"system": finding.origin.system, "record_id": finding.origin.record_id},
    }


# --- record.json ------------------------------------------------------------


def _user(raw: dict[str, Any]) -> User:
    return User(
        id=raw["id"],
        name=raw["name"],
        role=Role(raw["role"]),
        language=raw.get("language", "de"),
        display_name=raw.get("display_name", ""),
    )


def _client(raw: dict[str, Any]) -> Client:
    return Client(
        raw["id"],
        raw["given_name"],
        raw["family_name"],
        date.fromisoformat(raw["birth_date"]),
        Gender(raw.get("gender", "unknown")),
    )


def _visit(raw: dict[str, Any]) -> Visit:
    return Visit(
        id=raw["id"],
        client_id=raw["client_id"],
        nurse_id=raw["nurse_id"],
        started_at=_moment(raw["started_at"]),
        ended_at=_moment(raw["ended_at"]) if raw.get("ended_at") else None,
    )


def _task(raw: dict[str, Any]) -> CareTask:
    return CareTask(
        raw["id"], raw["client_id"], raw["description"], TaskStatus(raw.get("status", "open"))
    )


def _entry(raw: dict[str, Any]) -> Entry:
    return Entry(
        id=raw["id"],
        visit_id=raw["visit_id"],
        client_id=raw["client_id"],
        author_id=raw["author_id"],
        status=EntryStatus.APPROVED,
        sentences=tuple(
            Sentence(
                section=s["section"],
                text=s["text"],
                sources=tuple(SourceRef(SourceKind(r["kind"]), r["id"]) for r in s["sources"]),
                preliminary=bool(s.get("preliminary", False)),
            )
            for s in raw["sentences"]
        ),
        created_at=_moment(raw["created_at"]),
        dictation_id=raw.get("dictation_id", ""),
        transcript=raw.get("transcript", ""),
        transcript_language=raw.get("transcript_language", "de"),
        model=raw.get("model", ""),
        approved_by=raw["approved_by"],
        approved_at=_moment(raw["approved_at"]),
    )


def _moment(text: str) -> datetime:
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError(f"'{text}' has no timezone; every datetime must carry one")
    return moment


def _read(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))
