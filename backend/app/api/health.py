import logging
import sqlite3
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from ..db.connection import probe

router = APIRouter()
log = logging.getLogger("uvicorn.error")


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    db: Literal["ok"]
    fts5: bool
    agent_configured: bool


class Failure(BaseModel):
    code: str
    message: str
    request_id: str


@router.get("/health", response_model=Health, responses={503: {"model": Failure}})
def health(request: Request):
    settings = request.app.state.settings
    try:
        available = probe(settings.database_path)
    except (OSError, sqlite3.Error, ValueError) as exc:
        failure = Failure(code="database_unavailable", message="Database check failed.",
                          request_id=uuid4().hex)
        log.error("Database probe failed (%s) request_id=%s", type(exc).__name__, failure.request_id)
        return JSONResponse(failure.model_dump(), status_code=503)
    if not available:
        log.warning("SQLite FTS5 unavailable")
    return Health(status="ok" if available else "degraded", db="ok", fts5=available,
                  agent_configured=settings.agent_configured)
