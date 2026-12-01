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
        thinking = SimpleNamespace(type="thinking", thinking="")
        block = SimpleNamespace(type="text", text='{"a": "x"}')
        return SimpleNamespace(
            content=[thinking, block],
            stop_reason="end_turn",
            usage=SimpleNamespace(input_tokens=9, output_tokens=4),
        )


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


def test_asks_for_structured_output_with_the_schema():
    # Changed by the Lead at the Wave 3 gate after the first live call: the
    # current model rejects a forced tool call and sampling parameters.
    client = StubClient()
    reply = ClaudeLanguageModel({"temperature": 0, "seed": 0}, client=client).generate(REQUEST)
    call = client.calls[0]
    assert reply.data == {"a": "x"}
    assert call["output_config"]["format"]["type"] == "json_schema"
    assert "title" not in call["output_config"]["format"]["schema"]
    assert "tools" not in call and "tool_choice" not in call
    assert "temperature" not in call and "seed" not in call
    assert (reply.info.input_tokens, reply.info.output_tokens) == (9, 4)


def test_a_declined_request_is_a_model_error():
    from app.ports.language_model import ModelError

    client = StubClient()
    client.create = lambda **kwargs: SimpleNamespace(
        content=[], stop_reason="refusal", usage=SimpleNamespace(input_tokens=1, output_tokens=0)
    )
    with pytest.raises(ModelError):
        ClaudeLanguageModel({}, client=client).generate(REQUEST)
