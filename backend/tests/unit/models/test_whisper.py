from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from app.adapters.speech.whisper import SAMPLE_RATE, WhisperSpeechToText, decode
from app.ports.speech_to_text import SpeechError

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def _tone(fmt: str, seconds: float = 1.0) -> bytes:
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
         "-f", fmt, "pipe:1"],
        capture_output=True, check=True,
    )
    return out.stdout


@pytest.mark.parametrize("fmt", ["wav", "ogg", "webm", "mp4", "mp4-index-at-end"])
def test_decodes_browser_formats_and_keeps_nothing_on_disk(fmt):
    data = {"mp4": _fragmented_mp4, "mp4-index-at-end": _indexed_at_end_mp4}.get(
        fmt, lambda: _tone(fmt)
    )()
    before = set(Path(tempfile.gettempdir()).glob("*.audio"))
    samples = decode(data)
    assert abs(samples.size - SAMPLE_RATE) < SAMPLE_RATE * 0.2
    assert set(Path(tempfile.gettempdir()).glob("*.audio")) == before


def _fragmented_mp4() -> bytes:
    return subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
         "-c:a", "aac", "-movflags", "frag_keyframe+empty_moov", "-f", "mp4", "pipe:1"],
        capture_output=True, check=True,
    ).stdout


def test_garbage_is_a_speech_error_and_leaves_no_file():
    before = set(Path(tempfile.gettempdir()).glob("*.audio"))
    with pytest.raises(SpeechError):
        decode(b"this is not audio")
    assert set(Path(tempfile.gettempdir()).glob("*.audio")) == before


def test_empty_recording_is_a_speech_error():
    adapter = WhisperSpeechToText({})
    if adapter.available():
        with pytest.raises(SpeechError):
            adapter.transcribe(b"")


def _indexed_at_end_mp4() -> bytes:
    """What a plain mp4 muxer writes: the index (moov) comes last, so a pipe cannot read it."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "clip.mp4"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
             "-c:a", "aac", str(path)],
            check=True,
        )
        return path.read_bytes()


def test_weights_come_from_the_local_copy_without_downloading(monkeypatch):
    import huggingface_hub

    calls = []

    def fake_snapshot(repo, local_files_only=False, **kw):
        calls.append(local_files_only)
        return "/local/weights"

    monkeypatch.setattr(huggingface_hub, "snapshot_download", fake_snapshot)
    adapter = WhisperSpeechToText({})
    assert adapter._weights() == "/local/weights" and calls == [True]


def test_a_missing_model_is_downloaded_once_and_the_log_says_so(monkeypatch, caplog):
    import huggingface_hub
    from huggingface_hub.errors import LocalEntryNotFoundError

    calls = []

    def fake_snapshot(repo, local_files_only=False, **kw):
        calls.append(local_files_only)
        if local_files_only:
            raise LocalEntryNotFoundError("not here")
        return "/downloaded"

    monkeypatch.setattr(huggingface_hub, "snapshot_download", fake_snapshot)
    adapter = WhisperSpeechToText({})
    with caplog.at_level("WARNING"):
        assert adapter._weights() == "/downloaded"
    assert calls == [True, False] and "downloading model weights" in caplog.text
    assert adapter._weights() == "/downloaded" and len(calls) == 2
