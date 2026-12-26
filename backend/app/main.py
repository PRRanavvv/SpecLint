from __future__ import annotations

import logging
import os
from pathlib import Path
import re
import sqlite3
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Path as PathParameter, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .analyzer import SpecInputError, analyze_spec
from .limits import MAX_REQUEST_BYTES, RequestSizeLimit
from .models import (
    DecisionCreateRequest,
    DecisionRecord,
    DecisionStatus,
    ExampleSpec,
    ProjectDomain,
    ReviewResolutionRequest,
    SpecAnalysisRequest,
    SpecAnalysisResponse,
    Strictness,
    SuppressionCreateRequest,
    SuppressionRecord,
    SuppressionReopenRequest,
    SuppressionStatus,
)
from .storage import (
    create_decision,
    create_suppression,
    decisions_markdown,
    list_decisions,
    list_suppressions,
    reconfirm_decision,
    reconfirm_suppression,
    reopen_decision,
    reopen_suppression,
    save_spec_version,
    workspace_hash,
)


ROOT = Path(__file__).resolve().parents[2]
STATIC_PATH = ROOT / "frontend" / "static"

app = FastAPI(
    title="SpecLint API",
    description="A compiler-style linter for ambiguous product specs.",
    version="0.1.0",
)

WORKSPACE_HEADER = "X-SpecLint-Workspace"


def parse_origins(value: str) -> list[str]:
    """Exact sites only. "*" would let any page call the API from a visitor's browser."""
    origins = [origin.strip().rstrip("/") for origin in value.split(",") if origin.strip()]
    allowed = [origin for origin in origins if re.fullmatch(r"https?://[\w.-]+(?::\d+)?", origin)]
    if ignored := [origin for origin in origins if origin not in allowed]:
        logging.getLogger("speclint").warning("Ignored SPECLINT_ALLOWED_ORIGINS entries that are not a site address: %s", ", ".join(ignored))
    return allowed


def allow_origins(application: FastAPI, origins: list[str]) -> None:
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Content-Type", WORKSPACE_HEADER],
    )


app.add_middleware(RequestSizeLimit, limit=MAX_REQUEST_BYTES)
# Added last, so that every answer, errors included, can be read by the configured frontend.
allow_origins(app, parse_origins(os.getenv("SPECLINT_ALLOWED_ORIGINS", "")))


