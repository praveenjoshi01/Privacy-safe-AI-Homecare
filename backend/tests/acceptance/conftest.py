"""Fixtures and collection rules for the acceptance scenarios.

- Each scenario runs twice: directly against `Workflow`, and over HTTP.
  Scenarios tagged @core run directly only.
- The configuration profile is chosen with ACCEPTANCE_PROFILE (default "fake").
- Scenarios tagged @expected_failure are marked as strict expected failures
  with the reason below; if one starts passing, the run reports it.
- ACCEPTANCE_MUTATION switches one rule off (see mutations.py).
"""

from __future__ import annotations

import os
import re

import pytest

from tests.acceptance.harness import (
    FEATURES_DIR,
    HttpDriver,
    System,
    WorkflowDriver,
    build_system,
    selected_profile,
)
from tests.acceptance.mutations import MUTATIONS

EXPECTED_FAILURES = {
    "bo7_report": "Wave 2 and 3: the model comparison test set, runner and report do not exist yet",
    "bo1_no_ids": "Wave 3 rule, not merged yet: no ids or placeholders in any text shown to a nurse",
    "bo5_task_not_dictated": "Wave 3 rule, not merged yet: a task appears in an entry only when dictated",
    "bo6_disagreement": (
        "Wave 3 rule, not merged yet: the handover lists a disagreement between "
        "dictation and finding under watch"
    ),
    "g5_handover_approved_only": "Wave 3 store rule (Developer A), not merged yet: a stored handover references approved entries only",
    "g5_handover_frozen": "Wave 3 store rule (Developer A), not merged yet: an acknowledged handover cannot be changed",
    "g10_third_person": (
        "documented limit (docs/CONTRACT.md section 5): only names the record knows "
        "are replaced; a third person named in a dictation reaches the model"
    ),
}

# Expected failures that hold only for one profile: profile -> {tag: reason}.
# Defect D2 (Postgres store did not enforce rule 4) was fixed in Developer A's
# Wave 2; the Lead removed its marks at the Wave 2 merge.
EXPECTED_FAILURES_BY_PROFILE: dict[str, dict[str, str]] = {}

# Examples of a scenario outline that are expected to fail: (tag, first column) -> reason.
EXPECTED_FAILING_EXAMPLES: dict[tuple[str, str], str] = {}

DRIVERS = ["workflow", "http"]


def scenario_tags() -> set[str]:
    tags: set[str] = set()
    for path in FEATURES_DIR.rglob("*.feature"):
        tags.update(re.findall(r"@(\w+)", path.read_text(encoding="utf-8")))
    return tags


def pytest_configure(config: pytest.Config) -> None:
    for tag in sorted(scenario_tags()):
        config.addinivalue_line("markers", f"{tag}: scenario tag from features/")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    here = os.path.dirname(__file__)
    run_live = "live" in (config.getoption("-m") or "")
    keep, drop = [], []
    for item in items:
        if not str(item.fspath).startswith(here):
            keep.append(item)
            continue
        callspec = getattr(item, "callspec", None)
        driver = callspec.params.get("driver_kind") if callspec else None
        if driver == "http" and item.get_closest_marker("core") is not None:
            drop.append(item)
            continue
        if item.get_closest_marker("live") is not None and not run_live:
            item.add_marker(pytest.mark.skip(reason="calls a real model; run with -m live"))
        for tag, reason in EXPECTED_FAILURES_BY_PROFILE.get(selected_profile(), {}).items():
            if item.get_closest_marker(tag) is not None:
                item.add_marker(pytest.mark.xfail(reason=reason, strict=True, raises=AssertionError))
        example = callspec.params.get("_pytest_bdd_example", {}) if callspec else {}
        for (tag, first), reason in EXPECTED_FAILING_EXAMPLES.items():
            if item.get_closest_marker(tag) is not None and first in example.values():
                item.add_marker(pytest.mark.xfail(reason=reason, strict=True, raises=AssertionError))
        if item.get_closest_marker("expected_failure") is not None:
            reason = next(
                (r for tag, r in EXPECTED_FAILURES.items() if item.get_closest_marker(tag)),
                "expected failure without a stated reason",
            )
            item.add_marker(pytest.mark.xfail(reason=reason, strict=True, raises=AssertionError))
        keep.append(item)
    if drop:
        config.hook.pytest_deselected(items=drop)
        items[:] = keep


@pytest.fixture(params=DRIVERS)
def driver_kind(request: pytest.FixtureRequest) -> str:
    return request.param


@pytest.fixture
def system(driver_kind: str, monkeypatch: pytest.MonkeyPatch) -> System:
    mutation = MUTATIONS.get(os.environ.get("ACCEPTANCE_MUTATION", ""))
    if os.environ.get("ACCEPTANCE_MUTATION") and mutation is None:
        raise ValueError(f"unknown mutation {os.environ['ACCEPTANCE_MUTATION']!r}")
    if mutation and mutation.before:
        mutation.before(monkeypatch)
    profile = selected_profile()
    workflow, probes = build_system(profile)
    driver = HttpDriver(workflow) if driver_kind == "http" else WorkflowDriver(workflow)
    result = System(profile, workflow, probes, driver)
    if mutation and mutation.after:
        mutation.after(monkeypatch, result)
    return result
