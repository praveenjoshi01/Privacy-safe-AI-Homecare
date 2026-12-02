"""Mutation checks: switch off the rule a scenario protects, and see it fail.

The fake parts already make several outcomes come true, so a scenario could
pass even if the rule it is about were missing. Each mutation below removes
one rule, the way a careless change might, and names the scenarios (by tag)
that must then fail. `test_mutations.py` runs them.

A mutation is chosen with the environment variable ACCEPTANCE_MUTATION and
applied by the `system` fixture: `before` runs before the system is built,
`after` once it is built. Mutations patch only this test process.
"""

from __future__ import annotations

import logging
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

import pytest

import app.config.settings as settings_mod
import app.core.handover as handover_mod
import app.core.placeholders as placeholders_mod
import app.core.review as review_mod
import app.core.workflow as workflow_mod
from app.core.source_check import CheckResult
from app.domain.models import AuditRecord, Role, SourceKind, SourceRef

MP = pytest.MonkeyPatch


@dataclass(frozen=True)
class Mutation:
    about: str
    targets: tuple[str, ...]  # scenario tags that must fail
    before: Callable[[MP], None] | None = None
    after: Callable[[MP, Any], None] | None = None


_check = workflow_mod.check


def _patch_check(mp: MP, change: Callable[[CheckResult, Any], CheckResult]) -> None:
    def check(sentences: Any, context: Any, sections: Any, nurse_id: Any = None) -> CheckResult:
        return change(_check(sentences, context, sections, nurse_id), context)

    mp.setattr(workflow_mod, "check", check)


def _let_through(reasons: tuple[str, ...]) -> Callable[[MP], None]:
    def apply(mp: MP) -> None:
        def change(result: CheckResult, context: Any) -> CheckResult:
            passed = tuple(r.sentence for r in result.rejected if r.reason.startswith(reasons))
            kept = tuple(r for r in result.rejected if not r.reason.startswith(reasons))
            return CheckResult(result.accepted + passed, kept)

        _patch_check(mp, change)

    return apply


def _any_source_valid(mp: MP) -> None:
    def change(result: CheckResult, context: Any) -> CheckResult:
        valid = context.source_ids()
        passed = tuple(
            r.sentence
            for r in result.rejected
            if any((s.kind, s.id) in valid for s in r.sentence.sources)
        )
        kept = tuple(r for r in result.rejected if r.sentence not in passed)
        return CheckResult(result.accepted + passed, kept)

    _patch_check(mp, change)


def _preliminary(value: bool) -> Callable[[MP], None]:
    def apply(mp: MP) -> None:
        def change(result: CheckResult, context: Any) -> CheckResult:
            accepted = tuple(replace(s, preliminary=value) for s in result.accepted)
            return CheckResult(accepted, result.rejected)

        _patch_check(mp, change)

    return apply


def _dictation_not_kept(mp: MP) -> None:
    original = workflow_mod.Workflow._draft

    def draft(self: Any, *args: Any) -> Any:
        view = original(self, *args)
        return replace(view, entry=replace(view.entry, dictation_id=""))

    mp.setattr(workflow_mod.Workflow, "_draft", draft)


def _record_shows_drafts(mp: MP, system: Any) -> None:
    store = system.workflow.store
    original = store.list_entries
    mp.setattr(store, "list_entries", lambda client_id, status=None: original(client_id))


def _drop_audit(actions: tuple[str, ...]) -> Callable[[MP, Any], None]:
    def apply(mp: MP, system: Any) -> None:
        audit = system.workflow.audit
        original = audit.record

        def record(item: AuditRecord) -> None:
            if item.action not in actions:
                original(item)

        mp.setattr(audit, "record", record)

    return apply


def _author_check_off(mp: MP) -> None:
    mp.setattr(review_mod, "_own_draft", lambda store, entry_id, user: store.get_entry(entry_id))


def _store_rules_off(mp: MP, system: Any) -> None:
    store = system.workflow.store
    entries = store._entries  # fake store only; mutation checks run on the fake profile
    mp.setattr(store, "save_entry", lambda entry: entries.__setitem__(entry.id, entry))


def _reading_language(rule: Callable[[Any, str], str | None]) -> Callable[[MP], None]:
    def apply(mp: MP) -> None:
        mp.setattr(workflow_mod.Workflow, "_reading_language", staticmethod(rule))

    return apply


