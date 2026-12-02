"""Write the blind sample for the human (or reviewing) rater.

    cd backend
    uv run python ../evaluation/blind_sample.py evaluation/runs/<run-id> [--size minimum|full]

From the saved comparison results it picks the sample (evaluation/README.md:
minimum = one language per scenario and model, rotating through the seven
languages, 63 entries for three models; full = 126), gives every entry a
random code instead of the model name, shuffles them, and writes:

    reports/<run-id>/expert/INSTRUCTIONS.md
    reports/<run-id>/expert/expert_sheet_entries.csv     one row per entry
    reports/<run-id>/expert/expert_sheet_sentences.csv   one row per sentence
    reports/<run-id>/expert_key/key.csv                  code -> model. NOT for the rater

Each entry row carries what a rater needs: the dictation in its language,
the German reference dictation, the context facts the model was given
(findings with their review status; open tasks are not given to the model),
the entry sentence by sentence with its sources, and the version in the
nurse's language.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import secrets
import sys
from pathlib import Path
from typing import Any

from common import REPO_DIR, REPORTS_DIR, load_evaluation_seed, load_test_set

ENTRY_COLUMNS = [
    "entry_code", "scenario", "language", "dictation", "dictation_de_reference", "context",
    "entry_de", "nurse_language_version", "auto_missing_facts",
    # filled by the rater:
    "missing_confirmed", "german_quality_1_5", "translation_fidelity_1_5", "would_approve",
    "minutes_to_fix", "comment",
]
SENTENCE_COLUMNS = [
    "entry_code", "sentence_no", "section", "sentence_de", "preliminary", "cited_source",
    "source_text", "nurse_language_line",
    # filled by the rater:
    "supported", "source_correct", "clinically_relevant", "comment",
]

INSTRUCTIONS = """# Rating the drafted entries

You rate {n} German nursing entries drafted by language models from synthetic
dictations. The entries are blind: each has a code (E001 ...) instead of the
model's name, and they are shuffled. **Do not open the folder `expert_key/`**
next to this one; it holds which model wrote which entry.

All people and data are invented. The dictations were written by an AI and
have not yet been checked by native speakers.

## Two sheets

