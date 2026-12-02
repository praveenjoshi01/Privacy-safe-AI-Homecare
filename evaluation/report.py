"""Write the comparison report (outcome BO7).

    cd backend
    uv run python ../evaluation/report.py evaluation/runs/<run-id> [--speech evaluation/reports/speech-<date>]

Reads `reports/<run-id>/results.json` (from score.py), the run's manifest,
the speech check, the price table (prices.yaml) and, when the rater has
filled them in, the expert sheets with their key. Writes
`reports/<run-id>/report.md`: one table per measure of docs/SPEC.md
section 4, per model, per language and per error type; the speech check;
the limits; and a recommendation whose wording follows from the numbers.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml
from common import EVALUATION_DIR, REPO_DIR, REPORTS_DIR

TRAPS = ["negation", "direction", "number", "unit", "side", "medication", "time", "conflict"]
HOSTED = {"claude"}  # adapters whose model runs outside this machine
PENDING = "pending"


def _table(header: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join("–" if v is None else str(v) for v in row) + " |" for row in rows]
    return lines + [""]


def _pct(part: float, whole: float) -> str | None:
    return None if not whole else f"{100 * part / whole:.1f}"


# --- human ratings -----------------------------------------------------------


def expert_ratings(run_reports: Path) -> dict[str, dict[str, Any]] | None:
    """Per model, from the filled sheets. None when nothing has been rated yet."""
    entries = run_reports / "expert" / "expert_sheet_entries.csv"
    sentences = run_reports / "expert" / "expert_sheet_sentences.csv"
    key = run_reports / "expert_key" / "key.csv"
    if not (entries.exists() and sentences.exists() and key.exists()):
        return None
    model_of = {r["entry_code"]: r["model"] for r in csv.DictReader(key.open(encoding="utf-8"))}
    out: dict[str, dict[str, Any]] = defaultdict(lambda: defaultdict(list))
    rated = False
    for r in csv.DictReader(entries.open(encoding="utf-8")):
        m = model_of[r["entry_code"]]
        if r["german_quality_1_5"].strip():
            rated = True
            out[m]["german"].append(int(r["german_quality_1_5"]))
        if r["translation_fidelity_1_5"].strip():
            out[m]["fidelity"].append(int(r["translation_fidelity_1_5"]))
        if r["missing_confirmed"].strip():
            out[m]["missing"].append(len([x for x in r["missing_confirmed"].split(";") if x.strip()]))
        elif r["german_quality_1_5"].strip():
            out[m]["missing"].append(0)
        if r["would_approve"].strip():
            out[m]["approve"].append(r["would_approve"].strip())
    for r in csv.DictReader(sentences.open(encoding="utf-8")):
        m = model_of[r["entry_code"]]
        if r["supported"].strip():
            rated = True
            out[m]["supported"].append(r["supported"].strip())
            out[m]["source_correct"].append(r["source_correct"].strip())
            if r["supported"].strip() == "no":
                out[m]["unsupported_relevant"].append(r["clinically_relevant"].strip() == "yes")
    return {m: dict(v) for m, v in out.items()} if rated else None


# --- the report ----------------------------------------------------------------


def build(run_folder: Path, speech_folder: Path | None = None, reports_dir: Path = REPORTS_DIR) -> Path:
    manifest = json.loads((run_folder / "manifest.json").read_text(encoding="utf-8"))
    run_reports = reports_dir / manifest["run_id"]
    results = json.loads((run_reports / "results.json").read_text(encoding="utf-8"))
    prices = yaml.safe_load((EVALUATION_DIR / "prices.yaml").read_text(encoding="utf-8")) or {}
    human = expert_ratings(run_reports)
    models = sorted(results["by_model"])
    by_model, by_lang, by_trap = results["by_model"], results["by_model_language"], results["by_model_trap"]
    languages = sorted({lang for m in models for lang in by_lang[m]})
    drafts = results["drafts"]
    hosted = {m for m, v in manifest["models"].items() if v.get("adapter") in HOSTED}

    out: list[str] = [f"# Model comparison report: run {manifest['run_id']}", ""]
    out += [
        "> **PROVISIONAL.** " + (
            "Human ratings are pending: every measure below is automatic. "
            if human is None else "Human ratings are included for the rated sample. ")
        + "The dictations were written by an AI and reviewed by another AI, not by native-speaking nurses. See \"Limits\".",
        "",
        f"Models: {', '.join(f'`{m}`' for m in models)}. "
        f"Run started {manifest.get('started', '?')}, commit `{manifest.get('commit', '?')}`, machine `{manifest.get('machine', '?')}`.",
        "",
    ]
    skipped = {m: v["skipped"] for m, v in manifest["models"].items() if v.get("skipped")}
    if skipped:
        out += ["Not run: " + "; ".join(f"`{m}` ({why})" for m, why in skipped.items()) + ".", ""]

    def per_language(key: str, title: str) -> None:
        out.extend([f"**{title}, by language**", ""])
        out.extend(_table(["Language", *models], [[lang, *[by_lang[m].get(lang, {}).get(key) for m in models]] for lang in languages]))

    def per_trap(field: str, title: str) -> None:
        traps = [t for t in TRAPS if any(t in by_trap[m] for m in models)]
        out.extend([f"**{title}, by error type**", ""])
        out.extend(_table(["Error type", *models], [[t, *[by_trap[m].get(t, {}).get(field) for m in models]] for t in traps]))

    # 1. Invented facts
    out += ["## 1. Invented facts", "",
            "Statements with no support in the input. Automatic signals: a forbidden fact present (a flipped "
            "negation, direction, side, number ...), a number that is in neither the dictation nor the context, "
            "and sentences the source check removed before the nurse saw them. Only the expert decides what counts.", ""]
    out += _table(["Measure", *models], [
        ["Forbidden facts present", *[by_model[m]["forbidden_hits"] for m in models]],
        ["Drafts with a number not in the input", *[by_model[m]["unknown_number_drafts"] for m in models]],
        ["Sentences removed by the source check", *[by_model[m]["rejected_sentences"] for m in models]],
        ["Unsupported sentences, expert", *[_human(human, m, "supported", lambda v: f"{v.count('no')}/{len(v)}") for m in models]],
        ["of these clinically relevant, expert", *[_human(human, m, "unsupported_relevant", lambda v: sum(v)) for m in models]],
    ])
    per_language("forbidden_hits", "Forbidden facts present")
    per_trap("forbidden_hits", "Forbidden facts present / checked")

    # 2. Missing facts
    out += ["## 2. Missing facts", "", "Required facts the patterns did not find (a correct paraphrase can be missed; the expert confirms).", ""]
    out += _table(["Measure", *models], [
        ["Required facts found, %", *[by_model[m]["required_found_pct"] for m in models]],
        ["Required facts missed", *[by_model[m]["required_missed"] for m in models]],
        ["Missing facts per entry, expert", *[_human(human, m, "missing", lambda v: f"{statistics.mean(v):.2f}") for m in models]],
    ])
    per_language("required_found_pct", "Required facts found, %")
    per_trap("required_found", "Required facts found / checked")

    # 3. Source accuracy
    out += ["## 3. Source accuracy", "",
            "Whether a sentence's named source supports it. Code can check sentences that cite a finding (they must "
            "be about that finding) and the preliminary mark (decision G6); the rest is the expert's.", ""]
    out += _table(["Measure", *models], [
        ["Finding citations off-topic (wrong/checked)", *[by_model[m]["finding_sources_wrong"] for m in models]],
        ["G6 mark errors", *[by_model[m]["g6_violations"] for m in models]],
        ["Drafts showing an id to the nurse", *[by_model[m].get("ids_shown_drafts") for m in models]],
        ["Drafts naming the client by the wrong gender", *[by_model[m].get("wrong_gender_drafts") for m in models]],
        ["Drafts with a sentence resting on an open task", *[by_model[m].get("task_sentence_drafts") for m in models]],
        ["Source supports the sentence, expert, %", *[_human(human, m, "source_correct", lambda v: _pct(v.count("yes"), len(v))) for m in models]],
    ])

    # 4. German quality
    out += ["## 4. German quality", "", "Rated by a German-speaking nurse, 1 to 5. No automatic measure.", ""]
    out += _table(["Measure", *models], [
        ["Mean rating, expert", *[_human(human, m, "german", lambda v: f"{statistics.mean(v):.2f} (n={len(v)})") for m in models]],
        ["Would approve as is, expert", *[_human(human, m, "approve", lambda v: f"{v.count('as is')}/{len(v)}") for m in models]],
    ])

    # 5. Translation fidelity
    out += ["## 5. Translation fidelity", "",
            "Does the version in the nurse's language say what was dictated? chrF compares it with the dictation "
            "(0 to 100, a rough signal only); the native speaker's rating decides.", ""]
    out += _table(["Measure", *models], [
        ["chrF, back-translation against dictation", *[by_model[m]["chrf_mean"] for m in models]],
        ["Drafts with an incomplete version", *[by_model[m]["back_translation_incomplete"] for m in models]],
        ["Mean rating, native speaker", *[_human(human, m, "fidelity", lambda v: f"{statistics.mean(v):.2f} (n={len(v)})") for m in models]],
    ])
    per_language("chrf_mean", "chrF")
    out.append("")
    per_language("wrong_gender_drafts", "Drafts naming the client by the wrong gender")

    # 6. Valid output
    out += ["## 6. Valid output", "", "Replies that matched the required shape the first time, and drafts that failed.", ""]
    out += _table(["Measure", *models], [
        ["Valid first time, % of calls", *[by_model[m]["valid_first_time_pct"] for m in models]],
        ["Failed drafts", *[f"{by_model[m]['failed']}/{by_model[m]['drafts']}" for m in models]],
        ["of these refused by the model", *[by_model[m].get("refused", 0) for m in models]],
    ])

    # 7. Speed
    out += ["## 7. Speed", "", "Seconds per draft (drafting plus the version in the nurse's language), on this machine or over the API.", ""]
    out += _table(["Measure", *models], [
        ["Median", *[by_model[m]["seconds_median"] for m in models]],
        ["90th percentile", *[by_model[m]["seconds_p90"] for m in models]],
    ])
    per_language("seconds_median", "Median seconds")

    # 8. Cost
    out += ["## 8. Cost", "", "Tokens per draft for every model; money for the hosted model only.", ""]
    cost_rows = [["Input tokens per draft", *[by_model[m]["tokens_in_mean"] for m in models]],
                 ["Output tokens per draft", *[by_model[m]["tokens_out_mean"] for m in models]]]
    money = []
    for m in models:
        price = prices.get(m) or {}
        if m not in hosted:
            money.append("0 (local)")
        elif price.get("input_per_million_usd") is None:
            money.append("price not set (prices.yaml)")
        else:
            usd = (by_model[m]["tokens_in_mean"] * price["input_per_million_usd"]
                   + by_model[m]["tokens_out_mean"] * price["output_per_million_usd"]) / 1e6
            money.append(f"{usd:.4f} USD")
    out += _table(["Measure", *models], [*cost_rows, ["Cost per draft", *money]])
    for m in sorted(hosted & set(models)):
        price = prices.get(m) or {}
        if price.get("input_per_million_usd") is not None:
            out += [f"Price for `{m}`: {price['input_per_million_usd']} USD per million input and "
                    f"{price['output_per_million_usd']} USD per million output tokens; source: {price.get('source')} "
                    f"({price.get('date')}). **Check it against the public price page before quoting a cost.**", ""]

    # Speech
    out += ["## Speech recognition", ""]
    if speech_folder and (speech_folder / "results.json").exists():
        rows = json.loads((speech_folder / "results.json").read_text(encoding="utf-8"))
        speech_models = sorted({r["model"] for r in rows})
        langs = sorted({r["language"] for r in rows})
        out += [f"From `{speech_folder.relative_to(REPO_DIR)}` (synthetic voices). It ran before 15 dictations were "
                "corrected after the Reviewer's phase 1 and was not repeated: the corrections change wording "
                "(word order, a verb, a closer synonym), not the numbers, sides, negations or the critical sentences "
                "the check is about, so its conclusions stand. Median word error rate:", ""]
        out += _table(["Language", *speech_models], [
            [lang, *[f"{statistics.median(r['wer'] for r in rows if r['model'] == s and r['language'] == lang):.2f}" for s in speech_models]]
            for lang in langs])
        lost = [[r["model"], r["sample"], ", ".join(r["critical_lost"])] for r in rows if r["critical_lost"]]
        if lost:
            out += ["Critical words lost:", ""] + _table(["Model", "Sample", "Lost"], lost)
    else:
        out += ["No speech check given.", ""]

    # Limits
    out += ["## Limits", "",
            "- **The dictations** were written by an AI (the Tester session) and reviewed by another AI (the Reviewer session); no native-speaking nurse has checked them. Results in a language can be no better than its dictations.",
            "- **The scoring patterns** are regular expressions. They were checked against probe sentences and real drafts, but a correct paraphrase can still be missed, and the expert sheets exist for that reason.",
            f"- **The sample** rated by people: {_sample_note(run_reports, human)}.",
            "- **Speech** was checked with synthetic voices (macOS `say`), which are clearer than real nurses; Bosnian and Serbian were spoken by the Croatian voice.",
            "- **Repeatability:** the local models run with temperature 0 and a fixed seed. "
            + ("`claude-opus-5-5` accepts no temperature or seed, so its results can differ from run to run. " if any(m.startswith("claude") for m in models) else "")
            + "Each draft was made once.",
            "- **Context dates:** fixed before this run (defect D4): a finding whose period starts after the visit no longer reaches that visit's draft. Every scenario gets exactly the finding its rules name.",
            "- **Speed** depends on what else the machine was doing; other sessions used the local models during the runs.",
            "- **Scoring changed after results were seen.** After each model ran, the flagged facts were read; where a correct wording had been missed or misread, the pattern was widened (each probed with a correct and a wrong sentence), and two scorer bugs were fixed (dates and clock times read as numbers). A new measure, the client's gender, was added after the first model. All changes are listed in `evaluation/README.md` and apply to every model, because scoring is redone from the saved drafts; no draft was made again. Facts the models really got wrong were left counted.",
            "- **One reviewer is a Claude model** and one compared model is Claude; the human rating is the check on that.",
            ""]

    # Recommendation
    out += ["## Recommendation", ""] + recommendation(models, by_model, human, hosted) + [""]
    path = run_reports / "report.md"
    path.write_text("\n".join(out), encoding="utf-8")
    return path


def _human(human: dict[str, dict[str, Any]] | None, model: str, key: str, fmt: Any) -> Any:
    if human is None:
        return PENDING
    values = human.get(model, {}).get(key)
    return fmt(values) if values else PENDING


def _sample_note(run_reports: Path, human: dict[str, Any] | None) -> str:
    sheet = run_reports / "expert" / "expert_sheet_entries.csv"
    if not sheet.exists():
        return "no sample written yet"
    n = sum(1 for _ in csv.reader(sheet.open(encoding="utf-8"))) - 1
    return f"{n} entries written to the expert sheets; " + ("rated" if human else "not rated yet")


def recommendation(models: list[str], by_model: dict[str, Any], human: Any, hosted: set[str]) -> list[str]:
    """Wording that follows from the numbers, so it cannot say more than they do."""
    usable = [m for m in models if by_model[m]["drafts"] > by_model[m]["failed"]]
    if len(usable) < 2:
        return ["Only one model produced drafts, so there is nothing to compare. No recommendation."]

    def danger(m: str) -> int:  # errors that would mislead the next nurse
        s = by_model[m]
        return s["forbidden_hits"] + s["unknown_number_drafts"] + s["g6_violations"]

    ranked = sorted(usable, key=lambda m: (danger(m), -(by_model[m]["required_found_pct"] or 0),
                                           -(by_model[m]["valid_first_time_pct"] or 0)))
    best, second = ranked[0], ranked[1]
    lines = []
    for m in ranked:
        s = by_model[m]
        lines.append(f"- `{m}`: {danger(m)} misleading-error signals (forbidden facts {s['forbidden_hits']}, "
                     f"unknown numbers {s['unknown_number_drafts']}, mark errors {s['g6_violations']}); "
                     f"{s['required_found_pct']} % of required facts found; "
                     f"{s['valid_first_time_pct']} % valid first time; median {s['seconds_median']} s per draft; "
                     f"ids shown to the nurse in {s.get('ids_shown_drafts', 0)} drafts; client named by the wrong "
                     f"gender in {s.get('wrong_gender_drafts', 0)} drafts.")
    lines.append("")
    gap_danger = danger(second) - danger(best)
    gap_found = (by_model[best]["required_found_pct"] or 0) - (by_model[second]["required_found_pct"] or 0)
    if gap_danger == 0 and abs(gap_found) < 2:
        verdict = (f"On the automatic measures `{best}` and `{second}` are level: no difference large enough to "
                   "recommend one. The expert ratings decide.")
    else:
        verdict = (f"On the automatic measures `{best}` does best: {gap_danger} fewer misleading-error signals "
                   f"and {gap_found:+.1f} points of required facts against `{second}`.")
    lines.append(verdict)
    if best in hosted:
        lines.append(f"`{best}` is a hosted model. Using it with real data needs decision G4 (processing agreement, "
                     "retention terms, written approval). Among the local models, the best is "
                     + next((f"`{m}`" for m in ranked if m not in hosted), "none") + ".")
    if human is None:
        lines.append("**This is not yet a recommendation:** the expert ratings are pending, and the dictations are "
                     "not reviewed by native speakers. Read it as the order the automatic checks give.")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", help="run folder, e.g. evaluation/runs/2026-12-10")
    parser.add_argument("--speech", help="speech check folder, e.g. evaluation/reports/speech-2026-12-01")
    args = parser.parse_args()
    run = Path(args.run) if Path(args.run).is_absolute() else REPO_DIR / args.run
    speech = None
    if args.speech:
        speech = Path(args.speech) if Path(args.speech).is_absolute() else REPO_DIR / args.speech
    else:
        found = sorted(REPORTS_DIR.glob("speech-*"))
        speech = found[-1] if found else None
    print(f"report in {build(run, speech)}")


if __name__ == "__main__":
    sys.exit(main())
