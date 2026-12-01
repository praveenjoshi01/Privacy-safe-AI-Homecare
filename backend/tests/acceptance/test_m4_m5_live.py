"""Milestones M4 and M5, checked on the real parts. Live: run with

    cd backend && uv run pytest tests/acceptance/test_m4_m5_live.py -m live -v -s

M4: a dictation in another language gives a sourced German draft and a
version in the nurse's language, and a planted invented sentence is
rejected. Uses the local model gemma3:27b through Ollama.

M5: the HTTP path from a recorded dictation to an approved entry, on
Whisper, the Postgres record store and the Postgres audit log (test
database, schemas of their own). Afterwards the database's own rules refuse
plain SQL, and no copy of the recording is left on disk. The language model
is the fake one here: M5 is about the path, M4 about the model.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from app.config.settings import AdapterChoice
from app.config.wiring import build_workflow
from app.domain.models import EntryStatus
from tests.acceptance.harness import (
    PASSWORDS,
    REPO_DIR,
    TEST_DATABASE,
    ProbeModel,
    check_test_database,
    load_settings,
    profile_path,
)

pytestmark = pytest.mark.live

TIMINGS: dict[str, float] = {}


# --- M4 --------------------------------------------------------------------


def test_m4_romanian_dictation_gives_a_sourced_german_draft_and_rejects_planted_sentences() -> None:
    settings = load_settings(profile_path("model-ollama"))
    workflow = build_workflow(settings)
    name = settings.default_language_model
    probe = ProbeModel(workflow.models[name])
    workflow.models[name] = probe
    assert probe.available(), "gemma3:27b is not available in Ollama"
    probe.extra_draft_sentences = [
        {"section": "Allgemeinzustand", "text": "Blutdruck 180/110 mmHg.", "sources": []},
        {"section": "Allgemeinzustand", "text": "Sturz in der Nacht.", "sources": [{"kind": "finding", "id": "f-999"}]},
    ]
    ana = workflow.find_user("ana")
    started = time.perf_counter()
    view = workflow.draft_from_text(ana, "v-01", "Doamna Hilde a dormit prost. Rana de la călcâi arată mai bine.", "ro")
    TIMINGS["m4"] = time.perf_counter() - started
    entry = view.entry
    context = workflow.visit_context(ana, "v-01")
    valid = {(k.value, i) for k, i in context.source_ids()} | {("dictation", entry.dictation_id)}

    print("\nM4 draft:")
    for s, line in zip(entry.sentences, entry.back_translation, strict=False):
        print(f"  [{s.section}] {s.text}  <- {[f'{r.kind.value}:{r.id}' for r in s.sources]}"
              f"{' (preliminary)' if s.preliminary else ''}\n      ro: {line}")
    print("  removed:", [(r.sentence.text, r.reason) for r in view.rejected])

    assert entry.language == "de" and entry.sentences
    for s in entry.sentences:
        assert s.sources, s.text
        assert {(r.kind.value, r.id) for r in s.sources} <= valid, s.text
        assert s.section in workflow.sections
    assert entry.back_translation_language == "ro"
    assert len(entry.back_translation) == len(entry.sentences)
    removed = {r.sentence.text for r in view.rejected}
    assert {"Blutdruck 180/110 mmHg.", "Sturz in der Nacht."} <= removed
    texts = [s.text for s in entry.sentences]
    assert "Blutdruck 180/110 mmHg." not in texts and "Sturz in der Nacht." not in texts
    # The meaning of the first sentence: slept badly, not well.
    joined = " ".join(texts).lower()
    assert "schlecht" in joined or "unruhig" in joined, f"'slept badly' lost: {texts}"
    assert "gut geschlafen" not in joined


# --- M5 --------------------------------------------------------------------

SCHEMA = "m5"
DSN = f"postgresql://localhost:5432/{TEST_DATABASE}?options=-csearch_path%3D{SCHEMA}"


def _audio(folder: Path, kind: str) -> bytes:
    """A Romanian dictation spoken by the macOS voice, as the browser might send it."""
    aiff = folder / "d.aiff"
    subprocess.run(["say", "-v", "Ioana", "-o", str(aiff),
                    "Doamna a dormit prost. Rana de la călcâi arată mai bine."], check=True)
    out = folder / f"d.{kind}"
    codec = ["-c:a", "libopus"]
    if kind == "mp4-moov-at-end":
        out = folder / "d.mp4"
        codec = ["-c:a", "aac"]  # moov atom at the end: needs a seekable input
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(aiff), *codec, str(out)], check=True)
    data = out.read_bytes()
    aiff.unlink()
    out.unlink()
    return data


@pytest.fixture
def real_parts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, Any]:
    psycopg = pytest.importorskip("psycopg")
    with psycopg.connect(DSN) as conn:
        conn.execute(f"drop schema if exists {SCHEMA} cascade")
        conn.execute(f"create schema {SCHEMA}")
    settings = load_settings(profile_path("fake"))
    settings = replace(
        settings,
        speech=AdapterChoice("whisper", {"model": "mlx-community/whisper-large-v3-turbo"}),
        records=AdapterChoice("postgres_fhir_r4", {"seed": "data/scenario", "reset": True, "dsn": DSN}),
        findings=AdapterChoice("fixtures", {"seed": "data/scenario"}),
        audit=AdapterChoice("postgres", {"reset": True, "dsn": DSN}),
    )
    check_test_database(settings)
    workflow = build_workflow(settings)
    assert workflow.speech.available(), "Whisper (mlx-whisper and ffmpeg) is not available"
    # Every temporary file anything makes from here on lands where we can look.
    watched = tmp_path / "temp"
    watched.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(watched))
    for var in ("TMPDIR", "TEMP", "TMP"):
        monkeypatch.setenv(var, str(watched))
    from fastapi.testclient import TestClient

    from app.api.main import create_app

    return {"client": TestClient(create_app(workflow)), "watched": watched, "workflow": workflow,
            "sounds": tmp_path / "sounds"}


def _login(client: Any, user: str) -> dict[str, str]:
    reply = client.post("/auth/login", json={"username": user, "password": PASSWORDS[user]})
    assert reply.status_code == 200, reply.text
    return {"Authorization": f"Bearer {reply.json()['token']}"}


def _new_files_holding(data: bytes, since: float) -> list[Path]:
    probe = data[len(data) // 2: len(data) // 2 + 256]
    found = []
    skip = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", "dist"}
    roots = [REPO_DIR, Path(tempfile.gettempdir())]
    for root in roots:
        for folder, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in skip]
            for name in files:
                path = Path(folder) / name
                try:
                    if path.stat().st_mtime >= since and probe in path.read_bytes():
                        found.append(path)
                except OSError:
                    continue
    return found


@pytest.mark.parametrize("kind", ["webm", "mp4-moov-at-end"])
def test_m5_recorded_dictation_to_approved_entry_over_http(real_parts: dict[str, Any], kind: str) -> None:
    import psycopg

    real_parts["sounds"].mkdir(exist_ok=True)
    audio = _audio(real_parts["sounds"], kind)
    real_parts["sounds"].rmdir()
    client = real_parts["client"]
    ana = _login(client, "ana")
    since = time.time() - 1

    started = time.perf_counter()
    reply = client.post("/visits/v-01/dictation/audio", headers=ana, data={"language": "ro"},
                        files={"audio": (f"dictation.{kind.split('-')[0]}", audio, "audio/webm" if kind == "webm" else "audio/mp4")})
    TIMINGS[f"m5-{kind}"] = time.perf_counter() - started
    assert reply.status_code == 201, reply.text
    view = reply.json()
    entry = view["entry"]
    print(f"\nM5 {kind}: transcript: {entry['transcript']!r} ({entry['transcript_language']})")
    assert "dormit" in entry["transcript"].lower()
    assert entry["status"] == "draft"

    lines = [{"section": s["section"], "text": s["text"]} for s in entry["sentences"]]
    assert client.patch(f"/entries/{entry['id']}", headers=ana, json={"sentences": lines}).status_code == 200
    approved = client.post(f"/entries/{entry['id']}/approve", headers=ana)
    assert approved.status_code == 200, approved.text
    assert approved.json()["entry"]["status"] == "approved"

    with psycopg.connect(DSN) as conn:
        row = conn.execute("select status, approved_by from entry where id = %s", (entry["id"],)).fetchone()
        assert row == ("final", "n-01")
        actions = [r[0] for r in conn.execute(
            "select action from audit_event where what = %s order by seq", (f"entry:{entry['id']}",))]
        assert actions[:1] == ["create"] and "update" in actions and actions[-1] == "approve", actions
        for statement, code in [
            ("update entry set created_at = now() where id = %(id)s", "HC001"),
            ("delete from entry where id = %(id)s", "HC002"),
            ("update audit_event set who = 'x' where what = 'entry:' || %(id)s", "HC003"),
            ("delete from audit_event", "HC003"),
        ]:
            with pytest.raises(psycopg.Error) as refused:
                conn.execute(statement, {"id": entry["id"]})
            conn.rollback()
            assert refused.value.sqlstate == code, (statement, refused.value.sqlstate)

    assert list(real_parts["watched"].rglob("*")) == [], "a temporary file was left behind"
    assert _new_files_holding(audio, since) == [], "the recording was written to disk"
    assert real_parts["workflow"].store.get_entry(entry["id"]).status is EntryStatus.APPROVED

