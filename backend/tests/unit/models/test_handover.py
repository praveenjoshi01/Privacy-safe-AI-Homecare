from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from app.adapters.llm.fake import FakeLanguageModel
from app.adapters.records.fake import FakeRecordStore
from app.core.handover import PRELIMINARY_PREFIX, build_handover
from app.core.placeholders import Masker
from app.domain.models import Entry, EntryStatus, Sentence, SourceKind, SourceRef
from app.ports.language_model import CallInfo, ModelReply

NOW = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)


def sentence(text: str, kind: SourceKind = SourceKind.DICTATION, preliminary: bool = False):
    return Sentence("Allgemeinzustand", text, (SourceRef(kind, "x-1"),), preliminary)


def entry(eid: str, days_ago: int, *sentences: Sentence, status=EntryStatus.APPROVED) -> Entry:
    when = NOW - timedelta(days=days_ago)
    approved = status is EntryStatus.APPROVED
    return Entry(
        id=eid, visit_id="v-01", client_id="c-01", author_id="n-01", status=status,
        sentences=tuple(sentences), created_at=when,
        approved_by="n-01" if approved else None, approved_at=when if approved else None,
    )


class ScriptedModel:
    """Returns a fixed handover reply and remembers what it was sent."""

    name = "scripted"

    def __init__(self, reply: dict[str, Any]) -> None:
        self.reply = reply
        self.prompts: list[str] = []

    def available(self) -> bool:
        return True

    def generate(self, request):
        self.prompts.append(request.prompt)
        return ModelReply(self.reply, CallInfo(model=self.name))


@pytest.fixture
def store() -> FakeRecordStore:
    store = FakeRecordStore()
    store.save_entry(entry("e-1", 2, sentence("Die Wunde sieht besser aus.")))
    store.save_entry(entry("e-2", 1, sentence("Die Wunde ist größer als beim letzten Mal."),
                           sentence("Die Aktivität stieg um 40 Prozent.", SourceKind.FINDING, True)))
    return store


def build(store, model, now=NOW, handover_id="h-1"):
    return build_handover(store, model, Masker([]), "c-01", handover_id, now)


def test_unapproved_drafts_never_reach_the_model_or_the_handover(store):
    store.save_entry(entry("e-3", 0, sentence("GEHEIMER ENTWURF"), status=EntryStatus.DRAFT))
    model = ScriptedModel({"changes": [], "open_items": [], "watch_items": []})
    result = build(store, model)
    assert result.entry_ids == ("e-2", "e-1")
    assert "GEHEIMER" not in model.prompts[0]


def test_code_adds_open_tasks_and_preliminary_sentences_word_for_word(store):
    model = ScriptedModel({"changes": [], "open_items": [], "watch_items": []})
    result = build(store, model)
    assert result.open_items == ("Hausarzt wegen Schlafmedikation kontaktieren",)
    assert result.watch_items == (PRELIMINARY_PREFIX + "Die Aktivität stieg um 40 Prozent.",)


def test_model_items_are_kept_cleaned_and_deduplicated(store):
    model = ScriptedModel({
        "changes": ["Die Wunde ist jetzt größer als beim letzten Mal (id: e-2)."],
        "open_items": ["Hausarzt wegen Schlafmedikation kontaktieren"],  # repeats a task
        "watch_items": ["Die Wunde wurde zuerst als besser, dann als größer beschrieben."],
    })
    result = build(store, model)
    assert result.changes == ("Die Wunde ist jetzt größer als beim letzten Mal.",)
    assert len(result.open_items) == 1
    assert result.watch_items[-1].startswith("Die Wunde wurde zuerst")


def test_an_invented_number_or_unrelated_item_is_dropped(store):
    model = ScriptedModel({
        "changes": ["Die Wunde misst jetzt 9,9 cm².", "Der Blutzucker wurde kontrolliert."],
        "open_items": [], "watch_items": [],
    })
    assert build(store, model).changes == ()


def test_the_same_handover_is_returned_until_the_entries_change(store):
    model = ScriptedModel({"changes": [], "open_items": [], "watch_items": []})
    first = build(store, model)
    # Asking again with a new id gives the stored handover back, not a new one.
    assert build(store, model, handover_id="h-2").id == first.id and len(model.prompts) == 1
    store.save_entry(entry("e-4", 0, sentence("Neuer Eintrag zur Wunde.")))
    # (Changed by the Lead at the Wave 3 merge: a new handover gets a new id,
    # as in the product; the store refuses to overwrite an existing one.)
    assert build(store, model, handover_id="h-2").id == "h-2" and len(model.prompts) == 2


def test_runs_on_the_fake_model(store):
    result = build(store, FakeLanguageModel())
    assert result.changes and result.open_items


def test_a_model_item_that_repeats_a_preliminary_line_is_dropped(store):
    model = ScriptedModel({
        "changes": [], "open_items": [],
        "watch_items": ["Die Aktivität stieg um 40 Prozent (vorläufig)."],
    })
    assert len(build(store, model).watch_items) == 1


def test_a_nurse_can_acknowledge_once(store):
    from app.adapters.audit.fake import FakeAuditLog
    from app.core.handover import acknowledge
    from app.domain.errors import InvalidState, NotAllowed

    model = ScriptedModel({"changes": [], "open_items": [], "watch_items": []})
    handover = build(store, model)
    nurse = store.get_user("n-02")
    done = acknowledge(store, FakeAuditLog(), handover.id, nurse, NOW)
    assert done.acknowledged_by == "n-02"
    with pytest.raises(InvalidState):
        acknowledge(store, FakeAuditLog(), handover.id, nurse, NOW)
    with pytest.raises(NotAllowed):
        acknowledge(store, FakeAuditLog(), handover.id, store.get_user("r-01"), NOW)


def test_a_conflict_line_needs_a_nurse_sentence_and_a_finding_on_the_same_topic():
    store = FakeRecordStore()
    store.save_entry(entry("e-1", 1, sentence("Die Klientin hatte keine Schmerzen."),
                           sentence("Die Aktivität stieg um 40 Prozent.", SourceKind.FINDING)))
    line = "Widerspruch: Eine Pflegekraft beobachtete eine größere Wunde, die Messung zeigt eine kleinere Fläche."
    model = ScriptedModel({"changes": [], "open_items": [], "watch_items": [line]})
    assert build(store, model).watch_items == ()  # nobody dictated anything about a wound

    store = FakeRecordStore()
    store.save_entry(entry("e-1", 1, sentence("Die Wunde ist größer als beim letzten Mal."),
                           sentence("Die Wundfläche betrug 4,2 cm².", SourceKind.FINDING)))
    model = ScriptedModel({"changes": [], "open_items": [], "watch_items": [
        "Widerspruch: Eine Pflegekraft beobachtete eine größere Wunde, die Messung zeigt 4,2 cm²."]})
    assert len(build(store, model).watch_items) == 1
