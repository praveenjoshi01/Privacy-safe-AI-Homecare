"""The Postgres FHIR R4 store, against a real database.

These tests need Postgres. They use their own schema, `records_unit`, in the test
database `homecare_test` (see pg_support.py), and wipe it, so they never collide
with other sessions' runs there, and never touch `homecare`. When the database
cannot be reached they are skipped with a reason, never silently passed.
"""

from __future__ import annotations

import os
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

import pg_support

from app.adapters.common import REPO_DIR
from app.adapters.records import fhir_r4 as fhir
from app.adapters.records import fake, postgres_fhir_r4
from app.domain.errors import ApprovalRequired, InvalidState, NotFound
from app.domain.models import (
    Entry,
    EntryStatus,
    Handover,
    Sentence,
    SourceKind,
    SourceRef,
)
from app.domain.seed import load_seed

TEST_DSN = pg_support.DSN
NOW = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)


def _reachable() -> str | None:
    return pg_support.reachable()


pytestmark = pytest.mark.skipif(_reachable() is not None, reason=_reachable() or "")


@pytest.fixture(params=["fake", "postgres"])
def store(request):
    """The same scenario data behind each adapter."""
    options = {"seed": "data/scenario"}
    if request.param == "fake":
        return fake.build(options)
    return postgres_fhir_r4.build({**options, "dsn": TEST_DSN, "reset": True})


@pytest.fixture
def pg():
    return postgres_fhir_r4.build({"seed": "data/scenario", "dsn": TEST_DSN, "reset": True})


def a_draft(entry_id="e-1", **changes) -> Entry:
    entry = Entry(
        id=entry_id,
        visit_id="v-01",
        client_id="c-01",
        author_id="n-01",
        status=EntryStatus.DRAFT,
        sentences=(
            Sentence("Allgemeinzustand", "Müde.", (SourceRef(SourceKind.DICTATION, "d-1"),)),
        ),
        created_at=NOW,
        dictation_id="d-1",
        transcript="Obosită.",
        transcript_language="ro",
    )
    return replace(entry, **changes)


def approved(entry: Entry, at: datetime = NOW) -> Entry:
    return replace(entry, status=EntryStatus.APPROVED, approved_by="n-01", approved_at=at)


# --- behaviour every adapter shares (same tests on the fake and Postgres) ---


def test_lookups_return_the_seed_data(store):
    assert store.get_client("c-01").family_name == "Musterfrau"
    assert store.find_user_by_name("ana").id == "n-01"
    assert store.find_user_by_name("nobody") is None
    assert store.get_user("r-01").role.value == "reviewer"
    assert [v.id for v in store.list_visits("n-01")] == ["v-01", "v-02"]
    assert [v.id for v in store.list_visits_for_client("c-01")] == ["v-01", "v-03"]
    assert [t.id for t in store.list_open_tasks("c-01")] == ["t-01"]
    assert store.get_task("t-02").client_id == "c-02"


@pytest.mark.parametrize(
    "lookup", ["get_user", "get_client", "get_visit", "get_task", "get_entry", "get_handover"]
)
def test_unknown_ids_raise_not_found(store, lookup):
    with pytest.raises(NotFound):
        getattr(store, lookup)("x-unknown")


def test_a_draft_is_saved_changed_and_read_back(store):
    draft = a_draft()
    store.save_entry(draft)
    assert store.get_entry("e-1") == draft
    edited = replace(draft, sentences=(*draft.sentences, Sentence("Offene Punkte", "Arzt.", ())))
    store.save_entry(edited)
    assert store.get_entry("e-1") == edited


def test_rule_1_approval_needs_approver_and_time(store):
    with pytest.raises(ApprovalRequired):
        store.save_entry(replace(a_draft(), status=EntryStatus.APPROVED))
    with pytest.raises(ApprovalRequired):
        store.save_entry(replace(a_draft(), status=EntryStatus.APPROVED, approved_by="n-01"))
    with pytest.raises(ApprovalRequired):
        store.save_entry(replace(a_draft(), status=EntryStatus.APPROVED, approved_at=NOW))
    with pytest.raises(NotFound):
        store.get_entry("e-1")


