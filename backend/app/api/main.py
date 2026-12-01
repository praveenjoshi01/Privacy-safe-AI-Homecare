"""HTTP API. Skeleton that follows docs/CONTRACT.md; Developer C owns it.

It calls `Workflow` and nothing else from the core.

Note: no `from __future__ import annotations` here. FastAPI has to read the
parameter annotations of the route functions, which are defined inside
`create_app`, at runtime.
"""

from typing import Annotated, Any

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.config.settings import load_settings
from app.config.wiring import build_workflow
from app.core.workflow import EntryView, Workflow
from app.domain.errors import DomainError, InvalidState, NotAllowed, NotFound
from app.domain.models import EntryStatus, User
from app.ports import ModelError, ModelUnavailable, SpeechError, SpeechUnavailable

# Placeholder for real login: the token is this prefix plus the user id and
# no password is checked. Developer C replaces this in Wave 1.
TOKEN_PREFIX = "demo-"


class LoginBody(BaseModel):
    username: str
    password: str = ""


class DictationBody(BaseModel):
    text: str
    language: str
    model: str | None = None


class Line(BaseModel):
    section: str
    text: str


class EditBody(BaseModel):
    sentences: list[Line]


def create_app(workflow: Workflow | None = None) -> FastAPI:
    settings = load_settings()
    app = FastAPI(title="Nursing documentation and handover MVP", version="0.1.0")
    app.state.workflow = workflow or build_workflow(settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def error(exc: Exception, status: int) -> JSONResponse:
        return JSONResponse({"error": type(exc).__name__, "detail": str(exc)}, status_code=status)

    @app.exception_handler(DomainError)
    async def domain_error(_: Request, exc: DomainError) -> JSONResponse:
        if isinstance(exc, NotFound):
            return error(exc, 404)
        if isinstance(exc, NotAllowed):
            return error(exc, 403)
        if isinstance(exc, InvalidState):
            return error(exc, 409)
        return error(exc, 400)

    @app.exception_handler(ModelError)
    async def model_error(_: Request, exc: ModelError) -> JSONResponse:
        return error(exc, 503 if isinstance(exc, ModelUnavailable) else 502)

    @app.exception_handler(SpeechError)
    async def speech_error(_: Request, exc: SpeechError) -> JSONResponse:
        return error(exc, 503 if isinstance(exc, SpeechUnavailable) else 422)

    def wf() -> Workflow:
        return app.state.workflow

    def current_user(
        workflow: Annotated[Workflow, Depends(wf)],
        authorization: Annotated[str | None, Header()] = None,
    ) -> User:
        token = (authorization or "").removeprefix("Bearer ").strip()
        if not token.startswith(TOKEN_PREFIX):
            raise HTTPException(401, "not logged in")
        try:
            return workflow.get_user(token.removeprefix(TOKEN_PREFIX))
        except NotFound:
            raise HTTPException(401, "not logged in") from None

    Wf = Annotated[Workflow, Depends(wf)]
    Me = Annotated[User, Depends(current_user)]

    @app.get("/health")
    def health(workflow: Wf) -> dict[str, Any]:
        return {"status": "ok", "adapters": workflow.adapters()}

    @app.post("/auth/login")
    def login(body: LoginBody, workflow: Wf) -> Any:
        user = workflow.find_user(body.username)
        if user is None:
            raise HTTPException(401, "unknown user")
        return {"token": TOKEN_PREFIX + user.id, "user": jsonable_encoder(user)}

    @app.get("/me")
    def me(user: Me) -> Any:
        return jsonable_encoder(user)

    @app.get("/models")
    def models(workflow: Wf, user: Me) -> Any:
        return {"models": workflow.model_list(), "default": workflow.default_model}

    @app.get("/languages")
    def languages(user: Me) -> Any:
        return {"languages": settings.languages}

    @app.get("/template")
    def template(workflow: Wf, user: Me) -> Any:
        return {"sections": workflow.sections}

    @app.get("/visits")
    def visits(workflow: Wf, user: Me) -> Any:
        return jsonable_encoder(workflow.visits_for(user))

    @app.get("/visits/{visit_id}/context")
    def visit_context(visit_id: str, workflow: Wf, user: Me) -> Any:
        return jsonable_encoder(workflow.visit_context(user, visit_id))

    @app.post("/visits/{visit_id}/dictation", status_code=201)
    def dictation(visit_id: str, body: DictationBody, workflow: Wf, user: Me) -> Any:
        return _view(workflow.draft_from_text(user, visit_id, body.text, body.language, body.model))

    @app.post("/visits/{visit_id}/dictation/audio", status_code=201)
    async def dictation_audio(
        visit_id: str,
        workflow: Wf,
        user: Me,
        audio: Annotated[UploadFile, File()],
        language: Annotated[str | None, Form()] = None,
        model: Annotated[str | None, Form()] = None,
    ) -> Any:
        # Decision G7: the audio lives in memory for this call only.
        # Nothing here writes it to disk.
        data = await audio.read()
        return _view(workflow.draft_from_audio(user, visit_id, data, language, model))

    @app.get("/entries")
    def entries(
        workflow: Wf, user: Me, visit_id: str | None = None, status: EntryStatus | None = None
    ) -> Any:
        return jsonable_encoder(workflow.entries_for(user, visit_id, status))

    @app.get("/entries/{entry_id}")
    def get_entry(entry_id: str, workflow: Wf, user: Me) -> Any:
        return _view(workflow.get_entry(user, entry_id))

    @app.patch("/entries/{entry_id}")
    def edit_entry(entry_id: str, body: EditBody, workflow: Wf, user: Me) -> Any:
        lines = [(line.section, line.text) for line in body.sentences]
        return _view(workflow.edit_entry(user, entry_id, lines))

    @app.post("/entries/{entry_id}/approve")
    def approve_entry(entry_id: str, workflow: Wf, user: Me) -> Any:
        return _view(workflow.approve_entry(user, entry_id))

    @app.post("/entries/{entry_id}/discard")
    def discard_entry(entry_id: str, workflow: Wf, user: Me) -> Any:
        return _view(workflow.discard_entry(user, entry_id))

    @app.get("/clients/{client_id}/handover")
    def handover(client_id: str, workflow: Wf, user: Me) -> Any:
        return jsonable_encoder(workflow.handover_for(user, client_id))

    @app.post("/handovers/{handover_id}/acknowledge")
    def acknowledge(handover_id: str, workflow: Wf, user: Me) -> Any:
        return jsonable_encoder(workflow.acknowledge_handover(user, handover_id))

    @app.get("/audit")
    def audit(workflow: Wf, user: Me) -> Any:
        return jsonable_encoder(workflow.audit_records(user))

    return app


def _view(view: EntryView) -> Any:
    """An entry as every entry endpoint returns it. Model call details stay inside."""
    return {
        "entry": jsonable_encoder(view.entry),
        "client": jsonable_encoder(view.client),
        "sources": jsonable_encoder(view.sources),
        "rejected": [
            {"text": r.sentence.text, "section": r.sentence.section, "reason": r.reason}
            for r in view.rejected
        ],
    }


app = create_app()
