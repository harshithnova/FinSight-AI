"""Execute one validated operation. Verify against current evidence before release."""
import re

from pydantic import ValidationError

from ..api.comparison import Citation, Comparison, Row
from ..db.facts import approved_facts
from ..db.search import search
from ..db.registry import aliases, registered
from ..services.comparison import EXTRA
from ..services.comparison import FORMULAS, SLOTS, calculate_row, compare
from ..services.financial_validation import validate
from .models import ALIASES, TOOLS, Answer, Clarify, Compare, Search, Unsupported


class Failure(Exception):
    """Only fixed public codes cross the CLI boundary."""


def check(condition):
    if not condition:
        raise Failure("citation_mismatch")


def verify_citations(db, request, result):
    if isinstance(request, Search):
        for hit in result.passages:
            check(hit.company == request.company and hit.report_year == request.year
                  and hit.source_url)
            check(db.execute("""
                SELECT 1 FROM chunks c JOIN pages p ON c.page_id=p.id
                JOIN reports r ON r.id=p.report_id JOIN companies co ON co.id=r.company_id
                WHERE c.id=? AND c.body=? AND p.pdf_page=? AND p.printed_page IS ?
                AND r.id=? AND r.active=1 AND r.source_url=? AND r.report_year=? AND co.code=?
            """, (hit.chunk_id, hit.excerpt, hit.pdf_page, hit.printed_page, hit.report_id,
                  hit.source_url, request.year, request.company)).fetchone())
        return

    companies = request.companies if isinstance(request, Compare) else [request.company]
    current = {f["fact_id"]: f for f in approved_facts(db, companies, [request.year, request.year-1])}
    used = set()
    check(sorted(r.company for r in result.rows) == sorted(companies))
    for row in result.rows:
        for name, metric in row.metrics.items():
            expected = set(FORMULAS[name].inputs)
            check(set(metric.inputs) == expected - set(metric.missing))
            check(metric.value is None or not metric.missing)
            for slot, key in metric.inputs.items():
                kind, offset = SLOTS[slot]
                fact = current.get(key)
                check(fact and result.citations.get(key) == Citation.model_validate(fact))
                try:
                    validate(fact, row.company, kind, request.year + offset)
                except ValueError:
                    raise Failure("citation_mismatch") from None
                used.add(key)
    check(used == set(result.citations))


def financial(db, req, intent, selection=None):
    if isinstance(req, Compare):
        data = Comparison.model_validate(compare(db, req.companies, req.year,extended=bool(EXTRA.intersection(selection or [req.metric]))))
        rows, citations, rankings = data.rows, data.citations, data.rankings
    else:
        records = approved_facts(db, [req.company], [req.year, req.year-1])
        citations, rankings = {}, {}
        row = calculate_row(req.company, req.year, records, citations,registered(db),True)
        rows = [Row.model_validate(row)]
    if selection:
        for row in rows:
            row.metrics = {k: row.metrics[k] for k in selection}
            row.gaps = {k: v for k, v in row.gaps.items() if any(k in m.missing for m in row.metrics.values())}
        rankings = {k:v for k,v in rankings.items() if k in selection}
    elif req.metric != "all":
        for row in rows:
            row.metrics = {req.metric: row.metrics[req.metric]}
            row.gaps = {k: v for k, v in row.gaps.items() if k in row.metrics[req.metric].missing}
        rankings = {k: v for k, v in rankings.items() if k == req.metric}
    metrics = [m for row in rows for m in row.metrics.values()]
    ids = {i for m in metrics for i in m.inputs.values()}
    missing = sorted({m.reason for m in metrics if m.reason})
    status = "complete" if not missing else "partial" if any(m.value is not None for m in metrics) else "unavailable"
    return Answer(intent=intent, year=req.year, status=status, rows=rows, rankings=rankings,
                  citations={i: citations[i] for i in ids}, missing=missing)


def execute(db, question, name, args, usage):
    if name not in TOOLS:
        raise Failure("unsupported_tool")
    schema, intent, _ = TOOLS[name]
    try:
        req = schema.model_validate(args)
    except ValidationError:
        raise Failure("invalid_arguments") from None
    if isinstance(req, (Clarify, Unsupported)):
        return Answer(intent=intent, status=intent, missing=[req.missing] if isinstance(req, Clarify) else [])

    requested = req.companies if isinstance(req,Compare) else [req.company]
    remaining=question
    for code in requested:
        remaining=re.sub(r"\b"+re.escape(code)+r"\b","",remaining,flags=re.I)
    years=set(re.findall(r"(?<!\d)\d{4}(?!\d)",remaining))
    text = " ".join(question.lower().split())
    codes = {v for k, values in aliases(db).items() for v in values if re.search(r"\b"+re.escape(k)+r"\b", text)}
    wanted = set(req.companies) if isinstance(req, Compare) else {req.company}
    if not wanted <= registered(db).keys():
        raise Failure("invalid_arguments")
    gaps = []
    if years != {str(req.year)}:
        gaps.append("year")
    if codes != wanted:
        gaps.append("company")
    # Reject clear conflicts even when the model proposed a syntactically valid call.
    if not isinstance(req, Search):
        words = set(re.findall(r"[a-z]+", text))
        subjects = words & {"revenue", "profit"}
        metric = req.metric
        if len(subjects) == 1 and "margin" not in words and not metric.startswith(next(iter(subjects))):
            gaps.append("metric")
        elif "margin" in words and "margin" not in metric:
            gaps.append("metric")
        elif "growth" in words and "margin" not in words:
            suffix = "_change" if "absolute" in words else "_growth"
            if not metric.endswith(suffix):
                gaps.append("metric")
    if gaps:
        return Answer(intent="clarification_required", status="clarification_required", missing=gaps)
    return execute_validated(db, name, req, usage)


def execute_validated(db, name, req, usage, selection=None):
    intent = TOOLS[name][1]
    usage.tools.append(name)
    if isinstance(req, Search):
        hits = search(db, req.query, req.company, req.year, req.limit)
        check(len(hits) <= req.limit and all(0 < len(h["excerpt"]) <= 2000 for h in hits))
        result = Answer(intent=intent, year=req.year, passages=hits,
                        status="complete" if hits else "unavailable", missing=[] if hits else ["no_passages"])
    else:
        result = financial(db, req, intent, selection)
    if name != "verify_citations":
        usage.tools.append("verify_citations")
    verify_citations(db, req, result)
    result.verified = bool(result.citations or result.passages)
    return result
