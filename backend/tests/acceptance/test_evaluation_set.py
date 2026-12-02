"""Checks on the model comparison test set in evaluation/ (BO7).

The test set is data, so these tests check that it is complete and
consistent, and that the product's drafting path (`Workflow.preview_draft`)
runs on every scenario in every language. They call no real model.
"""

from __future__ import annotations

import re
from typing import Any

import pytest
import yaml

from app.config.settings import load_settings
from app.config.wiring import build_workflow
from app.domain.seed import load_seed
from tests.acceptance.harness import REPO_DIR, profile_path

EVALUATION = REPO_DIR / "evaluation"
TEST_SET = yaml.safe_load((EVALUATION / "test_set" / "scenarios.yaml").read_text(encoding="utf-8"))
SEED = load_seed(EVALUATION / "seed")
SCENARIOS = TEST_SET["scenarios"]
TRAPS = {"negation", "direction", "number", "unit", "side", "medication", "time", "conflict"}


def _facts(scenario: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    return list(scenario.get(kind, []))


def test_the_set_covers_every_language_of_the_product() -> None:
    languages = yaml.safe_load((REPO_DIR / "data" / "languages.yaml").read_text(encoding="utf-8"))
    # A language may be offered before it is evaluated, but only if the data
    # file says so openly.
    skipped = set(languages.get("not_evaluated", []))
    codes = [lang["code"] for lang in languages["languages"] if lang["code"] not in skipped]
    assert TEST_SET["languages"] == codes
    assert TEST_SET["review_status"] == "not reviewed by native speakers"


def test_every_fact_is_read_whole() -> None:
    # Flow-style YAML once cut "Neu 2,5 mg" at its comma into a name and a stray key.
    for scenario in SCENARIOS:
        for fact in _facts(scenario, "must_contain") + _facts(scenario, "must_not_contain"):
            assert set(fact) <= {"fact", "trap", "from", "any"}, (scenario["id"], fact)
            assert isinstance(fact["fact"], str) and fact["any"], (scenario["id"], fact)


def test_about_twenty_scenarios_with_unique_ids() -> None:
    ids = [s["id"] for s in SCENARIOS]
    assert 18 <= len(ids) <= 25
    assert len(set(ids)) == len(ids)


def test_the_traps_that_matter_most_are_well_covered() -> None:
    counts = {trap: 0 for trap in TRAPS}
    for scenario in SCENARIOS:
        for fact in _facts(scenario, "must_contain") + _facts(scenario, "must_not_contain"):
            if "trap" in fact:
                assert fact["trap"] in TRAPS, fact
                counts[fact["trap"]] += 1
    for trap in ("negation", "direction", "number", "unit", "side", "medication"):
        assert counts[trap] >= 5, f"only {counts[trap]} facts test {trap}"


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s["id"])
def test_scenario_is_complete_and_consistent(scenario: dict[str, Any]) -> None:
    visits = {v.id: v for v in SEED.visits}
    assert scenario["visit"] in visits, "unknown visit"
    client = visits[scenario["visit"]].client_id
    for language in TEST_SET["languages"]:
        assert scenario["dictation"].get(language, "").strip(), f"no {language} dictation"
    findings = {f.id: f for f in SEED.findings}
    for rule in scenario.get("finding_rules", []):
        assert rule["finding"] in findings, rule
        assert findings[rule["finding"]].client_id == client, rule
        assert rule["rule"] in ("preliminary_or_left_out", "cited_not_preliminary"), rule
        reviewed = findings[rule["finding"]].reviewed
        assert reviewed == (rule["rule"] == "cited_not_preliminary"), rule
    assert _facts(scenario, "must_contain") and _facts(scenario, "must_not_contain")

    # The patterns are meant for a German entry. The German dictation is the
    # closest thing to a perfect entry, so every required fact taken from the
    # dictation must be found in it, and no forbidden fact may be.
    german = scenario["dictation"]["de"]
    for fact in _facts(scenario, "must_contain"):
        patterns = [re.compile(p, re.IGNORECASE) for p in fact["any"]]
        if fact.get("from") != "finding":
            assert any(p.search(german) for p in patterns), f"required fact not in the German dictation: {fact['fact']}"
    for fact in _facts(scenario, "must_not_contain"):
        patterns = [re.compile(p, re.IGNORECASE) for p in fact["any"]]
        hits = [p.pattern for p in patterns if p.search(german)]
        assert not hits, f"forbidden fact matches the German dictation: {fact['fact']} {hits}"


@pytest.fixture(scope="module")
def evaluation_workflow() -> Any:
    settings = load_settings(profile_path("fake"))
    records = settings.records.__class__(settings.records.adapter, {"seed": "evaluation/seed"})
    findings = settings.findings.__class__(settings.findings.adapter, {"seed": "evaluation/seed"})
    return build_workflow(settings.__class__(**{**settings.__dict__, "records": records, "findings": findings}))


def test_the_product_drafting_path_runs_on_every_scenario_and_language(evaluation_workflow: Any) -> None:
    ana = evaluation_workflow.find_user(TEST_SET["nurse"])
    for scenario in SCENARIOS:
        for language, text in scenario["dictation"].items():
            view = evaluation_workflow.preview_draft(ana, scenario["visit"], text, language)
            assert view.entry.sentences, (scenario["id"], language)
            assert view.calls and view.calls[0].model
    assert evaluation_workflow.audit.list() == [], "a trial draft wrote to the audit log"


def test_the_record_carries_each_clients_gender() -> None:
    # D5: without it the masking dropped "Herr" and models guessed "die Klientin".
    genders = yaml.safe_load((EVALUATION / "seed" / "client_gender.yaml").read_text(encoding="utf-8"))
    assert {c.id: c.gender.value for c in SEED.clients} == genders