def _approve_without_version(mp: MP) -> None:
    def approve_entry(self: Any, user: Any, entry_id: str) -> Any:
        return self._view(review_mod.approve(self.store, self.audit, entry_id, user, self._now()))

    mp.setattr(workflow_mod.Workflow, "approve_entry", approve_entry)


class _Everything:
    def __contains__(self, item: object) -> bool:
        return True


def _any_language(mp: MP, system: Any) -> None:
    mp.setattr(system.workflow, "languages", _Everything())


def _acknowledge_ignored(mp: MP) -> None:
    mp.setattr(
        handover_mod, "acknowledge",
        lambda store, audit, handover_id, user, now: store.get_handover(handover_id),
    )


def _anyone_acknowledges(mp: MP) -> None:
    original = handover_mod.acknowledge

    def acknowledge(store: Any, audit: Any, handover_id: str, user: Any, now: Any) -> Any:
        return original(store, audit, handover_id, replace(user, role=Role.NURSE), now)

    mp.setattr(handover_mod, "acknowledge", acknowledge)


def _handover_always_new(mp: MP, system: Any) -> None:
    mp.setattr(system.workflow.store, "latest_handover", lambda client_id: None)


def _preview_saves(mp: MP) -> None:
    mp.setattr(workflow_mod.Workflow, "preview_draft", workflow_mod.Workflow.draft_from_text)


def _config_names_ignored(mp: MP) -> None:
    original = settings_mod._choice

    def choice(raw: dict[str, Any]) -> Any:
        return replace(original(raw), name=raw["adapter"])

    mp.setattr(settings_mod, "_choice", choice)


def _edit_resources_everything(mp: MP) -> None:
    original = review_mod.edit_draft

    def edit_draft(store: Any, audit: Any, entry_id: str, user: Any, sentences: Any, *rest: Any) -> Any:
        nurse = (SourceRef(SourceKind.NURSE, user.id),)
        sentences = tuple(replace(s, sources=nurse, preliminary=False) for s in sentences)
        return original(store, audit, entry_id, user, sentences, *rest)

    mp.setattr(review_mod, "edit_draft", edit_draft)


def _edit_keeps_preliminary(mp: MP) -> None:
    original = review_mod.edit_draft

    def edit_draft(store: Any, audit: Any, entry_id: str, user: Any, sentences: Any, *rest: Any) -> Any:
        sentences = tuple(
            replace(s, preliminary=True) if s.sources[0].kind is SourceKind.NURSE else s
            for s in sentences
        )
        return original(store, audit, entry_id, user, sentences, *rest)

    mp.setattr(review_mod, "edit_draft", edit_draft)


def _audio_kept(mp: MP, system: Any) -> None:
    speech = system.workflow.speech
    original = speech.transcribe

    def transcribe(audio: bytes, language: str | None = None) -> Any:
        with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as handle:
            handle.write(audio)  # and forget to remove it
        return original(audio, language)

    mp.setattr(speech, "transcribe", transcribe)


def _text_logged(mp: MP) -> None:
    original = workflow_mod.Workflow.draft_from_text

    def draft_from_text(self: Any, user: Any, visit_id: str, text: str, *rest: Any) -> Any:
        logging.getLogger("app.core.workflow").debug("drafting from %r", text)
        return original(self, user, visit_id, text, *rest)

    mp.setattr(workflow_mod.Workflow, "draft_from_text", draft_from_text)


def _hosted_default(mp: MP) -> None:
    original = settings_mod.load_settings

    def load_settings(config_path: Any = None) -> Any:
        settings = original(config_path)
        hosted = [m.name for m in settings.language_models if m.adapter == "claude"]
        return replace(settings, default_language_model=hosted[0]) if hosted else settings

    mp.setattr(settings_mod, "load_settings", load_settings)


def _key_ignored(mp: MP) -> None:
    import app.adapters.llm.claude as claude

    mp.setattr(claude.ClaudeLanguageModel, "available", lambda self: True)


def _model_choice_ignored(mp: MP) -> None:
    original = workflow_mod.Workflow._model
    mp.setattr(workflow_mod.Workflow, "_model", lambda self, name: original(self, None))


