from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from itertools import chain
import json
import logging
import os
from pathlib import Path
import re
import sqlite3
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Path as PathParameter, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import questions
from .browser_rules import BrowserRules
from .checking import Busy, Checks, TooSlow, Unreadable
from .examples import EXAMPLES
from .limits import MAX_REQUEST_BYTES, RateLimit, RequestSizeLimit, Visits, visitor
from .models import (
    DecisionCreateRequest,
    DecisionRecord,
    DecisionStatus,
    ExampleSpec,
    IdeaRequest,
    ReviewResolutionRequest,
    SpecAnalysisRequest,
    SpecAnalysisResponse,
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

checks = Checks()


@asynccontextmanager
async def running(application: FastAPI) -> AsyncIterator[None]:
    warming = asyncio.create_task(checks.warm_up())  # in the background, so that the health check answers at once
    yield
    warming.cancel()
    checks.close()


app = FastAPI(
    lifespan=running,
    title="SpecLint API",
    description="A compiler-style linter for ambiguous product specs.",
    version="0.1.0",
)

WORKSPACE_HEADER = "X-SpecLint-Workspace"
ANALYSES_A_MINUTE = 20  # for one visitor
QUESTIONS_A_MINUTE = 8  # live questions, which cost money
QUESTIONS_A_DAY = 60
REQUESTS_A_MINUTE = 120  # everything else: saving, reopening and listing decisions
ON_RENDER = bool(os.getenv("RENDER"))  # Render sets it on every service
visits = Visits()
budget = questions.Budget(each=QUESTIONS_A_DAY, all=questions.daily_limit())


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


def protect(application: FastAPI, origins: list[str], analyses: int = ANALYSES_A_MINUTE, requests: int = REQUESTS_A_MINUTE) -> None:
    application.add_middleware(RequestSizeLimit, limit=MAX_REQUEST_BYTES)
    application.add_middleware(RateLimit, visits=visits, analyses=analyses, questions=QUESTIONS_A_MINUTE, requests=requests, on_render=ON_RENDER)
    # These two come last, so that they reach every answer, errors included. The configured frontend can read them all.
    allow_origins(application, origins)
    application.add_middleware(BrowserRules)


protect(app, parse_origins(os.getenv("SPECLINT_ALLOWED_ORIGINS", "")))


@app.exception_handler(sqlite3.IntegrityError)
def conflicting_record(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": "A newer record already covers this issue."}, status_code=409)


@app.exception_handler(sqlite3.Error)
def storage_unavailable(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": "The decision log is unavailable right now."}, status_code=503)


NO_QUESTIONS = {
    "off": "Live questions are switched off.",
    "limit": "Today's live questions are used up.",
    "busy": "Too many live questions are being written right now.",
    "failed": "The AI service gave no answer.",
}


@app.exception_handler(questions.Unavailable)
def no_live_questions(request: Request, error: questions.Unavailable) -> JSONResponse:
    return JSONResponse({"detail": NO_QUESTIONS[error.reason], "reason": error.reason}, status_code=error.status)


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


class FreshFiles(StaticFiles):
    """Browsers may keep a file, but ask each time whether it is still the same. A short "not modified" answers that."""

    def file_response(self, *args, **kwargs) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


if STATIC_PATH.exists():
    app.mount("/static", FreshFiles(directory=STATIC_PATH), name="static")


def page(name: str) -> FileResponse:
    path = STATIC_PATH / name
    if not path.exists():
        raise HTTPException(status_code=404, detail="Frontend static files are missing.")
    return FileResponse(path, headers={"Cache-Control": "no-cache"})


@app.get("/", include_in_schema=False)
def landing() -> FileResponse:
    return page("landing.html")


@app.get("/idea", include_in_schema=False)
def idea_tool() -> FileResponse:
    return page("idea.html")


@app.get("/app", include_in_schema=False)
def tool() -> FileResponse:
    return page("index.html")


@app.get("/api/health")
def health() -> dict[str, str | bool]:
    """Also says whether live questions are on."""
    return {"status": "ok", "app": "SpecLint", "ai": questions.service() is not None}


@app.post("/api/questions")
def live_questions(idea: IdeaRequest, request: Request) -> StreamingResponse:
    """The decisions behind an idea, one JSON object per line, each sent as soon as it is written."""
    service = questions.service()
    if not service:
        raise questions.Unavailable("off", 503)
    if not budget.take(visitor(request.scope, ON_RENDER)):
        raise questions.Unavailable("limit", 429)
    coming = questions.ask(service, idea.idea, idea.app, idea.kind, idea.notes)
    first = next(coming)  # a failure is still an ordinary error here

    def written() -> Iterator[str]:
        for line in chain([first], coming):
            yield json.dumps(line, ensure_ascii=False) + "\n"

    # Without these a proxy may keep the lines until the last one is there.
    return StreamingResponse(written(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"})


@app.get("/api/examples", response_model=list[ExampleSpec])
def examples() -> list[ExampleSpec]:
    return EXAMPLES


@app.post("/api/analyze", response_model=SpecAnalysisResponse)
async def analyze(spec: SpecAnalysisRequest, request: Request, key: WorkspaceKey = None) -> SpecAnalysisResponse:
    try:
        report = await checks.check(visitor(request.scope, ON_RENDER), spec)
    except Unreadable as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except TooSlow as error:
        raise HTTPException(status_code=413, detail="This spec takes too long to check. Check one feature at a time.") from error
    if workspace := workspace_hash(key):  # nothing is saved without a workspace to save it for
        report.spec_version_id = await run_in_threadpool(remember, workspace, spec, report)
    return report


def remember(workspace: str, spec: SpecAnalysisRequest, report: SpecAnalysisResponse) -> str | None:
    try:
        return save_spec_version(
            report,
            workspace=workspace,
            title=spec.title,
            spec_text=spec.spec_text,
            strictness=spec.strictness,
            domain=spec.domain,
            risk_overlays=spec.risk_overlays,
        )
    except (OSError, sqlite3.Error):
        return None


@app.exception_handler(Busy)
def too_many_checks(request: Request, error: Busy) -> JSONResponse:
    return JSONResponse({"detail": "Earlier checks are still running. Try again in 10 seconds.", "retry_after": 10}, status_code=429, headers={"Retry-After": "10"})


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
