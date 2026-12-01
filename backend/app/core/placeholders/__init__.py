"""Replace names with placeholders before a model call, restore them after.

Decision G10: no model, local or hosted, sees a real name.
"""

from __future__ import annotations

import re
from collections.abc import Iterable


class Masker:
    """Holds one stable name-to-placeholder mapping for a whole draft.

    The same name always becomes the same placeholder, so text masked in
    several steps (context, then draft, then back-translation) stays
    consistent and can be restored.
    """

    def __init__(self, names: Iterable[str]) -> None:
        unique = sorted({n.strip() for n in names if n and n.strip()}, key=len, reverse=True)
        self._by_name = {name: f"[[PERSON_{i}]]" for i, name in enumerate(unique, start=1)}
        self._by_placeholder = {p: n for n, p in self._by_name.items()}
        if unique:
            alternatives = "|".join(re.escape(n) for n in unique)
            self._pattern: re.Pattern[str] | None = re.compile(
                rf"(?<!\w)({alternatives})(?!\w)", re.IGNORECASE
            )
        else:
            self._pattern = None
        self._lookup = {n.lower(): p for n, p in self._by_name.items()}

    def mask(self, text: str) -> str:
        if self._pattern is None:
            return text
        return self._pattern.sub(lambda m: self._lookup[m.group(1).lower()], text)

    def unmask(self, text: str) -> str:
        for placeholder, name in self._by_placeholder.items():
            text = text.replace(placeholder, name)
        return text

    def leaks(self, text: str) -> bool:
        """True when a known name is still present in `text`."""
        return self._pattern is not None and self._pattern.search(text) is not None
