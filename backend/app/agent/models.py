"""A function name is the intent discriminator. No model-authored answer field."""
import re
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator

from ..api.comparison import Citation, Ranking, Row
from ..api.library import Code, Hit
from ..ingestion.sources import SOURCES

ALIASES = {name.lower(): code for code, (name, _) in SOURCES.items()}
ALIASES.update(infy="INFY", infosys="INFY", tcs="TCS", **{"tata consultancy services": "TCS"})


def normalize(value):
    if isinstance(value, str):
        return ALIASES.get(" ".join(value.lower().split()), value)
    return value


Company = Annotated[Code, BeforeValidator(normalize)]
Year = Annotated[int, Field(ge=1900, le=9999)]
Derived = Literal["revenue_change", "profit_change", "revenue_growth", "profit_growth",
                  "net_margin", "margin_change"]
Statement = Literal["revenue","profit","profit_before_tax","total_expenses","total_assets",
                    "total_liabilities","total_equity","operating_cash_flow","investing_cash_flow","financing_cash_flow"]
MetricName = Statement | Literal[ "revenue_change", "profit_change",
                     "revenue_growth", "profit_growth", "net_margin", "margin_change"]


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Lookup(Args):
    company: Company
    year: Year
    metric: Statement


class Calculate(Args):
    company: Company
    year: Year
    metric: Derived


class Compare(Args):
    companies: list[Company] = Field(min_length=2, max_length=256)
    year: Year
    metric: MetricName | Literal["all"] = "all"

    @field_validator("companies")
    @classmethod
    def distinct(cls, codes):
        if len(set(codes)) != len(codes):
            raise ValueError("duplicate_company")
        return codes


class Search(Args):
    company: Company
    year: Year
    query: str = Field(min_length=1, max_length=160)
    limit: int = Field(default=2, ge=1, le=3)

    @field_validator("query")
    @classmethod
    def literal(cls, q):
        if not 1 <= len(re.findall(r"\w+", q)) <= 20 or re.search(r"[:/\\]", q):
            raise ValueError("invalid_query")
        return q


class Clarify(Args):
    missing: Literal["company", "year", "metric", "single_operation"]


class Unsupported(Args):
    pass


# Source requests look up a reviewed cell first. No caller-supplied citation IDs.
TOOLS = {
    "read_facts": (Lookup, "financial_fact_lookup", "Read an approved consolidated statement amount in INR crore."),
    "calculate_metrics": (Calculate, "financial_calculation", "Calculate one change, growth rate or margin."),
    "compare_companies": (Compare, "company_comparison", "Compare selected companies and rank a metric."),
    "search_reports": (Search, "document_search", "Find passages by short literal keywords and report year."),
    "verify_citations": (Lookup, "source_verification", "Locate and verify the source of an approved fact."),
    "clarify": (Clarify, "clarification_required", "Identify a missing or ambiguous input."),
    "unsupported": (Unsupported, "unsupported_request", "Decline an unsupported operation."),
}


class Usage(BaseModel):
    request_id: str
    model: str
    prompt_version: str
    requests: int = 0
    retries: int = 0
    provider_ms: int = 0
    tool_ms: int = 0
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    thought_tokens: int | None = None
    cached_tokens: int | None = None
    cost: None = None
    tools: list[str] = Field(default_factory=list)


class Answer(BaseModel):
    intent: Literal["financial_fact_lookup", "financial_calculation", "company_comparison",
                    "document_search", "source_verification", "clarification_required", "unsupported_request"]
    status: Literal["complete", "partial", "unavailable", "clarification_required", "unsupported_request"]
    year: int | None = None
    missing: list[str] = Field(default_factory=list)
    rows: list[Row] = Field(default_factory=list)
    rankings: dict[str, Ranking] = Field(default_factory=dict)
    citations: dict[int, Citation] = Field(default_factory=dict)
    passages: list[Hit] = Field(default_factory=list)
    verified: bool = False
