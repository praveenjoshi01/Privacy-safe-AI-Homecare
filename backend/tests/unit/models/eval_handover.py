"""Build a handover from two approved entries on one live model, and print it.

Usage (from backend/):  PYTHONPATH=. uv run python tests/unit/models/eval_handover.py <model>
Nurse ana (ro) and nurse maria (de) each dictate a visit for client c-01; both
entries are approved; a third draft is left unapproved. Then maria opens the
handover. Not a test.
"""

from __future__ import annotations

import sys
import time

from app.config.wiring import build_workflow

ANA = ("Rana de la călcâi este mai mare decât data trecută. Doamna nu a vrut să mănânce. "
       "Mâine trebuie sunat medicul de familie.", "ro")
MARIA = ("Die Wunde sieht heute etwas besser aus. Die Klientin hat gut gegessen. "
         "Die Wundauflage wurde gewechselt. Das Rezept für Verbandsmaterial muss noch geholt werden.",
         "de")
ANA_B = ("Doamna a căzut în baie, dar nu s-a rănit. Tensiunea a fost 150 din 90. "
         "Trebuie comandate pansamente.", "ro")
MARIA_B = ("Die Klientin hatte keine Schmerzen. Der Blutdruck lag bei 130 zu 80. "
           "Der Hausarzt wurde nicht erreicht.", "de")
DRAFT = ("GEHEIMER ENTWURF: Die Klientin ist gestürzt.", "de")


def main() -> None:
    name = sys.argv[1]
    global ANA, MARIA
    if "--b" in sys.argv:
        ANA, MARIA = ANA_B, MARIA_B
    workflow = build_workflow()
    if not workflow.models[name].available():
        sys.exit(f"{name} is not available")
    workflow.default_model = name
    ana, maria = workflow.find_user("ana"), workflow.find_user("maria")
    for user, visit, (text, lang) in [(ana, "v-01", ANA), (maria, "v-03", MARIA)]:
        view = workflow.draft_from_text(user, visit, text, lang, name)
        workflow.approve_entry(user, view.entry.id)
        print(f"approved entry by {user.name}: {len(view.entry.sentences)} sentences")
    workflow.draft_from_text(maria, "v-03", *DRAFT, name)  # stays a draft
    started = time.perf_counter()
    result = workflow.handover_for(maria, "c-01")
    print(f"\nHANDOVER ({name}, {time.perf_counter() - started:.0f}s, {len(result.entry_ids)} entries)")
    for title, items in [("Änderungen", result.changes), ("Offen", result.open_items),
                         ("Beobachten", result.watch_items)]:
        print(f"{title}:")
        for item in items:
            print("  -", item)
    text = " ".join([*result.changes, *result.open_items, *result.watch_items])
    print("draft leaked:", "GEHEIMER" in text, "| ids in text:", any(
        t in text for t in ("e-", "f-0", "d-", "t-0")))


if __name__ == "__main__":
    main()
