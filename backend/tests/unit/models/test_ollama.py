from __future__ import annotations

import json

import httpx
import pytest

from app.adapters.llm.ollama import OllamaLanguageModel, build
from app.ports.language_model import ModelError, ModelRequest, ModelUnavailable

SCHEMA = {
    "title": "T",
    "type": "object",
    "additionalProperties": False,
    "required": ["a"],
    "properties": {"a": {"type": "string"}},
}
REQUEST = ModelRequest(system="sys", prompt="hi", schema=SCHEMA)


def model_with(handler) -> OllamaLanguageModel:
    model = build({"model": "gemma3:27b"})
    model._client = httpx.Client(
        base_url=model.host, transport=httpx.MockTransport(handler)
    )
    return model


def test_sends_schema_as_format_and_reads_counts():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "message": {"content": '{"a": "x"}'},
                "prompt_eval_count": 7,
                "eval_count": 3,
            },
        )

    reply = model_with(handler).generate(REQUEST)
    assert reply.data == {"a": "x"}
    assert seen["format"] == SCHEMA and seen["stream"] is False
    assert seen["think"] is False and seen["options"]["seed"] == 0
    assert (reply.info.input_tokens, reply.info.output_tokens) == (7, 3)


def test_server_down_is_unavailable():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    with pytest.raises(ModelUnavailable):
        model_with(handler).generate(REQUEST)


def test_missing_model_is_unavailable():
    with pytest.raises(ModelUnavailable):
        model_with(lambda r: httpx.Response(404, json={})).generate(REQUEST)


def test_server_error_is_model_error():
    with pytest.raises(ModelError):
        model_with(lambda r: httpx.Response(500, json={})).generate(REQUEST)


def test_build_never_raises_and_unreachable_means_unavailable():
    model = build({"model": "gemma3:27b", "host": "http://127.0.0.1:9"})
    assert model.available() is False
    assert build({}).available() is False
