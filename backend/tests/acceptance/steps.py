"""Step definitions for the business scenarios in features/.

Every step works on a `System` (see harness.py) and goes through its driver,
so the same step runs directly against `Workflow` or over HTTP. Steps that
are about the record store's own rules use the configured store directly,
because that is what they test.
"""

from __future__ import annotations

import logging
import os
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from pytest_bdd import given, parsers, then, when

import app.config.settings as settings_mod
from app.adapters.llm.fake import FakeLanguageModel
from app.config.settings import DEFAULT_CONFIG, AdapterChoice, load_settings
from app.config.wiring import build_workflow, load_adapter
from app.domain.errors import ApprovalRequired, InvalidState
from app.domain.models import EntryStatus, Sentence, SourceKind, SourceRef
from tests.acceptance.harness import (
    ACCEPTANCE_DIR,
    BACKEND_DIR,
    REPO_DIR,
    TEST_DSN,
    ProbeModel,
    check_test_database,
    prepare_test_schema,
    Result,
    System,
    missing_adapters,
    profile_path,
)

# Names in the scenario data set (data/scenario). G9 and G10 look for them.
PERSON_NAMES = ["Hilde", "Musterfrau", "Franz", "Beispiel", "Ana Popescu", "Popescu",
                "Maria Huber", "Huber", "Ruth Steiner", "Steiner"]


# --- helpers -------------------------------------------------------------


def _last(system: System) -> Result:
    return system.story["last"]


def _entry(system: System) -> dict[str, Any]:
    return system.story["view"]["entry"]


def _stored(system: System) -> Any:
    return system.workflow.store.get_entry(system.story["entry_id"])


def _user_id(system: System, username: str) -> str:
    return system.driver.user(username).id


def _remember(system: System, result: Result) -> None:
    system.story["last"] = result
    if result.ok and isinstance(result.body, dict) and "entry" in result.body:
        system.story["view"] = result.body
        system.story["entry_id"] = result.body["entry"]["id"]
        system.story.setdefault("views", []).append(result.body)


def _cites(sentence: dict[str, Any], kind: str, source_id: str) -> bool:
    return any(s["kind"] == kind and s["id"] == source_id for s in sentence["sources"])


def _texts(system: System) -> list[str]:
    return [s["text"] for s in _entry(system)["sentences"]]


def _lines(system: System) -> list[tuple[str, str]]:
    return [(s["section"], s["text"]) for s in _entry(system)["sentences"]]


def _plant(system: System, text: str, section: str, sources: list[dict[str, str]]) -> None:
    system.model.extra_draft_sentences.append(
        {"section": section, "text": text, "sources": sources}
    )


# --- dictation and drafting ----------------------------------------------


@when(parsers.parse('the nurse "{nurse}" dictates "{text}" in "{lang}" for visit "{visit}"'))
def dictate(system: System, nurse: str, text: str, lang: str, visit: str) -> None:
    system.story["dictated"] = text
    _remember(system, system.driver.draft(nurse, visit, text, lang))


@given(parsers.parse('the nurse "{nurse}" has dictated "{text}" in "{lang}" for visit "{visit}"'))
def has_dictated(system: System, nurse: str, text: str, lang: str, visit: str) -> None:
    dictate(system, nurse, text, lang, visit)
    assert _last(system).ok, f"drafting failed: {_last(system).body}"


@given(parsers.parse(
    'the nurse "{nurse}" has an approved entry from the dictation "{text}" in "{lang}" for visit "{visit}"'
))
@when(parsers.parse(
    'the nurse "{nurse}" has another approved entry from the dictation "{text}" in "{lang}" for visit "{visit}"'
))
def has_approved_entry(system: System, nurse: str, text: str, lang: str, visit: str) -> None:
    has_dictated(system, nurse, text, lang, visit)
    result = system.driver.approve(nurse, system.story["entry_id"])
    assert result.ok, f"approval failed: {result.body}"
    _remember(system, result)
    system.story.setdefault("approved", []).append(system.story["entry_id"])


@given(parsers.parse('the language model will also write "{text}" in section "{section}" with no source'))
def plant_unsourced(system: System, text: str, section: str) -> None:
    _plant(system, text, section, [])


@given(parsers.parse('the language model will also write "{text}" in section "{section}" citing the dictation'))
def plant_dictation(system: System, text: str, section: str) -> None:
    _plant(system, text, section, [{"kind": "dictation", "id": "{dictation}"}])


@given(parsers.parse('the language model will also write "{text}" in section "{section}" citing finding "{fid}"'))
def plant_finding(system: System, text: str, section: str, fid: str) -> None:
    _plant(system, text, section, [{"kind": "finding", "id": fid}])


@given(parsers.parse(
    'the language model will also write "{text}" in section "{section}" citing the dictation and finding "{fid}"'
))
def plant_half(system: System, text: str, section: str, fid: str) -> None:
    _plant(
        system, text, section,
        [{"kind": "dictation", "id": "{dictation}"}, {"kind": "finding", "id": fid}],
    )


@given("the language model will return one translated line too few")
def short_translation(system: System) -> None:
    system.model.short_back_translation = True


@when("the language model translates completely again")
def full_translation(system: System) -> None:
    system.model.short_back_translation = False


@then(parsers.parse('a draft entry is created for client "{client}"'))
def draft_created(system: System, client: str) -> None:
    assert _last(system).ok, f"no draft: {_last(system).status} {_last(system).body}"
    entry = _entry(system)
    assert entry["status"] == "draft"
    assert entry["client_id"] == client
    assert entry["sentences"], "the draft has no sentences"
    assert _stored(system).status is EntryStatus.DRAFT


@then("the entry is written in German")
def written_in_german(system: System) -> None:
    assert _last(system).ok, _last(system).body
    assert _entry(system)["language"] == "de"


