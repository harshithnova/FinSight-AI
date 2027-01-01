"""Local-only extraction and explicit single-candidate review."""
import argparse
from decimal import InvalidOperation
import json
import logging
import sqlite3

from ..core.config import Settings
from ..db.connection import connect
from ..ingestion.sources import SOURCES
from .layout import amount
from .pipeline import migrate, run, verify, VERSION


def review(db, settings, candidate_id, decision, value=None, reason=None):
    db.row_factory = sqlite3.Row
    with db:
        db.execute("BEGIN IMMEDIATE")
        report = db.execute("""SELECT r.*,co.code company FROM candidates c
            JOIN reports r ON c.report_id=r.id JOIN companies co ON co.id=r.company_id
            WHERE c.id=? AND r.active""", (candidate_id,)).fetchone()
        if not report:
            raise ValueError("missing_active_candidate")
        verify(settings, report)
        if decision == "correct":
            if not reason or not reason.strip() or not value or amount(value) is None:
                raise ValueError("correction_and_reason_required")
            value = str(amount(value))
        elif value is not None:
            raise ValueError("unexpected_correction")
        db.execute("INSERT INTO reviews(candidate_id,decision,correction,reason) VALUES(?,?,?,?)",
                   (candidate_id, decision, value, reason))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["extract", "list", "approve", "correct", "reject"])
    parser.add_argument("--company", choices=SOURCES)
    parser.add_argument("--id", type=int)
    parser.add_argument("--reason")
    parser.add_argument("--value")
    args = parser.parse_args()
    settings = Settings()
    with connect(settings.database_path) as db:
        migrate(db)
        db.row_factory = sqlite3.Row
        if args.action == "extract":
            for code in [args.company] if args.company else SOURCES:
                print(code, run(db, settings, code))
        elif args.action != "list":
            if not args.id or args.company:
                parser.error("Review requires --id only as selector")
            review(db, settings, args.id, args.action, args.value, args.reason)
        for row in db.execute("""SELECT * FROM financial_evidence WHERE active
                AND (? IS NULL OR company=?) AND (? IS NULL OR id=?) ORDER BY id""",
                (args.company, args.company, args.id, args.id)):
            link = f"http://127.0.0.1:8000/api/v1/reports/{row['report_id']}/pdf#page={row['pdf_page']}"
            print(json.dumps(dict(row, evidence=link)))
        print("version", VERSION, "candidates / facts", tuple(db.execute(
            "SELECT count(*),count(fact_id) FROM financial_evidence WHERE active").fetchone()))


if __name__ == "__main__":
    try:
        main()
    except (InvalidOperation, ValueError, RuntimeError, OSError, sqlite3.Error) as exc:
        logging.error("Extraction or review failed (%s). Check archive, version and review state.",
                      type(exc).__name__)
        raise SystemExit(1) from None
