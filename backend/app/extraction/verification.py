"""Source checks for staged cells. Never infer a reported amount from arithmetic."""
import re
from decimal import Decimal, localcontext

from .layout import compact
from .tables import columns, normalize, KINDS

BALANCE = ("total_assets","total_equity","total_liabilities")
CASH = ("operating_cash_flow","investing_cash_flow","financing_cash_flow")


def support(rows, statement, args):
    """Capture reported net movement and alternative explicit totals for manual selection."""
    header = columns(rows,args["year"])
    if not header or statement["scope"]!="consolidated":
        return []
    start,pairs,gap = header
    if any("standalone" in compact(c.raw) for line in rows[:start+1] for c in line):
        return []
    result = []
    for i,line in enumerate(rows[start+1:], start+1):
        label = " ".join(c.raw.strip() for c in line if c.x < pairs[0][1].x-gap*.46)
        key = compact(label)
        if statement["kind"]=="cash_flows" and re.match(
                r"^d?net(?:increase(?:decrease)?|decrease|change)incashandcashequivalents",key):
            name = "cash_movement"
        elif statement.get("manual") and key in ("totalliabilities","totalofliabilities",
                "totalrevenuefromoperations","revenuefromoperations","totalequity","totalassets"):
            name = next((m for m in KINDS if compact(m) in key), "total_liabilities")
            if KINDS[name]!=statement["kind"]:
                continue
        else:
            continue
        for year,head in pairs:
            group = [c for c in line if abs(c.x-head.x)<gap*.46]
            if len(group)!=1:
                continue
            c = group[0]
            raw = c.decoded or c.raw
            try:
                value = normalize(raw,args["currency"],args["unit"])
            except ValueError:
                continue
            result.append(dict(metric=name,fiscal_year=year,raw_label=label,raw_value=c.raw,
                decoded=raw,amount_crore=value,year_header=head.raw,bbox=list(c.box),
                header_bbox=list(head.box),row=i,method="source_check",statement=statement["kind"],
                pdf_page=statement["pdf_page"],printed_page=statement["printed_page"],
                region=statement["region"],scope="consolidated",currency=args["currency"],
                unit=args["unit"],context="",glyph_recovered=raw!=c.raw))
    return result


def liabilities(found, args):
    """Proposals only, from unique archive cells in this single document."""
    for year in (args["year"], args["year"]-1):
        groups=[[c for c in found if c["metric"]==name and c["fiscal_year"]==year] for name in BALANCE]
        if list(map(len,groups))!=[1,1,0]:
            continue
        assets,equity=inputs=[g[0] for g in groups[:2]]
        if any(c["scope"]!="consolidated" or c["statement"]!="balance_sheet"
               or c["unit"]!=args["unit"] or c["currency"]!="INR" or not c["bbox"]
               or c["amount_crore"] is None or normalize(c["decoded"],"INR",args["unit"])!=c["amount_crore"]
               for c in inputs):
            continue
        with localcontext() as ctx:
            ctx.prec=80
            value=Decimal(assets["amount_crore"])-Decimal(equity["amount_crore"])
        if value>=0:
            yield dict(assets,metric="total_liabilities",method="derived",inputs=[dict(c) for c in inputs],
                       formula="total_assets - total_equity",amount_crore=format(value,"f"),
                       raw_label="",raw_value="",decoded="",context="",bbox=[],header_bbox=[],row=None)


def reconcile(parts, movement=None):
    """Allow half of each printed cell's least significant digit, in INR crore."""
    if any(not p for p in parts):
        return {"state":"unresolved"}
    with localcontext() as ctx:
        ctx.prec = 80
        values = [Decimal(p["amount_crore"]) for p in parts]
        tolerance = sum(Decimal(1).scaleb(v.as_tuple().exponent) for v in values)/2
        delta = sum(values[:-1])-values[-1]
        return dict(state="pass" if abs(delta)<=tolerance else "fail",
                    delta=str(delta), tolerance=str(tolerance), movement=movement)


def errors(item, source, meta):
    if not source:
        return ["missing_source"]
    issues = []
    if source["scope"]!="consolidated" or source["statement"]!=KINDS[item["metric"]]:
        issues.append("scope_or_statement")
    if source["currency"]!="INR" or meta["currency"]!="INR" or source["unit"]!=meta["unit"]:
        issues.append("currency_or_scale")
    if item["fiscal_year"] not in (meta["fiscal_year"],meta["fiscal_year"]-1) or (
            meta["period_end"]!=f'{meta["fiscal_year"]}-03-31'):
        issues.append("period")
    if source.get("method")=="derived":
        return issues+["derived_requires_review"]
    try:
        expected=normalize(source["decoded"],source["currency"],source["unit"])
        if expected!=source["amount_crore"] or expected!=item["amount_crore"]:
            issues.append("amount_mismatch")
    except (ValueError,TypeError):
        issues.append("invalid_number")
    return issues


def supplemental(rows,statement,args):
    """A reviewer may point to a separate consolidated disclosure, never type an amount."""
    head=compact(" ".join(c.raw for line in rows[:12] for c in line))
    if ("consolidated" not in head or "standalone" in head or "auditor" in head
            or "contents" in head or "march" not in head or args["unit"] not in head
            or any(s in head for s in ("usd","euro","gbp"))):
        return []
    return [dict(c,manual=True) for c in support(rows,statement,args) if c["metric"]!="cash_movement"]
