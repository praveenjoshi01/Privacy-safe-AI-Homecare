"""Speech to text with Whisper large-v3-turbo on Apple Silicon (mlx-whisper).

Options:
  model     Hugging Face repo, default "mlx-community/whisper-large-v3-turbo"
            (about 1.6 GB, downloaded on first use)
  fp16      default true

The weights are loaded from the local copy whenever it exists, with no call
to Hugging Face (decision G2: the default setup makes no outside call).
Only when the model is missing is it downloaded once, and the log says so.

Audio arrives exactly as the browser recorded it. ffmpeg decodes it from
memory to 16 kHz mono samples, so nothing is written to disk. Only when
a container cannot be read from a pipe (some mp4 files) a temporary file
is used, and it is removed in a `finally`, also on failure (decision G7).
"""

from __future__ import annotations

import importlib.util
import logging
import os
import shutil
import subprocess
import tempfile
import threading
import time
from typing import Any

from app.domain.models import Transcript
from app.ports.speech_to_text import SpeechError, SpeechUnavailable

log = logging.getLogger("app.adapters.speech.whisper")

SAMPLE_RATE = 16000
DEFAULT_MODEL = "mlx-community/whisper-large-v3-turbo"
_FFMPEG = ["ffmpeg", "-nostdin", "-v", "error", "-i"]
_OUTPUT = ["-f", "f32le", "-ac", "1", "-ar", str(SAMPLE_RATE), "pipe:1"]


class WhisperSpeechToText:
    name = "whisper-large-v3-turbo"

    def __init__(self, options: dict[str, Any]) -> None:
        self.model = str(options.get("model", DEFAULT_MODEL))
        self.fp16 = bool(options.get("fp16", True))
        self._lock = threading.Lock()  # one transcription at a time on the GPU
        self._path: str | None = None  # local folder of the weights, once known

    def available(self) -> bool:
        return shutil.which("ffmpeg") is not None and (
            importlib.util.find_spec("mlx_whisper") is not None
        )

    def transcribe(self, audio: bytes, language: str | None = None) -> Transcript:
        if not self.available():
            raise SpeechUnavailable("ffmpeg or mlx-whisper is not installed")
        if not audio:
            raise SpeechError("the recording is empty")
        samples = decode(audio)
        if samples.size < SAMPLE_RATE // 10:  # under a tenth of a second
            return Transcript("", language or "")
        import mlx_whisper

        started = time.perf_counter()
        try:
            with self._lock:
                result = mlx_whisper.transcribe(
                    samples,
                    path_or_hf_repo=self._weights(),
                    language=language,
                    fp16=self.fp16,
                    condition_on_previous_text=False,
                )
        except Exception as exc:
            raise SpeechError(f"transcription failed: {type(exc).__name__}") from exc
        log.info("speech seconds=%.1f audio_seconds=%.1f", time.perf_counter() - started,
                 samples.size / SAMPLE_RATE)
        return Transcript(
            text=str(result.get("text", "")).strip(),
            language=str(result.get("language") or language or ""),
        )

    def _weights(self) -> str:
        """Folder of the model weights. Local files only; downloads once when absent."""
        if self._path is None:
            from huggingface_hub import snapshot_download
            from huggingface_hub.errors import LocalEntryNotFoundError

            try:
                self._path = snapshot_download(self.model, local_files_only=True)
            except LocalEntryNotFoundError:
                log.warning(
                    "downloading model weights for %s from Hugging Face (first use only)",
                    self.model,
                )
                self._path = snapshot_download(self.model)
        return self._path


def decode(audio: bytes) -> Any:
    """Decode any container ffmpeg knows to float32 samples at 16 kHz."""
    import numpy as np

    out = _run(_FFMPEG + ["pipe:0"] + _OUTPUT, audio)
    if not out:
        # Some mp4 files need a seekable input. The file lives only inside this block.
        fd, path = tempfile.mkstemp(suffix=".audio")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(audio)
            out = _run(_FFMPEG + [path] + _OUTPUT, None)
        finally:
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
    if not out:
        raise SpeechError("the recording could not be decoded")
    return np.frombuffer(out, dtype=np.float32)


def _run(command: list[str], stdin: bytes | None) -> bytes | None:
    try:
        done = subprocess.run(command, input=stdin, capture_output=True, timeout=120, check=False)
    except subprocess.TimeoutExpired as exc:
        raise SpeechError("decoding the recording took too long") from exc
    return done.stdout if done.returncode == 0 else None


def build(options: dict[str, Any]) -> WhisperSpeechToText:
    return WhisperSpeechToText(options)
