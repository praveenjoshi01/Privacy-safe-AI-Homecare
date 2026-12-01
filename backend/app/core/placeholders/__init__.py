"""Replace names with placeholders before a model call, restore them after.

Decision G10: no model, local or hosted, sees a name from the record.

Known limit: only names the record knows (the client, the nurse) are
replaced. A third person the nurse mentions in the dictation, such as a
relative or a doctor, is not recognised. That needs a name-recognition
step and is listed as an open point in docs/SPEC.md before any real data.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

# A name may carry a short grammatical ending: German "Hildes", Romanian
# "Popescului", Slovak "Novákovi". Up to this many extra letters still count
# as the same name. The ending stays in the text, outside the placeholder.
MAX_ENDING = 4
# Short names get no ending allowance: "Ana" must not swallow "Analog".
MIN_LENGTH_FOR_ENDING = 4


class Masker:
    """Holds one stable name-to-placeholder mapping for a whole draft.

    The same name always becomes the same placeholder, so text masked in
    several steps (context, then draft, then back-translation) stays
    consistent and can be restored. Restoring writes the name as the
    record spells it.
    """

    def __init__(self, names: Iterable[str]) -> None:
        unique = sorted({n.strip() for n in names if n and n.strip()}, key=len, reverse=True)
        self._by_name = {name: f"[[PERSON_{i}]]" for i, name in enumerate(unique, start=1)}
        self._by_placeholder = {p: n for n, p in self._by_name.items()}
        self._lookup = {n.lower(): p for n, p in self._by_name.items()}
        if unique:
            alternatives = "|".join(re.escape(n) for n in unique)
            self._pattern: re.Pattern[str] | None = re.compile(
                rf"(?<!\w)({alternatives})(\w{{0,{MAX_ENDING}}})(?!\w)", re.IGNORECASE
            )
        else:
            self._pattern = None

    def mask(self, text: str) -> str:
        if self._pattern is None:
            return text
        return self._pattern.sub(self._replace, text)

    def unmask(self, text: str) -> str:
        for placeholder, name in self._by_placeholder.items():
            text = text.replace(placeholder, name)
        return text

    def leaks(self, text: str) -> bool:
        """True when a known name is still present in `text`."""
        if self._pattern is None:
            return False
        return any(self._replace(m) != m.group(0) for m in self._pattern.finditer(text))

    def placeholders(self) -> list[str]:
        return list(self._by_placeholder)

    def _replace(self, match: re.Match[str]) -> str:
        name, ending = match.group(1), match.group(2)
        if ending and len(name) < MIN_LENGTH_FOR_ENDING:
            return match.group(0)  # a different, longer word
        return self._lookup[name.lower()] + ending
