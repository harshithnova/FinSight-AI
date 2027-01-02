"""Read-only scoring of the six FY2025 development fixtures. No extraction imports."""
import csv
from decimal import Decimal
import json
from pathlib import Path
import sqlite3

from backend.app.core.config import ROOT, Settings

METRICS = ("total_assets", "total_liabilities", "total_equity", "revenue_from_operations",
           "total_expenses", "profit_before_tax", "profit_for_year", "operating_cash_flow",
           "investing_cash_flow", "financing_cash_flow")


def score(result, expected):
    actual = {(x["metric"], x["fiscal_year"]): x for x in result["candidates"]}
    slots = {(m, y) for m in METRICS for y in (2024, 2025)}
    if set(actual) != slots or len(result["candidates"]) != len(slots):
        raise ValueError("Unexpected candidate grid")
    correct = incorrect = missing = 0
    for key, c in actual.items():
        if c["status"] != "pending_review":
            missing += 1
            continue
        e, = [s for s in c["evidence"] if s["id"] == c["selected"]]
        reference = expected.get(key)
        if (reference and (e["metric"], e["fiscal_year"]) == key
                and e["scope"] == "consolidated" and e["currency"] == "INR" and e["unit"] == "crore"
                and (Decimal(c["amount_crore"]), e["pdf_page"], e["printed_page"]) == reference
                and c["amount_crore"] == e["amount_crore"]):
            correct += 1
        else:
            incorrect += 1
    return correct, incorrect, missing


def main():
    gold = {}
    with Path(__file__).with_name("staged_cells.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            table = gold.setdefault((r["code"], r["sha256"]), {})
            for y in (2024, 2025):
                table[r["metric"], y] = Decimal(r[f"fy{y}"]), int(r["pdf"]), r["printed"]
    if len(gold) != 6 or sum(map(len, gold.values())) != 108:
        raise ValueError("Incomplete reference")
    path = ROOT / Settings().database_path
    db = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)
    try:
        print("company correct incorrect missing")
        for (code, digest), table in sorted(gold.items()):
            row = db.execute("""SELECT e.result FROM intake_extractions e JOIN intake_documents d
                ON d.id=e.document_id WHERE d.sha256=? AND e.version=?
                ORDER BY e.rowid DESC LIMIT 1""", (digest, "8.5B.1")).fetchone()
            if not row:
                raise ValueError(f"Missing run for {code}")
            result = json.loads(row[0])
            if result["sha256"] != digest:
                raise ValueError("Mismatched archive")
            print(code, *score(result, table))
    finally:
        db.close()


if __name__ == "__main__":
    main()