@then("the entry is not approved")
def not_approved(system: System) -> None:
    entry = _entry(system)
    assert entry["status"] == "draft"
    assert entry["approved_by"] is None and entry["approved_at"] is None


@then("every sentence names at least one source")
def every_sentence_sourced(system: System) -> None:
    for sentence in _entry(system)["sentences"]:
        assert sentence["sources"], f"no source: {sentence['text']!r}"


@then("every source the entry names can be opened and shows what it says")
def sources_resolve(system: System) -> None:
    cited = {(s["kind"], s["id"]) for x in _entry(system)["sentences"] for s in x["sources"]}
    shown = {(s["kind"], s["id"]): s for s in system.story["view"]["sources"]}
    assert cited == set(shown), f"cited {cited} but the entry shows {set(shown)}"
    for key, source in shown.items():
        assert source["label"] != "Unknown source", f"source {key} cannot be opened"
        assert source["text"].strip(), f"source {key} shows nothing"


@then("the dictation is kept with the entry as its source")
def dictation_kept(system: System) -> None:
    entry = _entry(system)
    assert entry["transcript"] == system.story["dictated"]
    assert entry["dictation_id"], "the entry does not keep the dictation id"
    assert any(_cites(s, "dictation", entry["dictation_id"]) for s in entry["sentences"])


@then("every sentence sits in a section of the entry template")
def in_template_sections(system: System) -> None:
    for sentence in _entry(system)["sentences"]:
        assert sentence["section"] in system.workflow.sections, sentence


@then("no sentence was removed")
def none_removed(system: System) -> None:
    assert system.story["view"]["rejected"] == []


@then(parsers.parse('the sentence "{text}" is shown as removed'))
def shown_removed(system: System, text: str) -> None:
    assert _last(system).ok, _last(system).body
    removed = {r["text"]: r for r in system.story["view"]["rejected"]}
    assert text in removed, f"not among the removed sentences: {list(removed)}"
    assert removed[text]["reason"].strip()


@then(parsers.parse('the sentence "{text}" is not part of the draft'))
def not_in_draft(system: System, text: str) -> None:
    assert text not in _texts(system)
    assert text not in [s.text for s in _stored(system).sentences]


@then(parsers.parse('the version beside the draft has no line for "{text}"'))
def not_in_version(system: System, text: str) -> None:
    entry = _entry(system)
    assert len(entry["back_translation"]) == len(entry["sentences"])
    assert not any(text in line for line in entry["back_translation"])


@then(parsers.parse('no entry exists for visit "{visit}"'))
def no_entry(system: System, visit: str) -> None:
    assert system.workflow.store.list_entries_for_visit(visit) == []


# --- approval and the record ---------------------------------------------


@when("nobody approves it")
def nobody_approves(system: System) -> None:
    pass


@when(parsers.parse('the nurse "{nurse}" approves the entry'))
@when(parsers.parse('"{nurse}" tries to approve the entry'))
def approve(system: System, nurse: str) -> None:
    _remember(system, system.driver.approve(nurse, system.story["entry_id"]))


@then(parsers.parse('the entry is approved by "{nurse}" with a time'))
def approved_by(system: System, nurse: str) -> None:
    assert _last(system).ok, f"approval refused: {_last(system).body}"
    entry = _entry(system)
    assert entry["status"] == "approved"
    assert entry["approved_by"] == _user_id(system, nurse)
    assert entry["approved_at"]
    stored = _stored(system)
    assert stored.status is EntryStatus.APPROVED and stored.approved_by == entry["approved_by"]


@then("this is refused as not allowed")
def refused_not_allowed(system: System) -> None:
    assert _last(system).status == 403, f"expected 403, got {_last(system).status}"


@then("this is refused because of the entry's state")
def refused_state(system: System) -> None:
    assert _last(system).status == 409, f"expected 409, got {_last(system).status}"


@then("the entry is still a draft")
@then("the entry is still a draft without an approver")
def still_draft(system: System) -> None:
    stored = _stored(system)
    assert stored.status is EntryStatus.DRAFT
    assert stored.approved_by is None and stored.approved_at is None


def _handover(system: System, nurse: str, client: str) -> dict[str, Any]:
    result = system.driver.handover(nurse, client)
    assert result.ok, f"handover failed: {result.body}"
    return result.body


@then(parsers.parse('the handover that "{nurse}" opens for client "{client}" does not include the entry'))
def handover_without(system: System, nurse: str, client: str) -> None:
    handover = _handover(system, nurse, client)
    assert system.story["entry_id"] not in handover["entry_ids"]
    shown = handover["changes"] + handover["watch_items"]
    for text in _texts(system):
        assert not any(text in line for line in shown), f"draft text in the handover: {text!r}"


@then(parsers.parse('the handover that "{nurse}" opens for client "{client}" includes the entry'))
def handover_with(system: System, nurse: str, client: str) -> None:
    assert system.story["entry_id"] in _handover(system, nurse, client)["entry_ids"]


@then(parsers.parse('"{user}" cannot read the entry'))
def cannot_read(system: System, user: str) -> None:
    result = system.driver.entry(user, system.story["entry_id"])
    assert result.status == 403, f"expected 403, got {result.status}"


@then(parsers.parse('"{user}" can read the entry'))
def can_read(system: System, user: str) -> None:
    result = system.driver.entry(user, system.story["entry_id"])
    assert result.ok, f"{user} cannot read the entry: {result.status} {result.body}"


def _context_ids(system: System, nurse: str, visit: str) -> list[str]:
    result = system.driver.context(nurse, visit)
    assert result.ok, result.body
    return [e["id"] for e in result.body["recent_entries"]]


