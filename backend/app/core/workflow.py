"""The use cases, one method each. The API calls this and nothing else.

Owned by the Lead. It wires the core modules together and knows ports
only; which adapters stand behind them is decided in `app.config`.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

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
from app.ports import AuditLog, FindingSource, LanguageModel, RecordStore, SpeechToText

ENTRY_LANGUAGE = "de"


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


@dataclass(frozen=True)
class DraftResult:
    entry: Entry
    rejected: tuple[Rejected, ...]


@dataclass(frozen=True)
class VisitSummary:
    visit: Visit
    client: Client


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

    def adapters(self) -> dict[str, object]:
        return {
            "speech": self.speech.name,
            "language_models": sorted(self.models),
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
        return [
            VisitSummary(v, self.store.get_client(v.client_id))
            for v in self.store.list_visits(user.id)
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
    ) -> DraftResult:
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
    ) -> DraftResult:
        self._require(user, Role.NURSE)
        if not text.strip():
            raise InvalidState("the dictation is empty")
        visit = self.store.get_visit(visit_id)
        if visit.nurse_id != user.id:
            raise NotAllowed("this visit belongs to another nurse")
        llm = self._model(model)

        dictation = Dictation(self._new_id("d"), visit.id, text.strip(), language)
        context = build_context(self.store, self.findings, visit, dictation)
        masker = self._masker(context.client, user)

        raw = draft_sentences(context, llm, self.sections, masker)
        result = check(raw, context)
        translated = self._back_translation(result.accepted, user, llm, masker)

        entry = Entry(
            id=self._new_id("e"),
            visit_id=visit.id,
            client_id=visit.client_id,
            author_id=user.id,
            status=EntryStatus.DRAFT,
            sentences=result.accepted,
            created_at=self._now(),
            language=ENTRY_LANGUAGE,
            transcript=dictation.text,
            transcript_language=language,
            back_translation=translated,
            back_translation_language=user.language if translated else None,
            model=llm.name,
        )
        review.save_draft(self.store, self.audit, entry, self._now())
        return DraftResult(entry, result.rejected)

    # --- review -----------------------------------------------------------

    def get_entry(self, user: User, entry_id: str) -> Entry:
        entry = self.store.get_entry(entry_id)
        if entry.status is not EntryStatus.APPROVED and entry.author_id != user.id:
            raise NotAllowed("a draft is visible to its author only")
        self._log(user, "read", f"entry:{entry.id}")
        return entry

    def edit_entry(self, user: User, entry_id: str, lines: list[tuple[str, str]]) -> Entry:
        """Replace the draft's sentences with `lines` of (section, text).

        A line the nurse left untouched keeps its sources. A changed or new
        line is sourced to the nurse.
        """
        entry = self.store.get_entry(entry_id)
        kept = {(s.section, s.text): s for s in entry.sentences}
        nurse = (SourceRef(SourceKind.NURSE, user.id),)
        sentences = tuple(
            kept.get((section, text)) or Sentence(section, text, nurse)
            for section, text in ((s.strip(), t.strip()) for s, t in lines)
            if text
        )
        llm = self._model(entry.model or None)
        masker = self._masker(self.store.get_client(entry.client_id), user)
        translated = self._back_translation(sentences, user, llm, masker)
        return review.edit_draft(
            self.store, self.audit, entry_id, user, sentences, translated, self._now()
        )

    def approve_entry(self, user: User, entry_id: str) -> Entry:
        return review.approve(self.store, self.audit, entry_id, user, self._now())

    def discard_entry(self, user: User, entry_id: str) -> Entry:
        return review.discard(self.store, self.audit, entry_id, user, self._now())

    # --- handover ---------------------------------------------------------

    def handover_for(self, user: User, client_id: str) -> Handover:
        self._require(user, Role.NURSE)
        client = self.store.get_client(client_id)
        result = handover_mod.build_handover(
            self.store,
            self._model(None),
            self._masker(client, user),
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

    def _back_translation(
        self, sentences: tuple[Sentence, ...], user: User, llm: LanguageModel, masker: Masker
    ) -> tuple[str, ...]:
        if user.language == ENTRY_LANGUAGE:
            return ()
        return back_translate(sentences, user.language, llm, masker)

    def _model(self, name: str | None) -> LanguageModel:
        key = name or self.default_model
        try:
            return self.models[key]
        except KeyError:
            raise NotFound(f"language model '{key}' is not configured") from None

    @staticmethod
    def _masker(client: Client, user: User) -> Masker:
        return Masker(
            [
                f"{client.given_name} {client.family_name}",
                client.given_name,
                client.family_name,
                user.name,
            ]
        )

    @staticmethod
    def _require(user: User, role: Role) -> None:
        if user.role is not role:
            raise NotAllowed(f"this action needs the role '{role.value}'")

    def _log(self, user: User, action: str, what: str) -> None:
        self.audit.record(AuditRecord(user.id, action, what, self._now()))
