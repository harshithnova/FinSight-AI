import argparse
import hashlib
import logging
import os
import tempfile
from pathlib import Path

import pymupdf

from ..core.config import Settings
from ..db.connection import connect
from ..db.library import counts, initialize, rebuild
from .chunking import chunks
from .sources import SOURCES, YEAR, acquire


def index_pages(db, pdf, report_id, settings):
    for number, page in enumerate(pdf, 1):
        raw = page.get_text("text")
        page_id = db.execute("INSERT INTO pages(report_id,pdf_page,raw_text) VALUES(?,?,?)",
                             (report_id, number, raw)).lastrowid
        # Block boundaries supply paragraph breaks absent from plain PDF text.
        searchable = "\n\n".join(b[4] for b in page.get_text("blocks") if b[6] == 0)
        pieces = chunks(searchable, settings.chunk_size, settings.chunk_overlap)
        db.executemany("INSERT INTO chunks(page_id,ordinal,body) VALUES(?,?,?)",
                       ((page_id, i, piece) for i, piece in enumerate(pieces)))


def summary(db, report_id, status):
    pages, total, sparse = db.execute("""
        SELECT count(DISTINCT p.id),count(c.id),
               count(DISTINCT CASE WHEN length(trim(raw_text))<40 THEN p.id END)
        FROM pages p LEFT JOIN chunks c ON c.page_id=p.id WHERE p.report_id=?
    """, (report_id,)).fetchone()
    return dict(id=report_id, status=status, pages=pages, chunks=total, sparse_pages=sparse)


def ingest(db, settings, code, local=None):
    name, url = SOURCES[code]
    folder = settings.storage
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as work:
        temp = Path(work) / "input.pdf"
        digest = acquire(code, temp, settings.max_pdf_bytes, local)
        key = f"{code}_FY{YEAR}_{digest}.pdf"
        destination = folder / key
        with db:
            db.execute("BEGIN IMMEDIATE")
            if destination.is_symlink():
                raise ValueError("unsafe destination")
            if destination.exists():
                with destination.open("rb") as src:
                    if hashlib.file_digest(src, "sha256").hexdigest() != digest:
                        raise ValueError("storage mismatch")
            existing = db.execute("SELECT id,local_key FROM reports WHERE sha256=?", (digest,)).fetchone()
            if existing:
                if existing[1] != key:
                    raise ValueError("source mismatch")
                if not destination.exists():
                    os.replace(temp, destination)
                return summary(db, existing[0], "duplicate")
            db.execute("INSERT INTO companies(code,name) VALUES(?,?) ON CONFLICT(code) DO NOTHING",
                       (code, name))
            company = db.execute("SELECT id FROM companies WHERE code=?", (code,)).fetchone()[0]
            first = not db.execute("SELECT 1 FROM reports WHERE company_id=? AND report_year=?",
                                   (company, YEAR)).fetchone()
            report = db.execute("""INSERT INTO reports
                (company_id,report_year,source_url,local_key,sha256,active) VALUES(?,?,?,?,?,?)""",
                                (company, YEAR, url, key, digest, first)).lastrowid
            with pymupdf.open(temp) as pdf:
                index_pages(db, pdf, report, settings)
            result = summary(db, report, "active" if first else "pending review")
            if not destination.exists():
                os.replace(temp, destination)
            return result


def activate(db, digest):
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT company_id,report_year FROM reports WHERE sha256=?", (digest,)).fetchone()
        if not row:
            raise ValueError("unknown hash")
        db.execute("UPDATE reports SET active=0 WHERE company_id=? AND report_year=?", row)
        db.execute("UPDATE reports SET active=1 WHERE sha256=?", (digest,))


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--company", choices=SOURCES)
    mode.add_argument("--rebuild", action="store_true")
    mode.add_argument("--activate-reviewed", metavar="SHA256")
    parser.add_argument("--local", type=Path)
    args = parser.parse_args()
    if args.local and not args.company:
        parser.error("--local requires --company")
    settings = Settings()
    failed = False
    with connect(settings.database_path) as db:
        initialize(db)
        if args.rebuild:
            rebuild(db)
        elif args.activate_reviewed:
            activate(db, args.activate_reviewed)
        else:
            for code in [args.company] if args.company else SOURCES:
                try:
                    result = ingest(db, settings, code, args.local)
                    if result["sparse_pages"]:
                        logging.warning("%s has %d sparse pages", code, result["sparse_pages"])
                    print(code, result, db.execute("SELECT sha256 FROM reports WHERE id=?",
                                                   (result["id"],)).fetchone()[0], flush=True)
                except Exception as exc:
                    failed = True
                    reason = str(exc) if str(exc).startswith("HTTP ") else type(exc).__name__
                    logging.error("%s import failed (%s). Check source or use --local.", code, reason)
        print(counts(db))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
