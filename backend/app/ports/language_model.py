from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class ModelRequest:
    system: str  # standing instructions
    prompt: str  # the task and its input
    schema: dict[str, Any]  # JSON Schema the reply must match; has a "title"


@dataclass(frozen=True)
class CallInfo:
    """What one `generate` call cost. Used by the evaluation, never logged in full."""

    model: str
    seconds: float = 0.0
    attempts: int = 1  # how many times the model was asked before a valid reply
    first_reply_valid: bool = True
    input_tokens: int | None = None
    output_tokens: int | None = None
    raw_text: str = ""  # the model's last reply as text, before parsing


@dataclass(frozen=True)
class ModelReply:
    data: dict[str, Any]  # matches the request's schema
    info: CallInfo


class LanguageModel(Protocol):
    name: str

    def available(self) -> bool:
        """Can this model be used right now?

        Cheap, and never calls the model: for a local model, the server is
        reachable and the model is present; for a hosted one, the key is set.
        """
        ...

    def generate(self, request: ModelRequest) -> ModelReply:
        """Return a reply that matches `request.schema`.

        The adapter is responsible for getting valid structured output from
        its model (native structured output, retries, repair) and reports
        what that took in `ModelReply.info`. It raises `ModelUnavailable`
        when the model cannot be reached, and `ModelError` when it answers
        but not validly. `build()` never raises for a missing key or server,
        so the app always starts.
        """
        ...


class ModelError(Exception):
    """The model could not produce a valid reply."""


class ModelUnavailable(ModelError):
    """The model cannot be reached: no key, server down, model not present."""
