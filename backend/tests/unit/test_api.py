"""The HTTP layer on the default config (all fake adapters)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def _login(client: TestClient, username: str) -> dict[str, str]:
    reply = client.post("/auth/login", json={"username": username})
    assert reply.status_code == 200
    return {"Authorization": f"Bearer {reply.json()['token']}"}


def test_health_names_the_adapters(client):
    reply = client.get("/health")
    assert reply.status_code == 200
    body = reply.json()
    assert body["status"] == "ok"
    assert body["adapters"]["records"] == "fake"
    assert body["adapters"]["language_models"] == ["fake"]


def test_everything_else_needs_a_login(client):
    assert client.get("/visits").status_code == 401
    assert client.post("/auth/login", json={"username": "nobody"}).status_code == 401


def test_dictate_approve_handover_over_http(client):
    ana = _login(client, "ana")
    maria = _login(client, "maria")

    visits = client.get("/visits", headers=ana).json()
    assert [v["visit"]["id"] for v in visits] == ["v-01", "v-02"]
    assert visits[0]["client"]["family_name"] == "Musterfrau"

    context = client.get("/visits/v-01/context", headers=ana).json()
    assert len(context["findings"]) == 2

    draft = client.post(
        "/visits/v-01/dictation",
        headers=ana,
        json={"text": "Doamna a dormit prost.", "language": "ro"},
    )
    assert draft.status_code == 201
    entry = draft.json()["entry"]
    assert entry["status"] == "draft"
    assert entry["sentences"][0]["sources"][0]["kind"] == "dictation"

    # Another nurse cannot see or approve the draft.
    assert client.get(f"/entries/{entry['id']}", headers=maria).status_code == 403
    assert client.post(f"/entries/{entry['id']}/approve", headers=maria).status_code == 403

    approved = client.post(f"/entries/{entry['id']}/approve", headers=ana)
    assert approved.status_code == 200
    assert approved.json()["approved_by"] == "n-01"

    # Approving twice is a conflict, not a second approval.
    assert client.post(f"/entries/{entry['id']}/approve", headers=ana).status_code == 409

    handover = client.get("/clients/c-01/handover", headers=maria).json()
    assert handover["entry_ids"] == [entry["id"]]
    ack = client.post(f"/handovers/{handover['id']}/acknowledge", headers=maria)
    assert ack.json()["acknowledged_by"] == "n-02"


def test_audio_upload(client):
    ana = _login(client, "ana")
    reply = client.post(
        "/visits/v-01/dictation/audio",
        headers=ana,
        files={"audio": ("note.wav", b"not really audio", "audio/wav")},
    )
    assert reply.status_code == 201
    assert reply.json()["entry"]["transcript_language"] == "ro"


def test_audit_is_for_the_admin_only(client):
    assert client.get("/audit", headers=_login(client, "ana")).status_code == 403
    assert client.get("/audit", headers=_login(client, "admin")).status_code == 200


def test_unknown_ids_are_404(client):
    ana = _login(client, "ana")
    assert client.get("/entries/nope", headers=ana).status_code == 404
    assert client.get("/visits/nope/context", headers=ana).status_code == 404
