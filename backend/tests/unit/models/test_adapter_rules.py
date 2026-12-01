from __future__ import annotations

import pytest

from app.adapters.llm._structured import Answer, structured_reply
from app.adapters.llm.ollama import build
from app.core.drafting import strip_ids
from app.ports.language_model import ModelError, ModelRequest

SCHEMA = {"title": "T", "type": "object", "required": ["a"],
          "properties": {"a": {"type": "integer"}}}


def test_model_error_never_contains_the_reply_text():
    secret = "Frau Hildegard Musterfrau hat Schmerzen"
    with pytest.raises(ModelError) as caught:
        structured_reply("m", ModelRequest("s", "p", SCHEMA),
                         lambda r: Answer('{"a": "%s"}' % secret))
    assert secret not in str(caught.value) and "Musterfrau" not in str(caught.value)
    with pytest.raises(ModelError) as caught:
        structured_reply("m", ModelRequest("s", "p", SCHEMA), lambda r: Answer(secret))
    assert secret not in str(caught.value)


@pytest.mark.parametrize("host", ["http://localhost:11434", "http://127.0.0.1:11434",
                                  "http://[::1]:11434", "localhost:11434"])
def test_local_hosts_are_accepted(host):
    assert build({"model": "m", "host": host}).host


@pytest.mark.parametrize("host", ["http://192.168.1.20:11434", "http://example.com", "http://localhoost:11434"])
def test_other_hosts_are_refused_unless_allowed(host):
    with pytest.raises(ValueError):
        build({"model": "m", "host": host})
    assert build({"model": "m", "host": host, "allow_remote": True}).host


def test_availability_is_cached(monkeypatch):
    model = build({"model": "m", "host": "http://127.0.0.1:9"})
    calls = []
    monkeypatch.setattr(model, "_ask_server", lambda: calls.append(1) or False)
    assert model.available() is False and model.available() is False
    assert len(calls) == 1


@pytest.mark.parametrize("raw, clean", [
    ("Die Wunde sieht besser aus. (id: d-3b41)", "Die Wunde sieht besser aus."),
    ("Die Fläche betrug 4,2 cm² (f-002).", "Die Fläche betrug 4,2 cm²."),
    ("Der Hausarzt (ids: t-01, f-001) soll kommen.", "Der Hausarzt soll kommen."),
    ("Laut Sensor f-001 stieg die Aktivität.", "Laut Sensor stieg die Aktivität."),
    ("Der e-Mail-Verkehr und D-Dimer bleiben.", "Der e-Mail-Verkehr und D-Dimer bleiben."),
])
def test_ids_are_stripped_from_text(raw, clean):
    assert strip_ids(raw) == clean


def test_iso_dates_become_german_dates():
    from app.core.drafting import normalize_dates

    assert normalize_dates("von 2026-11-28 bis 2026-11-30") == "von 28.11.2026 bis 30.11.2026"
