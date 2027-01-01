"""Local publication routes. Source annual reports keep their existing namespace."""
import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict

from .library import DB
from .research import Result, local
from ..core.config import ROOT
from ..db import publications as store
from ..services import renderer
from ..services.publication import PublicationError, build

VERSION = "1.0"
Kind = Literal["executive", "detailed"]
router = APIRouter(tags=["Research publications"], dependencies=[Depends(local)])


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid")
    report_type: Kind


class Info(Options):
    id: str
    run_id: str
    title: str
    version: str
    companies: list[str]
    year: int
    status: Literal["complete", "partial"]
    created_at: str
    researched_at: str
    page_count: int
    file_size: int
    sha256: str
    preview_url: str
    download_url: str


def folder(request):
    return ROOT / request.app.state.settings.generated_dir


def prepare(db, key):
    store.initialize(db)
    row = db.execute("SELECT * FROM runs WHERE id=?", (key,)).fetchone()
    if not row:
        raise PublicationError("Research run not found.", 404)
    if row["status"] not in ("complete", "partial"):
        raise PublicationError("A completed or partial result with evidence is required.")
    try:
        result = Result.model_validate_json(row["snapshot"])
        if result.run_id != key or result.status != row["status"]:
            raise ValueError()
        view = build(db, result)
    except (ValueError, KeyError, ArithmeticError, TypeError, AttributeError) as exc:
        raise PublicationError("Cannot verify this research snapshot.") from exc
    scope = result.scope
    topic = "Financial performance" if view["rows"] else "Report disclosures"
    if set(scope.metrics) == {"revenue_growth", "net_margin"}:
        topic = "Growth and margins"
    elif len(scope.metrics) == 1:
        topic = scope.metrics[0].replace("_", " ").capitalize()
    return view, dict(title=f"{topic} · FY{scope.year}", year=scope.year, companies=scope.companies,
                      researched_at=row["created_at"], status=result.status, run_id=key)


def compose(db, key, kind):
    view, meta = prepare(db, key)
    uid = uuid4().hex
    base = "/api/v1/research-reports/" + uid
    meta.update(id=uid, report_type=kind, version=VERSION, created_at=datetime.now(timezone.utc).isoformat(),
                preview_url=base+"/preview", download_url=base+"/download")
    try:
        html, pdf, count = renderer.render(meta, view)
    except PublicationError:
        raise
    except Exception as exc:
        logging.getLogger("uvicorn.error").warning("Local publication renderer unavailable")
        raise PublicationError("PDF rendering failed. Check local Chromium and retry.", 503) from exc
    meta.update(page_count=count, sha256=hashlib.sha256(pdf).hexdigest(), file_size=len(pdf))
    return Info(**meta).model_dump(), html, pdf


@router.get("/runs/{id}/publication")
def eligibility(id: UUID, db: DB) -> dict:
    return prepare(db, id.hex)[1]


@router.post("/runs/{id}/reports")
def generate(id: UUID, options: Options, db: DB, request: Request) -> Info:
    store.initialize(db)
    previous = store.lookup(db, id.hex, options.report_type, VERSION)
    if previous:
        meta = json.loads(previous[0])
        store.content(folder(request), meta)
        return meta
    return store.save(db, folder(request), *compose(db, id.hex, options.report_type))


@router.get("/runs/{id}/memo", response_class=HTMLResponse)
def memo(id: UUID, db: DB):
    store.initialize(db)
    previous = store.lookup(db, id.hex, "executive", VERSION)
    html = previous[1] if previous else compose(db, id.hex, "executive")[1]
    return HTMLResponse(html, headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox"})


@router.get("/research-reports")
def history(db: DB) -> list[Info]:
    store.initialize(db)
    return [json.loads(r[0]) for r in db.execute(
        "SELECT metadata FROM research_reports ORDER BY created DESC")]


@router.get("/research-reports/{id}")
def details(id: UUID, db: DB) -> Info:
    store.initialize(db)
    row = db.execute("SELECT metadata FROM research_reports WHERE id=?", (id.hex,)).fetchone()
    if not row:
        raise PublicationError("Publication not found.", 404)
    return Info.model_validate_json(row[0])


class PDF(Response):
    media_type = "application/pdf"


def serve(request, meta, disposition):
    data = store.content(folder(request), meta.model_dump())
    filename = f"FinSight-{meta.report_type}-FY{meta.year}-{meta.id[:8]}.pdf"
    return PDF(data, headers={"Content-Disposition": f'{disposition}; filename="{filename}"',
                              "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/research-reports/{id}/preview", response_class=PDF)
def preview(id: UUID, db: DB, request: Request):
    return serve(request, details(id, db), "inline")


@router.get("/research-reports/{id}/download", response_class=PDF)
def download(id: UUID, db: DB, request: Request):
    return serve(request, details(id, db), "attachment")
