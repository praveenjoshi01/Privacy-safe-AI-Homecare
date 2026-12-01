"""One thin path through every port, on fake adapters.

This is the Wave 0 gate. It exists to prove the ports by using them, not
to test the product in depth; the Tester's scenarios do that.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from app.domain.errors import ApprovalRequired, InvalidState, NotAllowed
from app.domain.models import EntryStatus, SourceKind
from app.ports import ModelUnavailable

ANA = "n-01"  # nurse, reads Romanian
MARIA = "n-02"  # nurse, reads German
VISIT = "v-01"  # Ana's visit to client c-01
CLIENT = "c-01"
DICTATION = "Doamna Hilde a dormit prost. Rana arată mai bine."
SECTION = "Allgemeinzustand"


def test_dictation_to_handover(workflow):
    ana = workflow.get_user(ANA)
    maria = workflow.get_user(MARIA)

    # 1. Dictation in another language gives a German draft, every sentence sourced.
    result = workflow.draft_from_text(ana, VISIT, DICTATION, "ro")
    entry = result.entry
    assert entry.status is EntryStatus.DRAFT
    assert entry.language == "de"
    assert len(entry.sentences) == 4  # two dictated, two findings
    assert all(s.sources for s in entry.sentences)
    assert result.rejected == ()

    # 2. The nurse sees a version in the language she dictated in, one line per sentence.
    assert entry.back_translation_language == "ro"
    assert len(entry.back_translation) == len(entry.sentences)

    # 2b. Every source can be shown to her as text, and the dictation id is kept.
    assert entry.dictation_id
    kinds = {s.kind: s for s in result.sources}
    assert kinds[SourceKind.DICTATION].text == DICTATION
    assert {s.id for s in result.sources if s.kind is SourceKind.FINDING} == {"f-001", "f-002"}
    assert all(s.label != "Unknown source" for s in result.sources)

    # 3. The unreviewed sensor finding is marked preliminary, the reviewed wound one is not.
    by_finding = {
        s.sources[0].id: s for s in entry.sentences if s.sources[0].kind is SourceKind.FINDING
    }
    assert by_finding["f-001"].preliminary is True
    assert by_finding["f-002"].preliminary is False

    # 4. Until approval the entry is in neither the record nor the handover.
    assert workflow.store.list_entries(CLIENT, EntryStatus.APPROVED) == []
    assert workflow.handover_for(maria, CLIENT).entry_ids == ()

    # 5. The nurse approves; the entry enters the record with her name on it.
    approved = workflow.approve_entry(ana, entry.id).entry
    assert approved.status is EntryStatus.APPROVED
    assert approved.approved_by == ANA
    assert approved.approved_at is not None

    # 6. The next nurse gets a handover built from it, and acknowledges.
    handover = workflow.handover_for(maria, CLIENT)
    assert handover.entry_ids == (entry.id,)
    assert handover.changes and handover.open_items and handover.watch_items
    assert workflow.acknowledge_handover(maria, handover.id).acknowledged_by == MARIA

    # 7. Everything that happened is in the audit log.
    admin = workflow.get_user("a-01")
    actions = [(r.who, r.action) for r in workflow.audit_records(admin)]
    assert (ANA, "create") in actions
    assert (ANA, "approve") in actions
    assert (MARIA, "acknowledge") in actions


def test_draft_from_audio_uses_the_speech_port(workflow):
    ana = workflow.get_user(ANA)
    result = workflow.draft_from_audio(ana, VISIT, b"not really audio")
    assert result.entry.transcript_language == "ro"
    assert result.entry.transcript


def test_sentence_without_a_valid_source_never_reaches_the_nurse(workflow, model):
    model.extra_draft_sentences = [
        {"section": "Allgemeinzustand", "text": "Blutdruck 180/110.", "sources": []},
        {
            "section": "Allgemeinzustand",
            "text": "Sturz in der Nacht.",
            "sources": [{"kind": "finding", "id": "f-999"}],
        },
    ]
    ana = workflow.get_user(ANA)
    result = workflow.draft_from_text(ana, VISIT, DICTATION, "ro")
    texts = [s.text for s in result.entry.sentences]
    assert "Blutdruck 180/110." not in texts
    assert "Sturz in der Nacht." not in texts
    assert {r.sentence.text for r in result.rejected} == {
        "Blutdruck 180/110.",
        "Sturz in der Nacht.",
    }


def test_sentence_in_an_unknown_section_is_rejected(workflow, model):
    model.extra_draft_sentences = [
        {
            "section": "Erfundener Abschnitt",
            "text": "Etwas.",
            "sources": [{"kind": "finding", "id": "f-002"}],
        }
    ]
    result = workflow.draft_from_text(workflow.get_user(ANA), VISIT, DICTATION, "ro")
    assert "Etwas." not in [s.text for s in result.entry.sentences]
    assert result.rejected[0].reason.startswith("unknown section")


def test_no_approval_without_the_version_in_the_nurses_language(workflow, model):
    ana = workflow.get_user(ANA)
    model.fail_back_translation = True
    entry = workflow.draft_from_text(ana, VISIT, DICTATION, "ro").entry
    assert entry.back_translation == ()
    with pytest.raises(InvalidState):
        workflow.approve_entry(ana, entry.id)

    # Saving again redoes the translation; then approval works.
    model.fail_back_translation = False
    lines = [(s.section, s.text) for s in entry.sentences]
    assert len(workflow.edit_entry(ana, entry.id, lines).entry.back_translation) == len(lines)
    assert workflow.approve_entry(ana, entry.id).entry.status is EntryStatus.APPROVED


def test_reading_language_follows_the_dictation_then_the_profile(workflow):
    ana = workflow.get_user(ANA)  # profile language: Romanian
    maria = workflow.get_user(MARIA)  # profile language: German
    in_hungarian = workflow.preview_draft(ana, VISIT, "Rosszul aludt.", "hu").entry
    assert in_hungarian.back_translation_language == "hu"
    in_german = workflow.preview_draft(ana, VISIT, "Sie hat schlecht geschlafen.", "de").entry
    assert in_german.back_translation_language == "ro"
    german_nurse = workflow.preview_draft(maria, "v-03", "Sie hat gut geschlafen.", "de").entry
    assert german_nurse.back_translation_language is None
    assert german_nurse.back_translation == ()


def test_preview_saves_and_logs_nothing(workflow):
    ana = workflow.get_user(ANA)
    view = workflow.preview_draft(ana, VISIT, DICTATION, "ro")
    assert view.calls and view.calls[0].model == "fake"
    assert workflow.store.list_entries(CLIENT) == []
    assert workflow.audit.list() == []


def test_unsupported_language_is_refused(workflow):
    with pytest.raises(InvalidState):
        workflow.draft_from_text(workflow.get_user(ANA), VISIT, "Hello.", "xx")


def test_unavailable_model_is_reported_not_crashed(workflow, model):
    model.is_available = False
    assert workflow.model_list() == [{"name": "fake", "available": False}]
    with pytest.raises(ModelUnavailable):
        workflow.draft_from_text(workflow.get_user(ANA), VISIT, DICTATION, "ro")


def test_who_may_read_an_entry(workflow):
    ana = workflow.get_user(ANA)
    maria = workflow.get_user(MARIA)
    reviewer = workflow.get_user("r-01")
    admin = workflow.get_user("a-01")
    entry = workflow.draft_from_text(ana, VISIT, DICTATION, "ro").entry
    for other in (maria, reviewer, admin):
        with pytest.raises(NotAllowed):
            workflow.get_entry(other, entry.id)
    workflow.approve_entry(ana, entry.id)
    assert workflow.get_entry(maria, entry.id).entry.id == entry.id
    assert workflow.get_entry(reviewer, entry.id).client.id == CLIENT
    with pytest.raises(NotAllowed):
        workflow.get_entry(admin, entry.id)


def test_the_nurse_finds_her_entries_again(workflow):
    ana = workflow.get_user(ANA)
    entry = workflow.draft_from_text(ana, VISIT, DICTATION, "ro").entry
    assert [e.id for e in workflow.entries_for(ana, visit_id=VISIT)] == [entry.id]
    assert workflow.entries_for(ana, status=EntryStatus.APPROVED) == []
    summary = next(v for v in workflow.visits_for(ana) if v.visit.id == VISIT)
    assert [(e.id, e.status) for e in summary.entries] == [(entry.id, EntryStatus.DRAFT)]
    # The other nurse does not see the draft on her visit list.
    maria = workflow.get_user(MARIA)
    assert all(not v.entries for v in workflow.visits_for(maria))


def test_store_refuses_an_approved_entry_without_an_approver(workflow):
    ana = workflow.get_user(ANA)
    entry = workflow.draft_from_text(ana, VISIT, DICTATION, "ro").entry
    with pytest.raises(ApprovalRequired):
        workflow.store.save_entry(replace(entry, status=EntryStatus.APPROVED))
    assert workflow.store.get_entry(entry.id).status is EntryStatus.DRAFT


def test_approved_entry_cannot_be_changed(workflow):
    ana = workflow.get_user(ANA)
    entry = workflow.draft_from_text(ana, VISIT, DICTATION, "ro").entry
    workflow.approve_entry(ana, entry.id)
    with pytest.raises(InvalidState):
        workflow.edit_entry(ana, entry.id, [(SECTION, "Etwas anderes.")])
    with pytest.raises(InvalidState):
        workflow.store.save_entry(
            replace(
                entry,
                status=EntryStatus.APPROVED,
                approved_by="n-02",
                approved_at=datetime(2026, 12, 2, tzinfo=UTC),
            )
        )


def test_only_the_author_can_approve(workflow):
    ana = workflow.get_user(ANA)
    entry = workflow.draft_from_text(ana, VISIT, DICTATION, "ro").entry
    with pytest.raises(NotAllowed):
        workflow.approve_entry(workflow.get_user(MARIA), entry.id)
    with pytest.raises(NotAllowed):
        workflow.approve_entry(workflow.get_user("a-01"), entry.id)


def test_edited_line_is_sourced_to_the_nurse_and_untouched_lines_keep_their_source(workflow):
    ana = workflow.get_user(ANA)
    entry = workflow.draft_from_text(ana, VISIT, DICTATION, "ro").entry
    first = entry.sentences[0]
    edited = workflow.edit_entry(
        ana,
        entry.id,
        [(first.section, first.text), ("Allgemeinzustand", "Sie hat gut gegessen.")],
    )
    assert edited.entry.sentences[0].sources == first.sources
    assert edited.entry.sentences[1].sources[0].kind is SourceKind.NURSE
    assert len(edited.entry.back_translation) == 2


def test_discarded_entry_stays_out_of_the_handover(workflow):
    ana = workflow.get_user(ANA)
    entry = workflow.draft_from_text(ana, VISIT, DICTATION, "ro").entry
    workflow.discard_entry(ana, entry.id)
    assert workflow.handover_for(workflow.get_user(MARIA), CLIENT).entry_ids == ()


def test_no_name_reaches_the_model(workflow, model):
    ana = workflow.get_user(ANA)
    entry = workflow.draft_from_text(ana, VISIT, DICTATION, "ro").entry
    workflow.approve_entry(ana, entry.id)
    workflow.handover_for(workflow.get_user(MARIA), CLIENT)

    assert model.requests, "the model was never called"
    for request in model.requests:
        for name in ("Hilde", "Musterfrau", "Ana", "Popescu"):
            assert name not in request.prompt
    # The name is back in what the nurse reads.
    assert any("Hilde" in s.text for s in entry.sentences)
