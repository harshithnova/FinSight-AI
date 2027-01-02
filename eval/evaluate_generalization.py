"""Read-only nine-report score. All references in INR crore, independent of extraction."""
import csv
from decimal import Decimal
import json
from pathlib import Path
import sqlite3

from backend.app.core.config import ROOT, Settings
from .evaluate_staged import METRICS


def matches(cell, reference, metric, year, unit):
    return (cell["scope"]=="consolidated" and cell["metric"]==metric and cell["fiscal_year"]==year
            and cell["currency"]=="INR" and cell["unit"]==unit
            and (Decimal(cell["amount_crore"]),cell["pdf_page"],cell["printed_page"])==reference)


def main():
    gold={}
    for name in ("staged_cells.csv","additional_cells.csv"):
        with Path(__file__).with_name(name).open(encoding="utf-8-sig") as file:
            for row in csv.DictReader(file):
                table=gold.setdefault((row["code"],row["sha256"]),{})
                for year in (2024,2025):
                    table[row["metric"],year]=(Decimal(row[f"fy{year}"]),int(row["pdf"]),row["printed"])
    assert len(gold)==9 and sum(map(len,gold.values()))==166
    db=sqlite3.connect((ROOT/Settings().database_path).as_uri()+"?mode=ro",uri=True)
    for (code,digest),table in gold.items():
        unit="million" if code in ("MSIL","WIPRO") else "crore"
        result,=db.execute("""SELECT e.result FROM intake_extractions e JOIN intake_documents d
            ON d.id=e.document_id WHERE d.sha256=? AND e.version=?""",(digest,"8.5D.1")).fetchone()
        run=json.loads(result)
        assert run["sha256"]==digest
        direct=derived=wrong=missing=0
        slots={(m,y) for m in METRICS for y in (2024,2025)}
        for c in run["candidates"]:
            m,y=c["metric"],c["fiscal_year"]
            slots.remove((m,y))
            if c["status"]!="pending_review":
                missing+=1
                continue
            e,=[v for v in c["evidence"] if v["id"]==c["selected"]]
            if e["method"]=="derived":
                a,b="total_assets","total_equity"
                valid=(m=="total_liabilities" and (m,y) not in table
                       and e["formula"]=="total_assets - total_equity" and len(e["inputs"])==2
                       and all(matches(v,table[k,y],k,y,unit) for k,v in zip((a,b),e["inputs"]))
                       and Decimal(c["amount_crore"])==table[a,y][0]-table[b,y][0])
                derived+=valid
            else:
                valid=matches(e,table.get((m,y)),m,y,unit) and e["amount_crore"]==c["amount_crore"]
                direct+=valid
            if not valid:
                wrong+=1
                print("Mismatch",code,m,y)
        assert not slots
        print(code,direct,derived,wrong,missing,run["usage"]["requests"])
    db.close()


if __name__=="__main__":
    main()
