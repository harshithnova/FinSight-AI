import hashlib
import json
from collections import Counter
from pathlib import Path
import sqlite3

import pymupdf

from ..db.search import search
from ..ingestion.sources import SOURCES, YEAR
from .layout import TITLE, METRICS, compact, extract, read_rows

VERSION = "1.0"


def migrate(db):
    path = Path(__file__).parents[1] / "db/financial.sql"
    db.executescript(path.read_text(encoding="utf-8-sig"))


def discover(db, report, pdf):
    hits = search(db, '"consolidated statement of profit and loss"', report["company"], YEAR, 10)
    priority = {h["pdf_page"] for h in hits if h["report_id"] == report["id"]}
    pages = db.execute("SELECT id,pdf_page,raw_text FROM pages WHERE report_id=? ORDER BY pdf_page",
                       (report["id"],)).fetchall()
    if len(pages) != len(pdf):
        raise ValueError("page_count_mismatch")
    results, diagnostics = [], {}
    for page_id, n, text in sorted(pages, key=lambda p: p[1] not in priority):
        if n not in priority and TITLE not in compact(text):
            continue
        cells, reason = extract(read_rows(pdf[n-1]), YEAR)
        diagnostics[n] = reason
        for cell in cells:
            results.append(dict(page_id=page_id, **cell))
    multiple = list(diagnostics.values()).count("statement") > 1
    counts = Counter((c["metric"], c["period_end"]) for c in results)
    for cell in results:
        reasons = [cell["validation_reason"]]
        if multiple:
            reasons.append("ambiguous_page")
        if counts[cell["metric"], cell["period_end"]] > 1:
            reasons.append("ambiguous_cell")
        cell["extraction_status"] = "extracted" if len(reasons) == 1 and cell["parsed_value"] is not None else "needs_review"
        cell["validation_reason"] = ",".join(reasons)
    missing = [f"{m}:{y}" for m in METRICS for y in (YEAR-1, YEAR)
               if not counts[m, f"{y}-03-31"]]
    return results, dict(pages=diagnostics, missing=missing, ambiguous_page=multiple)


def verify(settings, report):
    code = report["company"]
    key = f"{code}_FY{YEAR}_{report['sha256']}.pdf"
    path = settings.storage / key
    if (code not in SOURCES or report["source_url"] != SOURCES[code][1] or
            report["report_year"] != YEAR or report["local_key"] != key or
            path.resolve().parent != settings.storage or path.is_symlink()):
        raise ValueError("invalid_report")
    with path.open("rb") as src:
        if hashlib.file_digest(src, "sha256").hexdigest() != report["sha256"]:
            raise ValueError("hash_mismatch")
    return path


def run(db, settings, code):
    db.row_factory = sqlite3.Row
    report = db.execute("""SELECT r.*,code company FROM reports r JOIN companies co
                           ON co.id=r.company_id WHERE active AND code=? AND report_year=?""",
                        (code, YEAR)).fetchone()
    if not report:
        raise ValueError("missing_active_report")
    with pymupdf.open(verify(settings, report)) as pdf:
        cells, diagnostics = discover(db, report, pdf)
    rid = report["id"]
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM reports WHERE id=? AND active", (rid,)).fetchone():
            raise ValueError("version_changed")
        previous = db.execute("SELECT id FROM extraction_runs WHERE report_id=? AND version=?",
                              (rid, VERSION)).fetchone()
        rows = [dict(c, bbox=json.dumps(c["bbox"]), header_bbox=json.dumps(c["header_bbox"])) for c in cells]
        if previous:
            stored = db.execute("SELECT * FROM candidates WHERE run_id=? ORDER BY id", (previous[0],)).fetchall()
            if len(rows) != len(stored) or any(any(s[k] != v for k, v in row.items())
                                               for s, row in zip(stored, rows)):
                raise ValueError("prediction_drift_increment_version")
            return "unchanged", diagnostics
        run_id = db.execute("INSERT INTO extraction_runs(report_id,version,diagnostics) VALUES(?,?,?)",
                            (rid, VERSION, json.dumps(diagnostics))).lastrowid
        for row in rows:
            db.execute("""INSERT INTO candidates(run_id,report_id,page_id,metric,period_end,raw_label,
                        raw_value,year_header,bbox,header_bbox,unit_header,parsed_value,
                        extraction_status,validation_reason)
                        VALUES(:run,:report,:page_id,:metric,:period_end,:raw_label,:raw_value,
                        :year_header,:bbox,:header_bbox,:unit_header,:parsed_value,
                        :extraction_status,:validation_reason)""", dict(row, run=run_id, report=rid))
    return "stored", diagnostics
