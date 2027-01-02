"""Geometry only. No network, database or evaluation inputs."""
from decimal import Decimal, localcontext
import re

from .layout import Cell, METRICS, amount, compact

PL = "profit_loss"
BS = "balance_sheet"
CF = "cash_flows"
LABELS = {**{label: name for name, label in METRICS.items()},
          "profitaftertax": "profit_for_year", "profitfortheyearaftertax": "profit_for_year",
          "profitbeforetax": "profit_before_tax", "totalexpenses": "total_expenses",
          "totalassets": "total_assets", "totalliabilities": "total_liabilities",
          "totalequity": "total_equity"}
FLOWS = ("operating", "investing", "financing")
KINDS = {name: BS if name in ("total_assets","total_liabilities","total_equity") else PL
         for name in LABELS.values()}
KINDS.update({k+"_cash_flow": CF for k in FLOWS})
SCALE = {"crore":0, "lakh":-2, "million":-1, "billion":2, "thousand":-4, "rupee":-7}


def normalize(text, currency, unit):
    value = amount(text)
    if value is None or currency != "INR" or unit not in SCALE:
        raise ValueError("missing_or_unsupported")
    with localcontext() as ctx:
        ctx.prec = max(len(value.as_tuple().digits), 28)
        return format(value.scaleb(SCALE[unit]), "f")


def metric(label, kind):
    text = re.sub(r"^\s*(?:[IVX]+[.)]?|\d+[.)])\s+", "", label)
    text = re.sub(r"\s*\([IVXABC+\- ]+\)\s*$", "", text)
    text = re.sub(r"\s*[-:]?\s*\[[ABC]\]\s*$", "", text)
    key = compact(text)
    if kind == CF:
        for name in FLOWS:
            if re.fullmatch(r"netcash(?:flows?)?(?:(?:generated|provided|used|from|in|by|for|and))*"
                            +name+r"activities", key):
                return name+"_cash_flow"
    match = LABELS.get(key)
    return match if KINDS.get(match)==kind else None


def year_of(raw):
    text = raw.strip()
    found = re.fullmatch(r"(?:FY\s*)?((?:19|20)\d\d)\s*[-–/]\s*(\d{2}|\d{4})", text, re.I)
    if found:
        end = int(found[1])+1
        return end if str(end).endswith(found[2]) else None
    found = re.fullmatch(r"(?:(?:asat|yearended|fortheyearended|fy)?(?:march31|31(?:st)?march|3103)?)"
                         r"((?:19|20)\d{2})",compact(text))
    return int(found[1]) if found else None


def columns(rows, year):
    lead = compact(" ".join(c.raw for row in rows[:16] for c in row))
    if "conveniencetranslation" in lead or "usdollar" in lead:
        return None
    for index,line in enumerate(rows):
        pairs = []
        for c in line:
            fy = year_of(c.raw)
            if not fy and re.fullmatch(r"31,?\s+(?:19|20)\d\d", c.raw.strip()):
                if any(abs(p.x-c.x)<35 and compact(p.raw).endswith("march")
                       for prev in rows[max(0,index-2):index] for p in prev):
                    fy = int(c.raw.strip()[-4:])
                    above = next(p for prev in reversed(rows[max(0,index-2):index]) for p in prev
                                 if abs(p.x-c.x)<35 and compact(p.raw).endswith("march"))
                    c = Cell(above.raw+"\n"+c.raw,(c.box[0],above.box[1],c.box[2],c.box[3]))
            if fy:
                pairs.append((fy,c))
        if len(pairs)==2 and {y for y,_ in pairs}=={year,year-1}:
            gap = pairs[1][1].x-pairs[0][1].x
            if gap>0:
                return index, pairs, gap
    return None


def alternative(label, kind):
    """Only propose plausible group totals. Semantic selection is still required."""
    key = compact(label)
    if kind==PL:
        if re.fullmatch(r"(?:total)?(?:operatingrevenue|revenuefromoperationsnet|netsales)",key):
            return "revenue_from_operations"
        if re.fullmatch(r"(?:net|group|consolidated)profit(?:aftertax|fortheyear)",key):
            return "profit_for_year"
        if key in ("aggregateexpenses","totalexpenditure"):
            return "total_expenses"
    if kind==CF:
        for flow in FLOWS:
            if re.fullmatch(r"net(?:funds|cash).*"+flow+"activities",key):
                return flow+"_cash_flow"


def cells(rows, statement, year, currency, unit):
    """Preserve alternatives. A note outside both column bands is never an amount."""
    kind = statement["kind"]
    if statement["scope"]!="consolidated" or kind not in (PL,BS,CF):
        return
    header = columns(rows,year)
    if not header:
        return
    start,pairs,gap = header
    if any("standalone" in compact(c.raw) for line in rows[:start+1] for c in line):
        return
    previous = ""
    for i,line in enumerate(rows[start+1:],start+1):
        left = [c for c in line if c.x < pairs[0][1].x-gap*.46]
        parts = [c.raw.strip() for c in left if re.search("[a-zA-Z]{2}", c.raw)]
        label = " ".join(parts)
        name = metric(label,kind)
        if previous and metric(previous+" "+label,kind):
            label = previous+"\n"+label
            name = metric(label,kind)
        groups = [[c for c in line if abs(c.x-head.x)<gap*.46 and
                   re.search(r"\d|^[\s–—-]+$",c.raw)] for _,head in pairs]
        previous = label if not any(groups) else ""
        method = "row"
        # A blank subtotal immediately between non-controlling interests and liabilities,
        # or an outer total beside the inner NCI amounts on the same line.
        if kind==BS and i+1<len(rows) and compact(" ".join(c.raw for c in rows[i+1]))=="liabilities":
            context = label or " ".join(c.raw for c in rows[i-1])
            if "noncontrollinginterest" in compact(context):
                if not left and all(len(g)==1 for g in groups):
                    method = "unlabelled_equity_subtotal"
                elif all(len(g)==2 for g in groups):
                    groups = [[g[-1]] for g in groups]
                    method = "outer_equity_subtotal"
                if method!="row":
                    name = "total_equity"
        if not name and label and all(len(g)==1 for g in groups):
            name = alternative(label,kind)
            method = "semantic_candidate"
        if not name or not any(groups):
            continue
        for (fy,head),group in zip(pairs,groups):
            for c in group:
                raw = c.decoded or c.raw
                try:
                    value = normalize(raw,currency,unit)
                except ValueError:
                    value = None
                yield dict(metric=name,fiscal_year=fy,raw_label=label,raw_value=c.raw,
                           decoded=raw,amount_crore=value,year_header=head.raw,
                           bbox=list(c.box),header_bbox=list(head.box),row=i,method=method,
                           statement=kind,pdf_page=statement["pdf_page"],printed_page=statement["printed_page"],
                           region=statement["region"],scope="consolidated",currency=currency,unit=unit,
                           context=" | ".join(" ".join(x.raw for x in r)[:110]
                                              for r in rows[i-1:i+2:2]),
                           glyph_recovered=raw!=c.raw)
