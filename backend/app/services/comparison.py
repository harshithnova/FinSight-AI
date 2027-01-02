"""On-demand comparisons from one approved-fact snapshot."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from functools import partial
import logging
from typing import Callable

from ..db.facts import approved_facts
from ..db.registry import registered
from ..extraction.tables import KINDS
from .financial_calculations import Unavailable, change, display, growth, margin, margin_change, require
from .financial_validation import PROFIT, REVENUE, validate, validate_group

log = logging.getLogger("uvicorn.error")
REASONS = {
    "missing_current_value": "The requested year lacks a required approved fact.",
    "missing_previous_value": "The preceding year lacks a required approved fact.",
    "zero_denominator": "Division by zero is undefined.",
    "negative_profit_baseline": "Percentage growth from a loss is not meaningful. See absolute change.",
    "negative_revenue": "Negative revenue is outside the supported calculation policy.",
    "invalid_number": "An amount is not a finite decimal string.",
    "missing_evidence": "Source evidence is incomplete.",
    "invalid_report": "Report identity or reporting year is inconsistent.",
    "report_mismatch": "The calculation requires a common report version.",
    "inactive_report": "The report version is inactive.",
    "unapproved_fact": "Human approval is missing.",
    "duplicate_fact": "More than one input competes for a financial slot.",
    "company_mismatch": "Company identity does not match.",
    "metric_mismatch": "Source label or metric does not match.",
    "period_mismatch": "The March year-end or year header does not match.",
    "incompatible_scope": "Consolidated scope is required.",
    "incompatible_currency": "INR is required.",
    "incompatible_unit": "Amounts must be in crore.",
}
SLOTS = {"revenue": (REVENUE, 0), "previous_revenue": (REVENUE, -1),
         "profit": (PROFIT, 0), "previous_profit": (PROFIT, -1)}


@dataclass(frozen=True)
class Formula:
    inputs: tuple[str, ...]
    unit: str
    expression: str
    compute: Callable[..., Decimal]


EXTRA=set(KINDS)-{REVENUE,PROFIT}
SLOTS.update({name:(name,0) for name in sorted(EXTRA)})
FORMULAS = {
    key: Formula((key,), "crore", metric, require) for key, (metric, _) in SLOTS.items()
}
for name in ("revenue", "profit"):
    pair = (name, "previous_" + name)
    FORMULAS[name + "_change"] = Formula(pair, "crore", "current - previous",
                                         partial(change, revenue=name == "revenue"))
    FORMULAS[name + "_growth"] = Formula(pair, "percent", "(current - previous) / previous * 100",
                                         partial(growth, revenue=name == "revenue"))
FORMULAS.update(
    net_margin=Formula(("profit", "revenue"), "percent", "profit / revenue * 100", margin),
    previous_net_margin=Formula(("previous_profit", "previous_revenue"), "percent",
                                "previous profit / previous revenue * 100", margin),
    margin_change=Formula(("profit", "revenue", "previous_profit", "previous_revenue"),
                          "percentage_points", "current net margin - previous net margin", margin_change),
)


def ranking(values, metric):
    if len(values) < 2:
        return dict(status="unavailable", leaders=[], reason="insufficient_comparable_companies",
                    explanation="At least two comparable values are required.")
    highest = max(values.values())
    leaders = sorted(code for code, value in values.items() if value == highest)
    explanation = "Highest unrounded value."
    if metric == "margin_change" and highest < 0:
        explanation = "All margins declined. The higher change is a smaller decline."
    if len(leaders) > 1:
        explanation = "Equal highest values. " + explanation
    return dict(status="tie" if len(leaders) > 1 else "ranked", leaders=leaders,
                reason=None, explanation=explanation)


def calculate_row(code, year, records, citations, names=None, extended=False):
    slots, gaps = {}, {}
    for slot, (metric, offset) in SLOTS.items():
        if slot in EXTRA and not extended:
            continue
        matches = [r for r in records if r["company"] == code and r["metric"] == metric
                   and r["fiscal_year"] == year + offset]
        if not matches:
            gaps[slot] = "missing_previous_value" if offset else "missing_current_value"
            continue
        if len(matches) != 1:
            gaps[slot] = "duplicate_fact"
            continue
        fact = matches[0]
        try:
            value = validate(fact, code, metric, year + offset)
        except Unavailable as exc:
            gaps[slot] = str(exc)
            continue
        slots[slot] = (fact, value)
        citations[fact["fact_id"]] = fact

    metrics = {}
    for name, formula in FORMULAS.items():
        if name in EXTRA and not extended:
            continue
        inputs = [slots[s] for s in formula.inputs if s in slots]
        missing = [s for s in formula.inputs if s in gaps]
        reason = gaps[missing[0]] if missing else None
        value = None
        if not missing:
            try:
                validate_group([f for f, _ in inputs])
                value = formula.compute(*(v for _, v in inputs))
            except Unavailable as exc:
                reason = str(exc)
        warnings = sorted({f["validation_reason"] for f, _ in inputs if f["validation_reason"] != "ok"})
        metrics[name] = dict(
            formula_id=name, formula=formula.expression, unit=formula.unit,
            currency="INR" if formula.unit == "crore" else None,
            status="available" if value is not None else "unavailable",
            value=format(value, "f") if value is not None else None,
            display=display(value) if value is not None else None,
            inputs={s: slots[s][0]["fact_id"] for s in formula.inputs if s in slots},
            missing=missing, reason=reason, explanation=REASONS.get(reason), warnings=warnings)
    return dict(company=code, name=(names or {}).get(code,code), metrics=metrics, gaps=gaps)


def compare(db, companies, year, *, extended=False):
    codes = sorted(companies)
    names=registered(db)
    if not codes or len(set(codes)) != len(codes) or not set(codes) <= names.keys():
        raise ValueError("invalid_companies")
    records = approved_facts(db, codes, (year, year-1))
    citations = {}
    # Identical recurring ratios must have the same precision, even when
    # stored decimal scales differ. Reserve room for products of four inputs.
    width = max((len(f["amount_crore"]) for f in records if isinstance(f["amount_crore"], str)),
                default=0)
    with localcontext() as ctx:
        ctx.prec = max(60, 10 * width + 12)
        ctx.rounding = ROUND_HALF_EVEN
        extended=extended or any(r["metric"] in EXTRA for r in records)
        rows = [calculate_row(code, year, records, citations,names,extended) for code in codes]
    rankings = {}
    for name in FORMULAS:
        if name in rows[0]["metrics"] and not name.startswith("previous_"):
            values = {row["company"]: Decimal(row["metrics"][name]["value"]) for row in rows
                      if row["metrics"][name]["value"] is not None}
            rankings[name] = ranking(values, name)
    complete = all(m["value"] is not None for row in rows for m in row["metrics"].values())
    status = "complete" if complete else "partial" if citations else "unavailable"
    log.info("Comparison year=%d status=%s approved_inputs=%d", year, status, len(citations))
    return dict(companies=codes, fiscal_year=year, previous_fiscal_year=year-1, status=status,
                reason="unsupported_period" if not records else None, rows=rows,
                citations=citations, rankings=rankings,
                limitations=["Historical consolidated March year-ends only.",
                             "Each ranking compares one metric. No overall score."])
