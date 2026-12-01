from __future__ import annotations

from typing import Protocol

from app.domain.models import AuditRecord


class AuditLog(Protocol):
    name: str

    def record(self, record: AuditRecord) -> None:
        """Append one record. Records are never changed or removed."""
        ...

    def list(self) -> list[AuditRecord]:
        """All records, oldest first."""
        ...
