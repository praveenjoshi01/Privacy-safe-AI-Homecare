from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class ModelRequest:
    system: str  # standing instructions
    prompt: str  # the task and its input
    schema: dict[str, Any]  # JSON Schema the reply must match; has a "title"


class LanguageModel(Protocol):
    name: str

    def generate(self, request: ModelRequest) -> dict[str, Any]:
        """Return a reply that matches `request.schema`.

        The adapter is responsible for getting valid structured output from
        its model (native structured output, retries, repair). It raises
        `ModelError` when it cannot.
        """
        ...


class ModelError(Exception):
    """The model could not produce a valid reply."""
