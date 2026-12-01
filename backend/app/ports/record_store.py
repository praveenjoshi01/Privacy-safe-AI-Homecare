from __future__ import annotations

from typing import Protocol

from app.domain.models import CareTask, Client, Entry, EntryStatus, Handover, User, Visit


class RecordStore(Protocol):
    """Saves and loads the care record.

    Rules every adapter must enforce itself, not leave to the caller:

    1. `save_entry` with status APPROVED and no `approved_by` / `approved_at`
       raises `ApprovalRequired`.
    2. `save_entry` for an entry that is already APPROVED or DISCARDED raises
       `InvalidState`. Corrections are new entries.
    3. `save_entry` with a non-approved status but an approver set raises
       `InvalidState`.

    Lookups by id raise `NotFound` when nothing matches.
    """

    name: str

    # people and clients
    def get_user(self, user_id: str) -> User: ...
    def find_user_by_name(self, name: str) -> User | None: ...
    def get_client(self, client_id: str) -> Client: ...

    # visits and tasks
    def get_visit(self, visit_id: str) -> Visit: ...
    def list_visits(self, nurse_id: str) -> list[Visit]: ...
    def list_open_tasks(self, client_id: str) -> list[CareTask]: ...

    # entries: newest first
    def get_entry(self, entry_id: str) -> Entry: ...
    def list_entries(self, client_id: str, status: EntryStatus | None = None) -> list[Entry]: ...
    def save_entry(self, entry: Entry) -> None: ...

    # handovers
    def get_handover(self, handover_id: str) -> Handover: ...
    def latest_handover(self, client_id: str) -> Handover | None: ...
    def save_handover(self, handover: Handover) -> None: ...
