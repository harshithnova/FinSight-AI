"""Local multipart intake. Limit the actual body before spooling and the file during copy."""
import logging
import hashlib
from fastapi.responses import FileResponse
from ..core.config import ROOT
import re
from threading import BoundedSemaphore
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser
from python_multipart.exceptions import MultipartParseError

from .library import DB, failure
from .health import Failure
from .research import local
from ..extraction.staged import Extraction, extract
from ..ingestion import intake
from ..ingestion.intake import UploadError

router = APIRouter(prefix="/documents", tags=["Private document intake"], dependencies=[Depends(local)],
                   responses={403: {"description":"Local access only"},404: {"model":Failure},
                              422: {"model":Failure},503: {"model":Failure}})
slots = BoundedSemaphore(2)
Confidence = Literal["HIGH","MEDIUM","LOW","UNKNOWN"]


class Evidence(BaseModel):
    text: str
    pdf_page: int
    printed_page: str | None
    method: str
    confidence: Confidence
    review_required: bool


class Support(BaseModel):
    pdf_page: int
    printed_page: str | None
    method: str
    text: str


class Candidate(Evidence):
    supporting: list[Support] = []
    value: str | int


class Field(BaseModel):
    value: str | int | None
    confidence: Confidence
    review_required: bool
    candidates: list[Candidate]


class Statement(Evidence):
    kind: str
    scope: str
    region: Literal["left","right","full"] = "full"
    bbox: tuple[float,float,float,float] | None = None
    signals: list[str]
    possible_continuation: bool
    scope_page: int | None = None
    evidence_ids: list[str] = []
    origin: str = "deterministic"


class Status(BaseModel):
    id: str
    status: Literal["UNSUPPORTED","PENDING_REVIEW","FAILED"]
    warnings: list[str]
    review_required: bool
    updated_at: str


class Analysis(Status):
    discovery: list[dict] = []
    understanding: dict | None = None
    metadata: dict[str,Field]
    statements: list[Statement]
    version: str


class Document(Analysis):
    filename: str
    size: int
    sha256: str
    page_count: int | None
    readable_text: bool | None
    created_at: str
    duplicate: bool


async def error_handler(request, exc):
    return failure(exc.status, exc.code, exc.message)


class TooLarge(MultiPartException):
    pass


async def bounded(request, maximum):
    total = 0
    async for block in request.stream():
        total += len(block)
        if total > maximum:
            raise TooLarge("body limit")
        yield block


BODY = {"requestBody":{"required":True,"content":{"multipart/form-data":{"schema":{
    "type":"object","required":["file"],"properties":{"file":{"type":"string","format":"binary"}}}}}}}


@router.post("/upload", openapi_extra=BODY, response_model=Document, responses={
    201: {"model":Document,"description":"New staged document"},
    200: {"description":"Existing SHA-256 match"}, 413: {"description":"Upload limit"},
    415: {"description":"Expected a PDF"}, 422: {"description":"Invalid file or multipart data"},
    503: {"description":"Upload processing busy or unavailable"}})
async def upload(request: Request, response: Response, db: DB):
    """Send a single file. Scanned and encrypted PDFs are retained as unsupported."""
    settings = request.app.state.settings
    maximum = settings.max_pdf_bytes + 16384
    length = request.headers.get("content-length","0")
    if not length.isdecimal() or len(length)>12 or int(length)>maximum:
        raise UploadError(413,"upload_limit","Choose a smaller PDF.")
    if not request.headers.get("content-type","").lower().startswith("multipart/form-data"):
        raise UploadError(415,"multipart_required","Send a PDF as multipart field file.")
    if not slots.acquire(blocking=False):
        raise UploadError(503,"upload_busy","Two uploads are running. Retry shortly.")
    try:
        parser = MultiPartParser(request.headers,bounded(request,maximum),max_files=1,max_fields=0)
        try:
            form = await parser.parse()
        except TooLarge:
            raise UploadError(413,"upload_limit","Choose a smaller PDF.") from None
        except (MultiPartException, MultipartParseError, ValueError, KeyError):
            raise UploadError(422,"invalid_multipart","Send exactly one file field.") from None
        try:
            file = form.get("file")
            if not isinstance(file, UploadFile) or not file.filename:
                raise UploadError(422,"missing_file","Send a file using field file.")
            name = file.filename
            if len(name)>240 or re.search(r'[/\\:\x00-\x1f\x7f<>|"?*\u202a-\u202e]',name) or name.startswith("."):
                raise UploadError(422,"unsafe_filename","Use a simple filename without directories.")
            if file.size is not None and file.size>settings.max_pdf_bytes:
                raise UploadError(413,"upload_limit","Choose a smaller PDF.")
            if not name.lower().endswith(".pdf"):
                raise UploadError(415,"invalid_extension","Choose a .pdf file.")
            result = await run_in_threadpool(intake.ingest,db,settings,name,file.file)
            response.status_code = 200 if result["duplicate"] else 201
            logging.getLogger("uvicorn.error").info("Intake id=%s status=%s duplicate=%s",
                result["id"],result["status"],result["duplicate"])
            return result
        finally:
            await form.close()
    finally:
        slots.release()


@router.get("")
def documents(db: DB, page: int=Query(1,ge=1,le=100000), limit: int=Query(10,ge=1,le=50)) -> list[Document]:
    intake.initialize(db)
    return [intake.document(row) for row in db.execute(
        "SELECT * FROM intake_documents ORDER BY created_at DESC,id LIMIT ? OFFSET ?",(limit,(page-1)*limit))]


@router.get("/{document_id}",response_model=Document)
def detail(document_id: UUID, db: DB):
    intake.initialize(db)
    return intake.document(db.execute("SELECT * FROM intake_documents WHERE id=?",(document_id.hex,)).fetchone())


@router.get("/{document_id}/pdf",response_class=FileResponse)
def staged_pdf(document_id: UUID,request: Request,db: DB):
    """Local-only source for pre-approval review."""
    item=detail(document_id,db)
    root=(ROOT/request.app.state.settings.upload_dir).resolve()
    path=root/(document_id.hex+".pdf")
    if path.is_symlink() or not path.is_file() or path.resolve().parent!=root:
        raise UploadError(404,"archive_unavailable","Source PDF unavailable.")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream,"sha256").hexdigest()!=item["sha256"]:
            raise UploadError(409,"archive_changed","Source PDF digest mismatch.")
    return FileResponse(path,media_type="application/pdf",filename=path.name,
                        content_disposition_type="inline",headers={"Cache-Control":"private, no-store"})


@router.get("/{document_id}/status",response_model=Status)
def status(document_id: UUID, db: DB):
    return detail(document_id,db)


@router.get("/{document_id}/evidence",response_model=Analysis)
def evidence(document_id: UUID, db: DB):
    return detail(document_id,db)


@router.post("/{document_id}/extract", response_model=Extraction)
def extract_candidates(document_id: UUID, request: Request, db: DB):
    """Extract private consolidated source cells. Reuse the saved version on repeat."""
    return extract(db, request.app.state.settings, document_id.hex)


@router.get("/{document_id}/candidates", response_model=Extraction)
def candidates(document_id: UUID, request: Request, db: DB):
    """Return unapproved source candidates for the current staged analysis."""
    return extract(db, request.app.state.settings, document_id.hex, retrieve=True)
