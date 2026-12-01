"""Round trip: domain type -> FHIR R4 JSON -> domain type gives the same thing."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone

import pytest

from app.adapters.common import REPO_DIR
from app.adapters.records import fhir_r4 as fhir
from app.domain.models import (
    Entry,
    EntryStatus,
    Handover,
    Sentence,
    SourceKind,
    SourceRef,
)
from app.domain.seed import load_seed

DATA_SETS = ["data/scenario", "data/synthetic"]
CET = timezone(timedelta(hours=1))


def through_json(resource):
    """What the database does to a resource: store it as JSON and read it back."""
    return json.loads(json.dumps(resource))


@pytest.fixture(params=DATA_SETS)
def seed(request):
    return load_seed(REPO_DIR / request.param)


def test_clients_round_trip_and_validate(seed):
    for client in seed.clients:
        resource = through_json(fhir.client_to_fhir(client))
        fhir.validate(resource)
        assert fhir.client_from_fhir(resource) == client


def test_users_round_trip_and_validate(seed):
    for user in seed.users:
        practitioner, role = (through_json(r) for r in fhir.user_to_fhir(user))
        fhir.validate(practitioner)
        fhir.validate(role)
        assert fhir.user_from_fhir(practitioner, role) == user


def test_visits_round_trip_and_validate(seed):
    for visit in seed.visits:
        resource = through_json(fhir.visit_to_fhir(visit))
        fhir.validate(resource)
        assert fhir.visit_from_fhir(resource) == visit


def test_tasks_round_trip_and_validate(seed):
    for task in seed.tasks:
        resource = through_json(fhir.task_to_fhir(task))
        fhir.validate(resource)
        assert fhir.task_from_fhir(resource) == task


def test_entries_round_trip_and_validate(seed):
    for entry in seed.entries:
        composition, provenance = (through_json(r) for r in fhir.entry_to_fhir(entry))
        fhir.validate(composition)
        fhir.validate(provenance)
        assert fhir.entry_from_fhir(composition, provenance) == entry


def an_entry(**changes) -> Entry:
    entry = Entry(
        id="e-test",
        visit_id="v-1",
        client_id="c-1",
        author_id="n-1",
        status=EntryStatus.DRAFT,
        sentences=(
            Sentence(
                "Allgemeinzustand",
                "  Müde, Größe ß – “zitiert” <b>&</b>  ",
                (SourceRef(SourceKind.DICTATION, "d-1"), SourceRef(SourceKind.NURSE, "n-1")),
            ),
            Sentence(
                "Beobachtungen und Befunde",
                "Sensor: Aktivität erhöht.",
                (SourceRef(SourceKind.FINDING, "f-1"),),
                preliminary=True,
            ),
            Sentence(
                "Allgemeinzustand",  # sections need not be contiguous
                "Wie am Vortag.",
                (SourceRef(SourceKind.ENTRY, "e-0"), SourceRef(SourceKind.TASK, "t-1")),
            ),
        ),
        created_at=datetime(2026, 12, 1, 9, 30, 15, 123456, tzinfo=CET),
        language="de",
        dictation_id="d-1",
        transcript="Obosită.  Doua rânduri\nși mai mult.",
        transcript_language="ro",
        back_translation=("Obosită.", "Senzor.", ""),
        back_translation_language="ro",
        model="gemma3:27b",
    )
    return replace(entry, **changes)


def round_trip(entry: Entry) -> Entry:
    composition, provenance = (through_json(r) for r in fhir.entry_to_fhir(entry))
    fhir.validate(composition)
    fhir.validate(provenance)
    return fhir.entry_from_fhir(composition, provenance)


def test_draft_with_every_field_round_trips():
    entry = an_entry()
    assert round_trip(entry) == entry


def test_composition_status_follows_entry_status():
    assert fhir.entry_to_fhir(an_entry())[0]["status"] == "preliminary"
    approved = an_entry(
        status=EntryStatus.APPROVED,
        approved_by="n-1",
        approved_at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
    )
    composition = fhir.entry_to_fhir(approved)[0]
    assert composition["status"] == "final"
    assert composition["attester"][0]["party"] == {"reference": "Practitioner/n-1"}
    assert round_trip(approved) == approved
    discarded = an_entry(status=EntryStatus.DISCARDED)
    assert fhir.entry_to_fhir(discarded)[0]["status"] == "entered-in-error"
    assert round_trip(discarded) == discarded


def test_entry_without_sentences_translation_or_model_round_trips():
    entry = an_entry(
        sentences=(),
        back_translation=(),
        back_translation_language=None,
        model="",
        transcript="",
    )
    assert round_trip(entry) == entry


def test_a_sentence_without_sources_keeps_its_place():
    entry = an_entry(
        sentences=(
            Sentence("Allgemeinzustand", "Eins.", (SourceRef(SourceKind.DICTATION, "d-1"),)),
            Sentence("Allgemeinzustand", "Zwei ohne Quelle.", ()),
            Sentence("Allgemeinzustand", "Drei.", (SourceRef(SourceKind.DICTATION, "d-1"),)),
        ),
        back_translation=(),
        back_translation_language=None,
    )
    assert round_trip(entry) == entry


def test_sentence_sources_are_recorded_in_the_provenance():
    provenance = fhir.entry_to_fhir(an_entry())[1]
    whats = [e["what"] for e in provenance["entity"]]
    assert whats[0] == {"identifier": {"system": fhir.SYSTEM_DICTATION, "value": "d-1"}}
    # findings are not stored on this server, so they are cited by identifier
    assert {"identifier": {"system": fhir.SYSTEM_FINDING, "value": "f-1"}} in whats
    assert {"reference": "Composition/e-0"} in whats
    assert {"reference": "Task/t-1"} in whats
    assert provenance["target"] == [{"reference": "Composition/e-test"}]
    participant_codes = {a["type"]["coding"][0]["system"] for a in provenance["agent"]}
    assert participant_codes == {fhir.SYSTEM_PARTICIPANT}


def test_an_entry_stored_before_wave_3_still_reads_back():
    """Old rows cited a finding as `Observation/<id>`; they must stay readable."""
    entry = an_entry()
    composition, provenance = (through_json(r) for r in fhir.entry_to_fhir(entry))
    for entity in provenance["entity"]:
        what = entity["what"]
        if what.get("identifier", {}).get("system") == fhir.SYSTEM_FINDING:
            entity["what"] = {"reference": f"Observation/{what['identifier']['value']}"}
    assert fhir.entry_from_fhir(composition, provenance) == entry


def test_a_datetime_without_timezone_is_refused():
    with pytest.raises(ValueError):
        fhir.entry_to_fhir(an_entry(created_at=datetime(2026, 12, 1, 9, 30)))


def test_handover_round_trips_with_and_without_acknowledgement():
    handover = Handover(
        id="h-1",
        client_id="c-1",
        created_at=datetime(2026, 12, 2, 7, 0, tzinfo=CET),
        entry_ids=("e-2", "e-1"),
        changes=("Wunde kleiner.", "Mehr Unruhe nachts."),
        open_items=("Hausarzt anrufen.",),
        watch_items=(),
    )
    for candidate in (
        handover,
        replace(
            handover,
            acknowledged_by="n-2",
            acknowledged_at=datetime(2026, 12, 2, 8, 0, tzinfo=UTC),
        ),
        replace(handover, entry_ids=(), changes=(), open_items=()),
    ):
        resource = through_json(fhir.handover_to_fhir(candidate))
        fhir.validate(resource)
        assert fhir.handover_from_fhir(resource) == candidate


def test_user_without_display_name_round_trips():
    from app.domain.models import Role, User

    user = User("a-9", "admin9", Role.ADMIN, "de", "")
    practitioner, role = (through_json(r) for r in fhir.user_to_fhir(user))
    fhir.validate(practitioner)
    assert fhir.user_from_fhir(practitioner, role) == user
