from __future__ import annotations

import pytest

from app.adapters.llm.replay import ReplayLanguageModel, build, save_reply
from app.core.drafting import DRAFT_SCHEMA
from app.ports.language_model import ModelError, ModelRequest

REQUEST = ModelRequest(system="s", prompt="p", schema=DRAFT_SCHEMA)
REPLY = {
    "sentences": [
        {"section": "A", "text": "Satz.", "sources": [{"kind": "dictation", "id": "d1"}]}
    ]
}


def test_prompt_specific_file_beats_general_file(tmp_path):
    (tmp_path / "Draft.json").write_text('{"sentences": []}')
    save_reply(tmp_path, REQUEST, REPLY)
    model = ReplayLanguageModel(tmp_path)
    assert model.generate(REQUEST).data == REPLY
    other = ModelRequest(system="s", prompt="other", schema=DRAFT_SCHEMA)
    assert model.generate(other).data == {"sentences": []}


def test_missing_and_stale_files_fail_loudly(tmp_path):
    model = ReplayLanguageModel(tmp_path)
    with pytest.raises(ModelError):
        model.generate(REQUEST)
    (tmp_path / "Draft.json").write_text('{"wrong": 1}')
    with pytest.raises(ModelError):
        model.generate(REQUEST)


def test_build_resolves_repo_relative_directory():
    model = build({"directory": "backend/tests/unit/models/replies"})
    assert model.available()
