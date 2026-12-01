"""In-memory record store. Lost on restart. For tests and the thin path."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from app.adapters.common import seed_from_options
from app.domain.errors import ApprovalRequired, InvalidState, NotFound
from app.domain.models import (
    CareTask,
    Client,
    Entry,
    EntryStatus,
    Handover,
    TaskStatus,
    User,
    Visit,
)
from app.domain.seed import SeedData


class FakeRecordStore:
    name = "fake"

    def __init__(self, seed: SeedData | None = None) -> None:
        seed = seed if seed is not None else seed_from_options({})
        self._users = {u.id: u for u in seed.users}
        self._clients = {c.id: c for c in seed.clients}
        self._visits = {v.id: v for v in seed.visits}
        self._tasks = {t.id: t for t in seed.tasks}
        self._entries: dict[str, Entry] = {e.id: e for e in seed.entries}
        self._handovers: dict[str, Handover] = {}

    def get_user(self, user_id: str) -> User:
        return _get(self._users, user_id, "user")

    def find_user_by_name(self, name: str) -> User | None:
        return next((u for u in self._users.values() if u.name == name), None)

    def get_client(self, client_id: str) -> Client:
        return _get(self._clients, client_id, "client")

    def get_visit(self, visit_id: str) -> Visit:
        return _get(self._visits, visit_id, "visit")

    def list_visits(self, nurse_id: str) -> list[Visit]:
        visits = [v for v in self._visits.values() if v.nurse_id == nurse_id]
        return sorted(visits, key=lambda v: v.started_at)

    def list_visits_for_client(self, client_id: str) -> list[Visit]:
        visits = [v for v in self._visits.values() if v.client_id == client_id]
        return sorted(visits, key=lambda v: v.started_at)

    def get_task(self, task_id: str) -> CareTask:
        return _get(self._tasks, task_id, "task")

    def list_open_tasks(self, client_id: str) -> list[CareTask]:
        return [
            t
            for t in self._tasks.values()
            if t.client_id == client_id and t.status is TaskStatus.OPEN
        ]

    def get_entry(self, entry_id: str) -> Entry:
        return _get(self._entries, entry_id, "entry")

    def list_entries(self, client_id: str, status: EntryStatus | None = None) -> list[Entry]:
        return _newest_first(
            e
            for e in self._entries.values()
            if e.client_id == client_id and (status is None or e.status is status)
        )

    def list_entries_for_visit(self, visit_id: str) -> list[Entry]:
        return _newest_first(e for e in self._entries.values() if e.visit_id == visit_id)

    def save_entry(self, entry: Entry) -> None:
        existing = self._entries.get(entry.id)
        if existing is not None and existing.status is not EntryStatus.DRAFT:
            raise InvalidState(
                f"entry {entry.id} is {existing.status.value} and can no longer be changed"
            )
        if entry.status is EntryStatus.APPROVED:
            if not entry.approved_by or entry.approved_at is None:
                raise ApprovalRequired("an approved entry needs an approver and a time")
            if entry.approved_by != entry.author_id:
                raise InvalidState("an entry is approved by its author, nobody else")
        elif entry.approved_by or entry.approved_at is not None:
            raise InvalidState("only an approved entry may carry an approver")
        self._entries[entry.id] = entry

    def get_handover(self, handover_id: str) -> Handover:
        return _get(self._handovers, handover_id, "handover")

    def latest_handover(self, client_id: str) -> Handover | None:
        handovers = [h for h in self._handovers.values() if h.client_id == client_id]
        return max(handovers, key=lambda h: h.created_at, default=None)

    def save_handover(self, handover: Handover) -> None:
        for entry_id in handover.entry_ids:
            entry = self._entries.get(entry_id)
            if (
                entry is None
                or entry.status is not EntryStatus.APPROVED
                or entry.client_id != handover.client_id
            ):
                raise InvalidState(
                    f"handover {handover.id} may only list approved entries of its client"
                )
        existing = self._handovers.get(handover.id)
        if existing is not None:
            if existing.acknowledged_by is not None:
                raise InvalidState(f"handover {handover.id} is acknowledged and frozen")
            unchanged = replace(
                handover, acknowledged_by=None, acknowledged_at=None
            ) == existing
            if not unchanged or handover.acknowledged_by is None:
                raise InvalidState(
                    f"the only change allowed to handover {handover.id} is to acknowledge it"
                )
        self._handovers[handover.id] = handover


def _newest_first(entries: Any) -> list[Entry]:
    return sorted(entries, key=lambda e: e.approved_at or e.created_at, reverse=True)


def _get(table: dict[str, Any], key: str, kind: str) -> Any:
    try:
        return table[key]
    except KeyError:
        raise NotFound(f"{kind} '{key}' not found") from None


def build(options: dict[str, Any]) -> FakeRecordStore:
    return FakeRecordStore(seed_from_options(options))
