"""Checks on the scenarios themselves.

1. Without any mutation, the scenarios run in a separate process exactly as
   they do here (this also proves the mechanism the BO8 adapter swap uses).
2. Every scenario that is expected to pass is protected by at least one
   mutation in mutations.py.
3. Under each mutation, every scenario it targets fails, in both drivers.

The runs happen in separate pytest processes, in parallel, once per session.
"""

from __future__ import annotations

import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from pytest_bdd.scenario import make_python_name

from tests.acceptance.harness import FEATURES_DIR
from tests.acceptance.mutations import MUTATIONS
from tests.acceptance.steps import Run, run_scenarios

pytestmark = pytest.mark.meta


def _scenarios() -> dict[str, set[str]]:
    """Scenario id tag -> all tags of that scenario."""
    found: dict[str, set[str]] = {}
    for path in FEATURES_DIR.rglob("*.feature"):
        for line in path.read_text(encoding="utf-8").splitlines():
            tags = set(re.findall(r"@(\w+)", line)) if line.strip().startswith("@") else set()
            ids = {t for t in tags if re.fullmatch(r"(bo\d|g\d+)_\w+", t)}
            for tag in ids:
                found[tag] = tags
    return found


SCENARIOS = _scenarios()
EXPECTED_TO_PASS = sorted(
    # Database and live-model scenarios have no mutation: switching their rule
    # off would mean changing another lane's schema or model.
    t for t, tags in SCENARIOS.items() if not tags & {"expected_failure", "meta", "postgres", "live"}
)


@pytest.fixture(scope="session")
def runs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Run]:
    folder: Path = tmp_path_factory.mktemp("mutations")
    jobs = {"": {"ACCEPTANCE_PROFILE": "fake"}}
    for name in MUTATIONS:
        jobs[name] = {"ACCEPTANCE_PROFILE": "fake", "ACCEPTANCE_MUTATION": name}
    with ThreadPoolExecutor(max_workers=max(4, (os.cpu_count() or 8) - 2)) as pool:
        futures = {
            name: pool.submit(run_scenarios, folder, env, "not meta")
            for name, env in jobs.items()
        }
        return {name: future.result() for name, future in futures.items()}


def _cases_for(run: Run, tag: str) -> dict[str, str]:
    """Test cases of one scenario, found by its tag in the scenario's test name."""
    title = _title(tag)
    return {name: outcome for name, outcome in run.cases.items() if name.startswith(title + "[")}


def _title(tag: str) -> str:
    for path in FEATURES_DIR.rglob("*.feature"):
        lines = path.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if line.strip().startswith("@") and f"@{tag}" in line.split():
                title = lines[i + 1].split(":", 1)[1].strip()
                return "test_" + make_python_name(title)
    raise AssertionError(f"no scenario tagged @{tag}")


def test_scenarios_pass_in_a_separate_run(runs: dict[str, Run]) -> None:
    baseline = runs[""]
    assert baseline.cases, baseline.output[-2000:]
    assert not baseline.failed, baseline.failed


def test_every_scenario_is_protected_by_a_mutation() -> None:
    covered = {t for m in MUTATIONS.values() for t in m.targets}
    assert not set(EXPECTED_TO_PASS) - covered, sorted(set(EXPECTED_TO_PASS) - covered)
    assert not covered - set(SCENARIOS), f"mutations name unknown scenarios: {covered - set(SCENARIOS)}"


@pytest.mark.parametrize("name", sorted(MUTATIONS))
def test_mutation_breaks_its_scenarios(runs: dict[str, Run], name: str) -> None:
    run = runs[name]
    for tag in MUTATIONS[name].targets:
        before = _cases_for(runs[""], tag)
        assert before and all(o == "passed" for o in before.values()), (
            f"@{tag} does not pass without the mutation: {before}"
        )
        after = _cases_for(run, tag)
        assert after, f"@{tag} did not run under mutation {name}:\n{run.output[-1500:]}"
        survived = [case for case, outcome in after.items() if outcome != "failed"]
        assert not survived, f"@{tag} still passes with '{MUTATIONS[name].about}': {survived}"
        # It must fail on an assertion of the scenario, not because the
        # mutation itself broke something.
        crashed = {c: run.messages[c] for c in after if not run.messages[c].startswith("AssertionError")}
        assert not crashed, f"@{tag} errored instead of failing under {name}: {crashed}"
