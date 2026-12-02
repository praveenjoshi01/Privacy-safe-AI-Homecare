"""Reject draft sentences that have no valid source.

Rule 1 of the spec: this runs in code, before the nurse sees the draft.
Wave 0 skeleton; Developer B owns it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date
from typing import Any

from app.domain.models import Context, Finding, Sentence, SourceKind


@dataclass(frozen=True)
class Rejected:
    sentence: Sentence
    reason: str


@dataclass(frozen=True)
class CheckResult:
    accepted: tuple[Sentence, ...]
    rejected: tuple[Rejected, ...]


def check(
    sentences: tuple[Sentence, ...],
    context: Context,
    sections: list[str],
    nurse_id: str | None = None,
) -> CheckResult:
    """Keep sentences whose every source exists in the context.

    A sentence is rejected when it is empty, names a section that is not in
    the template, has no source, or cites a source that is not in the
    context. Accepted sentences that cite an unreviewed finding are marked
    preliminary (decision G6). `nurse_id` makes that nurse a valid source,
    for sentences typed or edited during review.

    Two more rules, for sentences that cite a finding (the findings are
    structured, so code can check them without a model):
    - every number in the sentence must be in the cited findings (a value,
      a previous value, their difference, or a part of the period dates),
      or in the dictation when the sentence cites it as well;
    - the sentence must not say the opposite of the finding's direction
      (for example "gestiegen" for a value that fell).

    For sentences that cite only the dictation, only the existence of the
    source is proved. Whether the content is faithful is measured by the
    evaluation.
    """
    # A task is not a source for an entry: open tasks reach the next nurse
    # through the handover, and the model is not shown them when drafting.
    # (Tester's defect D3; added by the Lead at the Wave 4 merge.)
    valid = {(kind, id_) for kind, id_ in context.source_ids() if kind is not SourceKind.TASK}
    if nurse_id is not None:
        valid.add((SourceKind.NURSE, nurse_id))

    accepted: list[Sentence] = []
    rejected: list[Rejected] = []
    for sentence in sentences:
        if not sentence.text.strip():
            rejected.append(Rejected(sentence, "empty sentence"))
            continue
        if sentence.section not in sections:
            rejected.append(Rejected(sentence, f"unknown section: {sentence.section!r}"))
            continue
        if not sentence.sources:
            rejected.append(Rejected(sentence, "no source given"))
            continue
        unknown = [s for s in sentence.sources if (s.kind, s.id) not in valid]
        if unknown:
            names = ", ".join(f"{s.kind.value}:{s.id}" for s in unknown)
            rejected.append(Rejected(sentence, f"source not in context: {names}"))
            continue
        problem = _finding_problem(sentence, context)
        if problem:
            rejected.append(Rejected(sentence, problem))
            continue
        preliminary = any(
            s.kind is SourceKind.FINDING
            and (finding := context.finding(s.id)) is not None
            and not finding.reviewed
            for s in sentence.sources
        )
        accepted.append(replace(sentence, preliminary=preliminary))
    return CheckResult(_mark_preliminary(accepted), tuple(rejected))


# The wording follows the flag, in code, so it does not depend on the model (defect D7).
PRELIMINARY_MARKER = " (vorläufig, noch nicht geprüft)"
_SAYS_PRELIMINARY = re.compile(r"vorläufig|noch nicht geprüft|ungeprüft", re.IGNORECASE)


def says_preliminary(text: str) -> bool:
    return bool(_SAYS_PRELIMINARY.search(text))


def _findings_of(sentence: Sentence) -> frozenset[str]:
    return frozenset(r.id for r in sentence.sources if r.kind is SourceKind.FINDING)


def _mark_preliminary(sentences: list[Sentence]) -> tuple[Sentence, ...]:
    """A preliminary sentence says so in its text.

    When one finding is stated twice, once marked and once not, the unmarked
    sentence is dropped. Every other preliminary sentence without the words
    gets the fixed marker before its closing full stop.
    """
    marked = {
        _findings_of(s) for s in sentences if s.preliminary and says_preliminary(s.text)
    }
    result = []
    for s in sentences:
        if s.preliminary and not says_preliminary(s.text):
            if _findings_of(s) in marked:
                continue
            text = s.text.rstrip()
            stop = text[-1] if text[-1:] in ".!?" else ""
            s = replace(s, text=text[: len(text) - len(stop)] + PRELIMINARY_MARKER + stop)
        result.append(s)
    return tuple(result)


_DATE = re.compile(r"\b(\d{1,2})\.\s?(\d{1,2})\.(?:\s?(\d{4}))?")
_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_ID = re.compile(r"\b[a-z]{1,3}-[\w]+\b")
_NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?")
_UP_WORDS = ("gestiegen", "angestiegen", "zugenommen", "erhöht", "höher", "größer", "vergrößert",
             "vermehrt")
_DOWN_WORDS = ("gesunken", "abgenommen", "verringert", "reduziert", "zurückgegangen", "geringer",
               "kleiner", "verkleinert", "weniger", "abgefallen")


def _finding_problem(sentence: Sentence, context: Context) -> str | None:
    findings = [
        f
        for ref in sentence.sources
        if ref.kind is SourceKind.FINDING and (f := context.finding(ref.id)) is not None
    ]
    if not findings:
        return None

    allowed: set[float] = set()
    for finding in findings:
        allowed |= _numbers_of(finding)
    if any(ref.kind is SourceKind.DICTATION for ref in sentence.sources) and context.dictation:
        allowed |= {_to_number(m) for m in _NUMBER.findall(context.dictation.text)}
    text = _ID.sub(" ", _ISO_DATE.sub(lambda m: f"{m[3]}.{m[2]}.{m[1]}", sentence.text))
    for match in _DATE.finditer(text):
        day, month, year = int(match[1]), int(match[2]), int(match[3]) if match[3] else None
        if not any(_in_period(f, day, month, year) for f in findings):
            return f"date {match[0]} is outside the cited finding's period"
    text = _DATE.sub(" ", text)
    for token in _NUMBER.findall(text):
        if round(_to_number(token), 2) not in allowed:
            return f"number {token} is not in the cited finding"

    lowered = sentence.text.lower()
    for finding in findings:
        direction = _direction_of(finding)
        if direction == "up" and _says(lowered, _DOWN_WORDS) and not _says(lowered, _UP_WORDS):
            return "the sentence says the value fell, the finding says it rose"
        if direction == "down" and _says(lowered, _UP_WORDS) and not _says(lowered, _DOWN_WORDS):
            return "the sentence says the value rose, the finding says it fell"
    return None


def _in_period(finding: Finding, day: int, month: int, year: int | None) -> bool:
    year = year or finding.period.end.year
    try:
        when = date(year, month, day)
    except ValueError:
        return False
    return finding.period.start <= when <= finding.period.end


def _says(text: str, words: tuple[str, ...]) -> bool:
    return any(word in text for word in words)


def _to_number(token: str) -> float:
    return round(float(token.replace(",", ".")), 2)


def _numbers_of(finding: Finding) -> set[float]:
    found: set[float] = set()

    def walk(value: Any) -> None:
        if isinstance(value, bool):
            return
        if isinstance(value, (int, float)):
            found.add(round(float(value), 2))
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(finding.payload)
    value, previous = finding.payload.get("value"), finding.payload.get("previous_value")
    if isinstance(value, (int, float)) and isinstance(previous, (int, float)):
        found.add(round(abs(float(value) - float(previous)), 2))
        if previous:
            found.add(round(abs(value - previous) / abs(previous) * 100, 1))
            found.add(round(abs(value - previous) / abs(previous) * 100))
    for day in (finding.period.start, finding.period.end):
        found |= _date_numbers(day)
    return found


def _date_numbers(day: date) -> set[float]:
    return {float(day.day), float(day.month), float(day.year), float(day.year % 100)}


def _direction_of(finding: Finding) -> str | None:
    direction = finding.payload.get("direction")
    if direction in ("up", "down"):
        return str(direction)
    value, previous = finding.payload.get("value"), finding.payload.get("previous_value")
    if isinstance(value, (int, float)) and isinstance(previous, (int, float)) and value != previous:
        return "up" if value > previous else "down"
    return None
