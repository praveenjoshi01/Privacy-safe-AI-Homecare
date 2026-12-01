from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.adapters.llm.claude import KEY_VARIABLE, ClaudeLanguageModel, build
from app.ports.language_model import ModelRequest, ModelUnavailable

SCHEMA = {
    "title": "T",
    "type": "object",
    "additionalProperties": False,
    "required": ["a"],
    "properties": {"a": {"type": "string"}},
}
REQUEST = ModelRequest(system="sys", prompt="hi", schema=SCHEMA)


class StubClient:
    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        block = SimpleNamespace(type="tool_use", input={"a": "x"})
        return SimpleNamespace(content=[block], usage=SimpleNamespace(input_tokens=9, output_tokens=4))


def test_without_key_the_model_is_unavailable_but_builds(monkeypatch):
    monkeypatch.delenv(KEY_VARIABLE, raising=False)
    model = build({})
    assert model.name == "claude-opus-5-5"
    assert model.available() is False
    with pytest.raises(ModelUnavailable):
        model.generate(REQUEST)


def test_key_makes_it_available(monkeypatch):
    monkeypatch.setenv(KEY_VARIABLE, "test-key")
    assert build({"model": "other-model"}).available() is True


def test_forces_tool_call_with_schema():
    client = StubClient()
    reply = ClaudeLanguageModel({}, client=client).generate(REQUEST)
    call = client.calls[0]
    assert reply.data == {"a": "x"}
    assert call["tool_choice"] == {"type": "tool", "name": "reply"}
    assert "title" not in call["tools"][0]["input_schema"]
    assert "temperature" not in call
    assert (reply.info.input_tokens, reply.info.output_tokens) == (9, 4)
