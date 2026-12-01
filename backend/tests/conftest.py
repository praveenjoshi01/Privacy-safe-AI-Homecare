from __future__ import annotations

import pytest

from app.adapters.audit.fake import FakeAuditLog
from app.adapters.findings.fake import FakeFindingSource
from app.adapters.llm.fake import FakeLanguageModel
from app.adapters.records.fake import FakeRecordStore
from app.adapters.speech.fake import FakeSpeechToText
from app.core.workflow import Workflow

SECTIONS = ["Allgemeinzustand", "Beobachtungen und Befunde"]


@pytest.fixture
def model() -> FakeLanguageModel:
    return FakeLanguageModel()


@pytest.fixture
def workflow(model: FakeLanguageModel) -> Workflow:
    return Workflow(
        speech=FakeSpeechToText(),
        models={"fake": model},
        default_model="fake",
        store=FakeRecordStore(),
        findings=FakeFindingSource(),
        audit=FakeAuditLog(),
        sections=SECTIONS,
        languages=["de", "ro", "hu"],
    )
