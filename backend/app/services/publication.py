"""Project verified historical results onto print rows, without running tools."""
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
from collections import defaultdict

from ..db.registry import registered
from .insights import LABELS
from .comparison import FORMULAS, SLOTS, ranking
from .financial_calculations import display

COLORS = {"INFY": "#0d9185", "TCS": "#3568d4"}


class PublicationError(Exception):
    def __init__(self, message, code=409):
        self.message, self.code = message, code


def require(condition):
    if not condition:
        raise PublicationError("Incomplete or inconsistent saved evidence.")


def amount(value, unit):
    if unit != "crore":
        return value + ("%" if unit == "percent" else " pp")
    whole, _, fraction = value.partition(".")
    digits = whole.lstrip("-")
    groups = [digits[-3:]]
    digits = digits[:-3]
    while digits:
        groups.insert(0, digits[-2:])
        digits = digits[:-2]
    suffix = "." + fraction if fraction.strip("0") else ""
    return ("-" if whole.startswith("-") else "") + "₹" + ",".join(groups) + suffix + " Cr"


def verify_amount(spec, inputs, saved):
    # Comparison requests can raise precision above the default for recurring ratios.
    with localcontext() as ctx:
        ctx.prec = max(60, len(saved.as_tuple().digits))
        ctx.rounding = ROUND_HALF_EVEN
        require(spec.compute(*inputs) == saved)


def chart(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["label"]].append(row)
    if not groups:
        return []
    group = max(groups.values(), key=len)
    peak = max(abs(Decimal(r["value"])) for r in group) or Decimal(1)
    signed = any(Decimal(r["value"]) < 0 for r in group)
    zero = 150 if signed else 0
    bars = []
    for r in group:
        width = Decimal(r["value"]) / peak * (300 - zero)
        bars.append(dict(row=r, zero=zero, x=zero + min(width, 0), width=abs(width),
                         color=COLORS.get(r["company"], "#6957ac")))
    return bars


def build(db, result):
    scope = result.scope
    require(scope and scope.companies)
    rows, excerpts, sources = [], [], {}
    gaps = list(result.missing)
    tasks = {p.id: p for p in result.plan}

    def source(claim, ref, fact):
        field = "fact_id" if fact else "chunk_id"
        key = getattr(ref, field)
        record = db.execute(f"""SELECT r.sha256 FROM citations c
            JOIN pages p ON p.id=c.page_id JOIN reports r ON r.id=p.report_id
            JOIN companies co ON co.id=r.company_id
            WHERE c.run_id=? AND c.claim=? AND c.{field}=? AND c.report_id=?
            AND p.pdf_page=? AND (p.printed_page IS ? OR (r.local_key LIKE 'intake/%' AND p.printed_page IS NULL)) AND r.source_url=?
            AND r.report_year=? AND co.code=? AND c.page_id=
            (SELECT page_id FROM {'financial_evidence WHERE fact_id' if fact else 'chunks WHERE id'}=?)""",
            (result.run_id, claim, key, ref.report_id, ref.pdf_page, ref.printed_page,
             ref.source_url, ref.report_year, ref.company, key)).fetchone()
        require(record and ref.source_url)
        if fact:
            evidence = db.execute("""SELECT * FROM financial_evidence WHERE fact_id=?
                AND decision IN ('approve','correct')""", (key,)).fetchone()
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='intake_reviews'").fetchone():
                audit=db.execute("SELECT json_extract(payload,'$.source.printed_page') FROM intake_reviews WHERE fact_id=?",(key,)).fetchone()
                if audit:
                    require(audit[0]==ref.printed_page)
            require(evidence and all(evidence[k] == getattr(ref, k) for k in (
                "amount_crore", "metric", "raw_label", "period_end", "sha256", "raw_value",
                "company", "scope", "currency", "unit", "report_id", "year_header")))
            require(ref.scope == "consolidated" and ref.currency == "INR" and ref.unit == "crore")
        else:
            require(db.execute("SELECT 1 FROM chunks WHERE id=? AND body=?", (key, ref.excerpt)).fetchone())
        return sources.setdefault((field, key), dict(n=len(sources)+1, ref=ref, sha=record[0],
            href=("http://127.0.0.1:8000" if ref.source_url.startswith("/api/") else "")+ref.source_url,
            money=amount(ref.amount_crore, "crore") if fact else None))["n"]

    for task, answer in result.findings.items():
        plan = tasks[task]
        gaps.extend(answer.missing)
        if not answer.rows and not answer.passages:
            continue
        require(answer.verified and answer.year == plan.year == scope.year)
        for name, rank in answer.rankings.items():
            values = {r.company: Decimal(r.metrics[name].value) for r in answer.rows
                      if r.metrics[name].status == "available"}
            expected = ranking(values, name)
            require(rank.status == expected["status"] and rank.leaders == expected["leaders"])
        for row in answer.rows:
            require(row.company in plan.companies and row.company in scope.companies)
            for name, metric in row.metrics.items():
                label = LABELS[name]
                if metric.status != "available":
                    gaps.append(f"{row.company} {label} / {metric.reason or 'unavailable'}")
                    continue
                spec = FORMULAS[name]
                require(set(metric.inputs) == set(spec.inputs) and not metric.missing
                        and metric.unit == spec.unit and metric.formula == spec.expression
                        and Decimal(metric.value).is_finite() and display(Decimal(metric.value)) == metric.display)
                require(metric.formula_id == name and metric.currency == ("INR" if spec.unit == "crore" else None))
                links, inputs = [], []
                for slot in spec.inputs:
                    kind, offset = SLOTS[slot]
                    ref = answer.citations[metric.inputs[slot]]
                    require(ref.fact_id == metric.inputs[slot] and ref.company == row.company and ref.metric == kind
                            and ref.fiscal_year == scope.year + offset and ref.period_end == f"{ref.fiscal_year}-03-31")
                    inputs.append(Decimal(ref.amount_crore))
                    links.append(source(f"{task}.{row.company}.{name}", ref, True))
                # Verify against saved inputs only. Never substitute a recomputed result.
                verify_amount(spec, inputs, Decimal(metric.value))
                rank = answer.rankings.get(name)
                rows.append(dict(company=row.company, label=label, value=metric.display,
                    unit=metric.unit, exact=metric.value,
                    shown=amount(metric.display, metric.unit), links=links, formula=metric.formula,
                    lead=("Tie" if rank.status == "tie" else "Higher") if rank and row.company in rank.leaders else ""))
        for hit in answer.passages:
            require(hit.company in plan.companies and hit.company in scope.companies
                    and hit.report_year == scope.year and hit.excerpt.strip())
            excerpts.append(dict(company=hit.company, text=hit.excerpt, n=source(task, hit, False)))
    require(rows or excerpts)
    return dict(rows=rows, excerpts=excerpts, sources=list(sources.values()),
                gaps=list(dict.fromkeys(gaps)), warnings=result.warnings, limits=result.limitations,
                names=[registered(db)[c] for c in scope.companies])
