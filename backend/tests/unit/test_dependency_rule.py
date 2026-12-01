"""The rule that keeps parts replaceable.

- `domain` imports the standard library only.
- `ports` imports the standard library and `domain`.
- `core` imports the standard library, `domain`, `ports` and other `core` modules.
- Nothing outside `config` and the adapters themselves imports an adapter.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[2] / "app"

ALLOWED = {
    "domain": ("app.domain",),
    "ports": ("app.domain", "app.ports"),
    "core": ("app.domain", "app.ports", "app.core"),
    "api": ("app.domain", "app.ports", "app.core", "app.config", "app.api"),
}


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.append(node.module)
    return names


def _files(layer: str) -> list[Path]:
    return sorted((APP / layer).rglob("*.py"))


@pytest.mark.parametrize("layer", ["domain", "ports", "core"])
def test_inner_layers_use_only_the_standard_library_and_allowed_app_modules(layer):
    problems = []
    for path in _files(layer):
        for name in _imports(path):
            top = name.split(".")[0]
            if top == "app":
                if not name.startswith(ALLOWED[layer]):
                    problems.append(f"{path.relative_to(APP)} imports {name}")
            elif top != "__future__" and top not in sys.stdlib_module_names:
                problems.append(f"{path.relative_to(APP)} imports third-party {name}")
    assert not problems, "\n".join(problems)


def test_the_api_never_imports_an_adapter():
    problems = [
        f"{path.relative_to(APP)} imports {name}"
        for path in _files("api")
        for name in _imports(path)
        if name.startswith("app.adapters")
    ]
    assert not problems, "\n".join(problems)


def test_the_layers_exist():
    for layer in ("domain", "ports", "core", "adapters", "config", "api"):
        assert (APP / layer).is_dir(), f"missing app/{layer}"
