"""Private staging. No foreign keys to approved companies, reports or search."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from ..core.config import ROOT
from .metadata import VERSION
from .understanding import understand
from .sources import copy_envelope


class UploadError(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message


def initialize(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS intake_documents(
        id TEXT PRIMARY KEY, filename TEXT NOT NULL, storage_key TEXT NOT NULL UNIQUE,
        sha256 TEXT UNIQUE NOT NULL, size INTEGER NOT NULL CHECK(size>0),
        status TEXT NOT NULL CHECK(status IN ('PENDING_REVIEW','UNSUPPORTED','FAILED')),
        version TEXT NOT NULL, analysis TEXT NOT NULL CHECK(json_valid(analysis)),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE INDEX IF NOT EXISTS intake_created ON intake_documents(created_at DESC,id);
    CREATE TABLE IF NOT EXISTS intake_analysis_history(
        document_id TEXT NOT NULL REFERENCES intake_documents(id),
        version TEXT NOT NULL, analysis TEXT NOT NULL CHECK(json_valid(analysis)),
        status TEXT NOT NULL, archived_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(document_id,version));
    CREATE TABLE IF NOT EXISTS intake_pages(
        document_id TEXT NOT NULL REFERENCES intake_documents(id),
        pdf_page INTEGER NOT NULL CHECK(pdf_page>0), raw_text TEXT NOT NULL,
        PRIMARY KEY(document_id,pdf_page));
    """)


def document(row, duplicate=False):
    if row is None:
        raise UploadError(404,"unknown_document","Check the uploaded document ID.")
    data = dict(row)
    del data["storage_key"]
    data.update(json.loads(data.pop("analysis")))
    return dict(data, duplicate=duplicate, review_required=True)


def analyze(path, settings):
    output = path.with_suffix(".json")
    try:
        completed = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).with_name("pdf_worker.py")), str(path),
             str(settings.upload_max_pages), str(output)],
            timeout=settings.upload_timeout_seconds, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return dict(pages=[], count=None, issue="parser_timeout")
    if completed.returncode or not output.is_file():
        raise UploadError(422,"invalid_pdf","The PDF could not be read. Export an intact PDF and retry.")
    return json.loads(output.read_text(encoding="utf8"))


def ingest(db, settings, filename, stream):
    initialize(db)
    folder = ROOT / settings.upload_dir
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder) as work:
        path = Path(work)/"source.pdf"
        try:
            digest = copy_envelope(iter(lambda: stream.read(65536), b""),path,settings.max_pdf_bytes)
        except ValueError as error:
            if str(error)=="oversize":
                raise UploadError(413,"upload_limit","Choose a smaller PDF.") from None
            raise UploadError(422,"invalid_pdf","Select a nonempty, complete PDF.") from None
        lookup = "SELECT * FROM intake_documents WHERE sha256=?"
        existing = db.execute(lookup,(digest,)).fetchone()
        if existing:
            return document(existing, True)
        payload = analyze(path,settings)
        result = understand(payload,settings,path,digest)
        status = result.pop("status")
        if payload["issue"]=="parser_timeout":
            status = "FAILED"
        uid = uuid4().hex
        target = folder/(uid+".pdf")
        linked = False
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                existing = db.execute(lookup,(digest,)).fetchone()
                if existing:
                    return document(existing,True)
                os.link(path,target)
                linked = True
                db.execute("""INSERT INTO intake_documents
                    (id,filename,storage_key,sha256,size,status,version,analysis)
                    VALUES(?,?,?,?,?,?,?,?)""",
                    (uid,filename,target.name,digest,path.stat().st_size,status,VERSION,json.dumps(result)))
                db.executemany("INSERT INTO intake_pages VALUES(?,?,?)",
                               ((uid,n,t) for n,t in enumerate(payload["pages"],1)))
        except Exception:
            if linked:
                target.unlink(missing_ok=True)
            raise
        return document(db.execute(lookup,(digest,)).fetchone())
