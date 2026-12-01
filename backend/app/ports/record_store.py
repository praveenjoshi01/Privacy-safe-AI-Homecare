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
    4. `save_entry` with status APPROVED and an approver who is not the
       author raises `InvalidState`.

    5. `save_handover` with an entry that is not an approved entry of the
       same client raises `InvalidState`.
    6. `save_handover` over an existing handover raises `InvalidState`,
       unless the only change is to acknowledge it, once.

    Lookups by id raise `NotFound` when nothing matches.

    Loading data is not part of the port. `build(options)` accepts `seed`
    (a folder in the format of `app.domain.seed`) and, for stores that keep
    data between runs, `reset: true`. See `app.adapters.common`.

    Passwords are not kept here. Login is the API's business.
    """

    name: str

    # people and clients
    def get_user(self, user_id: str) -> User: ...
    def find_user_by_name(self, name: str) -> User | None: ...
    def get_client(self, client_id: str) -> Client: ...

    # visits: oldest first
    def get_visit(self, visit_id: str) -> Visit: ...
    def list_visits(self, nurse_id: str) -> list[Visit]: ...
    def list_visits_for_client(self, client_id: str) -> list[Visit]: ...

    # tasks
    def get_task(self, task_id: str) -> CareTask: ...
    def list_open_tasks(self, client_id: str) -> list[CareTask]: ...

    # entries: newest first, by approval time when approved, else creation time
    def get_entry(self, entry_id: str) -> Entry: ...
    def list_entries(self, client_id: str, status: EntryStatus | None = None) -> list[Entry]: ...
    def list_entries_for_visit(self, visit_id: str) -> list[Entry]: ...
    def save_entry(self, entry: Entry) -> None: ...

    # handovers
    def get_handover(self, handover_id: str) -> Handover: ...
    def latest_handover(self, client_id: str) -> Handover | None: ...
    def save_handover(self, handover: Handover) -> None: ...
