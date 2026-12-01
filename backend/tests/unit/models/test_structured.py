from __future__ import annotations

import pytest

from app.adapters.llm._structured import Answer, parse_json, structured_reply
from app.ports.language_model import ModelError, ModelRequest

SCHEMA = {
    "title": "T",
    "type": "object",
    "additionalProperties": False,
    "required": ["a"],
    "properties": {"a": {"type": "string"}},
}
REQUEST = ModelRequest(system="s", prompt="p", schema=SCHEMA)


def test_valid_first_reply():
    reply = structured_reply("m", REQUEST, lambda r: Answer('{"a": "x"}', 10, 5))
    assert reply.data == {"a": "x"}
    assert reply.info.attempts == 1 and reply.info.first_reply_valid
    assert (reply.info.input_tokens, reply.info.output_tokens) == (10, 5)


def test_code_fence_is_tolerated():
    assert parse_json('```json\n{"a": "x"}\n```') == {"a": "x"}


def test_retry_names_the_problem_and_sums_tokens():
    prompts = []
    answers = iter([Answer('{"b": 1}', 10, 5), Answer('{"a": "ok"}', 12, 6)])

    def ask(request):
        prompts.append(request.prompt)
        return next(answers)

    reply = structured_reply("m", REQUEST, ask)
    assert reply.data == {"a": "ok"}
    assert reply.info.attempts == 2 and not reply.info.first_reply_valid
    assert reply.info.input_tokens == 22 and reply.info.output_tokens == 11
    assert "rejected" in prompts[1] and prompts[0] == "p"


def test_gives_up_with_model_error():
    with pytest.raises(ModelError):
        structured_reply("m", REQUEST, lambda r: Answer("not json"))
