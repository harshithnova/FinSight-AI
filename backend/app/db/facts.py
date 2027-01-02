"""Shared read path for /facts and comparison. Never select candidate amounts."""
import json
import sqlite3


def approved_facts(db, companies=(), years=()):
    if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='financial_evidence'").fetchone():
        return []
    sql = """SELECT fact_id,id AS candidate_id,company,metric,period_end,amount_crore,
             currency,unit,scope,report_id,report_year,sha256,source_url,pdf_page,
             printed_page,raw_label,raw_value,year_header,bbox,reviewed_at,correction_note,
             validation_reason,active,decision
             FROM financial_evidence WHERE active=1 AND fact_id IS NOT NULL
             AND decision IN ('approve','correct')"""
    args = []
    for column, values in (("company", companies), ("period_end", [f"{y}-03-31" for y in years])):
        if values:
            sql += " AND " + column + " IN (" + ",".join("?" for _ in values) + ")"
            args.extend(values)
    cursor = db.cursor()
    cursor.row_factory = sqlite3.Row
    result = []
    linked = db.execute("SELECT 1 FROM sqlite_master WHERE name='intake_reviews'").fetchone()
    for row in cursor.execute(sql + " ORDER BY company,period_end,metric,fact_id", args):
        try:
            box = json.loads(row["bbox"])
        except (TypeError, ValueError):
            box = []
        fact=dict(row, fiscal_year=int(row["period_end"][:4]), bbox=box)
        if linked:
            audit=db.execute("SELECT payload FROM intake_reviews WHERE fact_id=?",(row["fact_id"],)).fetchone()
            if audit:
                source=json.loads(audit[0])["source"]
                fact["printed_page"]=source["printed_page"]
                fact["review_source"]=source
        result.append(fact)
    return result