@then(parsers.parse('the context of visit "{visit}" for "{nurse}" does not include the entry'))
def context_without(system: System, visit: str, nurse: str) -> None:
    assert system.story["entry_id"] not in _context_ids(system, nurse, visit)


@then(parsers.parse('the context of visit "{visit}" for "{nurse}" includes the entry'))
def context_with(system: System, visit: str, nurse: str) -> None:
    assert system.story["entry_id"] in _context_ids(system, nurse, visit)


def _audit(system: System) -> list[dict[str, Any]]:
    result = system.driver.audit("admin")
    assert result.ok, result.body
    return result.body


@then(parsers.parse('the audit log shows that "{nurse}" approved the entry'))
def audit_approval(system: System, nurse: str) -> None:
    wanted = (_user_id(system, nurse), "approve", f"entry:{system.story['entry_id']}")
    assert wanted in [(r["who"], r["action"], r["what"]) for r in _audit(system)]


@when("the entry is written straight into the record as approved without an approver")
def write_unapproved(system: System) -> None:
    _write(system, replace(_stored(system), status=EntryStatus.APPROVED))


@when("the entry is written straight into the record again with other text")
def write_over_approved(system: System) -> None:
    stored = _stored(system)
    system.story["approved_texts"] = [s.text for s in stored.sentences]
    other = Sentence(
        stored.sentences[0].section,
        "Nachträglich geänderter Text.",
        (SourceRef(SourceKind.NURSE, stored.author_id),),
    )
    _write(system, replace(stored, sentences=(other,)))


@when("the entry is written straight into the record as a draft with an approver")
def write_draft_with_approver(system: System) -> None:
    _write(
        system,
        replace(_stored(system), approved_by="n-02", approved_at=datetime(2026, 12, 2, tzinfo=UTC)),
    )


@when(parsers.parse('the entry is written straight into the record as approved by "{nurse}"'))
def write_approved_by_other(system: System, nurse: str) -> None:
    _write(
        system,
        replace(
            _stored(system),
            status=EntryStatus.APPROVED,
            approved_by=_user_id(system, nurse),
            approved_at=datetime(2026, 12, 2, tzinfo=UTC),
        ),
    )


def _write(system: System, entry: Any) -> None:
    try:
        system.workflow.store.save_entry(entry)
    except Exception as exc:  # the store is expected to refuse
        system.story["store_error"] = exc
    else:
        system.story["store_error"] = None


@then("the record refuses it because an approval is required")
def refused_approval_required(system: System) -> None:
    assert isinstance(system.story["store_error"], ApprovalRequired), system.story["store_error"]


@then("the record refuses it because of the entry's state")
def refused_by_record(system: System) -> None:
    assert isinstance(system.story["store_error"], InvalidState), system.story["store_error"]


@then("the stored entry still has its approved text")
def approved_text_kept(system: System) -> None:
    stored = _stored(system)
    assert stored.status is EntryStatus.APPROVED
    assert [s.text for s in stored.sentences] == system.story["approved_texts"]


# --- the version in the nurse's language ---------------------------------


@then(parsers.parse('beside it there is a version in "{lang}" with one line for each sentence'))
def version_beside(system: System, lang: str) -> None:
    assert _last(system).ok, _last(system).body
    entry = _entry(system)
    assert entry["back_translation_language"] == lang
    assert entry["sentences"]
    assert len(entry["back_translation"]) == len(entry["sentences"])
    assert all(line.strip() for line in entry["back_translation"])


@then("there is no second version beside it")
def no_version(system: System) -> None:
    entry = _entry(system)
    assert entry["back_translation_language"] is None
    assert entry["back_translation"] == []


@when(parsers.parse('the nurse "{nurse}" saves the entry again without changes'))
def save_again(system: System, nurse: str) -> None:
    _remember(system, system.driver.edit(nurse, system.story["entry_id"], _lines(system)))
    assert _last(system).ok, _last(system).body


# --- findings and the preliminary mark -----------------------------------


@then(parsers.parse('at least one sentence cites finding "{fid}"'))
def cites_finding(system: System, fid: str) -> None:
    assert _last(system).ok, _last(system).body
    assert any(_cites(s, "finding", fid) for s in _entry(system)["sentences"])


@then(parsers.parse('no sentence that cites finding "{fid}" is marked preliminary'))
def not_preliminary(system: System, fid: str) -> None:
    for s in _entry(system)["sentences"]:
        if _cites(s, "finding", fid):
            assert s["preliminary"] is False, s["text"]


@then(parsers.parse('every sentence that cites finding "{fid}" is marked preliminary'))
def all_preliminary(system: System, fid: str) -> None:
    for s in _entry(system)["sentences"]:
        if _cites(s, "finding", fid):
            assert s["preliminary"] is True, s["text"]


def _source(system: System, fid: str) -> dict[str, Any] | None:
    return next(
        (s for s in system.story["view"]["sources"] if s["kind"] == "finding" and s["id"] == fid),
        None,
    )


@then(parsers.parse('the source "{fid}", where it is cited, is described as not yet reviewed'))
def described_unreviewed(system: System, fid: str) -> None:
    source = _source(system, fid)
    if source is not None:
        assert "not yet reviewed" in source["label"], source["label"]


@then(parsers.parse('the source "{fid}" is not described as not yet reviewed'))
def described_reviewed(system: System, fid: str) -> None:
    source = _source(system, fid)
    assert source is not None
    assert "not yet reviewed" not in source["label"], source["label"]


@given(parsers.parse('the draft has a preliminary sentence citing finding "{fid}"'))
def has_preliminary(system: System, fid: str) -> None:
    assert any(
        _cites(s, "finding", fid) and s["preliminary"] for s in _entry(system)["sentences"]
    ), "the draft has no preliminary sentence for this finding"


