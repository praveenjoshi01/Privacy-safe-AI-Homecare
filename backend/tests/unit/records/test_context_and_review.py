"""core/context and core/review on the fake adapters (no database needed)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest

from app.adapters.audit.fake import FakeAuditLog
from app.adapters.findings.fake import FakeFindingSource
from app.adapters.records.fake import FakeRecordStore
from app.core import review
from app.core.context import RECENT_ENTRIES, build_context
from app.domain.errors import InvalidState, NotAllowed, NotFound
from app.domain.models import (
    Entry,
    EntryStatus,
    Role,
    Sentence,
    SourceKind,
    SourceRef,
    User,
)

NOW = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
DICT = (SourceRef(SourceKind.DICTATION, "d-1"),)
ANA = User("n-01", "ana", Role.NURSE, "ro", "Ana Popescu")
MARIA = User("n-02", "maria", Role.NURSE, "de", "Maria Huber")
RUTH = User("r-01", "ruth", Role.REVIEWER, "de", "Ruth Steiner")


def draft(entry_id="e-1", author="n-01", **changes) -> Entry:
    return replace(
        Entry(
            id=entry_id,
            visit_id="v-01",
            client_id="c-01",
            author_id=author,
            status=EntryStatus.DRAFT,
            sentences=(Sentence("Allgemeinzustand", "Müde.", DICT),),
            created_at=NOW,
        ),
        **changes,
    )


# --- context ---------------------------------------------------------------


def test_context_has_recent_approved_entries_open_tasks_and_findings():
    store, findings = FakeRecordStore(), FakeFindingSource()
    approved = replace(draft("e-a"), status=EntryStatus.APPROVED, approved_by="n-01", approved_at=NOW)
    store.save_entry(approved)
    store.save_entry(draft("e-draft"))  # a draft is not part of the record
    context = build_context(store, findings, store.get_visit("v-01"))
    assert [e.id for e in context.recent_entries] == ["e-a"]
    assert [t.id for t in context.open_tasks] == ["t-01"]
    assert {f.id for f in context.findings} == {"f-001", "f-002"}  # no earlier visit: all
    assert context.client.id == "c-01"
    assert (SourceKind.FINDING, "f-001") in context.source_ids()


def test_findings_are_those_since_the_start_of_the_previous_visit():
    store, findings = FakeRecordStore(), FakeFindingSource()
    # v-01 on 2026-12-01 is c-01's earlier visit; v-03 on 12-02 is the later one.
    # f-001 ends 11-30 and f-002 ends 11-29: both before 12-01, so neither is new.
    later = store.get_visit("v-03")
    assert build_context(store, findings, later).findings == ()
    earlier = store.get_visit("v-01")
    assert len(build_context(store, findings, earlier).findings) == 2


def test_a_finding_ending_on_the_day_the_previous_visit_started_is_included():
    store = FakeRecordStore()
    findings = FakeFindingSource()
    store._visits["v-01"] = replace(store._visits["v-01"], started_at=datetime(2026, 11, 30, 8, tzinfo=UTC))
    context = build_context(store, findings, store.get_visit("v-03"))
    assert [f.id for f in context.findings] == ["f-001"]  # ends 11-30; f-002 ends 11-29


def test_the_visit_itself_is_never_its_own_previous_visit():
    store, findings = FakeRecordStore(), FakeFindingSource()
    only = store.get_visit("v-02")  # c-02's only visit
    assert build_context(store, findings, only).client.id == "c-02"


def test_only_the_newest_entries_are_context():
    store, findings = FakeRecordStore(), FakeFindingSource()
    for i in range(RECENT_ENTRIES + 3):
        store.save_entry(
            replace(
                draft(f"e-{i}"),
                status=EntryStatus.APPROVED,
                approved_by="n-01",
                approved_at=NOW + timedelta(hours=i),
            )
        )
    context = build_context(store, findings, store.get_visit("v-01"))
    assert len(context.recent_entries) == RECENT_ENTRIES
    assert context.recent_entries[0].id == f"e-{RECENT_ENTRIES + 2}"


def test_context_for_an_unknown_client_is_not_found():
    store = FakeRecordStore()
    visit = replace(store.get_visit("v-01"), client_id="c-none")
    with pytest.raises(NotFound):
        build_context(store, FakeFindingSource(), visit)


# --- review ----------------------------------------------------------------


def setup():
    store, audit = FakeRecordStore(), FakeAuditLog()
    review.save_draft(store, audit, draft(), NOW)
    return store, audit


def test_a_draft_is_held_edited_and_approved_with_an_audit_line_each():
    store, audit = setup()
    new = (Sentence("Allgemeinzustand", "Besser.", (SourceRef(SourceKind.NURSE, "n-01"),)),)
    review.edit_draft(store, audit, "e-1", ANA, new, ("Mai bine.",), NOW)
    approved = review.approve(store, audit, "e-1", ANA, NOW)
    assert approved.status is EntryStatus.APPROVED and approved.approved_by == "n-01"
    assert store.get_entry("e-1").sentences == new
    assert [(r.who, r.action, r.what) for r in audit.list()] == [
        ("n-01", "create", "entry:e-1"),
        ("n-01", "update", "entry:e-1"),
        ("n-01", "approve", "entry:e-1"),
    ]


def test_a_draft_can_be_discarded_and_then_nothing_more_can_be_done():
    store, audit = setup()
    assert review.discard(store, audit, "e-1", ANA, NOW).status is EntryStatus.DISCARDED
    for action in (review.approve, review.discard):
        with pytest.raises(InvalidState):
            action(store, audit, "e-1", ANA, NOW)
    with pytest.raises(InvalidState):
        review.edit_draft(store, audit, "e-1", ANA, draft().sentences, (), NOW)


@pytest.mark.parametrize("other", [MARIA, RUTH, User("a-01", "admin", Role.ADMIN)])
def test_nobody_but_the_author_may_change_approve_or_discard(other):
    store, audit = setup()
    for call in (
        lambda: review.approve(store, audit, "e-1", other, NOW),
        lambda: review.discard(store, audit, "e-1", other, NOW),
        lambda: review.edit_draft(store, audit, "e-1", other, draft().sentences, (), NOW),
    ):
        with pytest.raises(NotAllowed):
            call()
    assert store.get_entry("e-1").status is EntryStatus.DRAFT
    assert [r.action for r in audit.list()] == ["create"]  # a refused action is not logged


def test_an_entry_cannot_be_approved_twice():
    store, audit = setup()
    review.approve(store, audit, "e-1", ANA, NOW)
    with pytest.raises(InvalidState):
        review.approve(store, audit, "e-1", ANA, NOW)
    assert [r.action for r in audit.list()].count("approve") == 1


def test_an_empty_entry_or_a_sentence_without_source_cannot_be_approved_or_held():
    store, audit = FakeRecordStore(), FakeAuditLog()
    with pytest.raises(InvalidState):
        review.save_draft(store, audit, draft(sentences=(Sentence("Allgemeinzustand", "x", ()),)), NOW)
    review.save_draft(store, audit, draft(sentences=()), NOW)
    with pytest.raises(InvalidState):
        review.approve(store, audit, "e-1", ANA, NOW)
    with pytest.raises(InvalidState):
        review.edit_draft(
            store, audit, "e-1", ANA, (Sentence("Allgemeinzustand", "x", ()),), (), NOW
        )


def test_save_draft_takes_only_drafts():
    store, audit = FakeRecordStore(), FakeAuditLog()
    with pytest.raises(InvalidState):
        review.save_draft(store, audit, draft(status=EntryStatus.DISCARDED), NOW)
    assert audit.list() == []
