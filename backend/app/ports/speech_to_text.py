from __future__ import annotations

from typing import Protocol

from app.domain.models import Transcript


class SpeechToText(Protocol):
    name: str

    def available(self) -> bool:
        """Can speech be transcribed right now? Cheap; does not load the model."""
        ...

    def transcribe(self, audio: bytes, language: str | None = None) -> Transcript:
        """Turn recorded speech into text.

        `audio` is the file exactly as the browser recorded it. The adapter
        must accept webm/opus, ogg, mp4 and wav, and work out the format
        from the bytes. `language` is a hint (ISO 639-1 code); when it is
        None the adapter detects the language. The transcript stays in the
        spoken language; translation is the language model's job.

        The audio is never kept (decision G7). An adapter that needs a file
        on disk writes a temporary one and removes it before returning,
        also when it fails.

        Raises `SpeechUnavailable` when the model cannot be used, and
        `SpeechError` when the audio cannot be decoded or transcribed.
        """
        ...


class SpeechError(Exception):
    """The audio could not be turned into text."""


class SpeechUnavailable(SpeechError):
    """Speech recognition cannot be used right now."""