def test_rule_2_an_approved_or_discarded_entry_cannot_change(store):
    store.save_entry(a_draft("e-1"))
    store.save_entry(approved(a_draft("e-1")))
    store.save_entry(replace(a_draft("e-2"), status=EntryStatus.DISCARDED))
    for entry_id in ("e-1", "e-2"):
        with pytest.raises(InvalidState):
            store.save_entry(replace(a_draft(entry_id), transcript="geändert"))
        with pytest.raises(InvalidState):
            store.save_entry(approved(a_draft(entry_id)))
    assert store.get_entry("e-1").transcript == "Obosită."


def test_rule_4_only_the_author_can_approve(store):
    store.save_entry(a_draft())
    with pytest.raises(InvalidState):
        store.save_entry(replace(approved(a_draft()), approved_by="n-02"))
    assert store.get_entry("e-1").status is EntryStatus.DRAFT


def test_rule_3_a_draft_or_discarded_entry_cannot_carry_an_approver(store):
    with pytest.raises(InvalidState):
        store.save_entry(replace(a_draft(), approved_by="n-01", approved_at=NOW))
    with pytest.raises(InvalidState):
        store.save_entry(replace(a_draft(), approved_by="n-01"))
    with pytest.raises(InvalidState):
        store.save_entry(
            replace(a_draft(), status=EntryStatus.DISCARDED, approved_by="n-01", approved_at=NOW)
        )


def test_entries_are_listed_newest_first_by_approval_or_creation_time(store):
    store.save_entry(approved(a_draft("e-old", created_at=NOW), NOW))
    store.save_entry(approved(a_draft("e-new", created_at=NOW), NOW + timedelta(hours=2)))
    store.save_entry(a_draft("e-draft", created_at=NOW + timedelta(hours=1)))
    assert [e.id for e in store.list_entries("c-01")] == ["e-new", "e-draft", "e-old"]
    assert [e.id for e in store.list_entries("c-01", EntryStatus.APPROVED)] == ["e-new", "e-old"]
    assert [e.id for e in store.list_entries("c-01", EntryStatus.DRAFT)] == ["e-draft"]
    assert store.list_entries("c-02") == []
    assert len(store.list_entries_for_visit("v-01")) == 3
    assert store.list_entries_for_visit("v-02") == []


def test_handovers_are_saved_replaced_and_found_by_client(store):
    store.save_entry(a_draft("e-1"))
    store.save_entry(approved(a_draft("e-1")))
    first = Handover("h-1", "c-01", NOW, ("e-1",), ("a",), ("b",), ("c",))
    later = Handover("h-2", "c-01", NOW + timedelta(days=1), (), (), (), ())
    assert store.latest_handover("c-01") is None
    store.save_handover(first)
    store.save_handover(later)
    assert store.latest_handover("c-01") == later
    acknowledged = replace(first, acknowledged_by="n-02", acknowledged_at=NOW)
    store.save_handover(acknowledged)
    assert store.get_handover("h-1") == acknowledged
    assert store.latest_handover("c-02") is None


# --- what only the database can promise ---------------------------------------


def test_the_database_itself_refuses_an_approved_entry_without_an_approver(pg):
    import psycopg

    composition, provenance = fhir.entry_to_fhir(a_draft())
    composition["status"] = "final"  # a direct write, around the store
    with psycopg.connect(TEST_DSN) as conn:
        conn.execute(
            "insert into entry_provenance (entry_id, resource) values (%s, %s)",
            ("e-1", psycopg.types.json.Jsonb(provenance)),
        )
        with pytest.raises(psycopg.errors.CheckViolation) as raised:
            conn.execute(
                "insert into entry (id, patient_id, encounter_id, author_id, status, created_at,"
                " resource) values ('e-1', 'c-01', 'v-01', 'n-01', 'final', now(), %s)",
                (psycopg.types.json.Jsonb(composition),),
            )
        assert raised.value.diag.constraint_name == "entry_approval_complete"


