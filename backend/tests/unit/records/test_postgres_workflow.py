"""The whole record side together: Workflow on the Postgres store and audit log.

Only the models and speech are fakes. This is the done-when check of Wave 2:
every action in docs/CONTRACT.md section 7 lands in the Postgres audit log, and
the context of a visit holds its entries, tasks and the findings since the
previous visit.
"""

from __future__ import annotations

import os

import pytest

from app.adapters.audit import postgres as audit_postgres
from app.adapters.findings import fixtures
from app.adapters.llm.fake import FakeLanguageModel
from app.adapters.records import postgres_fhir_r4
from app.adapters.speech.fake import FakeSpeechToText
from app.core.workflow import Workflow
from app.domain.errors import NotAllowed
from app.domain.models import EntryStatus

DSN = os.environ.get(
    "RECORDS_TEST_DATABASE_URL", "postgresql://localhost:5432/homecare_test_records"
)


def _reachable() -> str | None:
    try:
        import psycopg

        psycopg.connect(DSN, connect_timeout=2).close()
    except Exception as exc:  # noqa: BLE001
        return f"Postgres not reachable at the test database: {type(exc).__name__}"
    return None


pytestmark = pytest.mark.skipif(_reachable() is not None, reason=_reachable() or "")


@pytest.fixture
def workflow() -> Workflow:
    return Workflow(
        speech=FakeSpeechToText(),
        models={"fake": FakeLanguageModel()},
        default_model="fake",
        store=postgres_fhir_r4.build({"seed": "data/scenario", "dsn": DSN, "reset": True}),
        findings=fixtures.build({"seed": "data/scenario"}),
        audit=audit_postgres.build({"dsn": DSN, "reset": True}),
        sections=["Allgemeinzustand", "Beobachtungen und Befunde"],
        languages=["de", "ro", "hu"],
    )


def test_every_action_of_a_visit_lands_in_the_postgres_audit_log(workflow):
    ana = workflow.find_user("ana")
    admin = workflow.find_user("admin")
    workflow.visits_for(ana)
    workflow.visit_context(ana, "v-01")
    result = workflow.draft_from_text(ana, "v-01", "Frau war müde.", "de")
    entry_id = result.entry.id
    workflow.entries_for(ana)
    workflow.get_entry(ana, entry_id)
    workflow.edit_entry(ana, entry_id, [("Allgemeinzustand", "Frau war sehr müde.")])
    workflow.approve_entry(ana, entry_id)
    second = workflow.draft_from_text(ana, "v-01", "Noch etwas.", "de").entry.id
    workflow.discard_entry(ana, second)
    handover = workflow.handover_for(workflow.find_user("maria"), "c-01")
    workflow.acknowledge_handover(workflow.find_user("maria"), handover.id)

    seen = {(r.action, r.what.split(":")[0]) for r in workflow.audit_records(admin)}
    assert seen >= {
        ("read", "visits"),
        ("read", "visit"),
        ("create", "entry"),
        ("read", "entries"),
        ("read", "entry"),
        ("update", "entry"),
        ("approve", "entry"),
        ("discard", "entry"),
        ("read", "handover"),
        ("acknowledge", "handover"),
    }
    records = workflow.audit_records(admin)
    assert all(r.who in {"n-01", "n-02"} for r in records)
    assert [r.action for r in records if r.what == f"entry:{entry_id}"][:1] == ["create"]
    assert workflow.store.get_entry(entry_id).status is EntryStatus.APPROVED


def test_only_the_author_can_approve_and_the_database_agrees(workflow):
    ana, maria = workflow.find_user("ana"), workflow.find_user("maria")
    entry_id = workflow.draft_from_text(ana, "v-01", "Frau war müde.", "de").entry.id
    with pytest.raises(NotAllowed):
        workflow.approve_entry(maria, entry_id)
    assert workflow.store.get_entry(entry_id).status is EntryStatus.DRAFT


def test_the_context_of_a_visit_has_entries_tasks_and_findings_since_the_previous_visit(workflow):
    ana = workflow.find_user("ana")
    context = workflow.visit_context(ana, "v-01")
    assert {f.id for f in context.findings} == {"f-001", "f-002"}  # no earlier visit
    assert [t.id for t in context.open_tasks] == ["t-01"]
    entry_id = workflow.draft_from_text(ana, "v-01", "Müde.", "de").entry.id
    workflow.approve_entry(ana, entry_id)
    context = workflow.visit_context(ana, "v-01")
    assert [e.id for e in context.recent_entries] == [entry_id]
    # Maria's visit v-03 (12-02) comes after v-01 (12-01): the findings, which end
    # on 11-29 and 11-30, are older than the previous visit and are not repeated.
    later = workflow.visit_context(workflow.find_user("maria"), "v-03")
    assert later.findings == ()
    assert [e.id for e in later.recent_entries] == [entry_id]