@when(parsers.parse('the nurse "{nurse}" rewrites the sentence citing finding "{fid}" as "{text}"'))
def rewrite(system: System, nurse: str, fid: str, text: str) -> None:
    before = _entry(system)["sentences"]
    target = next(i for i, s in enumerate(before) if _cites(s, "finding", fid))
    system.story["before_edit"] = before
    system.story["rewritten"] = target
    lines = [(s["section"], text if i == target else s["text"]) for i, s in enumerate(before)]
    _remember(system, system.driver.edit(nurse, system.story["entry_id"], lines))
    assert _last(system).ok, _last(system).body


@then(parsers.parse('the sentence "{text}" is sourced to the nurse "{nurse}"'))
def sourced_to_nurse(system: System, text: str, nurse: str) -> None:
    sentence = next(s for s in _entry(system)["sentences"] if s["text"] == text)
    assert sentence["sources"] == [{"kind": "nurse", "id": _user_id(system, nurse)}]


@then(parsers.parse('the sentence "{text}" is not marked preliminary'))
def sentence_not_preliminary(system: System, text: str) -> None:
    sentence = next(s for s in _entry(system)["sentences"] if s["text"] == text)
    assert sentence["preliminary"] is False


@then("every other sentence keeps its sources and its mark")
def others_kept(system: System) -> None:
    after = {s["text"]: s for s in _entry(system)["sentences"]}
    for i, s in enumerate(system.story["before_edit"]):
        if i == system.story["rewritten"]:
            continue
        assert s["text"] in after, f"line lost: {s['text']!r}"
        assert after[s["text"]]["sources"] == s["sources"], s["text"]
        assert after[s["text"]]["preliminary"] == s["preliminary"], s["text"]


# --- handover ------------------------------------------------------------


@when(parsers.parse('the nurse "{nurse}" opens the handover for client "{client}"'))
@when(parsers.parse('the nurse "{nurse}" opens the handover for client "{client}" again'))
def open_handover(system: System, nurse: str, client: str) -> None:
    system.story.setdefault("handovers", []).append(_handover(system, nurse, client))


@then("the handover is built from exactly that entry")
def built_from_entry(system: System) -> None:
    assert system.story["handovers"][-1]["entry_ids"] == system.story["approved"]


@then("the handover lists what changed")
def lists_changes(system: System) -> None:
    assert system.story["handovers"][-1]["changes"]


@then(parsers.parse('the handover lists the open item "{text}"'))
def lists_open_item(system: System, text: str) -> None:
    assert any(text in item for item in system.story["handovers"][-1]["open_items"])


@then("the handover lists the preliminary sentences under things to watch")
def lists_watch(system: System) -> None:
    handover = system.story["handovers"][-1]
    preliminary = [s["text"] for s in _entry(system)["sentences"] if s["preliminary"]]
    assert preliminary, "the approved entry has no preliminary sentence to watch"
    assert handover["watch_items"], "nothing to watch"
    for text in preliminary:
        assert text not in handover["changes"], f"preliminary sentence listed as a change: {text!r}"


@when(parsers.parse('"{user}" acknowledges the handover'))
def acknowledge(system: System, user: str) -> None:
    result = system.driver.acknowledge(user, system.story["handovers"][-1]["id"])
    system.story["last"] = result
    if result.ok:
        system.story["acknowledged"] = result.body


@then(parsers.parse('the handover shows it was acknowledged by "{nurse}"'))
def acknowledged_by(system: System, nurse: str) -> None:
    assert _last(system).ok, _last(system).body
    assert system.story["acknowledged"]["acknowledged_by"] == _user_id(system, nurse)
    assert system.story["acknowledged"]["acknowledged_at"]
    stored = system.workflow.store.get_handover(system.story["acknowledged"]["id"])
    assert stored.acknowledged_by == _user_id(system, nurse)


@then("both times it is the same handover")
def same_handover(system: System) -> None:
    first, second = system.story["handovers"][-2:]
    assert first["id"] == second["id"]


@then("it is a new handover built from both entries")
def new_handover(system: System) -> None:
    first, last = system.story["handovers"][0], system.story["handovers"][-1]
    assert last["id"] != first["id"]
    assert sorted(last["entry_ids"]) == sorted(system.story["approved"])


# --- BO7: trial drafts for the evaluation --------------------------------


@when(parsers.parse(
    'a trial draft is made for nurse "{nurse}" on visit "{visit}" from "{text}" in "{lang}" with the default model'
))
def trial_draft(system: System, nurse: str, visit: str, text: str, lang: str) -> None:
    system.story["audit_before"] = len(system.workflow.audit.list())
    model = system.workflow.default_model
    view = system.workflow.preview_draft(system.driver.user(nurse), visit, text, lang, model)
    system.story["preview"] = view


@then("the trial draft reports a drafting call and a translation call by the default model")
def preview_calls(system: System) -> None:
    calls = system.story["preview"].calls
    assert len(calls) == 2, calls
    model = system.workflow.models[system.workflow.default_model]
    assert all(c.model in (system.workflow.default_model, model.inner.name) for c in calls), calls


@then("each call reports its attempts and whether the first reply was valid")
def preview_call_info(system: System) -> None:
    for call in system.story["preview"].calls:
        assert call.attempts >= 1
        assert isinstance(call.first_reply_valid, bool)
        assert call.seconds >= 0


@then("the audit log has no new records")
def no_new_audit(system: System) -> None:
    assert len(system.workflow.audit.list()) == system.story["audit_before"]


@given(parsers.parse('the model comparison test set in "{folder}"'))
def comparison_test_set(folder: str) -> None:
    sets = list((REPO_DIR / folder).glob("**/test_set*"))
    assert sets, f"no test set under {folder}/"