@app.exception_handler(sqlite3.IntegrityError)
def conflicting_record(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": "A newer record already covers this issue."}, status_code=409)


@app.exception_handler(sqlite3.Error)
def storage_unavailable(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": "The decision log is unavailable right now."}, status_code=503)


WorkspaceKey = Annotated[str | None, Header(alias=WORKSPACE_HEADER, description="A random key made by the browser: 64 lowercase hex characters.")]


def require_workspace(response: Response, key: WorkspaceKey = None) -> str:
    workspace = workspace_hash(key)
    if not workspace:
        raise HTTPException(status_code=400, detail=f"This needs a workspace key: 64 lowercase hex characters in the {WORKSPACE_HEADER} header.")
    response.headers["Cache-Control"] = "no-store"
    return workspace


Workspace = Annotated[str, Depends(require_workspace)]
SpecVersion = Annotated[str | None, Query(max_length=80)]
RecordId = Annotated[str, PathParameter(max_length=80)]



@app.get("/static/config.js", include_in_schema=False)
def own_config() -> Response:
    """A page served from here uses this API, whatever address the static site is set to."""
    return Response('window.SPECLINT_CONFIG = {"apiBaseUrl": ""};\n', media_type="text/javascript", headers={"Cache-Control": "no-cache"})


if STATIC_PATH.exists():
    app.mount("/static", StaticFiles(directory=STATIC_PATH), name="static")


EXAMPLES = [
    ExampleSpec(
        title="Transfer workspace ownership",
        spec_text=(
            "Workspace admins can transfer ownership to another member. "
            "The current owner should confirm the transfer and the new owner gets notified. "
            "The transfer should be simple and safe."
        ),
    ),
    ExampleSpec(
        title="Two-factor authentication setup",
        spec_text=(
            "Users can enable two-factor authentication from account settings. "
            "They scan a QR code and enter a verification code. "
            "The setup should be secure and easy to recover from."
        ),
    ),
    ExampleSpec(
        title="Password reset flow",
        spec_text=(
            "Users can reset their password by entering their email address. "
            "If the account exists, send a reset link. "
            "The link should expire and the process should prevent abuse."
        ),
    ),
    ExampleSpec(
        title="Connect GitHub repository",
        spec_text=(
            "Workspace admins can connect a GitHub repository to a project. "
            "The app imports pull requests and issues after authorization. "
            "The connection should be fast, reliable, and easy to disconnect."
        ),
    ),
]


@app.get("/")
def index() -> FileResponse:
    index_path = STATIC_PATH / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend static files are missing.")
    return FileResponse(index_path)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": "SpecLint"}


@app.get("/api/examples", response_model=list[ExampleSpec])
def examples() -> list[ExampleSpec]:
    return EXAMPLES


@app.post("/api/analyze", response_model=SpecAnalysisResponse)
def analyze(request: SpecAnalysisRequest, key: WorkspaceKey = None) -> SpecAnalysisResponse:
    try:
        report = analyze_spec(
            title=request.title,
            spec_text=request.spec_text,
            source_spec_text=request.source_spec_text,
            strictness=request.strictness,
            domain=request.domain,
            risk_overlays=request.risk_overlays,
        )
        workspace = workspace_hash(key)
        if not workspace:
            return report  # nothing is saved without a workspace to save it for
        try:
            report.spec_version_id = save_spec_version(
                report,
                workspace=workspace,
                title=request.title,
                spec_text=request.spec_text,
                strictness=request.strictness,
                domain=request.domain,
                risk_overlays=request.risk_overlays,
            )
        except (OSError, sqlite3.Error):
            report.spec_version_id = None
        return report
    except SpecInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/suppressions", response_model=list[SuppressionRecord])
def suppressions(
    workspace: Workspace,
    spec_version_id: SpecVersion = None,
    status: SuppressionStatus | None = None,
) -> list[SuppressionRecord]:
    return list_suppressions(workspace, spec_version_id=spec_version_id, status=status)


@app.post("/api/suppressions", response_model=SuppressionRecord)
def suppress(payload: SuppressionCreateRequest, workspace: Workspace) -> SuppressionRecord:
    return create_suppression(workspace, payload)


@app.patch("/api/suppressions/{suppression_id}/reopen", response_model=SuppressionRecord)
def reopen(
    suppression_id: RecordId,
    payload: SuppressionReopenRequest,
    workspace: Workspace,
) -> SuppressionRecord:
    record = reopen_suppression(workspace, suppression_id, payload)
    if not record:
        raise HTTPException(status_code=404, detail="Suppression not found.")
    return record


@app.patch("/api/suppressions/{suppression_id}/reconfirm", response_model=SuppressionRecord)
def reconfirm_suppression_review(
    suppression_id: RecordId,
    payload: ReviewResolutionRequest,
    workspace: Workspace,
) -> SuppressionRecord:
    record = reconfirm_suppression(workspace, suppression_id, payload)
    if not record:
        raise HTTPException(status_code=404, detail="Suppression not found.")
    return record


@app.get("/api/decisions", response_model=list[DecisionRecord])
def decisions(
    workspace: Workspace,
    spec_version_id: SpecVersion = None,
    status: DecisionStatus | None = None,
) -> list[DecisionRecord]:
    return list_decisions(workspace, spec_version_id=spec_version_id, status=status)


@app.post("/api/decisions", response_model=DecisionRecord)
def decide(payload: DecisionCreateRequest, workspace: Workspace) -> DecisionRecord:
    return create_decision(workspace, payload)


@app.patch("/api/decisions/{decision_id}/reconfirm", response_model=DecisionRecord)
def reconfirm_decision_review(
    decision_id: RecordId,
    payload: ReviewResolutionRequest,
    workspace: Workspace,
) -> DecisionRecord:
    record = reconfirm_decision(workspace, decision_id, payload)
    if not record:
        raise HTTPException(status_code=404, detail="Decision not found.")
    return record


@app.patch("/api/decisions/{decision_id}/reopen", response_model=DecisionRecord)
def reopen_decision_review(
    decision_id: RecordId,
    payload: SuppressionReopenRequest,
    workspace: Workspace,
) -> DecisionRecord:
    record = reopen_decision(workspace, decision_id, payload)
    if not record:
        raise HTTPException(status_code=404, detail="Decision not found.")
    return record


@app.get("/api/decisions/export", response_class=PlainTextResponse)
def export_decisions(workspace: Workspace, spec_version_id: SpecVersion = None) -> str:
    return decisions_markdown(workspace, spec_version_id=spec_version_id)
