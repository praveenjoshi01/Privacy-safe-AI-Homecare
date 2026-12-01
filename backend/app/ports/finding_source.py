from __future__ import annotations

from datetime import date
from typing import Protocol

from app.domain.models import Finding


class FindingSource(Protocol):
    name: str

    def findings_for(self, client_id: str, since: date | None = None) -> list[Finding]:
        """Sensor and wound findings for a client.

        With `since`, only findings whose period ends on or after that date.
        """
        ...
