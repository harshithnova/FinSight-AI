import logging
import re
import sqlite3
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from ..db.connection import connect
from ..db.library import initialize
from ..db.search import search
from .health import Failure

Code = Annotated[str, Query(pattern=r"^[A-Z][A-Z0-9_-]{1,19}$")]
router = APIRouter(tags=["Document library"], responses={422: {"model": Failure},
                                                        503: {"model": Failure}})


class Company(BaseModel):
    code: str
    name: str
    periods: list[int]


class Report(BaseModel):
    id: int
    company: str
    report_year: int
    url: str
    sha256: str


class Hit(BaseModel):
    report_id: int
    company: str
    report_year: int
    source_url: str
    pdf_page: int
    printed_page: str | None
    chunk_id: int
    section: str | None
    excerpt: str
    score: float


def failure(status, code, message):
    error = Failure(code=code, message=message, request_id=uuid4().hex)
    logging.getLogger("uvicorn.error").warning("%s request_id=%s", code, error.request_id)
    return JSONResponse(error.model_dump(), status_code=status)


async def invalid(request, exc: RequestValidationError):
    return failure(422, "invalid_request", "Check query and filter values.")


def connection(request: Request):
    try:
        with connect(request.app.state.settings.database_path) as db:
            if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='reports'").fetchone():
                initialize(db)
            db.row_factory = sqlite3.Row
            yield db
    except (sqlite3.Error, OSError) as exc:
        raise LibraryError from exc


class LibraryError(Exception):
    pass


async def unavailable(request, exc):
    return failure(503, "library_unavailable", "Library unavailable. Retry later.")


DB = Annotated[sqlite3.Connection, Depends(connection)]


@router.get("/workspace")
def registry(db: DB):
    from ..db.registry import workspace
    return workspace(db)


@router.get("/companies")
def companies(db: DB) -> list[Company]:
    """List companies with active report years."""
    rows = db.execute("""SELECT code,name,report_year FROM companies JOIN reports
                         ON companies.id=company_id WHERE active ORDER BY code,report_year DESC""")
    result = {}
    for code, name, year in rows:
        result.setdefault(code, Company(code=code, name=name, periods=[])).periods.append(year)
    return list(result.values())


@router.get("/reports")
def reports(db: DB, company: Code | None = None) -> list[Report]:
    """List active versions and their official source URLs."""
    return [Report(**dict(row)) for row in db.execute("""
        SELECT r.id,code company,report_year,source_url url,sha256
        FROM reports r JOIN companies ON companies.id=r.company_id
        WHERE active AND (? IS NULL OR code=?) ORDER BY code,report_year DESC""", (company, company))]


@router.get("/reports/{id}/pdf", response_class=FileResponse,
            responses={200: {"content": {"application/pdf": {}}}, 404: {"model": Failure}})
def pdf(request: Request, db: DB, id: Annotated[int, Path(gt=0, le=2**63-1)]):
    """Open an archived report inline. Append #page=N in the viewer."""
    row = db.execute("SELECT local_key FROM reports WHERE id=?", (id,)).fetchone()
    if row and re.fullmatch(r"intake/[a-f0-9]{32}\.pdf",row[0]):
        from ..core.config import ROOT
        from .research import local
        local(request)
        root=(ROOT/request.app.state.settings.upload_dir).resolve()
        path=root/row[0].split("/")[1]
        if path.is_file() and not path.is_symlink() and path.resolve().parent==root:
            return FileResponse(path,media_type="application/pdf",filename=path.name,content_disposition_type="inline")
    if row and re.fullmatch(r"[A-Z][A-Z0-9_-]{1,19}_FY\d{4}_[a-f0-9]{64}\.pdf", row[0]):
        root = request.app.state.settings.storage
        path = root / row[0]
        if path.is_file() and path.resolve().parent == root and not path.is_symlink():
            return FileResponse(path, media_type="application/pdf", filename=path.name,
                                content_disposition_type="inline")
    return failure(404, "missing_report", "Report or local PDF unavailable.")


@router.get("/search", response_model=list[Hit])
def passages(db: DB, q: Annotated[str, Query(min_length=1, max_length=200)],
             company: Code | None = None, report_year: Annotated[int | None, Query(ge=1900, le=9999)] = None,
             limit: Annotated[int, Query(ge=1, le=10)] = 5):
    """Find keywords or quoted phrases. Return one passage per page, exact lines first, then BM25."""
    from ..db.registry import registered
    if company and company not in registered(db):
        return failure(422,"unknown_company","Choose a registered company.")
    if not q.strip():
        return failure(422, "invalid_query", "Enter search terms.")
    try:
        return search(db, q, company, report_year, limit)
    except ValueError:
        return failure(422, "invalid_query", "Use at most 32 search terms.")
