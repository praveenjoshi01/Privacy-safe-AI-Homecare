"""Helpers every adapter may use. Owned by the Lead."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.domain.seed import SeedData, load_seed

REPO_DIR = Path(__file__).resolve().parents[3]
SCENARIO_DIR = REPO_DIR / "data" / "scenario"


def repo_path(path: str | Path) -> Path:
    """Resolve a path from config. Relative paths start at the repository root."""
    path = Path(path)
    return path if path.is_absolute() else REPO_DIR / path


def seed_from_options(options: dict[str, Any]) -> SeedData:
    """The data set named by `options["seed"]`, or the scenario set.

    Every records and findings adapter accepts the option `seed` (a folder
    in the format of `app.domain.seed`). Adapters that keep data between
    runs also accept `reset: true`, which empties the store before loading.
    """
    return load_seed(repo_path(options.get("seed") or SCENARIO_DIR))
