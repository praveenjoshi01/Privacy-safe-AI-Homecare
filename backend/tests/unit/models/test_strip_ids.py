"""Record ids never stay in a sentence: known ids exactly, id-shaped strings as a second net."""

import pytest

from app.core.drafting import strip_ids

KNOWN = ("f-001", "ef-21", "f-01-1", "e-09-04", "e-43206947b8", "d-3b41", "t-01")
IDS = ["f-001", "ef-21", "f-01-1", "e-09-04", "e-43206947b8"]


@pytest.mark.parametrize("known", [KNOWN, ()], ids=["known", "shape-only"])
@pytest.mark.parametrize("an_id", IDS)
@pytest.mark.parametrize("raw, clean", [
    ("{id} zeigt eine kleinere Wunde.", "zeigt eine kleinere Wunde."),
    ("Die Wunde ist kleiner {id} geworden.", "Die Wunde ist kleiner geworden."),
    ("Die Wunde ist kleiner geworden {id}.", "Die Wunde ist kleiner geworden."),
    ("Die Wunde ist kleiner ({id}) geworden.", "Die Wunde ist kleiner geworden."),
    ("Die Wunde ist kleiner [{id}].", "Die Wunde ist kleiner."),
    ("Die Wunde ist kleiner (Befund {id}).", "Die Wunde ist kleiner."),
    ("Die Wunde ist kleiner (id: {id}).", "Die Wunde ist kleiner."),
    ("Die Wunde ist kleiner #{id}.", "Die Wunde ist kleiner."),
    ("Die Wunde ist kleiner (#{id}, {id}).", "Die Wunde ist kleiner."),
])
def test_id_is_removed_in_every_position(known, an_id, raw, clean):
    assert strip_ids(raw.format(id=an_id), known) == clean


@pytest.mark.parametrize("raw, clean", [
    ("Befund f-01-1 zeigt eine Abnahme.", "Befund zeigt eine Abnahme."),
    ("Der Befund ef-21 und #ef-03 passen.", "Der Befund und passen."),
    ("Laut Eintrag e-09-04 war sie unruhig.", "Laut Eintrag war sie unruhig."),
    ("Siehe (e-43206947b8, f-001).", "Siehe."),
])
def test_no_fragments_are_left_behind(raw, clean):
    assert strip_ids(raw, KNOWN) == clean
    assert strip_ids(raw) == clean


def test_an_unusual_known_id_is_removed_exactly():
    assert strip_ids("Das Rezept (task_77x) fehlt.", ("task_77x",)) == "Das Rezept fehlt."


@pytest.mark.parametrize("text", [
    "Der Befund war unauffällig.",
    "Blutdruck 150 zu 90 mmHg am 28.11.2026.",
    "Die Wunde hatte 4,2 cm² und 5-10 mg wurden gegeben.",
    "Der e-Mail-Verkehr, D-Dimer und der Arzt-Brief bleiben.",
    "Die Mutter-Kind-Gruppe und Vitamin-D3 sind erwähnt.",
    "Von 2026-11-28 bis 2026-11-30 (Zeitraum).",
    "Die Hand-in-Hand-Pflege (siehe Plan) läuft.",
])
def test_ordinary_text_is_untouched(text):
    assert strip_ids(text, KNOWN) == text
    assert strip_ids(text) == text


def test_a_known_id_inside_a_longer_token_is_not_cut():
    assert strip_ids("Der Code xf-001z bleibt.", KNOWN) == "Der Code xf-001z bleibt."


def test_draft_restore_uses_the_ids_sent_in_the_prompt():
    from app.core.drafting import _restore
    from app.core.placeholders import Masker

    out = _restore(Masker([]), "Die Wunde (Befund zz_9) ist kleiner.", ("zz_9",))
    assert out == "Die Wunde ist kleiner."
