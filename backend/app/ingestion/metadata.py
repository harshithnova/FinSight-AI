"""Conservative metadata hypotheses, isolated from production facts."""
import re
from collections import defaultdict

VERSION = "8.5A.1"
FIELDS = ("company", "fiscal_year", "period_end", "document_type", "currency", "unit")
RANGE = re.compile(r"\b((?:19|20)\d\d)\s*[-–—/]\s*(\d{4}|\d{2})\b")
FY = re.compile(r"\bFY\s*([12]\d{3})\b(?!\s*[-–—/])", re.I)
END = re.compile(r"yearend(?:ed|ing)(?:on)?(?:31(?:st)?march|march31(?:st)?),?((?:19|20)\d\d)", re.I)
ANCHOR = re.compile(r"(?:to\s+(?:the\s+)?(?:board of directors|members|shareholders)\s+of|"
                    r"(?:registered |legal )?(?:company name|name of (?:the )?company))\s*[:\-]?\s*", re.I)
KINDS = {
    "balance_sheet": (("balancesheet",), ("assets", "liabilities", "equity")),
    "profit_loss": (("statementofprofitandloss", "statementofprofitloss", "profitandlossstatement"),
                    ("revenue", "expenses", "profitbefore", "totalincome")),
    "cash_flows": (("statementofcashflows", "cashflowstatement", "statementofcashflow"),
                   ("operatingactivities", "investingactivities", "financingactivities", "netcash")),
    "changes_equity": (("statementofchangesinequity",), ("equitysharecapital", "reserves", "balanceas", "retainedearnings")),
}


def compact(text):
    return re.sub("[^a-z0-9]", "", text.lower())


def statement(lines, context):
    head = compact(" ".join(lines[:10]))
    if any(x in head for x in ("contents", "independentauditor", "wehaveaudited", "notesformingpart")):
        return
    body = compact(" ".join(lines))
    for i in range(min(len(lines),9)):
        for size in (1, 2, 3):
            original = "\n".join(lines[i:i+size])
            heading = compact(original)
            prefix = next((s for s in ("standalone","consolidated","separate") if heading.startswith(s)), "")
            for kind, (titles, signals) in KINDS.items():
                if heading[len(prefix):] not in titles:
                    continue
                structure = [s for s in signals if s in body]
                if not structure or not any(x in body for x in ("yearended","asat","equitysharecapital","balanceas","particulars","note")):
                    continue
                scope = "standalone" if prefix == "separate" else prefix or context or "unknown"
                return dict(kind=kind, scope=scope, text=original, method="heading_and_structure",
                            confidence="HIGH" if prefix and len(structure)>1 else "MEDIUM",
                            review_required=True, signals=structure)


def printed(text):
    lines = text.splitlines()
    for i, line in enumerate(lines[:4]):
        if i and re.fullmatch(r"\d{1,3}", line.strip()) and any(
                x in compact(lines[i-1]) for x in ("annualreport","financialstatements")):
            return line.strip()


