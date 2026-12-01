from __future__ import annotations

from typing import Any

from app.domain.models import Transcript

DEFAULT_TEXT = "Doamna a dormit prost. Rana de la călcâi arată mai bine."
DEFAULT_LANGUAGE = "ro"


class FakeSpeechToText:
    """Ignores the audio and returns a fixed transcript."""

    name = "fake"

    def __init__(self, text: str = DEFAULT_TEXT, language: str = DEFAULT_LANGUAGE) -> None:
        self._text = text
        self._language = language

    def available(self) -> bool:
        return True

    def transcribe(self, audio: bytes, language: str | None = None) -> Transcript:
        return Transcript(self._text, language or self._language)


def build(options: dict[str, Any]) -> FakeSpeechToText:
    return FakeSpeechToText(
        options.get("text", DEFAULT_TEXT), options.get("language", DEFAULT_LANGUAGE)
    )
