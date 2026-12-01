"""Audit log in a Postgres table, append only (decision G8).

The database refuses to change or delete a row; see schema.sql. Each record
is kept as a FHIR AuditEvent.

Options (config.yaml): `dsn`, `dsn_env`, `database` as for the record store
(app/adapters/records/connection.py), and `reset: true` to empty the log,
which is only allowed on a database whose name contains "test".
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.adapters.records import fhir_r4 as fhir
from app.adapters.records.connection import check_may_reset, resolve_dsn
from app.domain.models import AuditRecord

log = logging.getLogger("app.adapters.audit")
SCHEMA = Path(__file__).with_name("schema.sql")


class PostgresAuditLog:
    name = "postgres"

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn
        import psycopg

        with psycopg.connect(dsn) as conn:
            conn.execute(SCHEMA.read_text(encoding="utf-8"))

    def reset(self) -> None:
        """Start the log again, whatever shape the table has. Only for tests.

        Dropping the table is the one way past the append-only triggers; the
        table is then made again from schema.sql.
        """
        import psycopg

        with psycopg.connect(self._dsn) as conn:
            conn.execute("drop table if exists audit_event cascade")
            conn.execute(SCHEMA.read_text(encoding="utf-8"))

    def record(self, record: AuditRecord) -> None:
        import psycopg
        from psycopg.types.json import Jsonb

        resource = fhir.audit_to_fhir(record)
        with psycopg.connect(self._dsn) as conn:
            conn.execute(
                "insert into audit_event (recorded, who, action, what, resource)"
                " values (%s, %s, %s, %s, %s)",
                (record.when, record.who, record.action, record.what, Jsonb(resource)),
            )
        log.info("audit %s %s", record.action, record.what)

    def list(self) -> list[AuditRecord]:
        import psycopg

        with psycopg.connect(self._dsn) as conn:
            rows = conn.execute("select resource from audit_event order by seq").fetchall()
        return [fhir.audit_from_fhir(r[0]) for r in rows]


def build(options: dict[str, Any]) -> PostgresAuditLog:
    dsn = resolve_dsn(options)
    if options.get("reset"):
        check_may_reset(dsn)
    log_ = PostgresAuditLog(dsn)
    if options.get("reset"):
        log_.reset()
    return log_
