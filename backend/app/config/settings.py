"""Read config.yaml and the optional .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent
DEFAULT_CONFIG = BACKEND_DIR / "config.yaml"


@dataclass(frozen=True)
class AdapterChoice:
    adapter: str
    options: dict[str, Any] = field(default_factory=dict)
    name: str = ""  # only used for language models


@dataclass(frozen=True)
class Settings:
    speech: AdapterChoice
    language_models: list[AdapterChoice]
    default_language_model: str
    records: AdapterChoice
    findings: AdapterChoice
    audit: AdapterChoice
    languages: list[dict[str, str]]
    sections: list[str]
    cors_origins: list[str]


def load_env_file(path: Path | None = None) -> None:
    """Load KEY=VALUE lines from .env into the environment, without overriding."""
    path = path or REPO_DIR / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def load_settings(config_path: Path | None = None) -> Settings:
    load_env_file()
    path = Path(config_path or os.environ.get("APP_CONFIG") or DEFAULT_CONFIG)
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    adapters = raw["adapters"]
    data = raw.get("data", {})

    languages = _read_yaml(path.parent / data["languages"])["languages"]
    template = _read_yaml(path.parent / data["entry_template"])

    return Settings(
        speech=_choice(adapters["speech"]),
        language_models=[_choice(m) for m in adapters["language_models"]],
        default_language_model=adapters["default_language_model"],
        records=_choice(adapters["records"]),
        findings=_choice(adapters["findings"]),
        audit=_choice(adapters["audit"]),
        languages=languages,
        sections=[s["title"] for s in template["sections"]],
        cors_origins=list(raw.get("api", {}).get("cors_origins", [])),
    )


def _choice(raw: dict[str, Any]) -> AdapterChoice:
    return AdapterChoice(
        adapter=raw["adapter"],
        options=dict(raw.get("options") or {}),
        name=raw.get("name", raw["adapter"]),
    )


def _read_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))