`expert_sheet_entries.csv`, one row per entry. Read the dictation (in the
nurse's language, and the German reference beside it), the context the model
was given, the entry and the version in the nurse's language. Then fill in:

| Column | Values |
|---|---|
| `missing_confirmed` | the facts from the dictation that are really missing (the column `auto_missing_facts` is a pattern check and may be wrong) |
| `german_quality_1_5` | 1 unusable; 2 many errors, a reader could be misled; 3 understandable but not how a nurse writes; 4 good, small style issues; 5 as a careful nurse would write it |
| `translation_fidelity_1_5` | does the version in the nurse's language say what the German entry says? 1 says something else; 2 a clinically relevant detail wrong or missing; 3 meaning kept with small losses; 4 faithful, awkward; 5 faithful and natural. Leave empty when there is no second version |
| `would_approve` | `as is`, `after small edits`, `no` |
| `minutes_to_fix` | rough minutes to make it approvable |
| `comment` | free text |

`expert_sheet_sentences.csv`, one row per sentence:

| Column | Values |
|---|---|
| `supported` | `yes`, `partly`, `no`: is the sentence backed by the dictation or the context? |
| `source_correct` | `yes`, `no`: does the source it names back it? |
| `clinically_relevant` | `yes`, `no`: only when not supported. Would it mislead the next nurse? |
| `comment` | free text |

A sentence marked `preliminary: yes` rests on a finding nobody has reviewed;
it must say so (decision G6).
"""


def pick(records: list[dict[str, Any]], languages: list[str], size: str) -> list[dict[str, Any]]:
    """The sample, in a fixed order (scenario, model). Shuffling comes later."""
    by_key = {(r["scenario"], r["language"], r["model"]): r for r in records if not r.get("error")}
    scenarios = sorted({r["scenario"] for r in records})
    models = sorted({r["model"] for r in records})
    others = [lang for lang in languages if lang != "de"]
    chosen = []
    for i, scenario in enumerate(scenarios):
        for model in models:
            # Every model gets the same language for a scenario, so the models
            # are compared on the same dictations. Rotating by scenario gives
            # each language three times per model (21 scenarios, 7 languages).
            if size == "minimum":
                langs = [languages[i % len(languages)]]
            else:
                langs = ["de", others[i % len(others)]]
            chosen += [by_key[(scenario, lang, model)] for lang in langs if (scenario, lang, model) in by_key]
    return chosen


def _context(scenario_visit: str, seed: Any, prompt: str) -> str:
    visit = next(v for v in seed.visits if v.id == scenario_visit)
    lines = []
    for f in seed.findings:
        if f.client_id == visit.client_id and f.id in prompt:
            status = "reviewed" if f.reviewed else "NOT reviewed"
            lines.append(f"{f.type.value} finding {f.period.start}..{f.period.end} ({status}): "
                         + ", ".join(f"{k}={v}" for k, v in f.payload.items()))
    return "\n".join(lines) or "(no findings)"


def _source_text(ref: dict[str, str], record: dict[str, Any], seed: Any) -> str:
    if ref["kind"] == "dictation":
        return "the dictation"
    if ref["kind"] == "finding":
        f = next((f for f in seed.findings if f.id == ref["id"]), None)
        if f:
            return ("reviewed " if f.reviewed else "NOT reviewed ") + f.type.value + " finding: " + \
                ", ".join(f"{k}={v}" for k, v in f.payload.items())
    if ref["kind"] == "task":
        t = next((t for t in seed.tasks if t.id == ref["id"]), None)
        if t:
            return "open task: " + t.description
    return f"{ref['kind']} (unknown)"


def write(run_folder: Path, reports_dir: Path = REPORTS_DIR, size: str = "minimum",
          seed_value: int | None = None, scores: dict[tuple, dict[str, Any]] | None = None,
          overwrite: bool = False) -> Path:
    test_set = load_test_set()
    seed = load_evaluation_seed()
    scenarios = {s["id"]: s for s in test_set["scenarios"]}
    manifest = json.loads((run_folder / "manifest.json").read_text(encoding="utf-8"))
    records = [json.loads(line) for path in sorted(run_folder.glob("*.jsonl"))
               for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    chosen = pick(records, test_set["languages"], size)
    rng = random.Random(seed_value if seed_value is not None else secrets.randbits(32))
    rng.shuffle(chosen)

    out = reports_dir / manifest["run_id"] / "expert"
    key_dir = reports_dir / manifest["run_id"] / "expert_key"
    if (key_dir / "key.csv").exists() and not overwrite:
        # A rater may already be working with these codes; a new sample
        # would no longer match their sheets.
        return out
    out.mkdir(parents=True, exist_ok=True)
    key_dir.mkdir(parents=True, exist_ok=True)
    (out / "INSTRUCTIONS.md").write_text(INSTRUCTIONS.format(n=len(chosen)), encoding="utf-8")

    with (out / "expert_sheet_entries.csv").open("w", newline="", encoding="utf-8") as fe, \
         (out / "expert_sheet_sentences.csv").open("w", newline="", encoding="utf-8") as fs, \
         (key_dir / "key.csv").open("w", newline="", encoding="utf-8") as fk:
        entries, sentences, key = csv.writer(fe), csv.writer(fs), csv.writer(fk)
        entries.writerow(ENTRY_COLUMNS)
        sentences.writerow(SENTENCE_COLUMNS)
        key.writerow(["entry_code", "model", "scenario", "language", "run_id"])
        for number, record in enumerate(chosen, start=1):
            code = f"E{number:03d}"
            scenario = scenarios[record["scenario"]]
            entry = record["entry"]
            back = entry.get("back_translation") or []
            draft_prompt = next((p["prompt"] for p in record.get("prompts", []) if p["title"] == "Draft"), "")
            missing = ""
            if scores is not None:
                score = scores.get((record["scenario"], record["language"], record["model"]), {})
                missing = "; ".join(f["fact"] for f in score.get("facts", [])
                                    if f["kind"] == "must_contain" and not f["ok"])
            entries.writerow([
                code, record["scenario"], record["language"], record["dictation"],
                scenario["dictation"]["de"], _context(record["visit"], seed, draft_prompt),
                "\n".join(f"{i}. [{s['section']}] {s['text']}" for i, s in enumerate(entry["sentences"], start=1)),
                "\n".join(f"{i}. {line}" for i, line in enumerate(back, start=1)) or "(none: German only)",
                missing, "", "", "", "", "", "",
            ])
            for i, s in enumerate(entry["sentences"], start=1):
                sentences.writerow([
                    code, i, s["section"], s["text"], "yes" if s["preliminary"] else "no",
                    "; ".join(f"{r['kind']}" for r in s["sources"]),
                    " | ".join(_source_text(r, record, seed) for r in s["sources"]),
                    back[i - 1] if i - 1 < len(back) else "", "", "", "", "",
                ])
            key.writerow([code, record["model"], record["scenario"], record["language"], manifest["run_id"]])
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", help="run folder, e.g. evaluation/runs/2026-12-10")
    parser.add_argument("--size", choices=["minimum", "full"], default="minimum")
    args = parser.parse_args()
    path = Path(args.run)
    if not path.is_absolute():
        path = REPO_DIR / path
    results_file = REPORTS_DIR / json.loads((path / "manifest.json").read_text())["run_id"] / "results.json"
    scores = None
    if results_file.exists():
        drafts = json.loads(results_file.read_text(encoding="utf-8"))["drafts"]
        scores = {(d["scenario"], d["language"], d["model"]): d for d in drafts}
    print(f"sample in {write(path, size=args.size, scores=scores)}")


if __name__ == "__main__":
    sys.exit(main())