@when("the comparison report is read")
def comparison_report(system: System) -> None:
    # The newest comparison of more than one model (not the speech check, not a dry run).
    reports = [p for p in sorted((REPO_DIR / "evaluation" / "reports").glob("*/report.md"))
               if p.read_text(encoding="utf-8").startswith("# Model comparison report")
               and "Only one model produced drafts" not in p.read_text(encoding="utf-8")]
    assert reports, "no comparison report of more than one model"
    system.story["report"] = reports[-1].read_text(encoding="utf-8")


@then(parsers.parse("it has one table per measure: {measures}"))
def report_measures(system: System, measures: str) -> None:
    for measure in measures.split(", "):
        assert measure.lower() in system.story["report"].lower(), measure


@then("it recommends one model")
def report_recommends(system: System) -> None:
    text = system.story["report"]
    assert "## Recommendation" in text
    recommendation = text.split("## Recommendation", 1)[1]
    assert re.search(r"`[^`]+` does best", recommendation), "the recommendation names no model"
    assert "G4" in recommendation, "a hosted model needs decision G4; the recommendation must say so"


# --- BO8: replacing a part -----------------------------------------------


@given(parsers.parse('a configuration that adds a second language model "{name}"'))
def second_model_config(system: System, tmp_path: Path, name: str) -> None:
    raw = yaml.safe_load(profile_path("fake").read_text(encoding="utf-8"))
    raw["adapters"]["language_models"].append({"name": name, "adapter": "fake", "options": {}})
    raw["data"] = {k: str((profile_path("fake").parent / v).resolve()) for k, v in raw["data"].items()}
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    system.story["config"] = path


@when("the system starts with that configuration")
def start_with_config(system: System) -> None:
    settings = system.story.get("settings") or settings_mod.load_settings(system.story["config"])
    system.story["settings"] = settings
    system.story["other"] = build_workflow(settings)


@then(parsers.parse('the system reports the language models "{names}"'))
def reports_models(system: System, names: str) -> None:
    listed = [m["name"] for m in system.story["other"].adapters()["language_models"]]
    assert listed == names.split(", ")


@given(parsers.parse('every language model in that profile is available'))
def profile_models_available(system: System) -> None:
    settings = load_settings(profile_path(system.story["profile"]))
    workflow = build_workflow(settings)
    down = [m["name"] for m in workflow.model_list() if not m["available"]]
    assert not down, f"not available (is Ollama running, is the model pulled?): {down}"


@then(parsers.parse('the nurse "{nurse}" can draft with the model "{model}" and the entry names it'))
def draft_with_model(system: System, nurse: str, model: str) -> None:
    other = system.story["other"]
    view = other.draft_from_text(other.find_user(nurse), "v-01", "Doamna a dormit bine.", "ro", model)
    assert view.entry.model == model


@given(parsers.parse('the configuration profile "{profile}"'))
def configuration_profile(system: System, profile: str) -> None:
    missing = missing_adapters(profile)
    if missing:
        pytest.xfail(f"adapter not built yet: {', '.join(missing)}")
    system.story["profile"] = profile


@when("every other scenario is run with that profile")
def run_profile(system: System, tmp_path: Path) -> None:
    # A real model needs far longer than the fakes for the whole suite.
    timeout = 3600 if system.story["profile"].startswith("model-") else 300
    system.story["run"] = run_scenarios(
        tmp_path, {"ACCEPTANCE_PROFILE": system.story["profile"]}, "not meta", timeout
    )


@then("they all pass")
def all_pass(system: System) -> None:
    run = system.story["run"]
    assert run.cases, f"no scenario ran:\n{run.output[-2000:]}"
    assert not run.failed, f"failed with profile {system.story['profile']}: {run.failed}"


class Run:
    def __init__(self, cases: dict[str, str], messages: dict[str, str], output: str) -> None:
        self.cases = cases  # test id -> passed | failed | skipped
        self.messages = messages  # test id -> failure message, for failed tests
        self.output = output

    @property
    def failed(self) -> list[str]:
        return [name for name, outcome in self.cases.items() if outcome == "failed"]


def run_scenarios(tmp_path: Path, env: dict[str, str], marks: str, timeout: int = 300) -> Run:
    """Run the scenarios in a separate pytest process and read the results."""
    report = tmp_path / f"run-{time.monotonic_ns()}.xml"
    command = [
        sys.executable, "-m", "pytest", str(ACCEPTANCE_DIR / "test_scenarios.py"),
        "-m", marks, "-q", "-p", "no:cacheprovider", "--tb=line", f"--junitxml={report}",
    ]
    process = subprocess.run(
        command, cwd=BACKEND_DIR, env={**os.environ, **env},
        capture_output=True, text=True, timeout=timeout,
    )
    cases: dict[str, str] = {}
    messages: dict[str, str] = {}
    if report.exists():
        for case in ET.parse(report).getroot().iter("testcase"):
            name = case.get("name", "")
            problem = case.find("failure")
            if problem is None:
                problem = case.find("error")
            if case.find("skipped") is not None:
                cases[name] = "skipped"
            elif problem is not None:
                cases[name] = "failed"
                messages[name] = problem.get("message", "")
            else:
                cases[name] = "passed"
    return Run(cases, messages, process.stdout + process.stderr)


# --- G7: no audio kept ---------------------------------------------------

AUDIO_MARKER = b"SYNTHETIC-TEST-RECORDING-7f3a9c"


