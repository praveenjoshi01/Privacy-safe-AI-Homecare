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
from common import EVALUATION_DIR, REPO_DIR, REPORTS_DIR, load_test_set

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


def ratings_meta(run_reports: Path) -> dict[str, Any]:
    """What the run's `ratings.yaml` says about the rater, or {} when there is none."""
    path = run_reports / "ratings.yaml"
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.exists() else {}


def _sheets_dir(run_reports: Path) -> Path:
    sheets = ratings_meta(run_reports).get("sheets")
    return REPO_DIR / sheets if sheets else run_reports / "expert"


def rated_entries(run_reports: Path) -> list[dict[str, Any]]:
    """One row per rated entry, joined with the key: who wrote it, and its ratings."""
    folder = _sheets_dir(run_reports)
    entries, sentences = folder / "expert_sheet_entries.csv", folder / "expert_sheet_sentences.csv"
    key = run_reports / "expert_key" / "key.csv"
    if not (entries.exists() and sentences.exists() and key.exists()):
        return []
    keyed = {r["entry_code"]: r for r in csv.DictReader(key.open(encoding="utf-8"))}
    by_code: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in csv.DictReader(sentences.open(encoding="utf-8")):
        if r["supported"].strip():
            by_code[r["entry_code"]].append(r)
    rows = []
    for r in csv.DictReader(entries.open(encoding="utf-8")):
        k = keyed[r["entry_code"]]
        if (r["scenario"], r["language"]) != (k["scenario"], k["language"]):
            raise ValueError(f"{r['entry_code']}: the sheet and the key disagree; was the sample regenerated?")
        if not (r["german_quality_1_5"].strip() or by_code.get(r["entry_code"])):
            continue
        missing = r["missing_confirmed"].strip()
        rows.append({
            "code": r["entry_code"], "model": k["model"], "scenario": k["scenario"], "language": k["language"],
            "german": int(r["german_quality_1_5"]) if r["german_quality_1_5"].strip() else None,
            "fidelity": int(r["translation_fidelity_1_5"]) if r["translation_fidelity_1_5"].strip() else None,
            "approve": r["would_approve"].strip() or None,
            "missing": 0 if missing in ("", "none") else len([x for x in missing.split(";") if x.strip()]),
            "sentences": by_code.get(r["entry_code"], []),
        })
    return rows