def test_the_database_itself_refuses_an_approver_who_is_not_the_author(pg):
    import psycopg

    composition, provenance = fhir.entry_to_fhir(approved(a_draft(), NOW))
    composition["attester"][0]["party"] = {"reference": "Practitioner/n-02"}  # JSON and column agree
    with psycopg.connect(TEST_DSN) as conn:
        conn.execute(
            "insert into entry_provenance (entry_id, resource) values (%s, %s)",
            ("e-1", psycopg.types.json.Jsonb(provenance)),
        )
        with pytest.raises(psycopg.errors.CheckViolation) as raised:
            conn.execute(
                "insert into entry (id, patient_id, encounter_id, author_id, status, created_at,"
                " approved_by, approved_at, resource) values ('e-1', 'c-01', 'v-01', 'n-01',"
                " 'final', now(), 'n-02', %s, %s)",
                (NOW, psycopg.types.json.Jsonb(composition)),
            )
        assert raised.value.diag.constraint_name == "entry_approver_is_author"


def test_the_database_refuses_to_approve_an_existing_draft_by_raw_update(pg):
    import psycopg

    pg.save_entry(a_draft())
    with psycopg.connect(TEST_DSN) as conn:
        with pytest.raises(psycopg.errors.CheckViolation) as raised:
            conn.execute("update entry set status = 'final' where id = 'e-1'")
        assert raised.value.diag.constraint_name == "entry_approval_complete"
    assert pg.get_entry("e-1").status is EntryStatus.DRAFT


def test_reset_is_refused_on_a_database_that_is_not_a_test_database():
    with pytest.raises(ValueError, match="test database"):
        postgres_fhir_r4.build({"dsn": "postgresql://localhost:5432/homecare", "reset": True})
    with pytest.raises(ValueError, match="test database"):
        postgres_fhir_r4.build({"database": "homecare", "reset": True})


