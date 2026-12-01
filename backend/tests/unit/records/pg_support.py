"""Where this lane's Postgres tests run: a schema of their own.

The database is the shared test database `homecare_test` (the reset guard
needs "test" in its name), but the tables live in the schema `records_unit`,
so another session's `make test` in `public` or in the Tester's schema
`acceptance` cannot reset our tables, or we theirs. The schema is dropped and
made again once per process. RECORDS_TEST_DATABASE_URL points at another
database; the schema is the same.
"""

from __future__ import annotations

import os

SCHEMA = "records_unit"
_BASE = os.environ.get("RECORDS_TEST_DATABASE_URL", "postgresql://localhost:5432/homecare_test")
_SEP = "&" if "?" in _BASE else "?"
DSN = f"{_BASE}{_SEP}options=-csearch_path%3D{SCHEMA}"
_ready = False


def reachable() -> str | None:
    """None when the test database answers, else the reason to skip."""
    try:
        import psycopg

        psycopg.connect(_BASE, connect_timeout=2).close()
    except Exception as exc:  # noqa: BLE001
        return f"Postgres not reachable at the test database: {type(exc).__name__}"
    return None


def prepare() -> str:
    """Drop and recreate our schema (once per process); return the DSN."""
    global _ready
    if not _ready:
        import psycopg

        with psycopg.connect(_BASE) as conn:
            conn.execute(f"drop schema if exists {SCHEMA} cascade")
            conn.execute(f"create schema {SCHEMA}")
        _ready = True
    return DSN
