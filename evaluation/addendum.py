"""Addendum to a comparison run: the effect of one product fix on the same drafts.

    cd backend
    uv run python ../evaluation/addendum.py evaluation/runs/<frozen-run> evaluation/runs/<rerun> --title "..."

The rerun holds only some drafts (for example the male-client scenarios
after the gender fix, D5). For exactly those (scenario, language, model)
the addendum puts the frozen run's scores next to the rerun's, per model:
the measure the fix is about and every other automatic measure, so a
side effect shows. The headline tables of the frozen run are not changed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from common import REPO_DIR, REPORTS_DIR, load_evaluation_seed, load_test_set
from score import _summary, score_record

ROWS = [
    ("wrong_gender_drafts", "Drafts naming the client by the wrong gender"),
    ("required_found_pct", "Required facts found, %"),
    ("required_missed", "Required facts missed"),
    ("forbidden_hits", "Forbidden facts present"),
    ("unknown_number_drafts", "Drafts with a number not in the input"),
    ("g6_violations", "G6 mark errors"),
    ("preliminary_unmarked_de", "Preliminary sentences whose German text does not say so"),
    ("preliminary_unmarked_line", "Preliminary sentences whose nurse-language line does not say so"),
    ("ids_shown_drafts", "Drafts showing an id to the nurse"),
    ("names_sent", "Drafts where a name reached the model"),
    ("failed", "Failed drafts"),
    ("valid_first_time_pct", "Valid output first time, % of calls"),
    ("seconds_median", "Seconds per draft, median"),
    ("tokens_in_mean", "Input tokens per draft"),
    ("chrf_mean", "Back-translation chrF vs dictation"),
    ("back_translation_incomplete", "Drafts with an incomplete nurse's-language version"),
]


def _records(folder: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for path in sorted(folder.glob("*.jsonl"))
            for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build(frozen: Path, rerun: Path, title: str, notes: list[str]) -> Path:
    scenarios = {s["id"]: s for s in load_test_set()["scenarios"]}
    seed = load_evaluation_seed()
    after = _records(rerun)
    keys = {(r["scenario"], r["language"], r["model"]) for r in after}
    before = [r for r in _records(frozen) if (r["scenario"], r["language"], r["model"]) in keys]
    models = sorted({r["model"] for r in after})

    def summary(records: list[dict[str, Any]], model: str) -> dict[str, Any]:
        return _summary([score_record(r, scenarios[r["scenario"]], seed) for r in records if r["model"] == model])

    manifest = json.loads((rerun / "manifest.json").read_text(encoding="utf-8"))
    out = [f"# Addendum: {title}", "",
           "> **ADDENDUM**, not part of the headline results. The tables of the frozen run "
           f"(`{frozen.relative_to(REPO_DIR)}`) stay as they are. This reruns only the drafts below on the "
           "product with the fix, to show its effect. Automatic measures only; same provisional status as the report.",
           "", f"Rerun `{rerun.relative_to(REPO_DIR)}`, commit `{manifest.get('commit')}`, started {manifest.get('started')}.", ""]
    out += [f"- {n}" for n in notes] + [""]
    for model in models:
        b, a = summary(before, model), summary(after, model)
        out += [f"## `{model}` ({a['drafts']} drafts)", "", "| Measure | Before (frozen run) | After the fix |", "|---|---|---|"]
        out += [f"| {label} | {b.get(key)} | {a.get(key)} |" for key, label in ROWS]
        out.append("")
    folder = REPORTS_DIR / manifest["run_id"]
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "addendum.md"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("frozen")
    parser.add_argument("rerun")
    parser.add_argument("--title", required=True)
    parser.add_argument("--note", action="append", default=[])
    args = parser.parse_args()
    print(build(REPO_DIR / args.frozen, REPO_DIR / args.rerun, args.title, args.note))


if __name__ == "__main__":
    sys.exit(main())
