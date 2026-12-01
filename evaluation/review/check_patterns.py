"""Check the scoring patterns of the test set against probe sentences.

Written by the Reviewer (an AI session). Reads only; changes nothing.

Run from the repository root (needs PyYAML, nothing else):

    python3 evaluation/review/check_patterns.py

For every probe in pattern-probes.yaml it reports whether the CURRENT
patterns (evaluation/test_set/scenarios.yaml) and the PROPOSED patterns
(proposed-corrections.yaml) give the expected answer. It also checks that
every proposed pattern list keeps the Tester's own rule: each required fact
is found in the German dictation, and no forbidden fact is.

Exit code 1 if a proposed pattern fails a probe or breaks the Tester's rule.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
TEST_SET = HERE.parent / "test_set" / "scenarios.yaml"


def load(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def hits(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def main() -> int:
    scenarios = {s["id"]: s for s in load(TEST_SET)["scenarios"]}
    corrections = load(HERE / "proposed-corrections.yaml")
    probes = load(HERE / "pattern-probes.yaml")["probes"]

    current: dict[tuple[str, str, str], list[str]] = {}
    from_finding: set[tuple[str, str, str]] = set()
    for sid, scenario in scenarios.items():
        for kind in ("must_contain", "must_not_contain"):
            for fact in scenario.get(kind, []):
                current[(sid, kind, fact["fact"])] = fact["any"]
                if fact.get("from") == "finding":
                    from_finding.add((sid, kind, fact["fact"]))

    proposed = dict(current)
    problems: list[str] = []

    for item in corrections["patterns"]:
        key = (item["scenario"], item["list"], item["fact"])
        if key not in current:
            problems.append(f"unknown fact in corrections: {key}")
            continue
        if current[key] != item["current"]:
            problems.append(f"'current' in corrections differs from the test set: {key}")
        proposed[key] = item["proposed"]
    for item in corrections.get("new_facts", []):
        key = (item["scenario"], item["list"], item["entry"]["fact"])
        if key in current:
            problems.append(f"new fact already exists: {key}")
        proposed[key] = item["entry"]["any"]

    # The dictation texts quoted as 'current' must be the ones in the test set.
    for item in corrections["dictations"]:
        actual = scenarios[item["scenario"]]["dictation"][item["language"]]
        if actual != item["current"]:
            problems.append(f"dictation 'current' differs: {item['scenario']} {item['language']}")

    # The Tester's rule, applied to the proposed patterns.
    for (sid, kind, fact), patterns in proposed.items():
        for p in patterns:
            try:
                re.compile(p, re.IGNORECASE)
            except re.error as exc:
                problems.append(f"does not compile: {sid} {fact}: {p} ({exc})")
        german = scenarios[sid]["dictation"]["de"]
        found = hits(patterns, german)
        if kind == "must_contain" and not found and (sid, kind, fact) not in from_finding:
            problems.append(f"proposed required fact not found in the German dictation: {sid} / {fact}")
        if kind == "must_not_contain" and found:
            problems.append(f"proposed forbidden fact matches the German dictation: {sid} / {fact}")

    rows = []
    fixed = still_bad = current_bad = 0
    for probe in probes:
        key = (probe["scenario"], probe["list"], probe["fact"])
        if key not in current and key not in proposed:
            problems.append(f"probe for unknown fact: {key}")
            continue
        for label in ("correct", "wrong"):
            for sentence in probe.get(label, []):
                # A correct sentence should match a required fact and not a forbidden one.
                expected = (probe["list"] == "must_contain") == (label == "correct")
                now = hits(current.get(key, []), sentence)
                new = hits(proposed[key], sentence)
                if now != expected:
                    current_bad += 1
                if new != expected:
                    still_bad += 1
                    problems.append(f"proposed pattern gives the wrong answer: {key} on {sentence!r}")
                elif now != expected:
                    fixed += 1
                rows.append((key, label, sentence, expected, now, new))

    print("scenario | list | fact | probe | sentence | current | proposed")
    for (sid, kind, fact), label, sentence, expected, now, new in rows:
        mark = lambda got: "ok" if got == expected else "WRONG"  # noqa: E731
        print(f"{sid} | {kind} | {fact} | {label} | {sentence} | {mark(now)} | {mark(new)}")

    print()
    print(f"probe sentences: {len(rows)}")
    print(f"wrong answer with the current patterns: {current_bad}")
    print(f"of these, right with the proposed patterns: {fixed}")
    print(f"wrong answer with the proposed patterns: {still_bad}")
    print(f"pattern lists changed: {len(corrections['patterns'])}, new facts: {len(corrections.get('new_facts', []))}")
    if problems:
        print("\nPROBLEMS:")
        for p in problems:
            print(" -", p)
        return 1
    print("\nNo problems: every proposed list compiles, keeps the Tester's rule and passes its probes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
