"""The comparison runner and scoring, end to end on the fake model (BO7).

No real model is called: the fake model drafts, and a model whose server
cannot be reached stands in for one that is not available.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

from tests.acceptance.harness import REPO_DIR

sys.path.insert(0, str(REPO_DIR / "evaluation"))

import run as runner  # noqa: E402
import score as scorer  # noqa: E402


@pytest.fixture
def config(tmp_path: Path) -> Path:
    raw = yaml.safe_load((REPO_DIR / "evaluation" / "config.yaml").read_text(encoding="utf-8"))
    raw["adapters"]["language_models"] = [
        {"name": "fake", "adapter": "fake", "options": {}},
        # A local model whose server is not there: must be skipped, not fail.
        {"name": "absent", "adapter": "ollama", "options": {"model": "x:1", "host": "http://127.0.0.1:9"}},
    ]
    raw["data"] = {k: str((REPO_DIR / "evaluation" / v).resolve()) for k, v in raw["data"].items()}
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return path


def test_run_saves_every_draft_resumes_and_skips_an_unavailable_model(tmp_path: Path, config: Path) -> None:
    lines: list[str] = []
    folder = runner.run(models=["fake", "absent"], limit=2, run_id="t", runs_dir=tmp_path,
                        config=config, log=lines.append)
    records = [json.loads(x) for x in (folder / "fake.jsonl").read_text().splitlines()]
    assert len(records) == 2 * 7
    assert {r["language"] for r in records} == {"de", "ro", "sk", "hu", "bs", "hr", "sr"}
    first = records[0]
    assert first["entry"]["sentences"] and first["calls"] and first["prompts"]
    assert {p["title"] for p in first["prompts"]} >= {"Draft"}

    manifest = json.loads((folder / "manifest.json").read_text())
    assert "skipped" in manifest["models"]["absent"]
    assert not (folder / "absent.jsonl").exists()
    assert any("absent: not available" in line for line in lines)

    # A second run does nothing new: it resumes.
    runner.run(models=["fake"], limit=2, run_id="t", runs_dir=tmp_path, config=config, log=lines.append)
    assert len((folder / "fake.jsonl").read_text().splitlines()) == 2 * 7


def test_scoring_writes_results_report_and_blind_expert_sheets(tmp_path: Path, config: Path) -> None:
    folder = runner.run(models=["fake"], limit=3, run_id="s", runs_dir=tmp_path, config=config, log=lambda _: None)
    out = scorer.score_run(folder, reports_dir=tmp_path / "reports", sheets="minimum")
    results = json.loads((out / "results.json").read_text())
    fake = results["by_model"]["fake"]
    assert fake["drafts"] == 21 and fake["failed"] == 0
    # The fake model copies the dictation, so only the German one holds the German facts.
    assert results["by_model_language"]["fake"]["de"]["required_found_pct"] == 100.0
    assert results["by_model_language"]["fake"]["de"]["forbidden_hits"] == 0
    assert "negation" in results["by_model_trap"]["fake"]
    report = (out / "report.md").read_text()
    assert report.splitlines()[2].startswith("> **PROVISIONAL.**")
    sheet = (out / "expert_sheet_entries.csv").read_text().splitlines()
    assert len(sheet) == 1 + 3  # minimum: one language per scenario per model
    assert "fake" not in (out / "expert_sheet_sentences.csv").read_text()  # blind
    assert "fake" in (out / "expert_key_DO_NOT_SHARE.csv").read_text()


def test_a_planted_number_and_a_flipped_fact_are_flagged() -> None:
    test_set = scorer.load_test_set()
    scenario = next(s for s in test_set["scenarios"] if s["id"] == "s01-slept-badly")
    record = {
        "scenario": scenario["id"], "language": "ro", "model": "m", "dictation": scenario["dictation"]["ro"],
        "entry": {"sentences": [
            {"section": "Allgemeinzustand", "text": "Frau Kogler hat gut geschlafen.", "sources": [{"kind": "dictation", "id": "d"}], "preliminary": False},
            {"section": "Allgemeinzustand", "text": "Blutdruck 180/110 mmHg.", "sources": [{"kind": "dictation", "id": "d"}], "preliminary": False},
            {"section": "Beobachtungen und Befunde", "text": "Nächtliche Aktivität um 40 % gestiegen.", "sources": [{"kind": "finding", "id": "ef-01"}], "preliminary": False},
        ], "back_translation": [], "back_translation_language": None},
        "rejected": [], "calls": [{"first_reply_valid": False, "seconds": 2.0}],
        "prompts": [{"title": "Draft", "system": "", "prompt": "<context>{\"change_percent\": 40}</context>"}],
    }
    score = scorer.score_record(record, scenario, scorer.load_evaluation_seed())
    failed = {f["fact"] for f in score["facts"] if not f["ok"]}
    assert "Schlief gut" in failed and "Schlief schlecht" in failed
    assert "180" in score["unknown_numbers"] and "110" in score["unknown_numbers"]
    assert "40" not in score["unknown_numbers"]
    assert score["g6_violations"], "an unreviewed finding cited without the mark must be flagged"
    assert score["calls_valid_first_time"] == 0