def _masking_off(mp: MP) -> None:
    mp.setattr(workflow_mod.Workflow, "_masker", lambda self, *args, **kwargs: workflow_mod.Masker([]))


def _no_name_endings(mp: MP) -> None:
    mp.setattr(placeholders_mod, "MAX_ENDING", 0)


import app.core.drafting as drafting_mod


def _tasks_shown(mp: MP) -> None:
    original = drafting_mod.context_to_data

    def context_to_data(context: Any, sections: Any) -> Any:
        data = original(context, sections)
        data["open_tasks"] = [{"id": t.id, "description": t.description} for t in context.open_tasks]
        return data

    mp.setattr(drafting_mod, "context_to_data", context_to_data)


def _handover_store_rules_off(mp: MP, system: Any) -> None:
    store = system.workflow.store
    handovers = store._handovers  # fake store only; mutation checks run on the fake profile
    mp.setattr(store, "save_handover", lambda h: handovers.__setitem__(h.id, h))


def _model_watch_items_dropped(mp: MP) -> None:
    original = handover_mod._model_items

    def model_items(reply: Any, key: str, *rest: Any) -> Any:
        return [] if key == "watch_items" else original(reply, key, *rest)

    mp.setattr(handover_mod, "_model_items", model_items)


def _report_without_recommendation(mp: MP) -> None:
    from pathlib import Path

    original = Path.read_text

    def read_text(self: Path, *args: Any, **kwargs: Any) -> str:
        text = original(self, *args, **kwargs)
        return text.split("## Recommendation", 1)[0] if self.name == "report.md" else text

    mp.setattr(Path, "read_text", read_text)


