from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel

from ..db.facts import approved_facts
from .library import DB
from .health import Failure

router = APIRouter(tags=["Reviewed financial facts"])


class Fact(BaseModel):
    fact_id: int
    candidate_id: int
    company: str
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
def facts(db: DB, company: Annotated[str | None, Query(pattern=r"^[A-Z][A-Z0-9_-]{1,19}$")] = None,
          fiscal_year: Annotated[int | None, Query(ge=1900, le=9999)] = None) -> list[Fact]:
    """Approved active consolidated facts only. Amounts are exact decimal strings in INR crore."""
    records = approved_facts(db, [company] if company else [], [fiscal_year] if fiscal_year else [])
    return [Fact(**row) for row in records]
