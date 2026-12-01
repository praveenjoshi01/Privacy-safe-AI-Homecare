"""The use cases, one method each. The API calls this and nothing else.

Owned by the Lead. It wires the core modules together and knows ports
only; which adapters stand behind them is decided in `app.config`.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.core import handover as handover_mod
from app.core import review
from app.core.context import build_context
from app.core.drafting import back_translate, draft_sentences
from app.core.placeholders import Masker
from app.core.source_check import Rejected, check
from app.domain.errors import InvalidState, NotAllowed, NotFound
from app.domain.models import (
    AuditRecord,
    Client,
    Context,
    Dictation,
    Entry,
    EntryStatus,
    Handover,
    Role,
    Sentence,
    SourceKind,
    SourceRef,
    User,
    Visit,
)
from app.ports import (
    AuditLog,
    CallInfo,
    FindingSource,
    LanguageModel,
    ModelUnavailable,
    RecordStore,
    SpeechToText,
)

ENTRY_LANGUAGE = "de"


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


@dataclass(frozen=True)
class SourceView:
    """A source, resolved to something a person can read."""

    kind: SourceKind
    id: str
    label: str
    text: str


@dataclass(frozen=True)
class EntryView:
    """An entry with what a screen needs beside it."""

    entry: Entry
    client: Client
    sources: tuple[SourceView, ...]
    rejected: tuple[Rejected, ...] = ()  # only right after drafting
    calls: tuple[CallInfo, ...] = ()  # only right after drafting; for the evaluation


@dataclass(frozen=True)
class EntryRef:
    id: str
    status: EntryStatus
    author_id: str


@dataclass(frozen=True)
class VisitSummary:
    visit: Visit
    client: Client
    entries: tuple[EntryRef, ...]  # the nurse's own entries plus approved ones


class Workflow:
    def __init__(
        self,
        *,
        speech: SpeechToText,
        models: dict[str, LanguageModel],
        default_model: str,
        store: RecordStore,
        findings: FindingSource,
        audit: AuditLog,
        sections: list[str],
        languages: list[str],
        now: Callable[[], datetime] = _utcnow,
        new_id: Callable[[str], str] = _new_id,
    ) -> None:
        if default_model not in models:
            raise ValueError(f"default model '{default_model}' is not among the configured models")
        self.speech = speech
        self.models = models
        self.default_model = default_model
        self.store = store
        self.findings = findings
        self.audit = audit
        self.sections = sections
        self.languages = languages
        self._now = now
        self._new_id = new_id

    # --- system -----------------------------------------------------------

    def model_list(self) -> list[dict[str, Any]]:
        return [
            {"name": name, "available": self.models[name].available()}
            for name in sorted(self.models)
        ]

    def adapters(self) -> dict[str, Any]:
        return {
            "speech": {"name": self.speech.name, "available": self.speech.available()},
            "language_models": self.model_list(),
            "default_language_model": self.default_model,
            "records": self.store.name,
            "findings": self.findings.name,
            "audit": self.audit.name,
        }

    # --- people -----------------------------------------------------------

    def find_user(self, username: str) -> User | None:
        return self.store.find_user_by_name(username)

    def get_user(self, user_id: str) -> User:
        return self.store.get_user(user_id)

    # --- visits -----------------------------------------------------------

    def visits_for(self, user: User) -> list[VisitSummary]:
        self._require(user, Role.NURSE)
        self._log(user, "read", f"visits:{user.id}")
        return [
            VisitSummary(
                visit,
                self.store.get_client(visit.client_id),
                tuple(
                    EntryRef(e.id, e.status, e.author_id)
                    for e in self.store.list_entries_for_visit(visit.id)
                    if self._may_read(user, e)
                ),
            )
            for visit in self.store.list_visits(user.id)
        ]

    def visit_context(self, user: User, visit_id: str) -> Context:
        self._require(user, Role.NURSE)
        visit = self.store.get_visit(visit_id)
        self._log(user, "read", f"visit:{visit.id}")
        return build_context(self.store, self.findings, visit)

    # --- drafting ---------------------------------------------------------

    def draft_from_audio(
        self,
        user: User,
        visit_id: str,
        audio: bytes,
        language: str | None = None,
        model: str | None = None,
    ) -> EntryView:
        """Transcribe and draft. The audio is not kept anywhere (decision G7)."""
        self._require(user, Role.NURSE)
        transcript = self.speech.transcribe(audio, language)
        return self.draft_from_text(user, visit_id, transcript.text, transcript.language, model)

    def draft_from_text(
        self,
        user: User,
        visit_id: str,
        text: str,
        language: str,
        model: str | None = None,
    ) -> EntryView:
        view = self._draft(user, visit_id, text, language, model)
        self._log(user, "read", f"visit:{visit_id}")
        review.save_draft(self.store, self.audit, view.entry, self._now())
        return view

    def preview_draft(
        self,
        user: User,
        visit_id: str,
        text: str,
        language: str,
        model: str | None = None,
    ) -> EntryView:
        """The same path as `draft_from_text`, but nothing is saved or logged.

        For the evaluation, so it measures exactly what the product does.
        """
        return self._draft(user, visit_id, text, language, model)

    def _draft(
        self, user: User, visit_id: str, text: str, language: str, model: str | None
    ) -> EntryView:
        self._require(user, Role.NURSE)
        if not text.strip():
            raise InvalidState("the dictation is empty")
        if language not in self.languages:
            raise InvalidState(f"the language '{language}' is not supported")
        visit = self.store.get_visit(visit_id)
        if visit.nurse_id != user.id:
            raise NotAllowed("this visit belongs to another nurse")
        llm = self._model(model)

        dictation = Dictation(self._new_id("d"), visit.id, text.strip(), language)
        context = build_context(self.store, self.findings, visit, dictation)
        masker = self._masker(context.client, user, context.recent_entries)

        drafted = draft_sentences(context, llm, self.sections, masker)
        result = check(drafted.sentences, context, self.sections)
        calls = [drafted.call]

        reading_language = self._reading_language(user, language)
        lines: tuple[str, ...] = ()
        if reading_language is not None:
            translated = back_translate(result.accepted, reading_language, llm, masker)
            lines = translated.lines
            if translated.call is not None:
                calls.append(translated.call)

        entry = Entry(
            id=self._new_id("e"),
            visit_id=visit.id,
            client_id=visit.client_id,
            author_id=user.id,
            status=EntryStatus.DRAFT,
            sentences=result.accepted,
            created_at=self._now(),
            language=ENTRY_LANGUAGE,
            dictation_id=dictation.id,
            transcript=dictation.text,
            transcript_language=language,
            back_translation=lines,
            back_translation_language=reading_language,
            model=llm.name,
        )
        return EntryView(
            entry=entry,
            client=context.client,
            sources=self._sources(entry),
            rejected=result.rejected,
            calls=tuple(calls),
        )

    # --- review -----------------------------------------------------------

    def get_entry(self, user: User, entry_id: str) -> EntryView:
        entry = self.store.get_entry(entry_id)
        if not self._may_read(user, entry):
            raise NotAllowed("you may not read this entry")
        self._log(user, "read", f"entry:{entry.id}")
        return self._view(entry)

    def entries_for(
        self, user: User, visit_id: str | None = None, status: EntryStatus | None = None
    ) -> list[Entry]:
        """The nurse's own entries, newest first, for one visit or all of theirs."""
        self._require(user, Role.NURSE)
        visits = (
            [self.store.get_visit(visit_id)] if visit_id else self.store.list_visits(user.id)
        )
        entries = [
            e
            for visit in visits
            for e in self.store.list_entries_for_visit(visit.id)
            if e.author_id == user.id and (status is None or e.status is status)
        ]
        self._log(user, "read", f"entries:{user.id}")
        return sorted(entries, key=lambda e: e.approved_at or e.created_at, reverse=True)

    def edit_entry(self, user: User, entry_id: str, lines: list[tuple[str, str]]) -> EntryView:
        """Replace the draft's sentences with `lines` of (section, text).

        A line the nurse left untouched keeps its sources and its
        preliminary mark. A changed or new line is sourced to the nurse and
        is no longer preliminary: the nurse has taken it over.
        """
        entry = self.store.get_entry(entry_id)
        kept = {(s.section, s.text): s for s in entry.sentences}
        nurse = (SourceRef(SourceKind.NURSE, user.id),)
        sentences = []
        for section, text in ((s.strip(), t.strip()) for s, t in lines):
            if not text:
                continue
            if section not in self.sections:
                raise InvalidState(f"'{section}' is not a section of the entry template")
            sentences.append(kept.get((section, text)) or Sentence(section, text, nurse))

        translated: tuple[str, ...] = ()
        if entry.back_translation_language is not None:
            llm = self._model(entry.model or None)
            masker = self._masker(self.store.get_client(entry.client_id), user, (entry,))
            translated = back_translate(
                tuple(sentences), entry.back_translation_language, llm, masker
            ).lines
        updated = review.edit_draft(
            self.store, self.audit, entry_id, user, tuple(sentences), translated, self._now()
        )
        return self._view(updated)

    def approve_entry(self, user: User, entry_id: str) -> EntryView:
        entry = self.store.get_entry(entry_id)
        # Rule 2: a nurse who reads another language approves only with that
        # version in front of them.
        if (
            entry.status is EntryStatus.DRAFT
            and entry.author_id == user.id
            and entry.back_translation_language is not None
            and len(entry.back_translation) != len(entry.sentences)
        ):
            raise InvalidState(
                "the version in the nurse's language is missing or incomplete; "
                "save the entry again to redo it before approving"
            )
        return self._view(review.approve(self.store, self.audit, entry_id, user, self._now()))

    def discard_entry(self, user: User, entry_id: str) -> EntryView:
        return self._view(review.discard(self.store, self.audit, entry_id, user, self._now()))

    # --- handover ---------------------------------------------------------

    def handover_for(self, user: User, client_id: str) -> Handover:
        """The current handover. A new one is built only when the approved entries changed."""
        self._require(user, Role.NURSE)
        client = self.store.get_client(client_id)
        approved = self.store.list_entries(client.id, EntryStatus.APPROVED)
        result = handover_mod.build_handover(
            self.store,
            self._model(None),
            self._masker(client, user, approved),
            client.id,
            self._new_id("h"),
            self._now(),
        )
        self._log(user, "read", f"handover:{result.id}")
        return result

    def acknowledge_handover(self, user: User, handover_id: str) -> Handover:
        return handover_mod.acknowledge(self.store, self.audit, handover_id, user, self._now())

    # --- audit ------------------------------------------------------------

    def audit_records(self, user: User) -> list[AuditRecord]:
        self._require(user, Role.ADMIN)
        return self.audit.list()

    # --- helpers ----------------------------------------------------------

    @staticmethod
    def _reading_language(user: User, dictation_language: str) -> str | None:
        """The language the nurse checks the draft in, or None when German is enough.

        The language they dictated in comes first; their profile language is
        the fallback when they dictated in German.
        """
        if dictation_language != ENTRY_LANGUAGE:
            return dictation_language
        if user.language != ENTRY_LANGUAGE:
            return user.language
        return None

    @staticmethod
    def _may_read(user: User, entry: Entry) -> bool:
        if entry.status is EntryStatus.APPROVED:
            return user.role in (Role.NURSE, Role.REVIEWER)
        return entry.author_id == user.id

    def _view(self, entry: Entry) -> EntryView:
        return EntryView(entry, self.store.get_client(entry.client_id), self._sources(entry))

    def _sources(self, entry: Entry) -> tuple[SourceView, ...]:
        refs: dict[tuple[SourceKind, str], SourceRef] = {}
        for sentence in entry.sentences:
            for ref in sentence.sources:
                refs.setdefault((ref.kind, ref.id), ref)
        findings = {f.id: f for f in self.findings.findings_for(entry.client_id)}
        return tuple(self._source_view(ref, entry, findings) for ref in refs.values())

    def _source_view(self, ref: SourceRef, entry: Entry, findings: dict[str, Any]) -> SourceView:
        label, text = "Unknown source", ""
        try:
            if ref.kind is SourceKind.DICTATION and ref.id == entry.dictation_id:
                label, text = "Dictation", entry.transcript
            elif ref.kind is SourceKind.FINDING and ref.id in findings:
                finding = findings[ref.id]
                label = (
                    f"{finding.type.value.capitalize()} finding, "
                    f"{finding.period.start.isoformat()} to {finding.period.end.isoformat()}"
                    + ("" if finding.reviewed else ", not yet reviewed")
                )
                text = "; ".join(f"{k}: {v}" for k, v in finding.payload.items())
            elif ref.kind is SourceKind.ENTRY:
                earlier = self.store.get_entry(ref.id)
                when = earlier.approved_at or earlier.created_at
                label = f"Entry of {when.date().isoformat()}"
                text = " ".join(s.text for s in earlier.sentences)
            elif ref.kind is SourceKind.TASK:
                label, text = "Open task", self.store.get_task(ref.id).description
            elif ref.kind is SourceKind.NURSE:
                label, text = "Written by the nurse", self.store.get_user(ref.id).shown_name
        except NotFound:
            pass
        return SourceView(ref.kind, ref.id, label, text)

    def _model(self, name: str | None) -> LanguageModel:
        key = name or self.default_model
        try:
            model = self.models[key]
        except KeyError:
            raise NotFound(f"language model '{key}' is not configured") from None
        if not model.available():
            raise ModelUnavailable(f"language model '{key}' is not available right now")
        return model

    def _masker(self, client: Client, user: User, entries: Any = ()) -> Masker:
        """Hide the client, the acting user, and everyone who wrote or approved `entries`.

        Earlier entries are sent to the model as context, and their text can
        name the colleague who wrote them.
        """
        people = {user.id: user}
        for entry in entries:
            for person_id in (entry.author_id, entry.approved_by):
                if person_id and person_id not in people:
                    try:
                        people[person_id] = self.store.get_user(person_id)
                    except NotFound:
                        continue
        names = [
            f"{client.given_name} {client.family_name}",
            client.given_name,
            client.family_name,
        ]
        for person in people.values():
            names += [person.shown_name, *person.shown_name.split()]
        return Masker(names)

    @staticmethod
    def _require(user: User, role: Role) -> None:
        if user.role is not role:
            raise NotAllowed(f"this action needs the role '{role.value}'")

    def _log(self, user: User, action: str, what: str) -> None:
        self.audit.record(AuditRecord(user.id, action, what, self._now()))
