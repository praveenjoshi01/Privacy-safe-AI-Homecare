"""Build the workflow from settings. The only place that loads adapters.

Convention: the adapter named `x` for a port lives in
`app/adapters/<folder>/x.py` and exposes `build(options: dict) -> adapter`.
"""

from __future__ import annotations

import importlib
from typing import Any

from app.config.logging_setup import configure_logging
from app.config.settings import AdapterChoice, Settings, load_settings
from app.core.workflow import Workflow

FOLDERS = {
    "speech": "speech",
    "language_model": "llm",
    "records": "records",
    "findings": "findings",
    "audit": "audit",
}


def load_adapter(port: str, choice: AdapterChoice) -> Any:
    module_name = f"app.adapters.{FOLDERS[port]}.{choice.adapter}"
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        if exc.name == module_name:
            raise ValueError(
                f"config names the adapter '{choice.adapter}' for {port}, "
                f"but {module_name} does not exist"
            ) from exc
        raise
    return module.build(choice.options)


def build_workflow(settings: Settings | None = None) -> Workflow:
    configure_logging()
    settings = settings or load_settings()
    models = {}
    for choice in settings.language_models:
        model = load_adapter("language_model", choice)
        model.name = choice.name
        models[choice.name] = model
    return Workflow(
        speech=load_adapter("speech", settings.speech),
        models=models,
        default_model=settings.default_language_model,
        store=load_adapter("records", settings.records),
        findings=load_adapter("findings", settings.findings),
        audit=load_adapter("audit", settings.audit),
        sections=settings.sections,
        languages=[lang["code"] for lang in settings.languages],
    )
