"""Five dictations with body parts and sides, on one live model. Not a test.

Usage (from backend/):  PYTHONPATH=. uv run python tests/unit/models/eval_bodyparts.py <model>
Prints the German sentence and its back-translation so a person can compare.
"""

from __future__ import annotations

import sys

from app.config.wiring import build_workflow

CASES = [
    ("sk", "Rana na päte je menšia. Členok je opuchnutý."),
    ("hu", "A sarok sebe jobb. A bal boka duzzadt. A vádli fáj."),
    ("ro", "Rana de la călcâiul drept s-a vindecat. Gamba stângă este umflată."),
    ("hr", "Na desnoj peti je crvenilo. Lijeva potkoljenica je otečena. Boli ga kuk."),
    ("sr", "Crvenilo na krsti je veće. Desna podlaktica je modra. Levi list boli."),
]


def main() -> None:
    name = sys.argv[1]
    workflow = build_workflow()
    nurse = workflow.find_user("ana")
    for i, (language, text) in enumerate(CASES, start=1):
        view = workflow.preview_draft(nurse, "v-01", text, language, name)
        entry = view.entry
        print(f"\n#{i} [{language}] {text}")
        for k, s in enumerate(entry.sentences):
            if any(r.kind.value == "dictation" for r in s.sources):
                back = entry.back_translation[k] if len(entry.back_translation) == len(
                    entry.sentences) else "(none)"
                print(f"  - {s.text}\n      back: {back}")


if __name__ == "__main__":
    main()
