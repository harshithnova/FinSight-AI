"""Offline evaluation only. Production never imports this package."""
import argparse
import csv
from decimal import Decimal, InvalidOperation
from itertools import product
from pathlib import Path
import sqlite3

from backend.app.core.config import Settings
from backend.app.db.connection import connect

KEY = ("company", "metric", "period_end")
EVIDENCE = (*KEY, "currency", "unit", "scope", "sha256", "source_url", "pdf_page", "printed_page")
EXPECTED = set(product(("INFY", "TCS"), ("revenue_from_operations", "profit_for_year"),
                       ("2024-03-31", "2025-03-31")))


def key(row):
    return tuple(row[k] for k in KEY)


def check(reference, predictions, reviewed=False):
    if not predictions:
        return False, "missing"
    if len(predictions) != 1:
        return False, "ambiguous"
    row = predictions[0]
    if not reviewed and row["extraction_status"] != "extracted":
        return False, "unresolved"
    for field in EVIDENCE:
        if str(reference[field]) != str(row[field]):
            return False, field
    try:
        value = Decimal(row["amount_crore" if reviewed else "parsed_value"])
        if value != Decimal(reference["expected"]):
            return False, "value"
    except (TypeError, InvalidOperation):
        return False, "invalid_value"
    return True, "ok"


def evaluate(refs, rows, version):
    if len(refs) != 8 or {key(r) for r in refs} != EXPECTED:
        raise ValueError("Expected eight distinct benchmark cells")
    approved = all(r["verification"] == "human_approved" for r in refs)
    results = []
    for ref in refs:
        group = [r for r in rows if key(r) == key(ref)]
        auto = [r for r in group if r["extraction_version"] == version]
        facts = [r for r in group if r["fact_id"] is not None]
        raw, why = check(ref, auto) if approved else (None, "reference_pending")
        reviewed, note = check(ref, facts, True) if approved and facts else (None, "pending")
        results.append(dict(**{k: ref[k] for k in KEY}, expected=ref["expected"],
                            predicted=[r["parsed_value"] for r in auto],
                            status=[r["extraction_status"] for r in auto],
                            covered=len(auto) == 1 and auto[0]["extraction_status"] == "extracted"
                            and auto[0]["parsed_value"] is not None,
                            raw=raw, reason=why, reviewed_value=[r["amount_crore"] for r in facts],
                            reviewed=reviewed, reviewed_reason=note))
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", default="1.0")
    args = parser.parse_args()
    with Path(__file__).with_name("financial_gold.csv").open(encoding="utf-8-sig") as file:
        refs = list(csv.DictReader(file))
    with connect(Settings().database_path) as db:
        db.execute("PRAGMA query_only=ON")
        db.row_factory = sqlite3.Row
        rows = db.execute("SELECT * FROM financial_evidence WHERE active").fetchall()
    results = evaluate(refs, rows, args.version)
    for row in results:
        print(row)
    print("coverage", sum(r["covered"] for r in results), "/ 8")
    for field in ("raw", "reviewed"):
        values = [r[field] for r in results]
        print(field, "pending" if None in values else f"{sum(values)}/8")


if __name__ == "__main__":
    main()