def detect(pages, count, issue=None, headers=None):
    options = defaultdict(dict)
    statements, warnings = [], []
    context = None
    context_page = None
    readable = any(len(re.findall("[A-Za-z]", t)) >= 20 for t in pages)
    if issue:
        warnings.append(issue)
    elif not readable:
        warnings.append("image_only_or_unreadable_text")
    elif not any(re.search(r"\b(?:report|year|limited|statements?)\b", t, re.I) for t in pages):
        warnings.append("unsupported_language_or_format")

    def add(field, value, method, original, score):
        key = str(value).casefold().rstrip(".")
        old = options[field].get(key)
        if not old or score > old[0]:
            options[field][key] = (score, dict(value=value, method=method, text=original[:450],
                pdf_page=number, printed_page=label, confidence={1:"LOW",2:"MEDIUM",3:"HIGH"}[score],
                review_required=True))

    for number, text in enumerate(pages, 1):
        label = printed(text)
        raw = [l.strip() for l in text.splitlines() if l.strip()]
        head = compact(text[:700])
        if "independentauditor" in head or "financialstatements" in head[:100]:
            for which in ("standalone","consolidated"):
                if which+"financialstatements" in head:
                    context = which
                    context_page = number
                    break
        first = headers[number-1].splitlines() if headers else []
        if context_page and number-context_page > 24:
            context = context_page = None
        candidate = statement(first+raw, context) or statement(raw,context)
        # Some PDFs emit the title after the body in content-stream order.
        if not candidate and raw and "contents" not in head and "auditor" not in head:
            candidate = statement([raw[-1]]+raw, context)
        if candidate:
            if candidate["scope"]=="unknown":
                warnings.append("statement_scope_uncertain")
            if context_page and not compact(candidate["text"]).startswith(("standalone","consolidated","separate")):
                candidate["scope_page"] = context_page
            previous_page = statements[-1] if statements else {}
            continued = (previous_page.get("pdf_page")==number-1
                         and previous_page.get("kind")==candidate["kind"]
                         and previous_page.get("scope")==candidate["scope"])
            statements.append(dict(candidate, pdf_page=number, printed_page=label,
                                   possible_continuation=continued))
        cover = number <= 3
        annual = "annualreport" in head
        if annual and (cover or any('annualreport' in compact(l) for l in raw[:3])):
            add("document_type","annual_report","report_heading",text[:150],3 if cover else 2)
        if "contents" in head[:100] and "financialstatements" in head:
            add("document_type","annual_report","contents_hint",text[:180],1)
        if cover and re.search(r"\b(invoice|prospectus|quarterly results|interim report)\b",text[:150],re.I):
            add("document_type","other","cover_heading",text[:150],3)
        for i, line in enumerate(raw[:35]):
            if len(line)>180:
                continue
            previous = raw[i-1] if i else ""
            name = ANCHOR.sub("",line,count=1)
            if re.fullmatch(r"[a-z0-9][\w&.,'’() -]{0,95}\s+(?:limited|ltd\.?)",name,re.I):
                anchor = ANCHOR.match(line) or ANCHOR.match(previous)
                if (anchor or (cover and i<12) or "corporateinformation" in head[:100]) and not re.search(
                        r"\b(?:for|by|and the|from|with)\b|(?:\b[a-z]\s+){2,}",name,re.I):
                    add("company",name,"identity_heading",line,3 if anchor or number==1 else 2)
            if (cover and i<14 or i<3 and annual) and ("annualreport" in compact(line)
                    or FY.search(line) or RANGE.search(line) or "financial year" in line.lower()):
                for match in RANGE.finditer(line):
                    end = int(match[1])+1
                    if str(end).endswith(match[2]):
                        add("fiscal_year",end,"annual_range",line,3 if number==1 or "annualreport" in compact(line) else 2)
                for year in FY.findall(line):
                    add("fiscal_year",int(year),"fy_heading",line,3 if number==1 or "annualreport" in compact(line) else 2)
        declaration = re.search(
            r"(?:presentation currency|presented in|prepared in)\s*(?:is\s+)?(?:the\s+)?(Indian rupees?|INR|USD|EUR|GBP)\b",
            text,re.I)
        if declaration:
            code = declaration[1].upper()
            add("currency","INR" if code.startswith("INDIAN") else code,"currency_note",declaration[0],2)
        notation = re.search(r"Indian rupees?\s*\(\s*\x60\s*\)",text,re.I)
        if notation:
            add("currency","INR","explicit_rupee_notation",notation[0],2)
        if candidate or cover or "independentauditor" in head:
            for i,line in enumerate(raw[:25]):
                if "year" in compact(line):
                    fragment = "\n".join(raw[i:i+3])
                    match = END.search(re.sub(r"\s","",fragment))
                    if match:
                        score = 3 if cover and not candidate else 2 if candidate else 1
                        add("fiscal_year",int(match[1]),"year_ended",fragment,score)
                        add("period_end",match[1]+"-03-31","year_ended",fragment,score)
                        break
            for line in raw[:20] if candidate or cover else []:
                if len(line)>125:
                    continue
                money = re.search(r"₹|\b(?:INR|Rs\.?|Indian rupees?|USD|EUR|GBP)\b",line,re.I)
                unit = re.search(r"\b(crores?|lakhs?|millions?|billions?|thousands?)\b",line,re.I)
                if money and (unit or "currency" in line.lower() or line.strip().upper() in ("INR","USD","GBP","EUR","₹")):
                    code = money[0].upper()
                    add("currency",code if code in ("USD","EUR","GBP") else "INR","explicit_currency",line,3 if candidate else 2)
                if unit and (money or re.search(r"\bin\b|[(\x60]",line,re.I)):
                    add("unit",unit[0].lower().rstrip("s"),"scale_heading",line,3 if candidate else 2)

    fields = {}
    for field in FIELDS:
        ranked = sorted(options[field].values(),key=lambda x:-x[0])
        choices = [item for _,item in ranked]
        ambiguous = len(choices)>1 and ranked[0][0]==ranked[1][0]
        selected = choices[0] if choices and not ambiguous else None
        if len(choices)>1 and selected:
            warnings.append("alternative_"+field)
        if len(choices)>20:
            warnings.append('candidate_limit_'+field)
        if not selected:
            warnings.append(("ambiguous_" if ambiguous else "missing_")+field)
        fields[field] = dict(value=selected["value"] if selected else None,
            confidence=selected["confidence"] if selected else "LOW" if choices else "UNKNOWN",
            review_required=True, candidates=choices[:20])
    if fields["period_end"]["value"] and str(fields["fiscal_year"]["value"]) != fields["period_end"]["value"][:4]:
        fields["period_end"].update(value=None, confidence="LOW")
        warnings.append("period_conflict")
    if not any(s["scope"]=="consolidated" for s in statements):
        warnings.append("no_consolidated_statement")
    if any(re.search(r"\b(bank|banking|insurance|insurer)\b",c["value"],re.I) for c in fields["company"]["candidates"]):
        warnings.append("possible_financial_institution")
    if fields["document_type"]["value"]=="other" or (not statements and not options["document_type"]):
        warnings.append("annual_report_not_established")
    if fields["currency"]["value"] not in (None,"INR"):
        warnings.append("review_reporting_currency")
    if any(s["possible_continuation"] for s in statements):
        warnings.append("check_continuation_pages")
    warnings = list(dict.fromkeys(warnings))
    unsupported = any(w in warnings for w in ("annual_report_not_established","possible_financial_institution",
        "unsupported_language_or_format","image_only_or_unreadable_text","encrypted","parser_limit"))
    return dict(page_count=count, readable_text=readable if not issue else None, metadata=fields,
                statements=statements, warnings=warnings, status="UNSUPPORTED" if unsupported else "PENDING_REVIEW")