def test_the_database_option_names_another_database_on_the_server(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost:5432/homecare")
    from app.adapters.records.connection import resolve_dsn

    assert resolve_dsn({"database": "homecare_test"}).endswith("/homecare_test")


def test_the_database_itself_freezes_an_approved_entry_and_forbids_deleting(pg):
    import psycopg

    pg.save_entry(a_draft())
    pg.save_entry(approved(a_draft()))
    with psycopg.connect(TEST_DSN) as conn:
        with pytest.raises(psycopg.Error) as raised:
            conn.execute("update entry set resource = resource || '{}'::jsonb where id = 'e-1'")
        assert raised.value.sqlstate == "HC001"
    with psycopg.connect(TEST_DSN) as conn:
        with pytest.raises(psycopg.Error) as raised:
            conn.execute("delete from entry where id = 'e-1'")
        assert raised.value.sqlstate == "HC002"
    with psycopg.connect(TEST_DSN) as conn:
        with pytest.raises(psycopg.Error) as raised:
            conn.execute("update entry_provenance set resource = resource where entry_id = 'e-1'")
        assert raised.value.sqlstate == "HC001"
    assert pg.get_entry("e-1").status is EntryStatus.APPROVED


def test_the_database_refuses_columns_that_disagree_with_the_fhir_json(pg):
    import psycopg

    composition, provenance = fhir.entry_to_fhir(a_draft())
    with psycopg.connect(TEST_DSN) as conn:
        conn.execute(
            "insert into entry_provenance (entry_id, resource) values (%s, %s)",
            ("e-1", psycopg.types.json.Jsonb(provenance)),
        )
        with pytest.raises(psycopg.errors.CheckViolation) as raised:
            conn.execute(
                "insert into entry (id, patient_id, encounter_id, author_id, status, created_at,"
                " approved_by, approved_at, resource) values ('e-1', 'c-01', 'v-01', 'n-01',"
                " 'final', now(), 'n-01', now(), %s)",  # JSON still says preliminary
                (psycopg.types.json.Jsonb(composition),),
            )
        assert raised.value.diag.constraint_name == "entry_resource_matches_columns"


def test_a_failed_save_leaves_nothing_behind(pg):
    with pytest.raises(NotFound):
        pg.save_entry(a_draft(visit_id="v-unknown"))
    with pytest.raises(ApprovalRequired):
        pg.save_entry(replace(a_draft("e-3"), status=EntryStatus.APPROVED))
    import psycopg

    with psycopg.connect(TEST_DSN) as conn:
        assert conn.execute("select count(*) from entry_provenance").fetchone()[0] == 0


def test_data_survives_a_new_store_and_is_not_loaded_twice():
    first = postgres_fhir_r4.build({"seed": "data/scenario", "dsn": TEST_DSN, "reset": True})
    first.save_entry(a_draft())
    second = postgres_fhir_r4.build({"seed": "data/scenario", "dsn": TEST_DSN})
    assert second.get_entry("e-1") == a_draft()
    assert len(second.list_visits("n-01")) == 2


# --- M2: the synthetic clients load as valid FHIR R4 and read back unchanged ----


def test_synthetic_clients_load_as_valid_fhir_and_read_back_unchanged():
    import psycopg

    seed = load_seed(REPO_DIR / "data" / "synthetic")
    store = postgres_fhir_r4.build({"seed": "data/synthetic", "dsn": TEST_DSN, "reset": True})

    assert [store.get_client(c.id) for c in seed.clients] == list(seed.clients)
    assert [store.get_user(u.id) for u in seed.users] == list(seed.users)
    assert [store.get_task(t.id) for t in seed.tasks] == list(seed.tasks)
    for visit in seed.visits:
        assert store.get_visit(visit.id) == visit
    for entry in seed.entries:
        assert store.get_entry(entry.id) == entry
    for client in seed.clients:
        expected = sorted(
            (e for e in seed.entries if e.client_id == client.id),
            key=lambda e: e.approved_at,
            reverse=True,
        )
        assert store.list_entries(client.id) == expected
        assert store.list_visits_for_client(client.id) == sorted(
            (v for v in seed.visits if v.client_id == client.id), key=lambda v: v.started_at
        )

    checked = 0
    with psycopg.connect(TEST_DSN) as conn:
        for table in (
            "patient", "practitioner", "practitioner_role", "encounter", "task",
            "entry", "entry_provenance",
        ):
            for (resource,) in conn.execute(f"select resource from {table}"):  # noqa: S608
                fhir.validate(resource)
                checked += 1
    assert checked == (
        len(seed.clients)
        + 2 * len(seed.users)  # a Practitioner and a PractitionerRole each
        + len(seed.visits)
        + len(seed.tasks)
        + 2 * len(seed.entries)  # a Composition and a Provenance each
    )


# --- handover rules in the database (Wave 3) ----------------------------------


def a_handover(handover_id="h-1", entry_ids=("e-1",), **changes) -> Handover:
    return replace(
        Handover(handover_id, "c-01", NOW, entry_ids, ("neu",), ("offen",), ("achten",)),
        **changes,
    )


def test_a_handover_cannot_list_a_draft_or_discarded_entry(pg):
    pg.save_entry(a_draft("e-draft"))
    pg.save_entry(replace(a_draft("e-discarded"), status=EntryStatus.DISCARDED))
    for entry_id in ("e-draft", "e-discarded"):
        with pytest.raises(InvalidState):
            pg.save_handover(a_handover(entry_ids=(entry_id,)))
    with pytest.raises(InvalidState):  # an entry that does not exist is not an approved one
        pg.save_handover(a_handover(entry_ids=("e-unknown",)))
    assert pg.latest_handover("c-01") is None


def test_a_handover_cannot_list_another_clients_entry(pg):
    pg.save_entry(a_draft("e-other", client_id="c-02", visit_id="v-02"))
    pg.save_entry(approved(a_draft("e-other", client_id="c-02", visit_id="v-02")))
    with pytest.raises(InvalidState):
        pg.save_handover(a_handover(entry_ids=("e-other",)))


def test_raw_sql_cannot_put_an_unapproved_entry_into_a_handover(pg):
    import psycopg
    from psycopg.types.json import Jsonb

    pg.save_entry(a_draft("e-draft"))
    resource = fhir.handover_to_fhir(a_handover(entry_ids=("e-draft",)))
    with psycopg.connect(TEST_DSN) as conn:
        conn.execute(
            "insert into handover (id, patient_id, created_at, resource)"
            " values ('h-1', 'c-01', %s, %s)",
            (NOW, Jsonb(resource)),
        )
        with pytest.raises(psycopg.Error) as raised:
            conn.execute(
                "insert into handover_entry (handover_id, position, entry_id)"
                " values ('h-1', 0, 'e-draft')"
            )
        assert raised.value.sqlstate == "HC005"


def test_raw_sql_cannot_hide_an_entry_in_the_json_without_a_link(pg):
    import psycopg
    from psycopg.types.json import Jsonb

    pg.save_entry(a_draft("e-draft"))
    resource = fhir.handover_to_fhir(a_handover(entry_ids=("e-draft",)))
    with psycopg.connect(TEST_DSN) as conn:
        conn.execute(
            "insert into handover (id, patient_id, created_at, resource)"
            " values ('h-1', 'c-01', %s, %s)",
            (NOW, Jsonb(resource)),
        )
        with pytest.raises(psycopg.Error) as raised:
            conn.commit()  # the deferred check runs here
        assert raised.value.sqlstate == "HC006"


def test_an_acknowledged_handover_cannot_change_in_raw_sql(pg):
    import psycopg

    pg.save_entry(a_draft("e-1"))
    pg.save_entry(approved(a_draft("e-1")))
    pg.save_handover(a_handover())
    pg.save_handover(a_handover(acknowledged_by="n-02", acknowledged_at=NOW))
    for statement in (
        "update handover set created_at = now() where id = 'h-1'",
        "update handover set acknowledged_by = null, acknowledged_at = null where id = 'h-1'",
        "update handover set resource = resource || '{\"title\": \"x\"}'::jsonb where id = 'h-1'",
        "delete from handover where id = 'h-1'",
        "update handover_entry set position = 5 where handover_id = 'h-1'",
        "delete from handover_entry where handover_id = 'h-1'",
    ):
        with psycopg.connect(TEST_DSN) as conn:
            with pytest.raises(psycopg.Error) as raised:
                conn.execute(statement)
            assert raised.value.sqlstate == "HC004", statement
    assert pg.get_handover("h-1").acknowledged_by == "n-02"


def test_acknowledging_is_the_only_update_and_it_happens_once(pg):
    pg.save_entry(a_draft("e-1"))
    pg.save_entry(approved(a_draft("e-1")))
    pg.save_handover(a_handover())
    with pytest.raises(InvalidState):  # changing the text is not an acknowledgement
        pg.save_handover(a_handover(changes=("anders",), acknowledged_by="n-02", acknowledged_at=NOW))
    with pytest.raises(InvalidState):  # nor is changing the entries
        pg.save_handover(a_handover(entry_ids=(), acknowledged_by="n-02", acknowledged_at=NOW))
    with pytest.raises(InvalidState):  # nor an update that acknowledges nothing
        pg.save_handover(a_handover(changes=("anders",)))
    acknowledged = a_handover(acknowledged_by="n-02", acknowledged_at=NOW)
    pg.save_handover(acknowledged)
    assert pg.get_handover("h-1") == acknowledged
    with pytest.raises(InvalidState):
        pg.save_handover(replace(acknowledged, acknowledged_by="n-01"))
    with pytest.raises(InvalidState):
        pg.save_handover(a_handover(acknowledged_by="n-01", acknowledged_at=NOW))


# --- reset on a database of another version -----------------------------------


def test_reset_works_on_a_database_with_an_older_shape():
    """An old table that points at ours used to make `truncate` fail."""
    import psycopg

    postgres_fhir_r4.build({"seed": "data/scenario", "dsn": TEST_DSN, "reset": True})
    with psycopg.connect(TEST_DSN) as conn:
        # What an older or newer version left behind: a table that references ours,
        # a missing table of ours, and a column and trigger of ours gone.
        conn.execute("create table handover_note (id text primary key, entry_id text references entry (id))")
        conn.execute("insert into handover_note select 'x', id from entry limit 1")
        conn.execute("drop table handover_entry")
        conn.execute("drop trigger entry_frozen on entry")
        conn.execute("alter table encounter add column legacy text")
    with pytest.raises(psycopg.errors.FeatureNotSupported):
        with psycopg.connect(TEST_DSN) as conn:
            conn.execute("truncate entry")  # the failure the old reset had

    store = postgres_fhir_r4.build({"seed": "data/scenario", "dsn": TEST_DSN, "reset": True})

    assert store.get_client("c-01")
    with psycopg.connect(TEST_DSN) as conn:
        # our tables and rules are back as this version defines them
        assert conn.execute("select to_regclass('handover_entry')").fetchone()[0]
        assert conn.execute(
            "select count(*) from information_schema.columns where table_name = 'encounter' and column_name = 'legacy'"
            " and table_schema = current_schema()"
        ).fetchone()[0] == 0
        assert conn.execute(
            "select count(*) from pg_trigger where tgname = 'entry_frozen' and tgrelid = 'entry'::regclass"
        ).fetchone()[0] == 1


def test_the_audit_log_resets_from_an_older_shape_too():
    import psycopg

    from app.adapters.audit import postgres as audit_postgres

    audit_postgres.build({"dsn": TEST_DSN, "reset": True})
    with psycopg.connect(TEST_DSN) as conn:
        conn.execute("alter table audit_event add column legacy text")
    log = audit_postgres.build({"dsn": TEST_DSN, "reset": True})
    assert log.list() == []
    with psycopg.connect(TEST_DSN) as conn:
        assert conn.execute(
            "select count(*) from information_schema.columns where table_name = 'audit_event'"
            " and column_name = 'legacy' and table_schema = current_schema()"
        ).fetchone()[0] == 0


# --- the client's gender (D5) -----------------------------------------------------


def test_the_clients_gender_is_stored_read_back_and_valid_fhir():
    import psycopg

    from app.domain.models import Gender

    store = postgres_fhir_r4.build({"seed": "data/synthetic", "dsn": TEST_DSN, "reset": True})
    assert store.get_client("c-01").gender is Gender.FEMALE
    assert store.get_client("c-02").gender is Gender.MALE
    with psycopg.connect(TEST_DSN) as conn:
        rows = conn.execute("select id, resource from patient order by id").fetchall()
    assert {r[1]["gender"] for r in rows} == {"female", "male"}
    for _, resource in rows:
        fhir.validate(resource)


def test_a_client_stored_before_gender_existed_reads_back_as_unknown():
    import psycopg

    from app.domain.models import Gender

    store = postgres_fhir_r4.build({"seed": "data/scenario", "dsn": TEST_DSN, "reset": True})
    with psycopg.connect(TEST_DSN) as conn:
        conn.execute("update patient set resource = resource - 'gender' where id = 'c-01'")
    old = store.get_client("c-01")
    assert old.gender is Gender.UNKNOWN
    assert old.given_name  # the rest is unharmed
