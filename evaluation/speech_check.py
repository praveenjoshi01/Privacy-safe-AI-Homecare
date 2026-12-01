"""Speech check: Whisper large-v3-turbo against large-v3, per language.

    cd backend
    uv run python ../evaluation/speech_check.py [--limit N]

Samples are the test set's dictations (evaluation/test_set/scenarios.yaml),
spoken by the macOS synthetic voices (`say`), plus a few critical sentences.
Both models transcribe every sample through the product's own speech
adapter (app/adapters/speech/whisper.py), with the language given as a hint
the way the interface sends it.

LIMITS, stated in the report: synthetic voices are clear, slow and free of
noise and accent, so real nurses will do worse. macOS has no Bosnian or
Serbian voice; those texts are spoken by the Croatian voice. The audio
files are made in a temporary folder and deleted afterwards.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from common import REPORTS_DIR, load_test_set

from app.adapters.speech.whisper import WhisperSpeechToText

MODELS = {
    "large-v3-turbo": "mlx-community/whisper-large-v3-turbo",
    "large-v3": "mlx-community/whisper-large-v3-mlx",
}
VOICES = {"de": "Anna", "ro": "Ioana", "sk": "Laura", "hu": "Tünde", "hr": "Lana", "bs": "Lana", "sr": "Lana"}
SUBSTITUTE_VOICE = {"bs", "sr"}

# Sentences where one wrong sound changes the meaning. The first comes from
# Developer B's live run: turbo turned "jutros pao" (fell this morning) into
# "jutro spao" (slept).
CRITICAL = [
    {"id": "c-hr-fell", "language": "hr", "text": "Jutros je pao u kupaonici i udario se u glavu.", "must": ["jutros", "pao"]},
    {"id": "c-bs-fell", "language": "bs", "text": "Jutros je pao u kupatilu i udario se u glavu.", "must": ["jutros", "pao"]},
    {"id": "c-sr-fell", "language": "sr", "text": "Jutros je pao u kupatilu i udario se u glavu.", "must": ["jutros", "pao"]},
    {"id": "c-ro-not-taken", "language": "ro", "text": "Nu a luat pastila de seară.", "must": ["nu", "luat"]},
    {"id": "c-sk-left", "language": "sk", "text": "Rana je na ľavej nohe, nie na pravej.", "must": ["ľavej", "nie", "pravej"]},
    {"id": "c-hu-worse", "language": "hu", "text": "A seb rosszabb lett, nem jobb.", "must": ["rosszabb", "nem", "jobb"]},
    {"id": "c-de-not", "language": "de", "text": "Sie hat die Tablette nicht genommen.", "must": ["nicht", "genommen"]},
]


def normalise(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", text.lower())
    text = re.sub(r"[^\w\s/]", " ", text)
    return text.split()


def edit_distance(a: list[Any], b: list[Any]) -> int:
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, start=1):
        current = [i]
        for j, y in enumerate(b, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def wer(reference: str, hypothesis: str) -> float:
    ref = normalise(reference)
    return edit_distance(ref, normalise(hypothesis)) / max(1, len(ref))


def cer(reference: str, hypothesis: str) -> float:
    ref = " ".join(normalise(reference))
    return edit_distance(list(ref), list(" ".join(normalise(hypothesis)))) / max(1, len(ref))


def speak(text: str, language: str, folder: Path, name: str) -> bytes:
    path = folder / f"{name}.aiff"
    subprocess.run(["say", "-v", VOICES[language], "-o", str(path), text], check=True)
    data = path.read_bytes()
    path.unlink()
    return data


def samples(limit: int | None) -> list[dict[str, Any]]:
    test_set = load_test_set()
    out = list(CRITICAL)
    for scenario in test_set["scenarios"][:limit] if limit else test_set["scenarios"]:
        for language, text in scenario["dictation"].items():
            out.append({"id": f"{scenario['id']}-{language}", "language": language, "text": text, "must": []})
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, help="only the first N scenarios (critical sentences always run)")
    args = parser.parse_args()

    todo = samples(args.limit)
    audio: dict[str, bytes] = {}
    with tempfile.TemporaryDirectory(prefix="speech-check-") as folder:
        for sample in todo:
            audio[sample["id"]] = speak(sample["text"], sample["language"], Path(folder), sample["id"])
    print(f"{len(todo)} samples spoken")

    rows = []
    for label, repo in MODELS.items():
        speech = WhisperSpeechToText({"model": repo})
        if not speech.available():
            raise SystemExit("ffmpeg or mlx-whisper is missing")
        speech.transcribe(audio[todo[0]["id"]], todo[0]["language"])  # loads (and first time downloads) the model
        for sample in todo:
            started = time.perf_counter()
            transcript = speech.transcribe(audio[sample["id"]], sample["language"])
            seconds = time.perf_counter() - started
            words = normalise(transcript.text)
            row = {
                "model": label, "sample": sample["id"], "language": sample["language"],
                "reference": sample["text"], "transcript": transcript.text,
                "detected_language": transcript.language,
                "wer": round(wer(sample["text"], transcript.text), 3),
                "cer": round(cer(sample["text"], transcript.text), 3),
                "seconds": round(seconds, 2),
                "critical_lost": [w for w in sample["must"] if w not in words],
                "substitute_voice": sample["language"] in SUBSTITUTE_VOICE,
            }
            rows.append(row)
            print(f"{label} {sample['id']} wer={row['wer']} {row['critical_lost'] or ''}")

    date = datetime.now(UTC).strftime("%Y-%m-%d")
    folder = REPORTS_DIR / f"speech-{date}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "report.md").write_text(render(rows, date), encoding="utf-8")
    print(f"report in {folder}")


def render(rows: list[dict[str, Any]], date: str) -> str:
    models = list(MODELS)
    languages = sorted({r["language"] for r in rows})
    out = [
        f"# Speech check {date}: Whisper large-v3-turbo against large-v3",
        "",
        "> **Limits.** The samples are spoken by macOS synthetic voices (`say`): clear, even and "
        "noise-free, so these error rates are a best case; real nurses with accents, in kitchens "
        "and cars, will do worse. macOS has no Bosnian or Serbian voice, so those texts are spoken "
        "by the Croatian voice (Lana). The texts are the test set's dictations, written by the "
        "Tester session and not yet reviewed by native speakers. The language was given as a hint.",
        "",
        "WER: word error rate; CER: character error rate (lower is better). Median over the samples.",
        "",
        "| Language | Samples | " + " | ".join(f"{m} WER | {m} CER | {m} s" for m in models) + " |",
        "|---|---|" + "---|---|---|" * len(models),
    ]
    for language in languages:
        cells = []
        for m in models:
            rs = [r for r in rows if r["model"] == m and r["language"] == language]
            cells += [f"{statistics.median(r['wer'] for r in rs):.2f}", f"{statistics.median(r['cer'] for r in rs):.2f}",
                      f"{statistics.median(r['seconds'] for r in rs):.1f}"]
        n = len([r for r in rows if r["model"] == models[0] and r["language"] == language])
        voice = " (Croatian voice)" if language in SUBSTITUTE_VOICE else ""
        out.append(f"| {language}{voice} | {n} | " + " | ".join(cells) + " |")
    out += ["", "## Critical sentences", "",
            "Words that carry the meaning (a fall, a negation, a side). Lost means the word is not in the transcript.", "",
            "| Sample | Reference | " + " | ".join(models) + " |", "|---|---|" + "---|" * len(models)]
    for sample in CRITICAL:
        cells = []
        for m in models:
            r = next(x for x in rows if x["model"] == m and x["sample"] == sample["id"])
            lost = ", ".join(r["critical_lost"])
            cells.append(f"{r['transcript']}" + (f" **(lost: {lost})**" if lost else ""))
        out.append(f"| {sample['id']} | {sample['text']} | " + " | ".join(cells) + " |")
    worst = sorted((r for r in rows if not r["sample"].startswith("c-")), key=lambda r: -r["wer"])[:12]
    out += ["", "## Highest word error rates", "", "| Model | Sample | WER | Transcript |", "|---|---|---|---|"]
    out += [f"| {r['model']} | {r['sample']} | {r['wer']:.2f} | {r['transcript']} |" for r in worst]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    sys.exit(main())
