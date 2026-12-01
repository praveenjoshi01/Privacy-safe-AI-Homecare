"""The HTTP layer on the default config (all fake adapters)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def _login(client: TestClient, username: str) -> dict[str, str]:
    reply = client.post("/auth/login", json={"username": username, "password": f"{username}-demo-2026"})
    assert reply.status_code == 200
    return {"Authorization": f"Bearer {reply.json()['token']}"}


def test_health_names_the_adapters(client):
    reply = client.get("/health")
    assert reply.status_code == 200
    body = reply.json()
    assert body["status"] == "ok"
    assert body["adapters"]["records"] == "fake"
    assert {"name": "fake", "available": True} in body["adapters"]["language_models"]
    assert body["adapters"]["default_language_model"] == "fake"
    assert body["adapters"]["speech"] == {"name": "fake", "available": True}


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
    body = draft.json()
    entry = body["entry"]
    assert entry["status"] == "draft"
    assert entry["sentences"][0]["sources"][0]["kind"] == "dictation"
    assert body["client"]["family_name"] == "Musterfrau"
    assert {s["kind"] for s in body["sources"]} == {"dictation", "finding"}
    assert body["rejected"] == []

    # The nurse finds the draft again from the visit.
    mine = client.get("/entries", headers=ana, params={"visit_id": "v-01"}).json()
    assert [e["id"] for e in mine] == [entry["id"]]
    assert client.get("/visits", headers=ana).json()[0]["entries"][0]["status"] == "draft"

    # Another nurse cannot see or approve the draft.
    assert client.get(f"/entries/{entry['id']}", headers=maria).status_code == 403
    assert client.post(f"/entries/{entry['id']}/approve", headers=maria).status_code == 403

    approved = client.post(f"/entries/{entry['id']}/approve", headers=ana)
    assert approved.status_code == 200
    assert approved.json()["entry"]["approved_by"] == "n-01"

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


def test_models_report_availability(client):
    reply = client.get("/models", headers=_login(client, "ana")).json()
    assert reply["default"] == "fake"
    assert {"name": "fake", "available": True} in reply["models"]
    # Decision G3: the hosted model is listed but never the default, and
    # without a key it reports itself as not available.
    claude = [m for m in reply["models"] if m["name"].startswith("claude")]
    assert all(m["name"] != reply["default"] for m in claude)


def test_a_model_that_is_down_is_503_not_500(client):
    ana = _login(client, "ana")
    client.app.state.workflow.models["fake"].is_available = False
    reply = client.post(
        "/visits/v-01/dictation", headers=ana, json={"text": "Bine.", "language": "ro"}
    )
    assert reply.status_code == 503
    assert reply.json()["error"] == "ModelUnavailable"


def test_login_checks_the_password(client):
    wrong = client.post("/auth/login", json={"username": "ana", "password": "nope"})
    assert wrong.status_code == 401
    assert wrong.json() == {"error": "Unauthorized", "detail": "wrong user name or password"}
    assert client.post("/auth/login", json={"username": "ana"}).status_code == 401
    assert client.post("/auth/login", json={"username": "ana", "password": ""}).status_code == 401


def test_a_made_up_token_is_refused(client):
    reply = client.get("/visits", headers={"Authorization": "Bearer demo-n-01"})
    assert reply.status_code == 401
    assert reply.json()["error"] == "Unauthorized"


def test_logout_ends_the_token(client):
    ana = _login(client, "ana")
    assert client.get("/me", headers=ana).status_code == 200
    assert client.post("/auth/logout", headers=ana).status_code == 200
    assert client.get("/me", headers=ana).status_code == 401


def test_tokens_expire():
    from app.api.auth import TokenStore

    now = [0.0]
    store = TokenStore(lifetime=10, clock=lambda: now[0])
    token = store.issue("n-01")
    assert store.user_id(token) == "n-01"
    now[0] = 11
    assert store.user_id(token) is None


def test_every_error_has_the_same_shape(client):
    ana = _login(client, "ana")
    bad = client.post("/visits/v-01/dictation", headers=ana, json={"text": "x"})
    assert bad.status_code == 422
    assert bad.json()["error"] == "ValidationError"
    assert "language" in bad.json()["detail"]
    assert client.get("/nowhere", headers=ana).json()["error"] == "NotFound"
    assert client.get("/audit", headers=ana).json()["error"] == "NotAllowed"
    assert client.get("/entries/nope", headers=ana).json()["error"] == "NotFound"


@pytest.mark.parametrize(
    "name, kind",
    [("note.webm", "audio/webm"), ("note.mp4", "audio/mp4"), ("note.wav", "audio/wav"), ("a.ogg", "")],
)
def test_audio_is_not_written_to_disk(client, tmp_path, monkeypatch, name, kind):
    """Recorded blobs and chosen files take the same upload path; neither leaves a file."""
    import tempfile

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    ana = _login(client, "ana")
    reply = client.post(
        "/visits/v-01/dictation/audio",
        headers=ana,
        files={"audio": (name, b"bytes", kind)} if kind else {"audio": (name, b"bytes")},
    )
    assert reply.status_code == 201
    assert list(tmp_path.rglob("*")) == []


def test_a_large_upload_stays_in_memory(client, monkeypatch):
    """Starlette moves uploads over 1 MB to a temporary file unless told otherwise."""
    import tempfile

    def no_disk(self, *args, **kwargs):
        raise AssertionError("the upload was moved to disk")

    monkeypatch.setattr(tempfile.SpooledTemporaryFile, "rollover", no_disk)
    ana = _login(client, "ana")
    reply = client.post(
        "/visits/v-01/dictation/audio",
        headers=ana,
        files={"audio": ("long.webm", b"x" * (3 * 1024 * 1024), "audio/webm")},
    )
    assert reply.status_code == 201


def test_a_huge_upload_is_refused(client):
    ana = _login(client, "ana")
    reply = client.post(
        "/visits/v-01/dictation/audio",
        headers={**ana, "Content-Length": str(60 * 1024 * 1024)},
        files={"audio": ("long.webm", b"x", "audio/webm")},
    )
    assert reply.status_code == 422


def test_a_user_id_resolves_to_a_display_name(client):
    ana = _login(client, "ana")
    assert client.get("/users/n-02", headers=ana).json() == {
        "id": "n-02",
        "name": "maria",
        "role": "nurse",
    }
    assert client.get("/users/nope", headers=ana).status_code == 404
    assert client.get("/users/n-02").status_code == 401
