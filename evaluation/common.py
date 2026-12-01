"""Shared pieces of the model comparison: paths, the test set, the workflow.

Run the scripts from `backend/` with `uv run python ../evaluation/<script>.py`,
so the backend's packages are importable.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

EVALUATION_DIR = Path(__file__).resolve().parent
REPO_DIR = EVALUATION_DIR.parent
BACKEND_DIR = REPO_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import yaml  # noqa: E402

from app.config.settings import load_settings  # noqa: E402
from app.config.wiring import build_workflow  # noqa: E402
from app.domain.seed import SeedData, load_seed  # noqa: E402
from app.ports import ModelReply, ModelRequest  # noqa: E402

CONFIG = EVALUATION_DIR / "config.yaml"
TEST_SET = EVALUATION_DIR / "test_set" / "scenarios.yaml"
SEED_DIR = EVALUATION_DIR / "seed"
RUNS_DIR = EVALUATION_DIR / "runs"
REPORTS_DIR = EVALUATION_DIR / "reports"

# Adapters that run on this machine. Their first call loads the model, so
# the runner makes one warm-up call that is not recorded.
LOCAL_ADAPTERS = {"ollama"}


def load_test_set(path: Path = TEST_SET) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_evaluation_seed() -> SeedData:
    return load_seed(SEED_DIR)


class Recorder:
    """Wraps a language model and keeps every request it was sent."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.name = inner.name
        self.requests: list[ModelRequest] = []

    def available(self) -> bool:
        return self.inner.available()

    def generate(self, request: ModelRequest) -> ModelReply:
        self.requests.append(request)
        return self.inner.generate(request)


def build(config: Path = CONFIG, model: str | None = None) -> tuple[Any, Any, dict[str, Any]]:
    """The workflow on the evaluation data, with `model` wrapped in a Recorder.

    Returns (workflow, recorder, settings of that model).
    """
    settings = load_settings(config)
    if model is not None:
        chosen = [m for m in settings.language_models if m.name == model]
        if not chosen:
            names = ", ".join(m.name for m in settings.language_models)
            raise SystemExit(f"unknown model '{model}'; configured: {names}")
        settings = replace(settings, language_models=chosen, default_language_model=model)
    workflow = build_workflow(settings)
    name = settings.default_language_model
    recorder = Recorder(workflow.models[name])
    workflow.models[name] = recorder
    choice = next(m for m in settings.language_models if m.name == name)
    return workflow, recorder, {"name": name, "adapter": choice.adapter, "options": choice.options}
