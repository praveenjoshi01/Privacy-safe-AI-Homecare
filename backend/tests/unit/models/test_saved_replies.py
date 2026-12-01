"""Checks on replies saved from the real models (see eval_dictations.py --save).

No model runs here. They show that what the real models returned still
passes the schema, and that the source check handles it, including a
planted invented sentence.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from app.adapters.common import SCENARIO_DIR
from app.core.drafting import BACK_TRANSLATION_SCHEMA, DRAFT_SCHEMA, _source_refs
from app.core.source_check import check
from app.adapters.llm._structured import problem_with
from app.domain.models import Context, Dictation, Sentence
from app.domain.seed import load_seed

REPLIES = Path(__file__).parent / "replies"
SECTIONS = ["Allgemeinzustand", "Beobachtungen und Befunde", "Durchgeführte Maßnahmen", "Offene Punkte"]
SEED = load_seed(SCENARIO_DIR)
DRAFTS = sorted(REPLIES.glob("*/Draft.*.json"))
TRANSLATIONS = sorted(REPLIES.glob("*/BackTranslation.*.json"))


def _context(dictation_id: str) -> Context:
    visit = next(v for v in SEED.visits if v.id == "v-01")
    return Context(
        client=next(c for c in SEED.clients if c.id == visit.client_id),
        visit=visit,
        dictation=Dictation(dictation_id, visit.id, "x", "ro"),
        open_tasks=tuple(t for t in SEED.tasks if t.client_id == visit.client_id),
        findings=tuple(f for f in SEED.findings if f.client_id == visit.client_id),
    )


def _sentences(reply: dict) -> tuple[Sentence, ...]:
    return tuple(
        Sentence(i["section"], i["text"], tuple(_source_refs(i["sources"])))
        for i in reply["sentences"]
    )


def _dictation_id(reply: dict) -> str:
    return next(r["id"] for s in reply["sentences"] for r in s["sources"] if r["kind"] == "dictation")


def test_replies_exist_for_both_local_models():
    assert len(DRAFTS) >= 10 and len(TRANSLATIONS) >= 10


@pytest.mark.parametrize("path", DRAFTS, ids=lambda p: f"{p.parent.name}/{p.name[:14]}")
def test_saved_draft_matches_schema_and_passes_the_source_check(path):
    reply = json.loads(path.read_text(encoding="utf-8"))["reply"]
    assert problem_with(reply, DRAFT_SCHEMA) is None
    result = check(_sentences(reply), _context(_dictation_id(reply)), SECTIONS)
    assert result.accepted
    assert all("[[" not in s.text for s in result.accepted)


@pytest.mark.parametrize("path", TRANSLATIONS, ids=lambda p: f"{p.parent.name}/{p.name[:20]}")
def test_saved_back_translation_matches_schema(path):
    reply = json.loads(path.read_text(encoding="utf-8"))["reply"]
    assert problem_with(reply, BACK_TRANSLATION_SCHEMA) is None
    assert reply["sentences"] and all(line.strip() for line in reply["sentences"])


@pytest.mark.parametrize("model", ["qwen3.8-27b", "gemma3-27b"])
def test_a_planted_invented_sentence_is_rejected(model):
    path = next(p for p in DRAFTS if p.parent.name == model)
    reply = json.loads(path.read_text(encoding="utf-8"))["reply"]
    sentences = _sentences(reply)
    invented = [
        replace(sentences[0], text="Die Klientin erhielt ein neues Medikament."),
        replace(sentences[0], text="Der Puls betrug 72.", sources=tuple(_source_refs(
            [{"kind": "finding", "id": "f-999"}]))),
        replace(sentences[0], text="Die Wunde misst 9,9 cm².", sources=tuple(_source_refs(
            [{"kind": "finding", "id": "f-002"}]))),
        replace(sentences[0], text="Ohne Quelle.", sources=()),
    ]
    result = check(sentences + tuple(invented), _context(_dictation_id(reply)), SECTIONS)
    assert [r.sentence.text for r in result.rejected][-3:] == [
        "Der Puls betrug 72.", "Die Wunde misst 9,9 cm².", "Ohne Quelle."
    ]
