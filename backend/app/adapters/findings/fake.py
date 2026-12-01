from __future__ import annotations

from datetime import date
from typing import Any

from app.adapters import fake_data
from app.domain.models import Finding


class FakeFindingSource:
    name = "fake"

    def __init__(self, findings: list[Finding] | None = None) -> None:
        self._findings = list(fake_data.FINDINGS if findings is None else findings)

    def findings_for(self, client_id: str, since: date | None = None) -> list[Finding]:
        return [
            f
            for f in self._findings
            if f.client_id == client_id and (since is None or f.period.end >= since)
        ]


def build(options: dict[str, Any]) -> FakeFindingSource:
    return FakeFindingSource()
