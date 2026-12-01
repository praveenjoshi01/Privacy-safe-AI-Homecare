"""Run a set of dictations through the product's drafting path on one live model.

Usage (from backend/):  uv run python tests/unit/models/eval_dictations.py <model> [--save DIR]
Prints each draft, its sources, rejected sentences and the back-translation,
so a person can judge whether the meaning survived. With --save the model's
replies are written in the format the replay adapter reads. Not a test.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from app.adapters.llm.replay import save_reply
from app.config.wiring import build_workflow

# (language, dictation, what the German must keep)
DICTATIONS = [
    ("ro", "Doamna a dormit prost. Rana de la călcâi arată mai bine.",
     "slept badly; wound better"),
    ("ro", "Nu a mâncat nimic la prânz. Tensiunea a fost 130 din 80. Am schimbat pansamentul.",
     "did not eat; BP 130/80; dressing changed"),
    ("hu", "A néni ma nem akart felkelni az ágyból. A seb rosszabbnak tűnik, mint tegnap. "
     "Nem volt láza.",
     "did not want to get up; wound worse than yesterday; no fever"),
    ("sk", "Pani sa dnes cítila lepšie. Bolesť v nohe je menšia. Vypila asi dva litre vody.",
     "felt better; leg pain less; about 2 litres"),
    ("hr", "Klijent je jutros pao u kupaonici, ali se nije ozlijedio. Boli ga lijevo koljeno.",
     "fell in bathroom; not injured; left knee hurts"),
    ("bs", "Rana na peti je veća nego prošli put. Pacijentica odbija tablete za spavanje.",
     "wound bigger than last time; refuses sleeping pills"),
    ("sr", "Danas nije imala bolove. Pritisak je bio 150 sa 90, malo viši nego juče.",
     "no pain; BP 150/90, slightly higher than yesterday"),
]


def main() -> None:
    name = sys.argv[1]
    save = Path(sys.argv[sys.argv.index("--save") + 1]) if "--save" in sys.argv else None
    workflow = build_workflow()
    model = workflow.models[name]
    if not model.available():
        sys.exit(f"{name} is not available")
    if save:
        original = model.generate

        def recording(request):
            reply = original(request)
            save_reply(save, request, reply.data, reply.info.raw_text)
            return reply

        model.generate = recording  # type: ignore[method-assign]
    nurse = workflow.find_user("ana")
    only = {int(n) for n in sys.argv[sys.argv.index("--only") + 1].split(",")} if "--only" in sys.argv else None
    for i, (language, text, keep) in enumerate(DICTATIONS, start=1):
        if only and i not in only:
            continue
        started = time.perf_counter()
        try:
            view = workflow.preview_draft(nurse, "v-01", text, language, name)
        except Exception as exc:  # report and go on
            print(f"\n#{i} [{language}] ERROR {type(exc).__name__}: {exc}")
            continue
        seconds = time.perf_counter() - started
        entry = view.entry
        print(f"\n#{i} [{language}] {seconds:.0f}s  KEEP: {keep}\n  SAID: {text}")
        for k, s in enumerate(entry.sentences):
            back = entry.back_translation[k] if len(entry.back_translation) == len(
                entry.sentences) else "(none)"
            srcs = ",".join(f"{r.kind.value}:{r.id[:6]}" for r in s.sources)
            print(f"  - {s.text}  [{srcs}]{' PRELIM' if s.preliminary else ''}\n      back: {back}")
        for r in view.rejected:
            print(f"  REJECTED: {r.sentence.text}  ({r.reason})")


if __name__ == "__main__":
    main()
