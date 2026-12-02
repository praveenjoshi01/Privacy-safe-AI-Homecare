"""Run the model comparison: every scenario, language and model.

    cd backend
    uv run python ../evaluation/run.py --models gemma3-27b --limit 2      # dry run
    uv run python ../evaluation/run.py                                     # everything

For each model in turn (one model at a time), for each scenario and
language, the runner calls `Workflow.preview_draft`, the product's own
drafting path, and appends one JSON line with everything needed to score
again later: the entry, the rejected sentences, the version in the nurse's
language, every `CallInfo`, the prompts sent, and any error.

Resumable: a (scenario, language) already in a model's file is skipped, so
an interrupted run continues where it stopped. A model that is not
available is skipped and the reason is written to the run's manifest.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from common import CONFIG, LOCAL_ADAPTERS, REPO_DIR, RUNS_DIR, build, load_test_set

from app.domain.errors import DomainError
from app.ports import ModelError
from app.ports.speech_to_text import SpeechError


def _git_commit() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_DIR,
                             capture_output=True, text=True, check=False)
        return out.stdout.strip()
    except OSError:
        return ""


def _done(path: Path) -> set[tuple[str, str]]:
    if not path.exists():
        return set()
    done = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            record = json.loads(line)
            done.add((record["scenario"], record["language"]))
    return done


# Errors worth waiting out: rate limits, overload, a server that is briefly away.
TRANSIENT = ("RateLimitError", "OverloadedError", "InternalServerError", "APIConnectionError",
             "APITimeoutError", "cannot be reached", "not reachable", "did not answer", "status 5")
BACKOFF_SECONDS = (30, 60, 120, 240, 480)


def _outcome(exc: Exception) -> str:
    if "declined the request" in str(exc):
        return "refusal"
    return "error"


def _draft_with_backoff(workflow: Any, nurse: Any, scenario: dict[str, Any], lang: str, name: str,
                        log: Any, sleep: Any = time.sleep) -> Any:
    for attempt, wait in enumerate((*BACKOFF_SECONDS, None), start=1):
        try:
            return workflow.preview_draft(nurse, scenario["visit"], scenario["dictation"][lang], lang, name)
        except ModelError as exc:
            if wait is None or not any(t in str(exc) for t in TRANSIENT):
                raise
            log(f"{name}: {scenario['id']} {lang}: {str(exc)[:80]}; waiting {wait} s (try {attempt})")
            sleep(wait)
    raise AssertionError("unreachable")


def _view_record(view: Any) -> dict[str, Any]:
    entry = view.entry
    return {
        "entry": {
            "language": entry.language,
            "sentences": [
                {
                    "section": s.section,
                    "text": s.text,
                    "sources": [{"kind": r.kind.value, "id": r.id} for r in s.sources],
                    "preliminary": s.preliminary,
                }
                for s in entry.sentences
            ],
            "back_translation": list(entry.back_translation),
            "back_translation_language": entry.back_translation_language,
            "transcript": entry.transcript,
            "model": entry.model,
        },
        "rejected": [
            {
                "section": r.sentence.section,
                "text": r.sentence.text,
                "sources": [{"kind": s.kind.value, "id": s.id} for s in r.sentence.sources],
                "reason": r.reason,
            }
            for r in view.rejected
        ],
        "calls": [asdict(c) for c in view.calls],
    }


def run(
    models: list[str] | None = None,
    limit: int | None = None,
    languages: list[str] | None = None,
    scenario_ids: list[str] | None = None,
    run_id: str | None = None,
    runs_dir: Path = RUNS_DIR,
    config: Path = CONFIG,
    warm_up: bool = True,
    log: Any = None,
) -> Path:
    log = log or (lambda line: print(line, flush=True))
    test_set = load_test_set()
    scenarios = test_set["scenarios"]
    if scenario_ids:
        scenarios = [s for s in scenarios if s["id"] in scenario_ids or s["id"][:3] in scenario_ids]
    scenarios = scenarios[:limit] if limit else scenarios
    languages = languages or test_set["languages"]
    run_id = run_id or datetime.now(UTC).strftime("%Y-%m-%d")
    folder = runs_dir / run_id
    folder.mkdir(parents=True, exist_ok=True)

    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {
        "run_id": run_id,
        "started": datetime.now(UTC).isoformat(),
        "commit": _git_commit(),
        "machine": f"{platform.machine()} {platform.platform()}",
        "test_set_review_status": test_set.get("review_status"),
        "models": {},
    }

    if models is None:
        from app.config.settings import load_settings

        models = [m.name for m in load_settings(config).language_models if m.name != "fake"]

    for name in models:  # one model at a time
        workflow, recorder, choice = build(config, name)
        entry = manifest["models"].setdefault(name, {"adapter": choice["adapter"], "options": choice["options"]})
        if not recorder.available():
            entry["skipped"] = "not available (server down, model missing, or no API key)"
            log(f"{name}: not available, skipped")
            _save(manifest_path, manifest)
            continue
        entry.pop("skipped", None)
        out = folder / f"{name}.jsonl"
        done = _done(out)
        nurse = workflow.find_user(test_set["nurse"])
        todo = [(s, lang) for s in scenarios for lang in languages if (s["id"], lang) not in done]
        log(f"{name}: {len(todo)} drafts to do, {len(done)} already done")
        if todo and warm_up and choice["adapter"] in LOCAL_ADAPTERS and not done:
            scenario, lang = todo[0]
            log(f"{name}: warm-up call (not recorded)")
            try:
                workflow.preview_draft(nurse, scenario["visit"], scenario["dictation"][lang], lang, name)
            except (ModelError, DomainError):
                pass
        with out.open("a", encoding="utf-8") as handle:
            for i, (scenario, lang) in enumerate(todo, start=1):
                recorder.requests.clear()
                started = time.perf_counter()
                record: dict[str, Any] = {
                    "scenario": scenario["id"],
                    "language": lang,
                    "model": name,
                    "visit": scenario["visit"],
                    "dictation": scenario["dictation"][lang],
                    "at": datetime.now(UTC).isoformat(),
                }
                try:
                    view = _draft_with_backoff(workflow, nurse, scenario, lang, name, log)
                except (ModelError, DomainError, SpeechError) as exc:
                    record["outcome"] = _outcome(exc)
                    record["error"] = {"type": type(exc).__name__, "message": str(exc)}
                else:
                    record["outcome"] = "ok"
                    record.update(_view_record(view))
                record["wall_seconds"] = round(time.perf_counter() - started, 3)
                record["prompts"] = [
                    {"title": r.schema.get("title"), "system": r.system, "prompt": r.prompt}
                    for r in recorder.requests
                ]
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                handle.flush()
                status = record["outcome"] if record["outcome"] != "error" else record["error"]["type"]
                log(f"{name}: {i}/{len(todo)} {scenario['id']} {lang} {status} {record['wall_seconds']:.1f}s")
        entry["finished"] = datetime.now(UTC).isoformat()
        _save(manifest_path, manifest)
    _save(manifest_path, manifest)
    return folder


def _save(path: Path, manifest: dict[str, Any]) -> None:
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", help="comma-separated model names from evaluation/config.yaml (default: all but fake)")
    parser.add_argument("--limit", type=int, help="only the first N scenarios (dry run)")
    parser.add_argument("--languages", help="comma-separated language codes (default: all)")
    parser.add_argument("--scenarios", help="comma-separated scenario ids or prefixes such as s02,s04 (default: all)")
    parser.add_argument("--run-id", help="folder name under evaluation/runs (default: today's date)")
    parser.add_argument("--no-warm-up", action="store_true")
    args = parser.parse_args()
    os.chdir(REPO_DIR / "backend")
    folder = run(
        models=args.models.split(",") if args.models else None,
        limit=args.limit,
        languages=args.languages.split(",") if args.languages else None,
        scenario_ids=args.scenarios.split(",") if args.scenarios else None,
        run_id=args.run_id,
        warm_up=not args.no_warm_up,
    )
    print(f"results in {folder}")


if __name__ == "__main__":
    sys.exit(main())
