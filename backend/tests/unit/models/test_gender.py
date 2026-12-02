from __future__ import annotations

from dataclasses import replace

import pytest

from app.adapters.common import SCENARIO_DIR
from app.adapters.records.fake import FakeRecordStore
from app.core.drafting import back_translate, draft_sentences
from app.core.handover import build_handover
from app.core.placeholders import Masker
from app.domain.models import Context, Dictation, Gender, Sentence, SourceKind, SourceRef
from app.domain.seed import load_seed
from app.ports.language_model import CallInfo, ModelReply

SEED = load_seed(SCENARIO_DIR)
SECTIONS = ["Allgemeinzustand"]


class Recorder:
    name = "recorder"

    def __init__(self, reply) -> None:
        self.reply, self.requests = reply, []

    def available(self) -> bool:
        return True

    def generate(self, request):
        self.requests.append(request)
        return ModelReply(self.reply, CallInfo(model=self.name))


def context(gender: Gender) -> Context:
    visit = next(v for v in SEED.visits if v.id == "v-01")
    client = replace(next(c for c in SEED.clients if c.id == visit.client_id), gender=gender)
    return Context(client=client, visit=visit, dictation=Dictation("d-1", visit.id, "Nem evett.", "hu"))


@pytest.mark.parametrize("gender", list(Gender))
def test_gender_reaches_the_draft_prompt(gender):
    model = Recorder({"sentences": []})
    draft_sentences(context(gender), model, SECTIONS, Masker([]))
    request = model.requests[0]
    assert f'"client_gender": "{gender.value}"' in request.prompt
    assert "client_gender" in request.system


def test_the_draft_prompt_asks_for_the_neutral_form_when_gender_is_unknown_and_never_guesses():
    system = Recorder({"sentences": []})
    draft_sentences(context(Gender.UNKNOWN), system, SECTIONS, Masker([]))
    text = system.requests[0].system
    assert "die betreute Person" in text and "neither \"er\" nor \"sie\"" in text
    assert "Never guess it" in text and '"female" is not a default' in text


def test_the_examples_show_all_three_forms():
    text = Recorder({"sentences": []})
    draft_sentences(context(Gender.MALE), text, SECTIONS, Masker([]))
    system = text.requests[0].system
    for form in ("Die Klientin hat mittags", "Der Klient hat mittags", "Die betreute Person hat mittags"):
        assert form in system


@pytest.mark.parametrize("gender", list(Gender))
def test_gender_reaches_the_handover_prompt(gender):
    store = FakeRecordStore()
    client = next(iter(store._clients.values()))
    store._clients[client.id] = replace(client, gender=gender)
    model = Recorder({"changes": [], "open_items": [], "watch_items": []})
    from datetime import UTC, datetime

    build_handover(store, model, Masker([]), client.id, "h-1", datetime.now(UTC))
    request = model.requests[0]
    assert f'"client_gender": "{gender.value}"' in request.prompt
    assert "die betreute Person" in request.system and "Never guess it" in request.system


def test_the_back_translation_prompt_keeps_the_gender_as_the_german_marks_it():
    model = Recorder({"sentences": ["Clientul nu a mâncat."]})
    sentence = Sentence("Allgemeinzustand", "Der Klient hat nicht gegessen.",
                        (SourceRef(SourceKind.DICTATION, "d-1"),))
    back_translate((sentence,), "ro", model, Masker([]))
    system = model.requests[0].system
    assert "masculine" in system and "feminine" in system and "neutral" in system
    assert "persoana îngrijită" in system


# --- D7: the back-translation of a preliminary sentence says so -------------------------

from app.core.drafting import PRELIMINARY_MARKERS, mark_translation  # noqa: E402


@pytest.mark.parametrize("language", sorted(PRELIMINARY_MARKERS))
def test_a_preliminary_line_without_the_marker_gets_it(language):
    out = mark_translation("Xyz 4,2.", language)
    assert PRELIMINARY_MARKERS[language] in out and out.endswith(").")


@pytest.mark.parametrize("language, line", [
    ("ro", "Suprafața a fost provizorie 4,2."), ("sk", "Predbežne 4,2."),
    ("hu", "Előzetes adat: 4,2."), ("hr", "Privremeno 4,2."),
    ("bs", "Još nije provjereno: 4,2."), ("sr", "Privremeno 4,2."),
])
def test_a_line_that_already_says_it_is_left_alone(language, line):
    assert mark_translation(line, language) == line


def test_back_translate_marks_only_preliminary_sentences():
    from dataclasses import replace as rep

    plain = Sentence("Allgemeinzustand", "A.", (SourceRef(SourceKind.DICTATION, "d-1"),))
    prelim = rep(plain, text="B.", preliminary=True)
    model = Recorder({"sentences": ["Prima.", "A doua."]})
    out = back_translate((plain, prelim), "ro", model, Masker([]))
    assert out.lines[0] == "Prima."
    assert PRELIMINARY_MARKERS["ro"] in out.lines[1]
