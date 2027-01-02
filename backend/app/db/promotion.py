"""Atomic bridge to the original review trigger and facts table."""
from pathlib import Path
from .registry import registration, index_report
import json
import sqlite3

from ..ingestion.intake import UploadError
from ..extraction.layout import compact


def conflict(code):
    raise UploadError(409,code,"Refresh the review evidence before proceeding.")


def install(db):
    """SQLite's table rebuild procedure, only when the original narrow CHECKs exist."""
    ddl=Path(__file__).with_name("financial.sql").read_text("utf-8-sig")
    current=db.execute("SELECT sql FROM sqlite_master WHERE name='candidates'").fetchone()
    if not current:
        db.executescript(ddl)
        return
    if "total_assets" in current[0]:
        return
    if ("profit_for_year" not in current[0] or db.in_transaction or
            db.execute("SELECT 1 FROM sqlite_master WHERE name='expanded_candidates'").fetchone()):
        conflict("unexpected_schema")
    db.execute("PRAGMA foreign_keys=OFF")
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            create=ddl[ddl.index("CREATE TABLE IF NOT EXISTS candidates"):].split(";",1)[0]
            db.execute(create.replace("EXISTS candidates","EXISTS expanded_candidates"))
            extras=db.execute("""SELECT sql FROM sqlite_master WHERE tbl_name='candidates'
                AND type IN ('index','trigger') AND name NOT IN
                ('candidate_run','candidate_immutable','keep_prediction') AND sql IS NOT NULL""").fetchall()
            db.execute("INSERT INTO expanded_candidates SELECT * FROM candidates")
            db.execute("DROP VIEW financial_evidence")
            db.execute("DROP TRIGGER reviewed_fact")
            db.execute("DROP TRIGGER validate_fact")
            db.execute("DROP TABLE candidates")
            db.execute("ALTER TABLE expanded_candidates RENAME TO candidates")
            statement=""
            for line in ddl.splitlines():
                if line.strip() in ("BEGIN IMMEDIATE;","COMMIT;"):
                    continue
                statement+=line+"\n"
                if sqlite3.complete_statement(statement):
                    db.execute(statement)
                    statement=""
            for sql, in extras:
                db.execute(sql)
            if db.execute("PRAGMA foreign_key_check").fetchone():
                conflict("migration_integrity")
    finally:
        db.execute("PRAGMA foreign_keys=ON")


def identity(db,doc,meta):
    report=db.execute("""SELECT r.*,c.name,c.code FROM reports r JOIN companies c
        ON c.id=r.company_id WHERE r.sha256=?""",(doc["sha256"],)).fetchone()
    if report:
        if (not report["active"] or report["report_year"]!=meta["fiscal_year"] or
                compact(report["name"])!=compact(meta["company"] or "")):
            conflict("report_identity")
    return report


def promote(db,doc,meta,item,action):
    report=identity(db,doc,meta)
    if not report:
        if not action.source_url and not action.confirm_official:
            raise UploadError(409,"official_source_required","Confirm the uploaded report is an official publication.")
        code=action.company_code or registration(db,doc,meta["company"])
        url=str(action.source_url) if action.source_url else "/api/v1/documents/"+doc["id"]+"/pdf"
        company=db.execute("SELECT * FROM companies WHERE code=?",(code,)).fetchone()
        if not company:
            from ..ingestion.sources import SOURCES
            if code in SOURCES and compact(SOURCES[code][0])!=compact(meta["company"]):
                conflict("reserved_company_code")
        if company and compact(company["name"])!=compact(meta["company"]):
            conflict("company_code_mismatch")
        if not company:
            if any(compact(c[0])==compact(meta["company"]) for c in db.execute("SELECT name FROM companies")):
                conflict("company_exists")
            db.execute("INSERT INTO companies(code,name) VALUES(?,?)",(code,meta["company"]))
        if db.execute("""SELECT 1 FROM reports JOIN companies ON companies.id=company_id
                       WHERE code=? AND report_year=? AND active""",(code,meta["fiscal_year"])).fetchone():
            conflict("active_report_exists")
        db.execute("""INSERT INTO reports(company_id,report_year,source_url,local_key,sha256,active)
            SELECT id,?,?,?,?,1 FROM companies WHERE code=?""",
            (meta["fiscal_year"],url,"intake/"+doc["storage_key"],doc["sha256"],code))
        report=identity(db,doc,meta)
        index_report(db,doc["id"],report["id"])
    if (action.company_code and action.company_code!=report["code"]) or (
            action.source_url and str(action.source_url)!=report["source_url"]):
        conflict("report_conflict")
    rid=report["id"]
    e=item["source"]
    db.execute("""INSERT OR IGNORE INTO pages(report_id,pdf_page,printed_page,raw_text)
        SELECT ?,pdf_page,?,raw_text FROM intake_pages WHERE document_id=? AND pdf_page=?""",
        (rid,e["printed_page"],doc["id"],e["pdf_page"]))
    page=db.execute("SELECT id FROM pages WHERE report_id=? AND pdf_page=?",(rid,e["pdf_page"])).fetchone()
    if not page:
        conflict("page_missing")
    version="verified-"+item["snapshot"]
    db.execute("INSERT OR IGNORE INTO extraction_runs(report_id,version,diagnostics) VALUES(?,?,?)",
               (rid,version,json.dumps({"document_id":doc["id"]})))
    run=db.execute("SELECT id FROM extraction_runs WHERE report_id=? AND version=?",(rid,version)).fetchone()[0]
    cid=db.execute("""INSERT INTO candidates(run_id,report_id,page_id,metric,period_end,raw_label,
        raw_value,year_header,bbox,header_bbox,unit_header,parsed_value,extraction_status,validation_reason)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,'extracted',?)""",
        (run,rid,page[0],item["metric"],item["period_end"],e["raw_label"],e["raw_value"],
         e["year_header"],json.dumps(e["bbox"]),json.dumps(e["header_bbox"]),e["unit"],
         e["amount_crore"],"glyph_recovered" if e["glyph_recovered"] else "verified")).lastrowid
    # Existing reviewed_fact trigger inserts and validates the production fact.
    db.execute("INSERT INTO reviews(candidate_id,decision,reason) VALUES(?,'approve',?)",
               (cid,item.get("correction_reason")))
    return db.execute("SELECT id FROM facts WHERE candidate_id=?",(cid,)).fetchone()[0]
