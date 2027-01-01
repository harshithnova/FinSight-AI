"""Loopback-only research. No raw provider payloads or question history."""
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Query
from pydantic import BaseModel

from ..agent.graph import run
from ..agent.models import Answer, Usage
from ..agent.planner import Request as ResearchRequest, Scope, Task
from ..agent.provider import Gemini
from ..db.research import read, recent
from .library import DB, failure


def local(request: Request):
    settings = request.app.state.settings
    allowed = {"127.0.0.1","::1","localhost"}
    if (not request.client or request.client.host not in allowed or request.url.hostname not in allowed
            or request.headers.get("origin") not in (None, settings.frontend_origin, str(request.base_url).rstrip("/"))):
        raise HTTPException(403,"Local access only")


router = APIRouter(tags=["Research"],dependencies=[Depends(local)])


class Execution(BaseModel):
    usage: Usage
    duration_ms: int
    tool_calls: int
    failed_calls: int
    successful_calls: int
    retrieval_retries: int
    verified_citations: int
    unavailable_tasks: int


class Result(BaseModel):
    run_id: str
    status: Literal["complete","partial","unavailable","failed","clarification_required"]
    scope: Scope | None
    plan: list[Task]
    summary: list[str]
    findings: dict[str, Answer]
    missing: list[str]
    warnings: list[str]
    citations: list[str]
    limitations: list[str]
    execution: Execution


def planner(request: Request):
    s = request.app.state.settings
    return Gemini(s.model_copy(update={
        "gemini_max_retries":min(s.gemini_max_retries,s.research_max_requests-1),
        "gemini_timeout_seconds":min(s.gemini_timeout_seconds,s.research_timeout_seconds),
    }))


@router.post("/research",response_model=Result)
def research(body: ResearchRequest, request: Request, db: DB, provider=Depends(planner)):
    settings = request.app.state.settings
    if not re.fullmatch(r"gemini-[0-9.]+-flash(?:-lite)?",settings.gemini_model):
        return failure(503,"model_unavailable","Invalid model configuration.")
    return run(db,settings,body,provider)


@router.get("/runs/{id}", response_model=Result)
def saved(id: UUID, db: DB):
    return read(db,id.hex) or failure(404,"unknown_run","Research run not found.")


@router.get("/runs/{id}/events",response_model=list[dict])
def events(id: UUID, db: DB):
    return read(db,id.hex,True) or failure(404,"unknown_run","Research run not found.")


class RunSummary(BaseModel):
    run_id: str
    created_at: str
    status: str
    companies: list[str]
    fiscal_year: int | None
    metrics: list[str]
    duration_ms: int
    citations: int
    documents: bool


@router.get("/runs",response_model=list[RunSummary])
def history(db: DB, page: int = Query(1,ge=1,le=100000), limit: int = Query(10,ge=1,le=50)):
    return recent(db,page,limit)
