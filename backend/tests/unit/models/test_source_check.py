from __future__ import annotations

import pytest

from app.adapters.common import SCENARIO_DIR
from app.core.source_check import check
from app.domain.seed import load_seed
from app.domain.models import Context, Dictation, Sentence, SourceKind, SourceRef

SECTIONS = ["Allgemeinzustand", "Beobachtungen und Befunde"]
SEED = load_seed(SCENARIO_DIR)
SENSOR = next(f for f in SEED.findings if f.payload.get("direction"))
WOUND = next(f for f in SEED.findings if "previous_value" in f.payload)


def make_context() -> Context:
    client = next(c for c in SEED.clients if c.id == SENSOR.client_id)
    visit = next(v for v in SEED.visits if v.client_id == client.id)
    return Context(
        client=client,
        visit=visit,
        dictation=Dictation("d-1", visit.id, "Pacientul a băut 2 litri.", "ro"),
        findings=(SENSOR, WOUND),
    )


def sentence(text: str, *sources: tuple[SourceKind, str]) -> Sentence:
    return Sentence("Beobachtungen und Befunde", text, tuple(SourceRef(k, i) for k, i in sources))


def reasons(text: str, *sources: tuple[SourceKind, str]) -> list[str]:
    result = check((sentence(text, *sources),), make_context(), SECTIONS)
    return [r.reason for r in result.rejected]


def test_correct_wound_sentence_passes():
    text = "Die Wundfläche war mit 4,2 cm² kleiner als zuvor (5,0 cm²), eine Abnahme um 0,8 cm²."
    assert reasons(text, (SourceKind.FINDING, WOUND.id)) == []


def test_invented_number_is_rejected():
    assert any("7,5" in r for r in reasons("Die Wunde maß 7,5 cm².", (SourceKind.FINDING, WOUND.id)))


def test_wrong_direction_is_rejected():
    out = reasons("Die Wundfläche ist größer geworden.", (SourceKind.FINDING, WOUND.id))
    assert out and "fell" in out[0]
    out = reasons("Die nächtliche Aktivität ist gesunken.", (SourceKind.FINDING, SENSOR.id))
    assert out and "rose" in out[0]


def test_number_from_dictation_is_allowed_when_dictation_is_cited():
    both = ((SourceKind.DICTATION, "d-1"), (SourceKind.FINDING, WOUND.id))
    assert reasons("Sie trank 2 Liter; die Wunde misst 4,2 cm².", *both) == []
    assert reasons("Sie trank 2 Liter.", (SourceKind.FINDING, WOUND.id))


@pytest.mark.parametrize("text", ["Sie trank 3 Liter.", "Sie trank drei Liter."])
def test_dictation_only_sentences_are_not_number_checked(text):
    assert reasons(text, (SourceKind.DICTATION, "d-1")) == []


def test_dates_are_checked_against_the_period_not_as_numbers():
    ok = "Die Fläche betrug am 29.11.2026 4,2 cm²."
    assert reasons(ok, (SourceKind.FINDING, WOUND.id)) == []
    assert any("period" in r for r in reasons(
        "Die Fläche betrug am 3.12.2026 4,2 cm².", (SourceKind.FINDING, WOUND.id)))
