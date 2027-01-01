from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel

from ..ingestion.sources import SOURCES
from ..services.comparison import compare
from .facts import Fact
from .health import Failure
from .library import DB, failure

router = APIRouter(tags=["Company comparison"])


class Citation(Fact):
    report_year: int
    decision: Literal["approve", "correct"]
    validation_reason: str


class Metric(BaseModel):
    formula_id: str
    formula: str
    status: Literal["available", "unavailable"]
    unit: Literal["crore", "percent", "percentage_points"]
    currency: str | None
    value: str | None
    display: str | None
    inputs: dict[str, int]
    missing: list[str]
    warnings: list[str]
    reason: str | None
    explanation: str | None


class Row(BaseModel):
    company: str
    name: str
    metrics: dict[str, Metric]
    gaps: dict[str, str]


class Ranking(BaseModel):
    status: Literal["ranked", "tie", "unavailable"]
    leaders: list[str]
    reason: str | None
    explanation: str


class Comparison(BaseModel):
    companies: list[str]
    fiscal_year: int
    previous_fiscal_year: int
    status: Literal["complete", "partial", "unavailable"]
    reason: str | None
    rows: list[Row]
    rankings: dict[str, Ranking]
    citations: dict[int, Citation]
    limitations: list[str]


@router.get("/compare", response_model=Comparison, responses={
    404: {"model": Failure, "description": "Unknown company"},
    422: {"model": Failure, "description": "Missing or invalid year, duplicate or malformed codes"},
    503: {"model": Failure, "description": "Storage unavailable"},
})
def comparison(db: DB, companies: Annotated[str, Query(max_length=64, examples=["TCS,INFY"])],
               fiscal_year: Annotated[int, Query(ge=1900, le=9999, examples=[2025])]):
    """Compare two companies. Metric inputs reference citations by fact ID.

    GET /api/v1/compare?companies=TCS,INFY&fiscal_year=2025
    Missing data yields HTTP 200 partial or unavailable. Display values use two decimals.
    """
    codes = [part.strip().upper() for part in companies.split(",")]
    if (len(codes) != 2 or len(set(codes)) != 2 or
            any(not c.isascii() or not c.isalpha() for c in codes)):
        return failure(422, "invalid_companies", "Enter two distinct comma-separated company codes.")
    if not set(codes) <= SOURCES.keys():
        return failure(404, "unknown_company", "Company is not in the approved registry.")
    return compare(db, codes, fiscal_year)
