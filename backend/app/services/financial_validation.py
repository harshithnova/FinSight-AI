import math
import re
from decimal import Decimal

from ..ingestion.sources import SOURCES
from ..extraction.layout import METRICS, compact
from .financial_calculations import Unavailable, require

REVENUE = "revenue_from_operations"
PROFIT = "profit_for_year"


def validate(fact, company, metric, year):
    if fact.get("decision") not in ("approve", "correct") or not fact.get("reviewed_at") or not fact.get("fact_id"):
        raise Unavailable("unapproved_fact")
    if not fact.get("active"):
        raise Unavailable("inactive_report")
    if company not in SOURCES or fact["company"] != company:
        raise Unavailable("company_mismatch")
    if metric not in METRICS or fact["metric"] != metric:
        raise Unavailable("metric_mismatch")
    if fact["fiscal_year"] != year or fact["period_end"] != f"{year}-03-31":
        raise Unavailable("period_mismatch")
    for field, expected in (("unit", "crore"), ("currency", "INR"), ("scope", "consolidated")):
        if fact[field] != expected:
            raise Unavailable("incompatible_" + field)
    box = fact.get("bbox")
    if (not all(fact.get(k) for k in ("candidate_id", "report_id", "pdf_page", "source_url",
                                      "raw_label", "year_header", "raw_value", "sha256"))
            or fact["pdf_page"] < 1 or not isinstance(box, list) or len(box) != 4
            or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in box)
            or box[0] >= box[2] or box[1] >= box[3]):
        raise Unavailable("missing_evidence")
    if (fact["report_id"] < 1 or fact["source_url"] != SOURCES[company][1]
            or not re.fullmatch("[0-9a-f]{64}", fact["sha256"])
            or fact["report_year"] not in (year, year + 1)):
        raise Unavailable("invalid_report")
    if compact(fact["raw_label"]) != METRICS[metric]:
        raise Unavailable("metric_mismatch")
    if not fact["year_header"].strip().endswith(str(year)):
        raise Unavailable("period_mismatch")
    value = fact["amount_crore"]
    if not isinstance(value, str) or not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", value):
        raise Unavailable("invalid_number")
    return require(Decimal(value), revenue=metric == REVENUE)


def validate_group(inputs):
    if len({(f["report_id"], f["sha256"]) for f in inputs}) != 1:
        raise Unavailable("report_mismatch")
    if len({f["fact_id"] for f in inputs}) != len(inputs):
        raise Unavailable("duplicate_fact")
