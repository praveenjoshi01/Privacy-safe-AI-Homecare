"""Reject draft sentences that have no valid source.

Rule 1 of the spec: this runs in code, before the nurse sees the draft.
Wave 0 skeleton; Developer B owns it.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from app.domain.models import Context, Sentence, SourceKind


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

    This proves that a source exists, not that it supports the sentence.
    Whether the content is faithful is measured by the evaluation.
    """
    valid = context.source_ids()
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
        preliminary = any(
            s.kind is SourceKind.FINDING
            and (finding := context.finding(s.id)) is not None
            and not finding.reviewed
            for s in sentence.sources
        )
        accepted.append(replace(sentence, preliminary=preliminary))
    return CheckResult(tuple(accepted), tuple(rejected))