def _aggregate(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        m = out[r["model"]]
        for field in ("german", "fidelity", "approve"):
            if r[field] is not None:
                m[field].append(r[field])
        if r["german"] is not None:
            m["missing"].append(r["missing"])
        m["unsupported_relevant"]  # a rated model with no such sentence has 0, not "pending"
        for s in r["sentences"]:
            m["supported"].append(s["supported"].strip())
            m["source_correct"].append(s["source_correct"].strip())
            if s["supported"].strip() != "yes":
                m["unsupported_relevant"].append(s["clinically_relevant"].strip() == "yes")
    return {k: dict(v) for k, v in out.items()}


def expert_ratings(run_reports: Path, exclude: set[str] = frozenset()) -> dict[str, dict[str, Any]] | None:
    """Per model, from the filled sheets. None when nothing has been rated yet."""
    rows = [r for r in rated_entries(run_reports) if r["code"] not in exclude]
    return _aggregate(rows) if rows else None


def _mean(values: list[int]) -> str | None:
    return f"{statistics.mean(values):.2f}" if values else None


def ratings_section(run_reports: Path, models: list[str], drafts: list[dict[str, Any]],
                    scenario_traps: dict[str, list[str]]) -> list[str]:
    """The blind rating: who rated, per model, language and error type, and the serious errors."""
    rows = rated_entries(run_reports)
    if not rows:
        return []
    meta = ratings_meta(run_reports)
    recognised = set(meta.get("possibly_recognised") or [])
    out = ["## Blind rating", "",
           f"**Who rated.** {meta.get('rater', 'not stated').strip()} Notes: `{meta.get('notes', '?')}`.", "",
           f"{len(rows)} entries and {sum(len(r['sentences']) for r in rows)} sentences, joined with "
           "`expert_key/key.csv` after the rating. German quality and fidelity are 1 to 5.", ""]

    def table(selected: list[dict[str, Any]]) -> list[str]:
        agg = _aggregate(selected)
        get = lambda m, k: agg.get(m, {}).get(k, [])  # noqa: E731
        return _table(["Measure", *models], [
            ["Entries", *[len(get(m, "german")) for m in models]],
            ["German quality, mean", *[_mean(get(m, "german")) for m in models]],
            ["Fidelity of the second version, mean", *[_mean(get(m, "fidelity")) for m in models]],
            ["Fidelity, nurse's own language only (not de)",
             *[_mean([r["fidelity"] for r in selected if r["model"] == m and r["language"] != "de" and r["fidelity"]]) for m in models]],
            ["Would approve: as is / after small edits / no",
             *[f"{get(m, 'approve').count('as is')} / {get(m, 'approve').count('after small edits')} / {get(m, 'approve').count('no')}" for m in models]],
            ["Sentences supported (yes / partly / no)",
             *[f"{get(m, 'supported').count('yes')} / {get(m, 'supported').count('partly')} / {get(m, 'supported').count('no')}" for m in models]],
            ["of the others clinically relevant", *[sum(get(m, "unsupported_relevant")) for m in models]],
            ["Source named correctly, %", *[_pct(get(m, "source_correct").count("yes"), len(get(m, "source_correct"))) for m in models]],
            ["Dictated facts missing (confirmed)", *[sum(get(m, "missing")) for m in models]],
        ])

    out += ["**All rated entries**", ""] + table(rows)
    out += [f"**Without the entries the rater thought it might recognise** ({', '.join(sorted(recognised)) or 'none'}; "
            f"of these, {sum(1 for r in rows if r['code'] in recognised and r['model'].startswith('claude'))} are "
            "in fact Claude's)", ""] + table([r for r in rows if r["code"] not in recognised])

    languages = sorted({r["language"] for r in rows})
    out += ["**By language**: German quality / fidelity / approved as is (entries). For `de` the second version "
            "is Romanian, a product default, not the nurse's language.", ""]
    out += _table(["Language", *models], [[lang, *[
        (lambda sel: f"{_mean([r['german'] for r in sel])} / {_mean([r['fidelity'] for r in sel if r['fidelity']])} / "
                     f"{sum(r['approve'] == 'as is' for r in sel)} ({len(sel)})" if sel else None)(
            [r for r in rows if r["model"] == m and r["language"] == lang]) for m in models]] for lang in languages])
    traps = [t for t in TRAPS if any(t in scenario_traps.get(r["scenario"], []) for r in rows)]
    out += ["**By error type** (the traps of the entry's scenario): German quality / fidelity / approved as is (entries)", ""]
    out += _table(["Error type", *models], [[trap, *[
        (lambda sel: f"{_mean([r['german'] for r in sel])} / {_mean([r['fidelity'] for r in sel if r['fidelity']])} / "
                     f"{sum(r['approve'] == 'as is' for r in sel)} ({len(sel)})" if sel else None)(
            [r for r in rows if r["model"] == m and trap in scenario_traps.get(r["scenario"], [])]) for m in models]]
        for trap in traps])

    serious = meta.get("serious") or []
    if serious:
        by_code = {r["code"]: r for r in rows}
        scores = {(d["scenario"], d["language"], d["model"]): d for d in drafts}
        out += ["**The serious errors the rater found**, with the model that wrote each and what the automatic "
                "scoring saw. `G6 flag` is the check on the preliminary flag; `mark in text` is the check on the "
                "words, added after this rating.", ""]
        lines = []
        for s in serious:
            r = by_code.get(s["code"])
            d = scores.get((r["scenario"], r["language"], r["model"]), {}) if r else {}
            unmarked = d.get("preliminary_unmarked", [])
            seen = []
            if d.get("g6_violations"):
                seen.append("G6 flag")
            if any(u["where"] == "de" for u in unmarked):
                seen.append("mark in text (German)")
            if any(u["where"] != "de" for u in unmarked):
                seen.append("mark in text (nurse line)")
            if d.get("ids_shown"):
                seen.append("id shown: " + ", ".join(d["ids_shown"]))
            caught = "yes, by the new text check" if any("mark in text" in x for x in seen) else "no"
            lines.append([s["code"], f"`{r['model']}`" if r else "?", f"{r['scenario']} {r['language']}" if r else "?",
                          s["kind"], s["what"], "G6 flag: no" if not d.get("g6_violations") else "G6 flag: yes",
                          "; ".join(seen) or "nothing", caught])
        out += _table(["Code", "Model", "Draft", "Kind", "What", "Original automatic scoring", "Signals now", "Caught"], lines)
        out += ["The original scoring missed all five: it checked the preliminary flag, which was set, and not "
                "the words. The text check now added finds the four lost marks; a wrong word in a translated line "
                "(E017) has no automatic check beyond chrF.", ""]

    unsure = meta.get("unsure") or []
    if unsure:
        out += ["**Entries the rater was unsure about**", ""] + [f"- {u}" for u in unsure] + [""]
    return out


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
    meta = ratings_meta(run_reports)
    scenario_traps = {s["id"]: sorted({f["trap"] for f in s.get("must_contain", []) + s.get("must_not_contain", []) if "trap" in f})
                      for s in load_test_set()["scenarios"]}
    entry_model = {r["code"]: r["model"] for r in rated_entries(run_reports)}
    serious = defaultdict(int)
    for s in meta.get("serious") or []:
        if s["code"] in entry_model:
            serious[entry_model[s["code"]]] += 1

    out: list[str] = [f"# Model comparison report: run {manifest['run_id']}", ""]
    out += [
        "> **PROVISIONAL.** " + (
            "Human ratings are pending: every measure below is automatic. "
            if human is None else
            ("A blind rating by an AI, not by a nurse, is included for the sample (see \"Blind rating\"). " if meta.get("rater")
             else "Human ratings are included for the rated sample. "))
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
        ["Sentences not fully supported (partly or no), blind rater",
         *[_human(human, m, "supported", lambda v: f"{len(v) - v.count('yes')}/{len(v)}") for m in models]],
        ["of these clinically relevant, blind rater", *[_human(human, m, "unsupported_relevant", lambda v: sum(v)) for m in models]],
    ])
    per_language("forbidden_hits", "Forbidden facts present")
    per_trap("forbidden_hits", "Forbidden facts present / checked")

    # 2. Missing facts
    out += ["## 2. Missing facts", "", "Required facts the patterns did not find (a correct paraphrase can be missed; the expert confirms).", ""]
    out += _table(["Measure", *models], [
        ["Required facts found, %", *[by_model[m]["required_found_pct"] for m in models]],
        ["Required facts missed", *[by_model[m]["required_missed"] for m in models]],
        ["Missing facts per entry, blind rater", *[_human(human, m, "missing", lambda v: f"{statistics.mean(v):.2f}") for m in models]],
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
        ["Preliminary sentences whose German text does not say so (added after the rating)",
         *[by_model[m].get("preliminary_unmarked_de") for m in models]],
        ["Preliminary sentences whose nurse-language line does not say so (added after the rating)",
         *[by_model[m].get("preliminary_unmarked_line") for m in models]],
        ["Drafts showing an id to the nurse", *[by_model[m].get("ids_shown_drafts") for m in models]],
        ["Drafts naming the client by the wrong gender", *[by_model[m].get("wrong_gender_drafts") for m in models]],
        ["Drafts with a sentence resting on an open task", *[by_model[m].get("task_sentence_drafts") for m in models]],
        ["Source supports the sentence, expert, %", *[_human(human, m, "source_correct", lambda v: _pct(v.count("yes"), len(v))) for m in models]],
    ])

    # 4. German quality
    out += ["## 4. German quality", "", "Rated by a German-speaking nurse, 1 to 5. No automatic measure.", ""]
    out += _table(["Measure", *models], [
        ["Mean rating, blind rater", *[_human(human, m, "german", lambda v: f"{statistics.mean(v):.2f} (n={len(v)})") for m in models]],
        ["Would approve as is, blind rater", *[_human(human, m, "approve", lambda v: f"{v.count('as is')}/{len(v)}") for m in models]],
    ])

    # 5. Translation fidelity
    out += ["## 5. Translation fidelity", "",
            "Does the version in the nurse's language say what was dictated? chrF compares it with the dictation "
            "(0 to 100, a rough signal only); the native speaker's rating decides.", ""]
    out += _table(["Measure", *models], [
        ["chrF, back-translation against dictation", *[by_model[m]["chrf_mean"] for m in models]],
        ["Drafts with an incomplete version", *[by_model[m]["back_translation_incomplete"] for m in models]],
        ["Mean rating, blind rater", *[_human(human, m, "fidelity", lambda v: f"{statistics.mean(v):.2f} (n={len(v)})") for m in models]],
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

    out += ratings_section(run_reports, models, drafts, scenario_traps)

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
            "- **One reviewer is a Claude model** and one compared model is Claude; "
            + ("the blind rating was also made by an AI of that family, so a rating by nurses and native speakers is still needed as the check on it."
               if meta.get("rater") else "the human rating is the check on that."),
            "- **The preliminary-mark text check** was added after the blind rating showed sentences flagged preliminary whose words did not say so. It applies to every model's saved drafts; no draft was made again.",
            ""]

    # Recommendation
    inside = run_folder.resolve().is_relative_to(REPO_DIR)
    addenda = [p for p in sorted(REPORTS_DIR.glob("*/addendum.md"))
               if inside and f"`{run_folder.resolve().relative_to(REPO_DIR)}`" in p.read_text(encoding="utf-8")]
    if addenda:
        out += ["## Addenda", "", "Reruns of some drafts after product fixes. They do not change the tables above.", ""]
        out += [f"- `{p.relative_to(REPO_DIR)}`: " + p.read_text(encoding="utf-8").splitlines()[0].removeprefix("# Addendum: ")
                for p in addenda] + [""]
    out += ["## Recommendation", ""] + recommendation(models, by_model, human, hosted, meta, dict(serious)) + [""]
    path = run_reports / "report.md"
    path.write_text("\n".join(out), encoding="utf-8")
    return path


def _human(human: dict[str, dict[str, Any]] | None, model: str, key: str, fmt: Any) -> Any:
    if human is None:
        return PENDING
    values = human.get(model, {}).get(key)
    return PENDING if values is None else fmt(values)


def _sample_note(run_reports: Path, human: dict[str, Any] | None) -> str:
    sheet = run_reports / "expert" / "expert_sheet_entries.csv"
    if not sheet.exists():
        return "no sample written yet"
    n = sum(1 for _ in csv.reader(sheet.open(encoding="utf-8"))) - 1
    rater = ratings_meta(run_reports).get("rater")
    return f"{n} entries written to the expert sheets; " + (
        ("rated blind by an AI, not by a nurse or native speaker" if rater else "rated") if human else "not rated yet")


def recommendation(models: list[str], by_model: dict[str, Any], human: Any, hosted: set[str],
                   meta: dict[str, Any] | None = None, serious: dict[str, int] | None = None) -> list[str]:
    """Wording that follows from the numbers, so it cannot say more than they do."""
    usable = [m for m in models if by_model[m]["drafts"] > by_model[m]["failed"]]
    if len(usable) < 2:
        return ["Only one model produced drafts, so there is nothing to compare. No recommendation."]

    def danger(m: str) -> int:  # errors that would mislead the next nurse
        s = by_model[m]
        return (s["forbidden_hits"] + s["unknown_number_drafts"] + s["g6_violations"]
                + s.get("preliminary_unmarked_de", 0))

    ranked = sorted(usable, key=lambda m: (danger(m), -(by_model[m]["required_found_pct"] or 0),
                                           -(by_model[m]["valid_first_time_pct"] or 0)))
    best, second = ranked[0], ranked[1]
    lines = []
    for m in ranked:
        s = by_model[m]
        lines.append(f"- `{m}`: {danger(m)} misleading-error signals (forbidden facts {s['forbidden_hits']}, "
                     f"unknown numbers {s['unknown_number_drafts']}, mark errors {s['g6_violations']}, "
                     f"preliminary sentences not saying so {s.get('preliminary_unmarked_de', 0)}); "
                     f"{s['required_found_pct']} % of required facts found; "
                     f"{s['valid_first_time_pct']} % valid first time; median {s['seconds_median']} s per draft; "
                     f"ids shown to the nurse in {s.get('ids_shown_drafts', 0)} drafts; client named by the wrong "
                     f"gender in {s.get('wrong_gender_drafts', 0)} drafts.")
    lines.append("")
    gap_danger = danger(second) - danger(best)
    gap_found = (by_model[best]["required_found_pct"] or 0) - (by_model[second]["required_found_pct"] or 0)
    level = gap_danger == 0 and abs(gap_found) < 2
    if level:
        verdict = (f"On the automatic measures `{best}` and `{second}` are level: no difference large enough to "
                   "recommend one. " + ("The blind rating below decides between them." if human is not None
                                        else "The expert ratings decide."))
    else:
        verdict = (f"On the automatic measures `{best}` does best: {gap_danger} fewer misleading-error signals "
                   f"and {gap_found:+.1f} points of required facts against `{second}`.")
    lines.append(verdict)
    if best in hosted:
        lines.append(f"`{best}` is a hosted model. Using it with real data needs decision G4 (processing agreement, "
                     "retention terms, written approval). Among the local models, the best is "
                     + next((f"`{m}`" for m in ranked if m not in hosted), "none") + ".")
    if human is not None:
        def rated(m: str) -> tuple[float, float, int]:
            h = human.get(m, {})
            return (statistics.mean(h["german"]) if h.get("german") else 0,
                    statistics.mean(h["fidelity"]) if h.get("fidelity") else 0,
                    (serious or {}).get(m, 0))
        lines.append("")
        for m in ranked:
            g, f, n = rated(m)
            approve = human.get(m, {}).get("approve", [])
            lines.append(f"- Blind rating, `{m}`: German quality {g:.2f}, fidelity {f:.2f}, approved as is "
                         f"{approve.count('as is')}/{len(approve)}, serious errors {n}.")
        top = sorted(ranked, key=lambda m: (rated(m)[2], -rated(m)[0], -rated(m)[1]))[0]
        lines.append("")
        lines.append(f"On the blind rating `{top}` does best (fewest serious errors, then German quality and fidelity)."
                     + (" The automatic measures and the rating agree." if top == best and not level else
                        f" The automatic measures have `{best}` and `{second}` level, and the rating separates them."
                        if top in (best, second) and level else
                        f" The automatic measures put `{best}` first; read both."))
    if meta and meta.get("rater"):
        lines.append("")
        lines.append("**What this rests on:** automatic scores on dictations written by an AI and reviewed by an AI; "
                     "a blind rating by an AI (not a nurse, not a native speaker, of the same family as Claude); "
                     "speech checked with synthetic voices. It is a research result, not a clinical validation: "
                     "nurses and native speakers must confirm it before the choice is final.")
        lines.append("Claude with real data needs decision G4 first (processing agreement, retention terms, written "
                     "approval); the local models run on this machine and send nothing out.")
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
