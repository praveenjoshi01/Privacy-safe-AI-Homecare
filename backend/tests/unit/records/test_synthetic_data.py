"""The synthetic data set is complete and consistent with itself."""

from __future__ import annotations

import re
from datetime import date

import pytest

from app.adapters.common import REPO_DIR
from app.adapters.findings import fixtures
from app.domain.models import EntryStatus, FindingType, ReviewStatus, SourceKind
from app.domain.seed import load_seed

FHIR_ID = re.compile(r"^[A-Za-z0-9.-]{1,64}$")


@pytest.fixture(scope="module")
def seed():
    return load_seed(REPO_DIR / "data" / "synthetic")


def test_has_ten_clients_and_the_four_users(seed):
    assert len(seed.clients) == 10
    assert {"ana", "maria", "ruth", "admin"} <= {u.name for u in seed.users}


def _own_visits(seed, client_id):
    """The visits of the client's own nurse (the one who made the history), not a covering nurse's."""
    visits = [v for v in seed.visits if v.client_id == client_id]
    own = min(visits, key=lambda v: v.started_at).nurse_id
    return [v for v in visits if v.nurse_id == own]


def test_every_client_has_a_history_and_an_open_visit(seed):
    for client in seed.clients:
        visits = _own_visits(seed, client.id)
        assert sum(v.ended_at is not None for v in visits) >= 4
        assert sum(v.ended_at is None for v in visits) == 1
        assert any(e.client_id == client.id for e in seed.entries)
    assert {e.status for e in seed.entries} == {EntryStatus.APPROVED}


def test_all_ids_are_fhir_ids(seed):
    everything = [*seed.users, *seed.clients, *seed.visits, *seed.tasks, *seed.entries]
    everything += list(seed.findings)
    assert all(FHIR_ID.match(item.id) for item in everything)


def test_every_cited_source_exists(seed):
    findings = {f.id for f in seed.findings}
    tasks = {t.id for t in seed.tasks}
    entries = {e.id: e for e in seed.entries}
    for entry in seed.entries:
        assert entry.dictation_id and entry.transcript
        for sentence in entry.sentences:
            assert sentence.sources
            for ref in sentence.sources:
                if ref.kind is SourceKind.DICTATION:
                    assert ref.id == entry.dictation_id
                elif ref.kind is SourceKind.FINDING:
                    assert ref.id in findings
                elif ref.kind is SourceKind.TASK:
                    assert ref.id in tasks
                elif ref.kind is SourceKind.ENTRY:
                    assert entries[ref.id].client_id == entry.client_id
                    assert entries[ref.id].approved_at < entry.created_at


def test_unreviewed_findings_are_marked_preliminary_in_entries(seed):
    unreviewed = {f.id for f in seed.findings if not f.reviewed}
    marked = 0
    for entry in seed.entries:
        for sentence in entry.sentences:
            cites_unreviewed = any(
                r.kind is SourceKind.FINDING and r.id in unreviewed for r in sentence.sources
            )
            assert sentence.preliminary == cites_unreviewed
            marked += cites_unreviewed
    assert marked > 0


def test_findings_mix_types_and_review_states(seed):
    assert {f.type for f in seed.findings} == {FindingType.SENSOR, FindingType.WOUND}
    assert {f.review.status for f in seed.findings} == set(ReviewStatus)
    assert all(f.client_id in {c.id for c in seed.clients} for f in seed.findings)
    assert all(not f.reviewed or (f.review.by and f.review.on) for f in seed.findings)


def test_the_fixture_source_serves_the_data_set():
    source = fixtures.build({"seed": "data/synthetic"})
    expected = load_seed(REPO_DIR / "data" / "synthetic").findings
    got = [f for c in ("c-01", "c-02", "c-03", "c-04", "c-05", "c-06", "c-07", "c-08",
                       "c-09", "c-10") for f in source.findings_for(c)]
    assert sorted(f.id for f in got) == sorted(f.id for f in expected)
    late = source.findings_for("c-01", since=date(2026, 11, 28))
    assert all(f.period.end >= date(2026, 11, 28) for f in late)
    assert source.findings_for("c-nobody") == []


# --- the demo story --------------------------------------------------------------


def _since_previous_visit(seed, client_id):
    """The open visit of a client and the findings a draft for it would see."""
    visits = sorted(_own_visits(seed, client_id), key=lambda v: v.started_at)
    *earlier, open_visit = visits
    since = earlier[-1].started_at.date()
    return [f for f in seed.findings if f.client_id == client_id and f.period.end >= since]


def test_one_client_has_a_reviewed_and_an_unreviewed_finding_since_the_previous_visit(seed):
    mixed = [
        c.id
        for c in seed.clients
        if {f.reviewed for f in _since_previous_visit(seed, c.id)} == {True, False}
    ]
    assert "c-01" in mixed


def test_two_clients_give_a_handover_something_to_say_under_every_heading(seed):
    """After one new entry the handover has changes (the new entry), open items (open
    tasks) and something to watch (a recent sentence resting on an unreviewed finding)."""
    ready = []
    for client in seed.clients:
        recent = sorted(
            (e for e in seed.entries if e.client_id == client.id),
            key=lambda e: e.approved_at,
            reverse=True,
        )[:4]  # four, because the new entry takes the fifth place
        watch = any(s.preliminary for e in recent for s in e.sentences)
        has_open = any(t.client_id == client.id and t.status.value == "open" for t in seed.tasks)
        if recent and watch and has_open:
            ready.append(client.id)
    assert len(ready) >= 2, ready


def test_maria_has_an_open_visit_on_dec_2_with_two_clients_that_ana_visits(seed):
    ana = next(u for u in seed.users if u.name == "ana")
    maria = next(u for u in seed.users if u.name == "maria")
    day = date(2026, 12, 2)
    entered = {e.visit_id for e in seed.entries}
    anas_clients = {
        v.client_id
        for v in seed.visits
        if v.nurse_id == ana.id and v.started_at.date() in (date(2026, 12, 1), day)
    }
    marias = {
        v.client_id
        for v in seed.visits
        if v.nurse_id == maria.id and v.started_at.date() == day and v.id not in entered
    }
    assert len(marias & anas_clients) >= 2
    assert {"c-01", "c-09"} <= marias


def test_every_client_has_a_gender_that_matches_the_given_name(seed):
    from app.domain.models import Gender

    assert all(c.gender in (Gender.FEMALE, Gender.MALE) for c in seed.clients)
    female = {"Gertrude", "Elfriede", "Margarete", "Herta", "Rosa"}
    for c in seed.clients:
        assert (c.gender is Gender.FEMALE) == (c.given_name in female)
