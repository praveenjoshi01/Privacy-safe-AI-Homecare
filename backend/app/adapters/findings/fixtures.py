"""Finding source that reads the partner fixture files.

Reads `findings.json` of a data set folder: a list of findings in the
envelope format described in docs/finding-format.md. A live sensor or wound
service replaces this module with another one; nothing else changes.

Options (config.yaml):
    seed   data set folder, relative to the repository root (default: scenario set)
    file   a findings file of its own, instead of `<seed>/findings.json`
"""

from __future__ import annotations

import json
import logging
from datetime import date
from typing import Any

from app.adapters.common import repo_path, seed_from_options
from app.domain.models import Finding
from app.domain.seed import finding_from_envelope

log = logging.getLogger("app.adapters.findings")


class FixtureFindingSource:
    name = "fixtures"

    def __init__(self, findings: list[Finding]) -> None:
        self._findings = list(findings)

    def findings_for(self, client_id: str, since: date | None = None) -> list[Finding]:
        # File order, the same as the fake source.
        return [
            f
            for f in self._findings
            if f.client_id == client_id and (since is None or f.period.end >= since)
        ]


def build(options: dict[str, Any]) -> FixtureFindingSource:
    if options.get("file"):
        raw = json.loads(repo_path(options["file"]).read_text(encoding="utf-8"))
        findings = [finding_from_envelope(r) for r in raw]
    else:
        findings = list(seed_from_options(options).findings)
    log.info("loaded %d findings from fixtures", len(findings))
    return FixtureFindingSource(findings)