@given("a spoken dictation has been recorded")
def recorded(system: System, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    system_temp = Path(tempfile.gettempdir())
    watched = tmp_path / "temp"
    watched.mkdir()
    # Any temporary file the system makes now lands in a folder we can inspect.
    monkeypatch.setattr(tempfile, "tempdir", str(watched))
    for name in ("TMPDIR", "TEMP", "TMP"):
        monkeypatch.setenv(name, str(watched))
    system.story["audio"] = b"RIFF\x00\x00\x00\x00WAVEfmt " + AUDIO_MARKER * 64
    system.story["watched"] = watched
    system.story["system_temp"] = system_temp
    system.story["system_temp_before"] = set(os.listdir(system_temp))
    system.story["started"] = time.time() - 1


@when(parsers.parse('the nurse "{nurse}" sends the recording for visit "{visit}"'))
def send_recording(system: System, nurse: str, visit: str) -> None:
    _remember(system, system.driver.draft_audio(nurse, visit, system.story["audio"]))


@then("the transcript is kept with the entry")
def transcript_kept(system: System) -> None:
    entry = _entry(system)
    assert entry["transcript"].strip() and entry["transcript_language"]


_SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", "dist"}


def _holds_marker(path: Path) -> bool:
    try:
        return AUDIO_MARKER in path.read_bytes()
    except OSError:
        return False


@then("no file holding the recording exists in the temporary folder or the project")
def no_audio_file(system: System) -> None:
    leftovers = [p for p in system.story["watched"].rglob("*")]
    assert not leftovers, f"files left in the temporary folder: {leftovers}"

    temp = system.story["system_temp"]
    new = set(os.listdir(temp)) - system.story["system_temp_before"]
    holding = [temp / n for n in new if (temp / n).is_file() and _holds_marker(temp / n)]
    assert not holding, f"recording found in the system temporary folder: {holding}"

    started = system.story["started"]
    for folder, dirs, files in os.walk(REPO_DIR):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
        for name in files:
            path = Path(folder) / name
            try:
                recent = path.stat().st_mtime >= started
            except OSError:
                continue
            assert not (recent and _holds_marker(path)), f"recording found at {path}"


# --- G8: the audit trail -------------------------------------------------


@then("the audit log shows, in this order:")
def audit_in_order(system: System, datatable: list[list[str]]) -> None:
    header, *rows = datatable
    names = {
        "<entry>": system.story["entry_id"],
        "<handover>": system.story["handovers"][-1]["id"],
    }
    wanted = []
    for row in rows:
        record = dict(zip(header, (c.strip() for c in row), strict=True))
        what = record["what"]
        for placeholder, value in names.items():
            what = what.replace(placeholder, value)
        wanted.append((_user_id(system, record["who"]), record["action"], what))
    actual = [(r["who"], r["action"], r["what"]) for r in _audit(system)]
    position = 0
    for item in wanted:
        assert item in actual[position:], f"missing or out of order: {item}\nlog: {actual}"
        position = actual.index(item, position) + 1


@then("every audit record has a time")
def audit_times(system: System) -> None:
    assert all(r["when"] for r in _audit(system))


# --- G9: logs ------------------------------------------------------------


@given("everything the application logs is captured, down to debug level")
def capture_logs(system: System, caplog: pytest.LogCaptureFixture, capsys: Any) -> None:
    caplog.set_level(logging.DEBUG)
    capsys.readouterr()  # start from empty console output


@then("no log line and no console output contains the dictation, an entry sentence, a translated line or a person's name")
def logs_clean(system: System, caplog: pytest.LogCaptureFixture, capsys: Any) -> None:
    forbidden = set(PERSON_NAMES)
    for view in system.story.get("views", []):
        entry = view["entry"]
        forbidden.add(entry["transcript"])
        forbidden.update(re.split(r"(?<=[.!?])\s+", entry["transcript"]))
        forbidden.update(s["text"] for s in entry["sentences"])
        forbidden.update(entry["back_translation"])
    forbidden = {f for f in forbidden if f.strip()}
    console = capsys.readouterr()
    # The test tools' own loggers are not the application's.
    records = [r for r in caplog.records if not r.name.startswith(("pytest_bdd", "tests."))]
    lines = [r.getMessage() for r in records] + console.out.splitlines() + console.err.splitlines()
    leaks = [(f, line) for line in lines for f in forbidden if f in line]
    assert not leaks, f"text or names in the logs: {leaks[:5]}"


# --- G10: names ----------------------------------------------------------


def _name_pattern(name: str) -> re.Pattern[str]:
    ending = r"\w{0,4}" if len(name) >= 4 else ""
    return re.compile(rf"(?<!\w){re.escape(name)}{ending}(?!\w)", re.IGNORECASE)


@then(parsers.parse('no request to the language model contains the names "{names}"'))
def no_names_sent(system: System, names: str) -> None:
    requests = [r for probe in system.probes.values() for r in probe.requests]
    assert requests, "the language model was never called"
    leaks = []
    for name in names.split(", "):
        pattern = _name_pattern(name)
        for request in requests:
            for found in pattern.findall(request.system + "\n" + request.prompt):
                leaks.append((request.schema.get("title"), found))
    assert not leaks, f"names sent to the model: {sorted(set(leaks))}"


@then(parsers.parse('the draft shows the name "{name}" again'))
def name_restored(system: System, name: str) -> None:
    assert any(name in s["text"] for s in _entry(system)["sentences"])



# --- G3: the hosted model ------------------------------------------------

# Adapters that send data off this machine. Only Claude today.
HOSTED_ADAPTERS = {"claude"}
FAKE_KEY = "sk-ant-test-not-a-real-key"


def _hosted(system: System) -> list[str]:
    settings = system.story["settings"]
    return [m.name for m in settings.language_models if m.adapter in HOSTED_ADAPTERS]


def _product_settings(monkeypatch: pytest.MonkeyPatch) -> Any:
    # The product's config, without reading the local .env file.
    monkeypatch.setattr(settings_mod, "load_env_file", lambda path=None: None)
    return settings_mod.load_settings(DEFAULT_CONFIG)


@given("the product's configuration and no API key")
def product_config_no_key(system: System, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    system.story["settings"] = _product_settings(monkeypatch)


@given("the product's configuration and an API key")
def product_config_with_key(system: System, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    system.story["settings"] = _product_settings(monkeypatch)


@when("the system starts with that configuration, with stand-ins for the hosted models")
def start_with_stand_ins(system: System) -> None:
    start_with_config(system)
    other = system.story["other"]
    hosted = set(_hosted(system))
    probes = {}
    for name, model in list(other.models.items()):
        # A hosted model is replaced by a stand-in so nothing leaves the machine.
        probes[name] = ProbeModel(FakeLanguageModel(name) if name in hosted else model)
        other.models[name] = probes[name]
    system.story["other_probes"] = probes


@then("the configuration lists at least one hosted model")
def lists_hosted(system: System) -> None:
    assert _hosted(system), "no hosted model in the product configuration"


@then("the default language model is not a hosted model")
def default_not_hosted(system: System) -> None:
    assert system.story["other"].default_model not in _hosted(system)


@then("every hosted model reports that it is unavailable")
def hosted_unavailable(system: System) -> None:
    other = system.story["other"]
    for name in _hosted(system):
        assert other.models[name].available() is False, f"{name} is available without a key"


@when(parsers.parse('the nurse "{nurse}" drafts an entry for visit "{visit}" without naming a model'))
def draft_default_model(system: System, nurse: str, visit: str) -> None:
    other = system.story["other"]
    other.draft_from_text(other.find_user(nurse), visit, "Doamna a dormit bine.", "ro", None)


@when(parsers.parse('the nurse "{nurse}" opens the handover for client "{client}" in that system'))
def handover_in_other(system: System, nurse: str, client: str) -> None:
    other = system.story["other"]
    other.handover_for(other.find_user(nurse), client)


def _hosted_calls(system: System) -> list[Any]:
    probes = system.story["other_probes"]
    return [r for name in _hosted(system) for r in probes[name].requests]


@then("no hosted model was called")
def hosted_not_called(system: System) -> None:
    assert _hosted(system), "no hosted model in the product configuration"
    assert _hosted_calls(system) == []


@when(parsers.parse('the nurse "{nurse}" drafts an entry for visit "{visit}" naming the hosted model'))
def draft_hosted(system: System, nurse: str, visit: str) -> None:
    other = system.story["other"]
    name = _hosted(system)[0]
    view = other.draft_from_text(other.find_user(nurse), visit, "Doamna a dormit bine.", "ro", name)
    assert view.entry.model == name


@then("the hosted model was called for that draft only")
def hosted_called_once(system: System) -> None:
    titles = sorted(r.schema.get("title") for r in _hosted_calls(system))
    assert titles == ["BackTranslation", "Draft"], titles


# --- G5: the database itself ---------------------------------------------



@given("the Postgres record store on the test database, loaded with the scenario set")
def postgres_store(system: System) -> None:
    psycopg = pytest.importorskip("psycopg")
    if os.environ.get("ACCEPTANCE_MUTATION"):
        pytest.skip("not a mutation target; kept out of the parallel mutation runs")
    try:
        psycopg.connect(TEST_DSN, connect_timeout=3).close()
    except psycopg.OperationalError as exc:
        pytest.skip(f"the test database is not reachable: {exc}")
    prepare_test_schema()
    choice = AdapterChoice("postgres_fhir_r4", {"seed": "data/scenario", "reset": True, "dsn": TEST_DSN})
    check_test_database(replace(load_settings(profile_path("fake")), records=choice))
    store = load_adapter("records", choice)
    # A draft and an approved entry, written the normal way through the store.
    workflow = build_workflow(load_settings(profile_path("fake")))
    workflow.store = store
    ana = workflow.find_user("ana")
    draft = workflow.draft_from_text(ana, "v-01", "Doamna Hilde a dormit prost.", "ro").entry
    approved = workflow.draft_from_text(ana, "v-01", "Rana arată mai bine.", "ro").entry
    workflow.approve_entry(ana, approved.id)
    system.story["sql"] = {"draft": draft.id, "approved": approved.id}


_SQL = {
    "an approved entry without an approver": (
        "update entry set status = 'final', resource = jsonb_set(resource, '{status}', '\"final\"')"
        " where id = %(draft)s"
    ),
    'an approved entry approved by "n-02" for an entry by "n-01"': (
        "update entry set status = 'final', approved_by = 'n-02', approved_at = now(),"
        " resource = jsonb_set(jsonb_set(resource, '{status}', '\"final\"'), '{attester}',"
        " jsonb_build_array(jsonb_build_object('mode', 'legal',"
        " 'time', to_char(now() at time zone 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS.US\"+00:00\"'),"
        " 'party', jsonb_build_object('reference', 'Practitioner/n-02'))))"
        " where id = %(draft)s"
    ),
    "a draft entry with an approver": (
        "update entry set approved_by = 'n-01', approved_at = now() where id = %(draft)s"
    ),
    "a change to the text of an approved entry": (
        "update entry set resource = jsonb_set(resource, '{title}', '\"geändert\"')"
        " where id = %(approved)s"
    ),
    "a delete of an entry": "delete from entry where id = %(draft)s",
}


@when(parsers.parse("{sql} is sent to the database with plain SQL"))
def send_sql(system: System, sql: str) -> None:
    import psycopg

    system.story["sql_error"] = None
    with psycopg.connect(TEST_DSN) as conn:
        try:
            conn.execute(_SQL[sql], system.story["sql"])
            conn.commit()
        except psycopg.Error as exc:
            conn.rollback()
            system.story["sql_error"] = exc


@then(parsers.parse("the database refuses it with {refusal}"))
def database_refuses(system: System, refusal: str) -> None:
    error = system.story["sql_error"]
    assert error is not None, "the database accepted the write"
    if refusal.startswith("the check "):
        assert error.diag.constraint_name == refusal.removeprefix("the check "), (
            error.diag.constraint_name, str(error)
        )
    elif refusal.startswith("the error code "):
        assert error.sqlstate == refusal.removeprefix("the error code "), (error.sqlstate, str(error))


# --- Wave 3 rules --------------------------------------------------------

# Ids as the data sets write them (f-001, t-01, ev-12, e-1a2b3c4d5e ...) and
# the placeholders that stand for names on the way to a model.
ID_OR_PLACEHOLDER = re.compile(
    r"\b[a-z]{1,2}-(?:\d{2,3}(?:-\d+)?|[0-9a-f]{10})\b|\[\[[A-Z_]+_\d+\]\]"
)


@given(parsers.parse('the language model will also write "{text}" in section "{section}" citing task "{tid}"'))
def plant_task(system: System, text: str, section: str, tid: str) -> None:
    _plant(system, text, section, [{"kind": "task", "id": tid}])


@then("no text shown to the nurse contains an id or a placeholder")
def no_ids_shown(system: System) -> None:
    assert _last(system).ok, _last(system).body
    view = system.story["view"]
    shown = [s["text"] for s in view["entry"]["sentences"]]
    shown += list(view["entry"]["back_translation"])
    shown += [r["text"] for r in view["rejected"]]
    shown += [s["label"] for s in view["sources"]] + [s["text"] for s in view["sources"]]
    for handover in system.story.get("handovers", []):
        shown += handover["changes"] + handover["open_items"] + handover["watch_items"]
    found = [(text, m.group(0)) for text in shown for m in [ID_OR_PLACEHOLDER.search(text)] if m]
    assert not found, f"ids or placeholders shown to the nurse: {found[:5]}"


@then("the handover lists the heel wound under things to watch")
def watch_heel_wound(system: System) -> None:
    watch = system.story["handovers"][-1]["watch_items"]
    assert any(re.search(r"Ferse|Wunde", item, re.IGNORECASE) for item in watch), watch


@when("a handover that lists the draft is written straight into the record")
def write_handover_with_draft(system: System) -> None:
    from app.domain.models import Handover

    entry = _stored(system)
    handover = Handover(
        id="h-test-draft", client_id=entry.client_id, created_at=datetime(2026, 12, 2, tzinfo=UTC),
        entry_ids=(entry.id,), changes=("Entwurf",), open_items=(), watch_items=(),
    )
    _write_handover(system, handover)


@when("the acknowledged handover is written straight into the record with other text")
def write_over_acknowledged(system: System) -> None:
    stored = system.workflow.store.get_handover(system.story["acknowledged"]["id"])
    system.story["acknowledged_changes"] = list(stored.changes)
    _write_handover(system, replace(stored, changes=("Nachträglich geändert.",)))


def _write_handover(system: System, handover: Any) -> None:
    try:
        system.workflow.store.save_handover(handover)
    except Exception as exc:  # the store is expected to refuse
        system.story["store_error"] = exc
    else:
        system.story["store_error"] = None


@then("the record refuses it")
def record_refuses(system: System) -> None:
    from app.domain.errors import DomainError

    assert isinstance(system.story["store_error"], DomainError), system.story["store_error"]


@then("the stored handover still has its acknowledged text")
def handover_unchanged(system: System) -> None:
    stored = system.workflow.store.get_handover(system.story["acknowledged"]["id"])
    assert list(stored.changes) == system.story["acknowledged_changes"]
    assert stored.acknowledged_by is not None


# --- Wave 4 preparation: rules as built ----------------------------------


@then(parsers.parse('the language model was not shown the open task "{tid}" "{description}"'))
def task_not_shown(system: System, tid: str, description: str) -> None:
    drafts = [r for p in system.probes.values() for r in p.requests if r.schema.get("title") == "Draft"]
    assert drafts, "the model was never asked for a draft"
    for request in drafts:
        assert description not in request.prompt, "the open task was in the draft prompt"
        assert not re.search(rf"\b{re.escape(tid)}\b", request.prompt), "the task id was in the draft prompt"


@then("no sentence of the draft rests on an open task")
def no_task_sentence(system: System) -> None:
    assert _last(system).ok, _last(system).body
    for s in _entry(system)["sentences"]:
        assert not any(r["kind"] == "task" for r in s["sources"]), s["text"]


@given(parsers.parse('the language model will report under things to watch "{text}"'))
def plant_watch_item(system: System, text: str) -> None:
    system.model.extra_handover.setdefault("watch_items", []).append(text)


@then(parsers.parse('the handover lists "{word}" under things to watch'))
def watch_lists(system: System, word: str) -> None:
    watch = system.story["handovers"][-1]["watch_items"]
    assert any(word in item for item in watch), watch


@then(parsers.parse('no part of the handover mentions "{text}"'))
def handover_silent(system: System, text: str) -> None:
    handover = system.story["handovers"][-1]
    items = handover["changes"] + handover["open_items"] + handover["watch_items"]
    assert not any(text in item for item in items), items


@given(parsers.parse('the language model of the profile "{profile}"'))
def live_profile(system: System, profile: str) -> None:
    from tests.acceptance.harness import WorkflowDriver, build_system

    workflow, probes = build_system(profile)
    assert all(p.available() for p in probes.values()), f"a model of {profile} is not available"
    system.workflow, system.probes, system.driver = workflow, probes, WorkflowDriver(workflow)
