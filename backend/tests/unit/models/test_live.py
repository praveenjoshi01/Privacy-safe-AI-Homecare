"""Calls real models. Excluded from `make test`; run with: uv run pytest -m live -s

Needs Ollama (for the local models), ANTHROPIC_API_KEY in the environment
(for Claude) and the `models` dependency group. A model that is not
available is skipped, not failed. Captured replies go to the scratch
folder named by LIVE_SAVE_DIR when it is set.
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import pytest

from app.adapters.llm.replay import save_reply
from app.config.wiring import build_workflow
from app.ports.language_model import ModelRequest

pytestmark = pytest.mark.live

DICTATION_RO = (
    "Doamna a dormit prost în noaptea asta. Rana de la călcâi arată mai bine, "
    "pansamentul a fost schimbat. Tensiunea a fost bună."
)


@pytest.mark.parametrize("model_name", ["gemma3-27b", "qwen3.8-27b", "claude-opus-5-5"])
def test_draft_through_the_product_path(model_name):
    workflow = build_workflow()
    model = workflow.models[model_name]
    if not model.available():
        pytest.skip(f"{model_name} is not available")
    user = workflow.find_user("ana")
    started = time.perf_counter()
    view = workflow.preview_draft(user, "v-01", DICTATION_RO, "ro", model_name)
    seconds = time.perf_counter() - started
    entry = view.entry
    print(f"\n{model_name}: {seconds:.1f}s, {len(entry.sentences)} sentences, "
          f"{len(view.rejected)} rejected")
    for s in entry.sentences:
        print("  ", s.section, "|", s.text, [f"{r.kind.value}:{r.id}" for r in s.sources],
              "(preliminary)" if s.preliminary else "")
    assert entry.sentences, "no sentence survived the source check"


def test_whisper_on_spoken_audio(tmp_path):
    from app.adapters.speech.whisper import build

    speech = build({})
    if not speech.available():
        pytest.skip("whisper is not available")
    wav = tmp_path / "say.aiff"
    subprocess.run(["say", "-v", "Anna", "-o", str(wav),
                    "Die Frau hat gut geschlafen. Die Wunde sieht besser aus."], check=True)
    started = time.perf_counter()
    transcript = speech.transcribe(wav.read_bytes(), None)
    print(f"\nwhisper: {time.perf_counter() - started:.1f}s -> {transcript}")
    assert transcript.language == "de" and "geschlafen" in transcript.text.lower()
