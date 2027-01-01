import json
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel

from .library import DB, Code
from .health import Failure

router = APIRouter(tags=["Reviewed financial facts"])


class Fact(BaseModel):
    fact_id: int
    candidate_id: int
    company: Code
    metric: str
    fiscal_year: int
    period_end: str
    amount_crore: str
    currency: str
    unit: str
    scope: str
    report_id: int
    sha256: str
    source_url: str
    pdf_page: int
    printed_page: str | None
    raw_label: str
    raw_value: str
    year_header: str
    bbox: list[float]
    reviewed_at: str
    correction_note: str | None


@router.get("/facts", responses={422: {"model": Failure}, 503: {"model": Failure}})
def facts(db: DB, company: Code | None = None,
          fiscal_year: Annotated[int | None, Query(ge=1900, le=9999)] = None) -> list[Fact]:
    """Approved active consolidated facts only. Amounts are exact decimal strings in INR crore."""
    if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='financial_evidence'").fetchone():
        return []
    period = f"{fiscal_year}-03-31" if fiscal_year else None
    rows = db.execute("""SELECT *,id AS candidate_id FROM financial_evidence WHERE active AND fact_id IS NOT NULL
        AND (? IS NULL OR company=?) AND (? IS NULL OR period_end=?)
        ORDER BY company,period_end,metric""", (company, company, period, period))
    return [Fact(**dict(row, fiscal_year=int(row["period_end"][:4]), bbox=json.loads(row["bbox"])))
            for row in rows]
