"""Record store: FHIR R4 JSON in Postgres.

The store speaks domain types. `fhir_r4.py` turns them into FHIR resources
and back; this module keeps the resources in Postgres. The approval rule is
enforced by the database (see `schema_r4.sql`), and this module only turns the
database's refusals into the domain errors the port promises.

Options (config.yaml):
    dsn_env   name of the environment variable holding the connection string
              (default DATABASE_URL; without it, a local database `homecare`)
    dsn       a connection string, instead of `dsn_env`
    database  another database on the same server (replaces the name in the string)
    seed      folder with record.json (see app.domain.seed); default: scenario set
    reset     true: empty the store first, then load the seed. Only allowed on a
              database whose name contains "test". Without it the seed is loaded
              only when the store is empty.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any

from app.adapters.common import seed_from_options
from app.adapters.records import fhir_r4 as fhir
from app.adapters.records.connection import check_may_reset, resolve_dsn
from app.domain.errors import ApprovalRequired, InvalidState, NotFound
from app.domain.models import (
    CareTask,
    Client,
    Entry,
    EntryStatus,
    Handover,
    User,
    Visit,
)
from app.domain.seed import SeedData

if TYPE_CHECKING:
    import psycopg

log = logging.getLogger("app.adapters.records")

SCHEMA = Path(__file__).with_name("schema_r4.sql")
TABLES = (
    "handover_entry, handover, entry_provenance, entry, task, encounter, practitioner_role, practitioner, patient"
)


class PostgresFhirR4Store:
    name = "postgres_fhir_r4"

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn
        self._create_schema()

    # --- connection -------------------------------------------------------

    @contextmanager
    def _tx(self) -> Iterator[psycopg.Connection]:
        """One transaction: commit on success, roll back on any error."""
        import psycopg

        with psycopg.connect(self._dsn) as conn:
            try:
                yield conn
            except psycopg.Error as exc:
                conn.rollback()
                error = _domain_error(exc)
                if error is exc:
                    raise
                raise error from exc

    def _create_schema(self) -> None:
        with self._tx() as conn:
            conn.execute(SCHEMA.read_text(encoding="utf-8"))

    def reset(self) -> None:
        """Start from nothing, whatever version of our tables is there.

        Truncating fails when an older or newer schema has tables that point at
        ours, so drop our tables (with whatever depends on them) and make them
        again from schema_r4.sql.
        """
        with self._tx() as conn:
            conn.execute(f"drop table if exists {TABLES} cascade")
            conn.execute(SCHEMA.read_text(encoding="utf-8"))
        log.info("record store emptied")

    def is_empty(self) -> bool:
        with self._tx() as conn:
            return conn.execute("select not exists (select 1 from patient)").fetchone()[0]

    # --- loading a data set (not part of the port) -------------------------

    def load(self, seed: SeedData) -> None:
        """Write a data set. Entries must be approved ones (see seed format)."""
        with self._tx() as conn:
            for client in seed.clients:
                self._put(conn, "patient", fhir.client_to_fhir(client))
            for user in seed.users:
                practitioner, role = fhir.user_to_fhir(user)
                conn.execute(
                    "insert into practitioner (id, login_name, resource) values (%s, %s, %s)",
                    (user.id, user.name, _json(practitioner)),
                )
                conn.execute(
                    "insert into practitioner_role (practitioner_id, resource) values (%s, %s)",
                    (user.id, _json(role)),
                )
            for visit in seed.visits:
                conn.execute(
                    "insert into encounter (id, patient_id, practitioner_id, started_at, resource)"
                    " values (%s, %s, %s, %s, %s)",
                    (
                        visit.id,
                        visit.client_id,
                        visit.nurse_id,
                        visit.started_at,
                        _json(fhir.visit_to_fhir(visit)),
                    ),
                )
            for task in seed.tasks:
                conn.execute(
                    "insert into task (id, patient_id, status, resource) values (%s, %s, %s, %s)",
                    (
                        task.id,
                        task.client_id,
                        fhir.task_to_fhir(task)["status"],
                        _json(fhir.task_to_fhir(task)),
                    ),
                )
            for entry in seed.entries:
                self._write_entry(conn, entry)
        log.info(
            "loaded seed: %d clients, %d users, %d visits, %d entries",
            len(seed.clients),
            len(seed.users),
            len(seed.visits),
            len(seed.entries),
        )

    @staticmethod
    def _put(conn: psycopg.Connection, table: str, resource: dict[str, Any]) -> None:
        conn.execute(
            f"insert into {table} (id, resource) values (%s, %s)",  # noqa: S608 fixed names
            (resource["id"], _json(resource)),
        )

    # --- people and clients ------------------------------------------------

    def get_user(self, user_id: str) -> User:
        return self._user("p.id = %s", user_id, f"user '{user_id}'")

    def find_user_by_name(self, name: str) -> User | None:
        try:
            return self._user("p.login_name = %s", name, f"user '{name}'")
        except NotFound:
            return None

    def _user(self, where: str, value: str, label: str) -> User:
        with self._tx() as conn:
            row = conn.execute(
                "select p.resource, r.resource from practitioner p"  # noqa: S608
                " join practitioner_role r on r.practitioner_id = p.id"
                f" where {where}",
                (value,),
            ).fetchone()
        if row is None:
            raise NotFound(f"{label} not found")
        return fhir.user_from_fhir(row[0], row[1])

    def get_client(self, client_id: str) -> Client:
        return fhir.client_from_fhir(self._one("patient", client_id, "client"))

    # --- visits and tasks --------------------------------------------------

    def get_visit(self, visit_id: str) -> Visit:
        return fhir.visit_from_fhir(self._one("encounter", visit_id, "visit"))

    def list_visits(self, nurse_id: str) -> list[Visit]:
        return self._visits("practitioner_id", nurse_id)

    def list_visits_for_client(self, client_id: str) -> list[Visit]:
        return self._visits("patient_id", client_id)

    def _visits(self, column: str, value: str) -> list[Visit]:
        with self._tx() as conn:
            rows = conn.execute(
                f"select resource from encounter where {column} = %s"  # noqa: S608
                " order by started_at, id",
                (value,),
            ).fetchall()
        return [fhir.visit_from_fhir(r[0]) for r in rows]

    def get_task(self, task_id: str) -> CareTask:
        return fhir.task_from_fhir(self._one("task", task_id, "task"))

    def list_open_tasks(self, client_id: str) -> list[CareTask]:
        with self._tx() as conn:
            rows = conn.execute(
                "select resource from task where patient_id = %s and status = %s order by id",
                (client_id, fhir.TASK_OPEN),
            ).fetchall()
        return [fhir.task_from_fhir(r[0]) for r in rows]

    # --- entries -----------------------------------------------------------

    def get_entry(self, entry_id: str) -> Entry:
        with self._tx() as conn:
            row = conn.execute(
                "select e.resource, p.resource from entry e"
                " join entry_provenance p on p.entry_id = e.id where e.id = %s",
                (entry_id,),
            ).fetchone()
        if row is None:
            raise NotFound(f"entry '{entry_id}' not found")
        return fhir.entry_from_fhir(row[0], row[1])

    def list_entries(self, client_id: str, status: EntryStatus | None = None) -> list[Entry]:
        return self._entries("e.patient_id = %s", client_id, status)

    def list_entries_for_visit(self, visit_id: str) -> list[Entry]:
        return self._entries("e.encounter_id = %s", visit_id, None)

    def _entries(self, where: str, value: str, status: EntryStatus | None) -> list[Entry]:
        sql = (
            "select e.resource, p.resource from entry e"  # noqa: S608
            " join entry_provenance p on p.entry_id = e.id"
            f" where {where}"
        )
        params: list[Any] = [value]
        if status is not None:
            sql += " and e.status = %s"
            params.append(fhir.ENTRY_TO_FHIR_STATUS[status])
        sql += " order by coalesce(e.approved_at, e.created_at) desc, e.id"
        with self._tx() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [fhir.entry_from_fhir(r[0], r[1]) for r in rows]

    def save_entry(self, entry: Entry) -> None:
        with self._tx() as conn:
            self._write_entry(conn, entry)
        log.info("saved entry %s as %s", entry.id, entry.status.value)

    def _write_entry(self, conn: psycopg.Connection, entry: Entry) -> None:
        # Nothing is checked here. The database refuses a bad entry on its own
        # (constraints and triggers in schema_r4.sql); `_domain_error` names why.
        composition, provenance = fhir.entry_to_fhir(entry)
        exists = conn.execute(
            "select 1 from entry where id = %s for update", (entry.id,)
        ).fetchone()
        # The provenance goes first: its trigger refuses a change to a frozen
        # entry, and a new entry does not exist yet.
        conn.execute(
            "insert into entry_provenance (entry_id, resource) values (%s, %s)"
            " on conflict (entry_id) do update set resource = excluded.resource",
            (entry.id, _json(provenance)),
        )
        params = (
            entry.client_id,
            entry.visit_id,
            entry.author_id,
            composition["status"],
            entry.created_at,
            entry.approved_by,
            entry.approved_at,
            _json(composition),
        )
        if exists:
            conn.execute(
                "update entry set patient_id = %s, encounter_id = %s, author_id = %s,"
                " status = %s, created_at = %s, approved_by = %s, approved_at = %s,"
                " resource = %s where id = %s",
                (*params, entry.id),
            )
        else:
            conn.execute(
                "insert into entry (patient_id, encounter_id, author_id, status, created_at,"
                " approved_by, approved_at, resource, id) values (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (*params, entry.id),
            )

    # --- handovers ---------------------------------------------------------

    def get_handover(self, handover_id: str) -> Handover:
        return fhir.handover_from_fhir(self._one("handover", handover_id, "handover"))

    def latest_handover(self, client_id: str) -> Handover | None:
        with self._tx() as conn:
            row = conn.execute(
                "select resource from handover where patient_id = %s"
                " order by created_at desc, id limit 1",
                (client_id,),
            ).fetchone()
        return fhir.handover_from_fhir(row[0]) if row else None

    def save_handover(self, handover: Handover) -> None:
        # A handover is written once, with the entries it is built from; after
        # that the only change the database accepts is its acknowledgement.
        resource = fhir.handover_to_fhir(handover)
        with self._tx() as conn:
            exists = conn.execute(
                "select 1 from handover where id = %s for update", (handover.id,)
            ).fetchone()
            columns = (
                handover.client_id,
                handover.created_at,
                handover.acknowledged_by,
                handover.acknowledged_at,
                _json(resource),
            )
            if exists:
                conn.execute(
                    "update handover set patient_id = %s, created_at = %s, acknowledged_by = %s,"
                    " acknowledged_at = %s, resource = %s where id = %s",
                    (*columns, handover.id),
                )
                return
            conn.execute(
                "insert into handover (patient_id, created_at, acknowledged_by, acknowledged_at,"
                " resource, id) values (%s, %s, %s, %s, %s, %s)",
                (*columns, handover.id),
            )
            for position, entry_id in enumerate(handover.entry_ids):
                conn.execute(
                    "insert into handover_entry (handover_id, position, entry_id)"
                    " values (%s, %s, %s)",
                    (handover.id, position, entry_id),
                )

    # --- helpers -----------------------------------------------------------

    def _one(self, table: str, row_id: str, kind: str) -> dict[str, Any]:
        with self._tx() as conn:
            row = conn.execute(
                f"select resource from {table} where id = %s",  # noqa: S608 fixed names
                (row_id,),
            ).fetchone()
        if row is None:
            raise NotFound(f"{kind} '{row_id}' not found")
        return row[0]


def _json(resource: dict[str, Any]) -> Any:
    from psycopg.types.json import Jsonb

    return Jsonb(resource)


def _domain_error(exc: Exception) -> Exception:
    """Turn a refusal by the database into the error the port promises."""
    import psycopg

    if isinstance(exc, psycopg.errors.CheckViolation):
        constraint = exc.diag.constraint_name
        if constraint == "entry_approval_complete":
            return ApprovalRequired("an approved entry needs an approver and a time")
        if constraint == "entry_approver_only_when_final":
            return InvalidState("only an approved entry may carry an approver")
        if constraint == "entry_approver_is_author":
            return InvalidState("an entry is approved by its author, nobody else")
    if isinstance(exc, psycopg.errors.ForeignKeyViolation):
        return NotFound("the entry refers to a client, visit or nurse that does not exist")
    if getattr(exc, "sqlstate", None) in ("HC001", "HC002", "HC004", "HC005", "HC006"):
        return InvalidState(exc.diag.message_primary or "the entry can no longer be changed")
    return exc


def build(options: dict[str, Any]) -> PostgresFhirR4Store:
    dsn = resolve_dsn(options)
    reset = bool(options.get("reset"))
    if reset and not options.get("force_reset"):
        check_may_reset(dsn)
    store = PostgresFhirR4Store(dsn)
    if reset:
        store.reset()
    if reset or store.is_empty():
        store.load(seed_from_options(options))
    return store
