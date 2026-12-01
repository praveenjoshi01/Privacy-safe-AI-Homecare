"""A language model that answers from saved reply files. No live model.

Options:
  directory  folder of reply files (relative paths start at the repo root)

For a request with schema title T and prompt P, the first file that exists wins:
  1. <T>.<h>.json   where h is the first 12 hex digits of sha256(P)
  2. <T>.json       the same answer for every prompt of that schema
A file holds the reply itself (a JSON object matching the schema), or
{"reply": {...}, "raw_text": "..."} when the raw text should be kept too.
The reply is validated against the request's schema, so a stale file
fails loudly. `save_reply` writes a file in form 1; live tests use it to
capture replies for later replay.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from app.adapters.common import repo_path
from app.adapters.llm._structured import problem_with
from app.ports.language_model import CallInfo, ModelError, ModelReply, ModelRequest


def prompt_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:12]


def save_reply(directory: Path, request: ModelRequest, reply: dict[str, Any], raw: str = "") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    title = request.schema.get("title", "reply")
    path = directory / f"{title}.{prompt_hash(request.prompt)}.json"
    path.write_text(
        json.dumps({"reply": reply, "raw_text": raw}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


class ReplayLanguageModel:
    def __init__(self, directory: Path, name: str = "replay") -> None:
        self.name = name
        self.directory = directory

    def available(self) -> bool:
        return self.directory.is_dir()

    def generate(self, request: ModelRequest) -> ModelReply:
        title = request.schema.get("title", "reply")
        candidates = [
            self.directory / f"{title}.{prompt_hash(request.prompt)}.json",
            self.directory / f"{title}.json",
        ]
        path = next((p for p in candidates if p.is_file()), None)
        if path is None:
            raise ModelError(f"no saved reply for '{title}' in {self.directory.name}")
        saved = json.loads(path.read_text(encoding="utf-8"))
        data = saved["reply"] if isinstance(saved, dict) and "reply" in saved else saved
        raw = saved.get("raw_text", "") if isinstance(saved, dict) and "reply" in saved else ""
        problem = problem_with(data, request.schema)
        if problem:
            raise ModelError(f"saved reply {path.name} does not match the schema: {problem}")
        return ModelReply(
            data=data,
            info=CallInfo(model=self.name, raw_text=raw or json.dumps(data, ensure_ascii=False)),
        )


def build(options: dict[str, Any]) -> ReplayLanguageModel:
    return ReplayLanguageModel(repo_path(options.get("directory", "backend/tests/replies")))
