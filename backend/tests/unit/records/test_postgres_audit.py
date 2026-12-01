"""The Postgres audit log: append only, in the database."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta, timezone

import pytest

from app.adapters.audit import fake, postgres
from app.domain.models import AuditRecord

DSN = os.environ.get(
    "RECORDS_TEST_DATABASE_URL", "postgresql://localhost:5432/homecare_test_records"
)
T0 = datetime(2026, 12, 2, 9, 0, 0, 250000, tzinfo=UTC)
CET = timezone(timedelta(hours=1))


def _reachable() -> str | None:
    try:
        import psycopg

        psycopg.connect(DSN, connect_timeout=2).close()
    except Exception as exc:  # noqa: BLE001
        return f"Postgres not reachable at the test database: {type(exc).__name__}"
    return None


pytestmark = pytest.mark.skipif(_reachable() is not None, reason=_reachable() or "")


@pytest.fixture(params=["fake", "postgres"])
def log(request):
    if request.param == "fake":
        return fake.build({})
    return postgres.build({"dsn": DSN, "reset": True})


@pytest.fixture
def pg():
    return postgres.build({"dsn": DSN, "reset": True})


RECORDS = [
    AuditRecord("n-01", "read", "visits:n-01", T0),
    AuditRecord("n-01", "create", "entry:e-1", T0 + timedelta(seconds=1)),
    AuditRecord("n-01", "update", "entry:e-1", T0.astimezone(CET) + timedelta(seconds=2)),
    AuditRecord("n-01", "approve", "entry:e-1", T0 + timedelta(seconds=3)),
    AuditRecord("n-02", "discard", "entry:e-2", T0 + timedelta(seconds=4)),
    AuditRecord("n-02", "acknowledge", "handover:h-1", T0 + timedelta(seconds=5)),
]


def test_records_come_back_oldest_first_exactly_as_written(log):
    assert log.list() == []
    for record in RECORDS:
        log.record(record)
    assert log.list() == RECORDS


def test_records_are_listed_in_the_order_they_were_written_not_by_time(log):
    late, early = RECORDS[3], RECORDS[0]
    log.record(late)
    log.record(early)
    assert log.list() == [late, early]


def test_the_database_refuses_to_change_delete_or_truncate_a_record(pg):
    import psycopg

    pg.record(RECORDS[0])
    for statement in (
        "update audit_event set who = 'n-99'",
        "delete from audit_event",
        "truncate audit_event",
    ):
        with psycopg.connect(DSN) as conn:
            with pytest.raises(psycopg.Error) as raised:
                conn.execute(statement)
            assert raised.value.sqlstate == "HC003", statement
    assert pg.list() == [RECORDS[0]]


def test_the_database_refuses_a_row_whose_columns_disagree_with_its_json(pg):
    import psycopg
    from psycopg.types.json import Jsonb

    from app.adapters.records import fhir_r4 as fhir

    resource = fhir.audit_to_fhir(RECORDS[0])
    with psycopg.connect(DSN) as conn:
        with pytest.raises(psycopg.errors.CheckViolation) as raised:
            conn.execute(
                "insert into audit_event (recorded, who, action, what, resource)"
                " values (now(), 'n-99', 'read', 'visits:n-01', %s)",
                (Jsonb(resource),),
            )
        assert raised.value.diag.constraint_name == "audit_event_resource_matches_columns"


def test_stored_audit_events_are_valid_fhir(pg):
    import psycopg

    from app.adapters.records import fhir_r4 as fhir

    for record in RECORDS:
        pg.record(record)
    with psycopg.connect(DSN) as conn:
        for (resource,) in conn.execute("select resource from audit_event"):
            fhir.validate(resource)


def test_reset_is_refused_on_a_database_that_is_not_a_test_database():
    with pytest.raises(ValueError, match="test database"):
        postgres.build({"dsn": "postgresql://localhost:5432/homecare", "reset": True})


def test_the_log_survives_a_new_adapter_without_reset(pg):
    pg.record(RECORDS[1])
    assert postgres.build({"dsn": DSN}).list() == [RECORDS[1]]
