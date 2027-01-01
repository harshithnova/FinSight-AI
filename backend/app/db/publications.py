"""Immutable HTML and metadata, with content-checked PDF storage."""
import hashlib
import json
import os
from tempfile import NamedTemporaryFile
from uuid import UUID

from .research import initialize as initialize_runs
from ..services.publication import PublicationError


def initialize(db):
    if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='research_reports'").fetchone():
        initialize_runs(db)
        db.executescript("""
        CREATE TABLE IF NOT EXISTS research_reports(
            id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(id),
            kind TEXT NOT NULL CHECK(kind IN ('executive','detailed')),
            version TEXT NOT NULL, created TEXT NOT NULL,
            metadata TEXT NOT NULL CHECK(json_valid(metadata)), html TEXT NOT NULL,
            UNIQUE(run_id,kind,version));
        CREATE INDEX IF NOT EXISTS publication_date ON research_reports(created DESC);
        CREATE TRIGGER IF NOT EXISTS fixed_publication BEFORE UPDATE ON research_reports
        BEGIN SELECT RAISE(ABORT,'immutable publication'); END;
        """)


def lookup(db, run, kind, version):
    return db.execute("SELECT metadata,html FROM research_reports WHERE run_id=? AND kind=? AND version=?",
                      (run, kind, version)).fetchone()


def content(folder, meta):
    path = folder / (UUID(meta["id"]).hex + ".pdf")
    if path.is_symlink() or not path.is_file():
        raise PublicationError("PDF is missing from the archive.", 410)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != meta["sha256"]:
        raise PublicationError("Archived PDF failed integrity verification.")
    return data


def save(db, folder, meta, html, pdf):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (meta["id"] + ".pdf")
    args = (meta["run_id"], meta["report_type"], meta["version"])
    linked = False
    with NamedTemporaryFile(dir=folder, delete=False) as tmp:
        name = tmp.name
    try:
        with open(name, "wb") as out:
            out.write(pdf)
        with db:
            db.execute("BEGIN IMMEDIATE")
            previous = lookup(db, *args)
            if previous:
                other = json.loads(previous[0])
                content(folder, other)
                return other
            os.link(name, path)
            linked = True
            db.execute("INSERT INTO research_reports VALUES(?,?,?,?,?,?,?)",
                       (meta["id"], *args, meta["created_at"], json.dumps(meta), html))
        return meta
    except Exception:
        if linked:
            path.unlink(missing_ok=True)
        raise
    finally:
        os.unlink(name)
