from __future__ import annotations

from typing import Any

from app.domain.models import AuditRecord


class FakeAuditLog:
    name = "fake"

    def __init__(self) -> None:
        self._records: list[AuditRecord] = []

    def record(self, record: AuditRecord) -> None:
        self._records.append(record)

    def list(self) -> list[AuditRecord]:
        return list(self._records)


def build(options: dict[str, Any]) -> FakeAuditLog:
    return FakeAuditLog()
