from __future__ import annotations

from typing import Protocol

from app.domain.models import Transcript


class SpeechToText(Protocol):
    name: str

    def transcribe(self, audio: bytes, language: str | None = None) -> Transcript:
        """Turn recorded speech into text.

        `language` is a hint (ISO 639-1 code). When it is None the adapter
        detects the language. The transcript stays in the spoken language;
        translation is the language model's job.
        """
        ...
