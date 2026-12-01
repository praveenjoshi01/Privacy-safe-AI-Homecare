"""A stand-in language model with predictable replies.

It reads the JSON block between <context> tags in the prompt and answers
by rule, so tests can assert on exact output. `extra_draft_sentences`
lets a test plant sentences, e.g. one with no valid source.
"""

from __future__ import annotations

import json
import re
from typing import Any

from app.ports.language_model import ModelError, ModelRequest

_CONTEXT = re.compile(r"<context>\s*(.*?)\s*</context>", re.DOTALL)


class FakeLanguageModel:
    def __init__(
        self, name: str = "fake", extra_draft_sentences: list[dict[str, Any]] | None = None
    ) -> None:
        self.name = name
        self.extra_draft_sentences = list(extra_draft_sentences or [])
        self.requests: list[ModelRequest] = []  # what the model was sent, for tests

    def generate(self, request: ModelRequest) -> dict[str, Any]:
        self.requests.append(request)
        match = _CONTEXT.search(request.prompt)
        if match is None:
            raise ModelError("no <context> block in the prompt")
        data = json.loads(match.group(1))
        title = request.schema.get("title")
        if title == "Draft":
            return self._draft(data)
        if title == "BackTranslation":
            language = data["target_language"]
            return {"sentences": [f"({language}) {s}" for s in data["sentences"]]}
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
                    "text": f"Befund ({finding['type']}): {json.dumps(finding['payload'])}",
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
