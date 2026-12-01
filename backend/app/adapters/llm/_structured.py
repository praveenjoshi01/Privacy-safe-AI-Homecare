"""Shared loop for adapters whose model answers with text.

The adapter supplies `ask`, which sends one request and returns the raw
reply text plus token counts. This module parses the text as JSON, checks
it against the request's schema, asks again with the problem named when
it does not match, and records what that took in `CallInfo`.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.ports.language_model import CallInfo, ModelError, ModelReply, ModelRequest

MAX_ATTEMPTS = 2


@dataclass(frozen=True)
class Answer:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None


Ask = Callable[[ModelRequest], Answer]

_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


def parse_json(text: str) -> Any:
    """Parse a model reply that should be JSON; tolerate a code fence."""
    text = text.strip()
    fenced = _FENCE.match(text)
    if fenced:
        text = fenced.group(1)
    return json.loads(text)


def problem_with(data: Any, schema: dict[str, Any], detail: bool = False) -> str | None:
    """Say how `data` breaks `schema`, or return None.

    The default wording is general (which rule, where) and never quotes the
    reply, because it ends up in error messages that reach the client.
    `detail=True` adds the library's message, for feeding back to the model.
    """
    import jsonschema

    validator = jsonschema.Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path))
    if not errors:
        return None
    first = errors[0]
    where = "/".join(str(p) for p in first.absolute_path) or "top level"
    general = f"the reply breaks the schema rule '{first.validator}' at {where}"
    return f"{general}: {first.message[:200]}" if detail else general


def structured_reply(
    model_name: str,
    request: ModelRequest,
    ask: Ask,
    max_attempts: int = MAX_ATTEMPTS,
) -> ModelReply:
    started = time.perf_counter()
    in_tokens: int | None = None
    out_tokens: int | None = None
    current = request
    general = "no reply"

    for attempt in range(1, max_attempts + 1):
        answer = ask(current)
        if answer.input_tokens is not None:
            in_tokens = (in_tokens or 0) + answer.input_tokens
        if answer.output_tokens is not None:
            out_tokens = (out_tokens or 0) + answer.output_tokens

        feedback = ""
        try:
            data = parse_json(answer.text)
        except json.JSONDecodeError:
            general = "the reply is not valid JSON"
            feedback = general
        else:
            found = problem_with(data, request.schema)
            if found is None:
                return ModelReply(
                    data=data,
                    info=CallInfo(
                        model=model_name,
                        seconds=time.perf_counter() - started,
                        attempts=attempt,
                        first_reply_valid=attempt == 1,
                        input_tokens=in_tokens,
                        output_tokens=out_tokens,
                        raw_text=answer.text,
                    ),
                )
            general = found
            feedback = problem_with(data, request.schema, detail=True) or found

        current = ModelRequest(
            system=request.system,
            prompt=(
                request.prompt
                + f"\n\nYour previous reply was rejected: {feedback}. "
                "Answer again with JSON that matches the schema exactly."
            ),
            schema=request.schema,
        )

    # The message names what was wrong, never the model's reply (it reaches the 502 body).
    raise ModelError(
        f"model '{model_name}' gave no valid reply after {max_attempts} attempts: {general}"
    )
