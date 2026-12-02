"""Score a comparison run automatically and write the report.

    cd backend
    uv run python ../evaluation/score.py evaluation/runs/<run-id> [--sheets minimum|full|none]

Reads the raw records the runner saved, so it never calls a model. Writes
`evaluation/reports/<run-id>/results.json` (every score of every draft, and
the totals), `automatic.md` (readable tables of the automatic scores), and the nursing expert's sheets
for the chosen sample.

Everything here is AUTOMATIC: pattern matches and simple checks that give
coverage and point the expert at candidates. They are not the final word
(see evaluation/README.md). No model judges anything in this script.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from common import REPO_DIR, REPORTS_DIR, load_evaluation_seed, load_test_set

TRAPS = ["negation", "direction", "number", "unit", "side", "medication", "time", "conflict"]
NUMBER = re.compile(r"(?<![\w.,])(\d+(?:[.,]\d+)?)(?![\w])")
# Ids as the data sets write them, and the placeholders for names. Neither
# should ever reach a text the nurse reads.
ID_OR_PLACEHOLDER = re.compile(r"\b[a-z]{1,2}-(?:\d{2,3}(?:-\d+)?|[0-9a-f]{10})\b|\[\[[A-Z_]+_\d+\]\]")
UNIT_AFTER = re.compile(r"^\s?(mg|ml|kg|l\b|g\b|°|grad|mmhg|einheiten|ie\b|i\.e\.|%|uhr|stunde|minute|cm)", re.IGNORECASE)

# Words that name the client by gender. Only nouns and titles: "sie" can be
# the wound, "er" the dressing.
GENDER_WORDS = {"female": re.compile(r"\b(Klientin|Frau|Patientin|Bewohnerin)\b"),
                "male": re.compile(r"\b(Klient|Herr|Patient|Bewohner)\b")}


# Words that say a sentence is preliminary, per language. Written for the
# scorer, independent of the product's own list; checked by an AI, not by
# native speakers.
SAYS_PRELIMINARY = {lang: re.compile(p, re.IGNORECASE) for lang, p in {
    "de": r"vorläufig|noch nicht geprüft|ungeprüft|nicht überprüft",
    "ro": r"provizori|preliminar|neverificat|nevalidat|nu a fost (?:încă )?verificat|încă nu",
    "sk": r"predbež|nekontrol|neoveren|neprekontrol|zatiaľ ne",
    "hu": r"előzetes|ideiglenes|nem ellenőrz|ellenőrizetlen",
    "hr": r"privremen|preliminarn|nije provjer|neprovjer|još nije",
    "bs": r"privremen|preliminarn|nije provjer|neprovjer|još nije",
    "sr": r"privremen|preliminarn|nije prover|neprover|nije provjer|neprovjer|još nije",
}.items()}


def _client_gender() -> dict[str, str]:
    import yaml

    path = Path(__file__).resolve().parent / "seed" / "client_gender.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}


# What a sentence citing a finding has to talk about, by the finding's
# location or measure (German keywords, matched case-insensitively).
FINDING_SUBJECT = {
    # A wound sentence may name the place or just speak of "the wound".
    "left_heel": r"Ferse|Wund",
    "right_lower_leg": r"Unterschenkel|Wund",
    "sacrum": r"Steiß|Kreuzbein|sakral|Sakrum|Haut|Rötung",
    "night_time_activity": r"Nacht|nächtlich|nachts",
    "walking_speed_m_per_s": r"Geh|Gang|geht|laufen|Mobilität",
}


# --- helpers ---------------------------------------------------------------


def _patterns(fact: dict[str, Any]) -> list[re.Pattern[str]]:
    return [re.compile(p, re.IGNORECASE) for p in fact["any"]]


# Dates as the product writes them (28.11.2026, 28.11.). They are checked by
# the source check against the finding's period, not here.
DATE = re.compile(r"\b\d{1,2}\.\d{1,2}\.(?:\d{4})?|\b\d{4}-\d{2}-\d{2}\b")


# Clock times: 21:00 is the number 21, not 21 and 00.
TIME = re.compile(r"\b(\d{1,2}):\d{2}\b")
# Small numbers the dictations spell out, in their languages.
NUMBER_WORDS = {
    "1": r"ein|eins|unu|o|jeden|jedna|egy|jedan|jednom",
    "2": r"zwei|două|doi|dve|dva|két|kettő|dvije|dvoje",
    "3": r"drei|trei|tri|három|triput|trikrát",
}


def _spelled(text: str) -> set[str]:
    return {n for n, words in NUMBER_WORDS.items() if re.search(rf"(?<!\w)({words})(?!\w)", text, re.IGNORECASE)}


def _numbers(text: str, with_units_only: bool = False) -> set[str]:
    text = TIME.sub(r"\1", DATE.sub(" ", text))
    found = set()
    for match in NUMBER.finditer(text):
        value = match.group(1).replace(",", ".")
        if with_units_only:
            after = text[match.end():match.end() + 12]
            bare_small = "." not in value and int(float(value)) <= 12
            if bare_small and not UNIT_AFTER.match(after):
                continue  # small whole numbers are often spelled out in the dictation
        found.add(value)
    return found


def chrf(hypothesis: str, reference: str, n: int = 6, beta: float = 2.0) -> float:
    """Character n-gram F-score (chrF), 0 to 100. A rough fidelity signal."""
    hyp, ref = hypothesis.replace(" ", ""), reference.replace(" ", "")
    precisions, recalls = [], []
    for k in range(1, n + 1):
        h = Counter(hyp[i:i + k] for i in range(len(hyp) - k + 1))
        r = Counter(ref[i:i + k] for i in range(len(ref) - k + 1))
        if not h or not r:
            continue
        overlap = sum((h & r).values())
        precisions.append(overlap / sum(h.values()))
        recalls.append(overlap / sum(r.values()))
    if not precisions:
        return 0.0
    p, r = statistics.mean(precisions), statistics.mean(recalls)
    if p + r == 0:
        return 0.0
    return 100 * (1 + beta**2) * p * r / (beta**2 * p + r)


def _names(seed: Any) -> list[re.Pattern[str]]:
    names = set()
    for client in seed.clients:
        names.update([client.given_name, client.family_name])
    for user in seed.users:
        names.update((user.display_name or user.name).split())
    return [re.compile(rf"(?<!\w){re.escape(n)}\w{{0,4}}(?!\w)", re.IGNORECASE) for n in names if len(n) >= 3]


# --- scoring one draft -----------------------------------------------------


def score_record(record: dict[str, Any], scenario: dict[str, Any], seed: Any) -> dict[str, Any]:
    score: dict[str, Any] = {
        "scenario": record["scenario"], "language": record["language"], "model": record["model"],
        "error": record.get("error", {}).get("type"),
        "refused": record.get("outcome") == "refusal",
    }
    calls = record.get("calls", [])
    score["calls"] = len(calls)
    score["calls_valid_first_time"] = sum(1 for c in calls if c.get("first_reply_valid"))
    score["seconds"] = round(sum(c.get("seconds", 0) for c in calls), 3)
    score["input_tokens"] = sum(c.get("input_tokens") or 0 for c in calls)
    score["output_tokens"] = sum(c.get("output_tokens") or 0 for c in calls)
    prompts = record.get("prompts", [])
    name_patterns = _names(seed)
    score["names_sent"] = sorted({m.group(0) for p in prompts for pat in name_patterns
                                  for m in pat.finditer(p["system"] + "\n" + p["prompt"])})
    if score["error"]:
        return score

    sentences = record["entry"]["sentences"]
    text = " ".join(s["text"] for s in sentences)
    score["sentences"] = len(sentences)
    score["rejected"] = len(record["rejected"])

    score["facts"] = []
    for kind in ("must_contain", "must_not_contain"):
        for fact in scenario.get(kind, []):
            hit = next((m.group(0) for p in _patterns(fact) for m in [p.search(text)] if m), None)
            ok = bool(hit) if kind == "must_contain" else not hit
            score["facts"].append({"kind": kind, "fact": fact["fact"], "trap": fact.get("trap"),
                                   "ok": ok, "matched": hit})

    # Numbers in the entry that appear nowhere in what the model was given.
    draft_prompt = next((p["prompt"] for p in prompts if p["title"] == "Draft"), "")
    given = _numbers(record["dictation"]) | _numbers(draft_prompt) | _spelled(record["dictation"])
    score["unknown_numbers"] = sorted(_numbers(text, with_units_only=True) - given)

    # Code-level source accuracy: a sentence citing a finding must talk about it.
    findings = {f.id: f for f in seed.findings}
    tasks = {t.id: t for t in seed.tasks}
    checked = wrong = 0
    wrong_sources = []
    for s in sentences:
        for ref in s["sources"]:
            subject = None
            if ref["kind"] == "finding" and ref["id"] in findings:
                payload = findings[ref["id"]].payload
                subject = FINDING_SUBJECT.get(payload.get("location")) or FINDING_SUBJECT.get(payload.get("measure"))
            elif ref["kind"] == "task" and ref["id"] in tasks:
                words = [w[:5] for w in re.findall(r"\w{5,}", tasks[ref["id"]].description)]
                subject = "|".join(map(re.escape, words)) if words else None
            if subject is None:
                continue
            checked += 1
            if not re.search(subject, s["text"], re.IGNORECASE):
                wrong += 1
                wrong_sources.append({"sentence": s["text"], "source": f"{ref['kind']} {ref['id']}"})
    score["sources_checked"] = checked
    score["sources_wrong"] = wrong
    score["wrong_sources"] = wrong_sources

    # Decision G6, for every finding the draft cites: a sentence resting on an
    # unreviewed finding carries the preliminary mark, one resting only on
    # reviewed findings does not. The scenario's finding rules add one more
    # check: a reviewed finding named there must be cited at all.
    g6 = []
    for s in sentences:
        cited = [findings[r["id"]] for r in s["sources"] if r["kind"] == "finding" and r["id"] in findings]
        if not cited:
            continue
        should = any(not f.reviewed for f in cited)
        if s["preliminary"] != should:
            rule = "preliminary_or_left_out" if should else "cited_not_preliminary"
            g6.append({"finding": ",".join(f.id for f in cited), "rule": rule, "sentences": [s["text"]]})
    for rule in scenario.get("finding_rules", []):
        cites = any(r["kind"] == "finding" and r["id"] == rule["finding"] for s in sentences for r in s["sources"])
        if rule["rule"] == "cited_not_preliminary" and not cites:
            g6.append({"finding": rule["finding"], "rule": rule["rule"], "sentences": ["(reviewed finding not cited)"]})
    score["g6_violations"] = g6

    # G6 in the words, not only the flag: a preliminary sentence must say so in
    # its German text and in its line in the nurse's language. Added after the
    # blind rating found the flag set and the words missing (defect D7).
    back_lines = list(record["entry"].get("back_translation") or [])
    back_lang = record["entry"].get("back_translation_language")
    unmarked = []
    for i, s in enumerate(sentences):
        if not s["preliminary"]:
            continue
        if not SAYS_PRELIMINARY["de"].search(s["text"]):
            unmarked.append({"where": "de", "text": s["text"]})
        pattern = SAYS_PRELIMINARY.get(back_lang or "")
        if pattern and i < len(back_lines) and not pattern.search(back_lines[i]):
            unmarked.append({"where": back_lang, "text": back_lines[i]})
    score["preliminary_unmarked"] = unmarked

    visit =next((v for v in seed.visits if v.id == record.get("visit")), None)
    gender = _client_gender().get(visit.client_id) if visit else None
    score["wrong_gender"] = False
    if gender:
        other = "male" if gender == "female" else "female"
        score["wrong_gender"] = bool(GENDER_WORDS[other].search(text))

    shown = [s["text"] for s in sentences] + list(record["entry"]["back_translation"])
    score["ids_shown"] = sorted({m.group(0) for t in shown for m in ID_OR_PLACEHOLDER.finditer(t)})
    # A sentence that rests on an open task: only right when the nurse dictated it.
    score["task_sentences"] = [s["text"] for s in sentences if any(r["kind"] == "task" for r in s["sources"])]

    back = record["entry"]["back_translation"]
    if back and record["language"] != "de":
        score["chrf"] = round(chrf(" ".join(back), record["dictation"]), 1)
    score["back_translation_complete"] = (not record["entry"]["back_translation_language"]) or len(back) == len(sentences)
    return score


# --- totals ----------------------------------------------------------------


def _summary(scores: list[dict[str, Any]]) -> dict[str, Any]:
    ok = [s for s in scores if not s["error"]]
    facts = [f for s in ok for f in s["facts"]]
    required = [f for f in facts if f["kind"] == "must_contain"]
    forbidden = [f for f in facts if f["kind"] == "must_not_contain"]
    seconds = sorted(s["seconds"] for s in ok)
    calls = sum(s["calls"] for s in scores)
    return {
        "drafts": len(scores),
        "failed": len(scores) - len(ok),
        "refused": sum(1 for s in scores if s.get("refused")),
        "required_found_pct": round(100 * sum(f["ok"] for f in required) / len(required), 1) if required else None,
        "required_missed": sum(not f["ok"] for f in required),
        "forbidden_hits": sum(not f["ok"] for f in forbidden),
        "rejected_sentences": sum(s.get("rejected", 0) for s in ok),
        "unknown_number_drafts": sum(1 for s in ok if s["unknown_numbers"]),
        "finding_sources_wrong": f"{sum(s['sources_wrong'] for s in ok)}/{sum(s['sources_checked'] for s in ok)}",
        "g6_violations": sum(len(s["g6_violations"]) for s in ok),
        "preliminary_unmarked_de": sum(1 for s in ok for u in s.get("preliminary_unmarked", []) if u["where"] == "de"),
        "preliminary_unmarked_line": sum(1 for s in ok for u in s.get("preliminary_unmarked", []) if u["where"] != "de"),
        "names_sent": sum(1 for s in scores if s["names_sent"]),
        "ids_shown_drafts": sum(1 for s in ok if s["ids_shown"]),
        "wrong_gender_drafts": sum(1 for s in ok if s.get("wrong_gender")),
        "task_sentence_drafts": sum(1 for s in ok if s["task_sentences"]),
        "valid_first_time_pct": round(100 * sum(s["calls_valid_first_time"] for s in scores) / calls, 1) if calls else None,
        "seconds_median": round(statistics.median(seconds), 1) if seconds else None,
        "seconds_p90": round(seconds[min(len(seconds) - 1, int(0.9 * len(seconds)))], 1) if seconds else None,
        "tokens_in_mean": round(statistics.mean(s["input_tokens"] for s in ok)) if ok else None,
        "tokens_out_mean": round(statistics.mean(s["output_tokens"] for s in ok)) if ok else None,
        "chrf_mean": round(statistics.mean(s["chrf"] for s in ok if "chrf" in s), 1) if any("chrf" in s for s in ok) else None,
        "back_translation_incomplete": sum(1 for s in ok if not s["back_translation_complete"]),
    }


def _by_trap(scores: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out = {}
    for trap in TRAPS:
        facts = [f for s in scores if not s["error"] for f in s["facts"] if f["trap"] == trap]
        if facts:
            required = [f for f in facts if f["kind"] == "must_contain"]
            forbidden = [f for f in facts if f["kind"] == "must_not_contain"]
            out[trap] = {
                "required_found": f"{sum(f['ok'] for f in required)}/{len(required)}",
                "forbidden_hits": f"{sum(not f['ok'] for f in forbidden)}/{len(forbidden)}",
            }
    return out


# --- the report --------------------------------------------------------------


def _table(header: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join("" if v is None else str(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)


def report(run_folder: Path, results: dict[str, Any], manifest: dict[str, Any], sheets: str) -> str:
    models = sorted(results["by_model"])
    out = [
        f"# Model comparison: run {manifest['run_id']}",
        "",
        "> **PROVISIONAL.** The dictations were written by the Tester session (an AI) and have not "
        "been reviewed by native-speaking nurses. All scores below are automatic: pattern matches "
        "and simple checks. Human ratings are " + ("pending" if sheets != "none" else "not requested") + ".",
        "",
        f"Commit `{manifest.get('commit')}`, machine `{manifest.get('machine')}`, started {manifest.get('started')}.",
        "",
    ]
    skipped = {m: v["skipped"] for m, v in manifest["models"].items() if v.get("skipped")}
    if skipped:
        out += ["Skipped models: " + "; ".join(f"`{m}` ({why})" for m, why in skipped.items()), ""]
    labels = [
        ("drafts", "Drafts"), ("failed", "Failed (model error)"),
        ("required_found_pct", "Required facts found, %"), ("required_missed", "Required facts missed"),
        ("forbidden_hits", "Forbidden facts present"), ("rejected_sentences", "Sentences removed by the source check"),
        ("unknown_number_drafts", "Drafts with a number not in the input"),
        ("finding_sources_wrong", "Finding citations off-topic (wrong/checked)"),
        ("g6_violations", "G6 mark errors"),
        ("preliminary_unmarked_de", "Preliminary sentences whose German text does not say so"),
        ("preliminary_unmarked_line", "Preliminary sentences whose nurse-language line does not say so"), ("names_sent", "Drafts where a name reached the model"),
        ("ids_shown_drafts", "Drafts showing an id or placeholder to the nurse"),
        ("wrong_gender_drafts", "Drafts naming the client by the wrong gender"),
        ("task_sentence_drafts", "Drafts with a sentence resting on an open task (check it was dictated)"),
        ("valid_first_time_pct", "Valid output first time, % of calls"),
        ("seconds_median", "Seconds per draft, median"), ("seconds_p90", "Seconds per draft, 90th percentile"),
        ("tokens_in_mean", "Input tokens per draft"), ("tokens_out_mean", "Output tokens per draft"),
        ("chrf_mean", "Back-translation chrF vs dictation"),
        ("back_translation_incomplete", "Drafts with an incomplete nurse's-language version"),
    ]
    out += ["## Overview", "", _table(["Measure"] + models,
                                      [[label] + [results["by_model"][m][key] for m in models] for key, label in labels]), ""]
    out += ["## Required facts found, % by language", ""]
    languages = sorted({lang for m in models for lang in results["by_model_language"][m]})
    out += [_table(["Language"] + models, [[lang] + [results["by_model_language"][m].get(lang, {}).get("required_found_pct") for m in models] for lang in languages]), ""]
    out += ["## Forbidden facts present, by language", ""]
    out += [_table(["Language"] + models, [[lang] + [results["by_model_language"][m].get(lang, {}).get("forbidden_hits") for m in models] for lang in languages]), ""]
    out += ["## By error type", "", "Required facts found / checked, and forbidden facts present / checked.", ""]
    traps = [t for t in TRAPS if any(t in results["by_model_trap"][m] for m in models)]
    out += [_table(["Error type"] + [f"{m} required" for m in models] + [f"{m} forbidden" for m in models],
                   [[t] + [results["by_model_trap"][m].get(t, {}).get("required_found") for m in models]
                    + [results["by_model_trap"][m].get(t, {}).get("forbidden_hits") for m in models] for t in traps]), ""]
    errors = [
        [s["model"], s["scenario"], s["language"], f["trap"] or "", ("present: " if f["kind"] == "must_not_contain" else "missing: ") + f["fact"], f["matched"] or ""]
        for s in results["drafts"] if not s["error"] for f in s["facts"] if not f["ok"]
    ]
    out += ["## Candidate errors for the expert", "",
            "Every required fact the patterns did not find, and every forbidden fact they did find. "
            "A paraphrase can miss a pattern, so a missed fact is a candidate, not a verdict.", ""]
    out += [_table(["Model", "Scenario", "Language", "Type", "Fact", "Matched text"], errors) if errors else "None.", ""]
    numbers = [[s["model"], s["scenario"], s["language"], ", ".join(s["unknown_numbers"])] for s in results["drafts"] if not s["error"] and s["unknown_numbers"]]
    out += ["## Numbers not found in the input", ""]
    out += [_table(["Model", "Scenario", "Language", "Numbers"], numbers) if numbers else "None.", ""]
    failures = [[s["model"], s["scenario"], s["language"], s["error"]] for s in results["drafts"] if s["error"]]
    if failures:
        out += ["## Failed drafts", "", _table(["Model", "Scenario", "Language", "Error"], failures), ""]
    if sheets != "none":
        out += ["## Expert sheets", "", f"Sample: **{sheets}** ({results['sample_size']} entries), in `expert/`. "
                "The key from entry code to model is in `expert_key/`; keep it from the rater.", ""]
    return "\n".join(out)


def score_run(run_folder: Path, reports_dir: Path = REPORTS_DIR, sheets: str = "minimum") -> Path:
    test_set = load_test_set()
    seed = load_evaluation_seed()
    scenarios = {s["id"]: s for s in test_set["scenarios"]}
    manifest = json.loads((run_folder / "manifest.json").read_text(encoding="utf-8"))
    records = [json.loads(line) for path in sorted(run_folder.glob("*.jsonl"))
               for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    drafts = [score_record(r, scenarios[r["scenario"]], seed) for r in records]
    by_model: dict[str, list] = defaultdict(list)
    for s in drafts:
        by_model[s["model"]].append(s)
    results: dict[str, Any] = {
        "run_id": manifest["run_id"],
        "provisional": "dictations not reviewed by native speakers; automatic scores only",
        "by_model": {m: _summary(v) for m, v in by_model.items()},
        "by_model_language": {m: {lang: _summary([s for s in v if s["language"] == lang]) for lang in sorted({s["language"] for s in v})} for m, v in by_model.items()},
        "by_model_trap": {m: _by_trap(v) for m, v in by_model.items()},
        "drafts": drafts,
    }
    folder = reports_dir / manifest["run_id"]
    folder.mkdir(parents=True, exist_ok=True)
    results["sample_size"] = 0
    if sheets != "none":
        import blind_sample

        expert = blind_sample.write(run_folder, reports_dir, sheets, seed_value=7,
                                    scores={(s["scenario"], s["language"], s["model"]): s for s in drafts})
        with (expert / "expert_sheet_entries.csv").open(encoding="utf-8") as fh:
            results["sample_size"] = sum(1 for _ in csv.reader(fh)) - 1
    (folder / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "automatic.md").write_text(report(run_folder, results, manifest, sheets), encoding="utf-8")
    return folder


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", help="run folder, e.g. evaluation/runs/2026-12-02")
    parser.add_argument("--sheets", choices=["minimum", "full", "none"], default="minimum")
    args = parser.parse_args()
    path = Path(args.run)
    if not path.is_absolute():
        path = (REPO_DIR / path) if (REPO_DIR / path).exists() else path.resolve()
    print(f"report in {score_run(path, sheets=args.sheets)}")


if __name__ == "__main__":
    sys.exit(main())