MUTATIONS: dict[str, Mutation] = {
    "report-without-recommendation": Mutation(
        "the comparison report ends before its recommendation",
        ("bo7_report",),
        before=_report_without_recommendation,
    ),
    "ids-kept": Mutation(
        "ids a model writes into a sentence are not removed",
        ("bo1_no_ids",),
        before=lambda mp: mp.setattr(drafting_mod, "strip_ids", lambda text, known_ids=(): text),
    ),
    "tasks-shown-to-model": Mutation(
        "the open tasks are given to the model when it drafts",
        ("bo5_task_not_dictated",),
        before=_tasks_shown,
    ),
    "handover-store-rules-off": Mutation(
        "the record store saves any handover it is given",
        ("g5_handover_approved_only", "g5_handover_frozen"),
        after=_handover_store_rules_off,
    ),
    "model-watch-items-dropped": Mutation(
        "the model's watch items are thrown away",
        ("bo6_disagreement",),
        before=_model_watch_items_dropped,
    ),
    "untraceable-items-kept": Mutation(
        "handover items that cannot be traced to the entries are kept",
        ("bo6_untraceable",),
        before=lambda mp: mp.setattr(handover_mod._Known, "traceable", lambda self, item: True),
    ),
    "hosted-model-default": Mutation(
        "the hosted model is the default",
        ("g3_not_default", "g3_only_when_named"),
        before=_hosted_default,
    ),
    "hosted-key-ignored": Mutation(
        "the hosted model counts as available without a key",
        ("g3_not_default",),
        before=_key_ignored,
    ),
    "model-choice-ignored": Mutation(
        "the model named in a request is ignored; the default is always used",
        ("g3_only_when_named",),
        before=_model_choice_ignored,
    ),
    "source-check-off": Mutation(
        "sentences without a valid source are let through",
        ("bo5_no_source", "bo5_unknown_source", "bo5_half_sourced", "bo5_other_client"),
        before=_let_through(("no source", "source not in context")),
    ),
    "source-check-any-valid": Mutation(
        "a sentence passes when any one of its sources is valid",
        ("bo5_half_sourced",),
        before=_any_source_valid,
    ),
    "section-check-off": Mutation(
        "sentences in sections the template does not have are let through",
        ("bo1_section",),
        before=_let_through(("unknown section",)),
    ),
    "entry-not-german": Mutation(
        "the entry is written in another language than German",
        ("bo1_sourced", "bo3_romanian", "bo3_german_only"),
        before=lambda mp: mp.setattr(workflow_mod, "ENTRY_LANGUAGE", "ro"),
    ),
    "dictation-not-kept": Mutation(
        "the entry does not keep the id of its dictation",
        ("bo1_sourced",),
        before=_dictation_not_kept,
    ),
    "record-shows-drafts": Mutation(
        "the record lists drafts as if they were approved",
        ("bo2_unapproved",),
        after=_record_shows_drafts,
    ),
    "drafts-readable-by-all": Mutation(
        "anyone may read anyone's draft",
        ("bo2_unapproved",),
        before=lambda mp: mp.setattr(
            workflow_mod.Workflow, "_may_read", staticmethod(lambda user, entry: True)
        ),
    ),
    "approval-not-audited": Mutation(
        "approvals are not written to the audit log",
        ("bo2_approved", "g8_trail"),
        after=_drop_audit(("approve",)),
    ),
    "reads-not-audited": Mutation(
        "reads are not written to the audit log",
        ("g8_trail",),
        after=_drop_audit(("read",)),
    ),
    "author-check-off": Mutation(
        "anyone may approve anyone's draft",
        ("bo2_other_person",),
        before=_author_check_off,
    ),
    "store-rules-off": Mutation(
        "the record store saves whatever it is given",
        ("bo2_direct_write", "g5_no_overwrite", "g5_draft_with_approver", "g5_author_approves"),
        after=_store_rules_off,
    ),
    "no-reading-version": Mutation(
        "no version in the nurse's language is made",
        ("bo3_romanian", "bo3_dictation_language"),
        before=_reading_language(lambda user, language: None),
    ),
    "reading-version-from-profile": Mutation(
        "the version follows the profile language, not the language dictated in",
        ("bo3_dictation_language",),
        before=_reading_language(lambda user, language: None if user.language == "de" else user.language),
    ),
    "reading-version-always": Mutation(
        "a version is made even for a German dictation by a German-speaking nurse",
        ("bo3_german_only",),
        before=_reading_language(lambda user, language: language),
    ),
    "approve-without-version": Mutation(
        "approval does not wait for the version in the nurse's language",
        ("bo3_incomplete",),
        before=_approve_without_version,
    ),
    "any-dictation-language": Mutation(
        "a dictation in any language is accepted",
        ("bo3_unsupported",),
        after=_any_language,
    ),
    "preliminary-never": Mutation(
        "sentences resting on unreviewed findings are not marked preliminary",
        ("bo4_labelled", "g6_takeover", "bo6_handover"),
        before=_preliminary(False),
    ),
    "preliminary-always": Mutation(
        "every sentence is marked preliminary, reviewed findings included",
        ("bo4_labelled",),
        before=_preliminary(True),
    ),
    "acknowledge-ignored": Mutation(
        "acknowledging a handover records nothing",
        ("bo6_handover",),
        before=_acknowledge_ignored,
    ),
    "handover-always-new": Mutation(
        "a new handover is built every time it is opened",
        ("bo6_stable",),
        after=_handover_always_new,
    ),
    "anyone-acknowledges": Mutation(
        "any role may acknowledge a handover",
        ("bo6_nurses_only",),
        before=_anyone_acknowledges,
    ),
    "preview-saves": Mutation(
        "a trial draft is saved and logged like a real one",
        ("bo7_preview",),
        before=_preview_saves,
    ),
    "config-names-ignored": Mutation(
        "the configuration's model names are ignored",
        ("bo8_config_names",),
        before=_config_names_ignored,
    ),
    "edit-resources-everything": Mutation(
        "an edit sources every line to the nurse, also the untouched ones",
        ("g6_takeover",),
        before=_edit_resources_everything,
    ),
    "edit-keeps-preliminary": Mutation(
        "a line the nurse rewrote stays preliminary",
        ("g6_takeover",),
        before=_edit_keeps_preliminary,
    ),
    "audio-kept": Mutation(
        "the speech step leaves a temporary copy of the recording",
        ("g7_no_audio",),
        after=_audio_kept,
    ),
    "text-logged": Mutation(
        "the dictation text is written to the debug log",
        ("g9_no_text",),
        before=_text_logged,
    ),
    "masking-off": Mutation(
        "names are not replaced before a model call",
        ("g10_known_names", "g10_handover"),
        before=_masking_off,
    ),
    "masking-without-endings": Mutation(
        "names with grammatical endings are not replaced",
        ("g10_known_names",),
        before=_no_name_endings,
    ),
}
