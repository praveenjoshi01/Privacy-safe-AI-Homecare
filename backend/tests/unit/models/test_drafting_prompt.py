from __future__ import annotations

from app.adapters.llm.fake import FakeLanguageModel
from app.core.drafting import _restore
from app.core.placeholders import Masker
from app.config.wiring import build_workflow


def test_mangled_placeholders_are_repaired_before_names_return():
    masker = Masker(["Hilde Berger"])
    for written in ("[[PERSON_1]]", "[PERSON_1]", "[[Person 1]]", "[[ PERSON_1 ]]"):
        assert _restore(masker, f"{written} schlief gut.") == "Hilde Berger schlief gut."


def test_system_prompt_states_the_rules_that_matter():
    from app.core.drafting import BACK_TRANSLATION_SYSTEM, DRAFT_SYSTEM

    for phrase in ("[[PERSON_1]]", "reviewed", "sections", "German"):
        assert phrase in DRAFT_SYSTEM
    assert "one translated sentence" in BACK_TRANSLATION_SYSTEM


def test_default_config_still_runs_on_fakes_with_real_models_listed():
    workflow = build_workflow()
    assert workflow.default_model == "fake"
    assert {"fake", "gemma3-27b", "qwen3.8-27b", "claude-opus-5-5"} <= set(workflow.models)
    assert workflow.models["fake"].available() is True
    assert isinstance(workflow.models["fake"], FakeLanguageModel)
