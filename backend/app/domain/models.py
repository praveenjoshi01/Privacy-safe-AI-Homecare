"""Plain data types used by the core.

Every datetime carries a timezone. Ids match [A-Za-z0-9.-]{1,64}, so they
are valid FHIR ids as they are.

Standard library only. No FHIR, no database, no web framework. The
RecordStore adapter converts these to and from its storage format.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from typing import Any


class Role(StrEnum):
    NURSE = "nurse"
    REVIEWER = "reviewer"
    ADMIN = "admin"


class FindingType(StrEnum):
    SENSOR = "sensor"
    WOUND = "wound"


class Confidence(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ReviewStatus(StrEnum):
    UNREVIEWED = "unreviewed"
    REVIEWED = "reviewed"


class EntryStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    DISCARDED = "discarded"


class TaskStatus(StrEnum):
    OPEN = "open"
    DONE = "done"


class Gender(StrEnum):
    """Administrative gender, as FHIR `Patient.gender` has it."""

    FEMALE = "female"
    MALE = "male"
    OTHER = "other"
    UNKNOWN = "unknown"


class SourceKind(StrEnum):
    """Where a sentence in an entry comes from."""

    DICTATION = "dictation"
    FINDING = "finding"
    ENTRY = "entry"  # an earlier approved entry
    TASK = "task"
    NURSE = "nurse"  # typed or edited by the nurse during review


@dataclass(frozen=True)
class User:
    id: str
    name: str  # login name
    role: Role
    language: str = "de"  # the language this person usually dictates and reads in
    display_name: str = ""  # full name as shown to people; used for masking

    @property
    def shown_name(self) -> str:
        return self.display_name or self.name


@dataclass(frozen=True)
class Client:
    id: str
    given_name: str
    family_name: str
    birth_date: date
    # Needed to write correct German ("der Klient" or "die Klientin"). The
    # model never sees the name, so without this it has to guess.
    gender: Gender = Gender.UNKNOWN


@dataclass(frozen=True)
class Visit:
    id: str
    client_id: str
    nurse_id: str
    started_at: datetime
    ended_at: datetime | None = None


@dataclass(frozen=True)
class Period:
    start: date
    end: date


@dataclass(frozen=True)
class Review:
    status: ReviewStatus
    by: str | None = None
    on: date | None = None


@dataclass(frozen=True)
class Origin:
    """The system a finding came from. Called `source` in the partner format."""

    system: str
    record_id: str


@dataclass(frozen=True)
class Finding:
    id: str
    type: FindingType
    client_id: str
    period: Period
    payload: dict[str, Any]
    confidence: Confidence
    review: Review
    origin: Origin

    @property
    def reviewed(self) -> bool:
        return self.review.status is ReviewStatus.REVIEWED


@dataclass(frozen=True)
class CareTask:
    id: str
    client_id: str
    description: str
    status: TaskStatus = TaskStatus.OPEN


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str


@dataclass(frozen=True)
class Dictation:
    id: str
    visit_id: str
    text: str
    language: str


@dataclass(frozen=True)
class SourceRef:
    kind: SourceKind
    id: str


@dataclass(frozen=True)
class Sentence:
    section: str
    text: str
    sources: tuple[SourceRef, ...]
    preliminary: bool = False  # rests on a finding nobody has reviewed yet


@dataclass(frozen=True)
class Entry:
    id: str
    visit_id: str
    client_id: str
    author_id: str
    status: EntryStatus
    sentences: tuple[Sentence, ...]
    created_at: datetime
    language: str = "de"
    dictation_id: str = ""  # the id sentences cite as their dictation source
    transcript: str = ""  # the dictation text, in the spoken language
    transcript_language: str = "de"
    back_translation: tuple[str, ...] = ()  # one item per sentence, same order
    back_translation_language: str | None = None
    model: str = ""
    approved_by: str | None = None
    approved_at: datetime | None = None


@dataclass(frozen=True)
class Handover:
    id: str
    client_id: str
    created_at: datetime
    entry_ids: tuple[str, ...]
    changes: tuple[str, ...]
    open_items: tuple[str, ...]
    watch_items: tuple[str, ...]
    acknowledged_by: str | None = None
    acknowledged_at: datetime | None = None


@dataclass(frozen=True)
class AuditRecord:
    who: str
    action: str  # read | create | update | approve | discard | acknowledge
    what: str  # e.g. "entry:e-1234"
    when: datetime


@dataclass(frozen=True)
class Context:
    """Everything known about a visit at the moment a draft is written."""

    client: Client
    visit: Visit
    dictation: Dictation | None = None
    recent_entries: tuple[Entry, ...] = ()
    open_tasks: tuple[CareTask, ...] = ()
    findings: tuple[Finding, ...] = field(default_factory=tuple)

    def source_ids(self) -> set[tuple[SourceKind, str]]:
        """Every source a sentence is allowed to cite."""
        ids: set[tuple[SourceKind, str]] = set()
        if self.dictation is not None:
            ids.add((SourceKind.DICTATION, self.dictation.id))
        ids.update((SourceKind.FINDING, f.id) for f in self.findings)
        ids.update((SourceKind.ENTRY, e.id) for e in self.recent_entries)
        ids.update((SourceKind.TASK, t.id) for t in self.open_tasks)
        return ids

    def finding(self, finding_id: str) -> Finding | None:
        return next((f for f in self.findings if f.id == finding_id), None)
