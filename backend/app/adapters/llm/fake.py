"""A stand-in language model with predictable replies.

It reads the JSON block between <context> tags in the prompt and answers
by rule, so tests can assert on exact output.

Hooks for tests:
- `extra_draft_sentences`: sentences added to every draft, e.g. one with
  no valid source.
- `fail_back_translation`: return one line too few, as a real model might.
- `is_available`: flip to False to act like a model that is down.
- `requests`: everything the model was sent.
"""

from __future__ import annotations

import json
import re
from typing import Any

from app.ports.language_model import (
    CallInfo,
    ModelError,
    ModelReply,
    ModelRequest,
    ModelUnavailable,
)

_TYPE_WORDS = {"wound": "Wunde", "sensor": "Sensor"}
_CONTEXT = re.compile(r"<context>\s*(.*?)\s*</context>", re.DOTALL)


class FakeLanguageModel:
    def __init__(
        self, name: str = "fake", extra_draft_sentences: list[dict[str, Any]] | None = None
    ) -> None:
        self.name = name
        self.extra_draft_sentences = list(extra_draft_sentences or [])
        self.fail_back_translation = False
        self.is_available = True
        self.requests: list[ModelRequest] = []

    def available(self) -> bool:
        return self.is_available

    def generate(self, request: ModelRequest) -> ModelReply:
        if not self.is_available:
            raise ModelUnavailable(f"model '{self.name}' is not available")
        self.requests.append(request)
        match = _CONTEXT.search(request.prompt)
        if match is None:
            raise ModelError("no <context> block in the prompt")
        data = self._answer(request.schema.get("title"), json.loads(match.group(1)))
        return ModelReply(
            data=data,
            info=CallInfo(model=self.name, raw_text=json.dumps(data, ensure_ascii=False)),
        )

    def _answer(self, title: str | None, data: dict[str, Any]) -> dict[str, Any]:
        if title == "Draft":
            return self._draft(data)
        if title == "BackTranslation":
            language = data["target_language"]
            lines = [f"({language}) {s}" for s in data["sentences"]]
            return {"sentences": lines[:-1] if self.fail_back_translation else lines}
        if title == "Handover":
            return self._handover(data)
        raise ModelError(f"the fake model does not know the schema '{title}'")

    def _draft(self, data: dict[str, Any]) -> dict[str, Any]:
        sections = data.get("sections") or ["Allgemein"]
        sentences: list[dict[str, Any]] = []
        dictation = data.get("dictation")
        if dictation:
            for part in re.split(r"(?<=[.!?])\s+", dictation["text"]):
                if part.strip():
                    sentences.append(
                        {
                            "section": sections[0],
                            "text": f"(de) {part.strip()}",
                            "sources": [{"kind": "dictation", "id": dictation["id"]}],
                        }
                    )
        for finding in data.get("findings", []):
            sentences.append(
                {
                    "section": sections[min(1, len(sections) - 1)],
                    # German type words, so code that looks for a topic in
                    # the text (the handover's conflict check) finds one.
                    "text": f"Befund ({_TYPE_WORDS.get(finding['type'], finding['type'])}): "
                    f"{json.dumps(finding['payload'])}",
                    "sources": [{"kind": "finding", "id": finding["id"]}],
                }
            )
        return {"sentences": sentences + self.extra_draft_sentences}

    @staticmethod
    def _handover(data: dict[str, Any]) -> dict[str, Any]:
        texts = [s for e in data.get("entries", []) for s in e["sentences"]]
        return {
            "changes": [s["text"] for s in texts if not s["preliminary"]],
            "open_items": list(data.get("open_tasks", [])),
            "watch_items": [s["text"] for s in texts if s["preliminary"]],
        }


def build(options: dict[str, Any]) -> FakeLanguageModel:
    return FakeLanguageModel(name=options.get("name", "fake"))
