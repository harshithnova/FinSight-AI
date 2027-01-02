"""Conservative metadata hypotheses, isolated from production facts."""
import re
import unicodedata
from datetime import date
from collections import defaultdict

VERSION = "8.5A.5"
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


def normalize(text):
    text = unicodedata.normalize("NFKC", text).replace("\u00ad", "")
    return re.sub("[‐‑‒–—−]", "-", text)


def compact(text):
    return re.sub("[^a-z0-9]", "", normalize(text).lower())


def statement(region, text, context, previous, trace, number):
    """Find every distinct heading in the region. Validate against that half only."""
    body = region.get("body") or text
    raw = [s.strip() for s in body.splitlines() if s.strip()]
    header = region.get("header", [])
    lines = [s for s, _ in header]
    lead = compact(" ".join(lines[:30] + raw[:8]))
    excluded = any(k in lead for k in ("tableofcontents","independentauditor","wehaveaudited",
                               "notesformingpart","auditorsreport")) or any(
            compact(s) == "contents" for s in lines + raw[:8])
    excluded |= any(k in lead for k in ("managementdiscussion", "financialhighlights",
                                          "historicalsummary", "materialaccountingpolicies"))
    density = len(re.findall(r"\b\d[\d,.]*", body))
    years = sorted(set(re.findall(r"\b(?:19|20)\d{2}\b",body)))[:6]
    key = compact(body)
    results = {}
    # Native text order also catches rotated tables and titles emitted last.
    for sequence, visual in ((lines, True), (raw[:12], False), (raw[-3:], False)):
        for i in range(len(sequence)):
            if i and compact(sequence[i-1]) in ("consolidated","standalone","separate"):
                continue
            for size in (1,2,3):
                if i+size > len(sequence):
                    break
                original = "\n".join(sequence[i:i+size])
                heading = compact(original).replace("statementsof", "statementof")
                title = re.sub(r"(?:contd|continued|continuation)$","",heading)
                continued = title != heading
                title = re.sub(r"(?:asat|ason|fortheyearended|forthefinancialyearended|yearended)(?:on)?[a-z0-9]{4,30}\d{4}$","",title)
                prefix = next((s for s in ("standalone","consolidated","separate") if title.startswith(s)), "")
                scope = "standalone" if prefix=="separate" else prefix or context or "unknown"
                for kind, (titles, signals) in KINDS.items():
                    if title[len(prefix):] not in titles or kind in results:
                        continue
                    structure = [s for s in signals if s in key]
                    record = dict(pdf_page=number,region=region["region"],kind=kind,scope=scope,
                                  heading=original[:220],numbers=density,years=years,
                                  rotated=region.get("rotated",False),signals=structure,
                                  font=region.get("fonts",{}).get(sequence[i]),reason="weak_structure")
                    trace.append(record)
                    if excluded or original.endswith(";") or "nameofsubsidiary" in key or (
                            i and compact(sequence[i-1]).endswith(("recognisedin","recognizedin"))):
                        record["reason"]="disclosure_or_prose"
                        continue
                    if kind == 'balance_sheet' and re.search(r'notestothe(?:standalone|consolidated)?financialstatements', compact(text[:350])):
                        record["reason"]="note"
                        continue
                    prior = next((r for r in previous if r["kind"]==kind and r["scope"]==scope), None)
                    if not prefix and kind=="balance_sheet" and len(structure)<2 and density>15 and "totalassets" not in key:
                        record["reason"]="weak_balance_sheet"
                        continue
                    if continued and prior:
                        structure.append("explicit_continuation")
                    if not structure or not any(x in key for x in (
                            "yearended","asat","equitysharecapital","balanceas","particulars","note","financingactivities")):
                        continue
                    box = None
                    if visual:
                        boxes = [v[1] for v in header[i:i+size]]
                        box = [min(b[0] for b in boxes),min(b[1] for b in boxes),
                               max(b[2] for b in boxes),max(b[3] for b in boxes)]
                    record.update(reason="selected",bbox=box)
                    results[kind] = dict(kind=kind,scope=scope,text=original,method="heading_and_structure",
                        confidence="HIGH" if prefix and len(structure)>1 else "MEDIUM",
                        review_required=True,signals=structure,bbox=box,
                        possible_continuation=continued or bool(prior))
    if not results and previous and not excluded:
        if "otherequitycont" in key[:180] and previous[-1]["kind"]=="changes_equity" and density>=10:
            results["changes_equity"] = dict(kind="changes_equity",scope=previous[-1]["scope"],text=body[:180],
                method="equity_continuation",confidence="MEDIUM",review_required=True,
                signals=["other_equity_continued"],possible_continuation=True)
    # An untitled facing page must repeat the comparative grid and finish the same table.
    if not results and not excluded and region["region"]=="right" and len(years)>=2 and density>=10:
        for prior in previous:
            if prior.get("pdf_page")!=number or prior["region"]!="left":
                continue
            kind = prior["kind"]
            if ("standalone" in lead or "consolidated" in lead and prior["scope"]!="consolidated"):
                continue
            if ((kind=="balance_sheet" and "equityandliabilities" in key and "currentliabilities" in key)
                    or (kind=="cash_flows" and "financingactivities" in key and "netcash" in key)):
                results[kind] = dict(kind=kind,scope=prior["scope"],text=body[:180],
                    method="facing_table",confidence="MEDIUM",review_required=True,
                    signals=["comparative_subtotals"],possible_continuation=True)
    if not results and not excluded and len(previous)==1 and region["region"]=="full":
        prior = previous[0]
        kind = prior["kind"]
        if ("particulars" in compact(body[:180]) and
                (kind=="changes_equity" and "equitysharecapital" in key and "otherequity" in key or
                 kind=="cash_flows" and "yearended" in key and "financingactivities" in key)):
            results[kind] = dict(kind=kind,scope=prior["scope"],text=body[:180],
                method="adjacent_table",confidence="MEDIUM",review_required=True,
                signals=["repeated_table_columns"],possible_continuation=True)
    # Retain near misses for independent review even if strict title parsing failed.
    for kind, (titles, signals) in KINDS.items():
        if kind in results:
            continue
        hits = [term for term in signals if term in key]
        for value, bounds in header:
            if any(compact(value).startswith(prefix+title) for title in titles
                   for prefix in ("","consolidated","standalone")) and len(hits)>=2 and density>=8:
                reason = "disclosure_or_prose" if excluded else "alternate_heading"
                if not any(x["pdf_page"]==number and x["region"]==region["region"] and x["kind"]==kind for x in trace[-12:]):
                    trace.append(dict(pdf_page=number,region=region["region"],kind=kind,
                        scope=context or "unknown",heading=value,bbox=bounds,signals=hits,
                        numbers=density,years=years,reason=reason))
                break
    for item in results.values():
        if item["method"]!="heading_and_structure":
            trace.append(dict(pdf_page=number,region=region["region"],kind=item["kind"],scope=item["scope"],
                              heading=item["text"],signals=item["signals"],numbers=density,years=years,reason="selected"))
    return list(results.values())


def printed(text):
    lines = text.splitlines()
    if len(lines)>1 and re.fullmatch(r"\d{1,4}",lines[0].strip()) and "annualreport" in compact(lines[1]):
        return lines[0].strip()
    for i, line in enumerate(lines[:4]):
        footer = re.search(r"(?:annual report|report and accounts)\s+\d{4}(?:[-/]\d+)?\s+(\d{1,4})\s*$",line,re.I)
        if footer:
            return footer[1]
        if i and re.fullmatch(r"\d{1,3}", line.strip()) and any(
                x in compact(lines[i-1]) for x in ("annualreport","financialstatements")):
            return line.strip()


def detect(pages, count, issue=None, layouts=None):
    options = defaultdict(dict)
    statements, warnings, trace = [], [], []
    context = None
    context_page = None
    supports = defaultdict(list)
    previous = []
    readable = any(len(re.findall("[A-Za-z]", t)) >= 20 for t in pages)
    if issue:
        warnings.append(issue)
    elif not readable:
        warnings.append("image_only_or_unreadable_text")
    elif not any(re.search(r"\b(?:report|year|limited|statements?)\b", t, re.I) for t in pages):
        warnings.append("unsupported_language_or_format")

    def add(field, value, method, original, score):
        key = str(value).casefold().rstrip(".")
        support = supports[field, key]
        if len(support)<6 and not any(e["method"]==method and e["pdf_page"]==number for e in support):
            support.append(dict(method=method,text=original[:450],pdf_page=number,printed_page=label))
        old = options[field].get(key)
        if not old or score > old[0]:
            options[field][key] = (score, dict(value=value, supporting=support, method=method, text=original[:450],
                pdf_page=number, printed_page=label, confidence={1:"LOW",2:"MEDIUM",3:"HIGH"}[score],
                review_required=True))

    for number, text in enumerate(pages, 1):
        regions = layouts[number-1] if layouts else [dict(region="full")]
        label = printed(text) if len(regions)==1 else None
        raw = [l.strip() for l in text.splitlines() if l.strip()]
        head = compact(text[:700])
        section = re.search(r"(standalone|consolidated)accounts",head[:100])
        if section:
            context, context_page = section[1], number
        elif "independentauditor" in head or "financialstatements" in head[:100]:
            for which in ("standalone","consolidated"):
                if which+"financialstatements" in head:
                    context = which
                    context_page = number
                    break
        if context_page and number-context_page > 24:
            context = context_page = None
        matches = []
        for region in regions:
            for hit in statement(region, text, context, previous+matches, trace, number):
                if hit["scope"]=="unknown":
                    warnings.append("statement_scope_uncertain")
                if context_page and not compact(hit["text"]).startswith(("standalone","consolidated","separate")):
                    hit["scope_page"] = context_page
                matches.append(dict(hit,pdf_page=number,region=region["region"],
                                    printed_page=region.get("printed_page") or label))
        statements.extend(matches)
        previous = matches
        candidate = bool(matches)
        cover = number <= 3
        annual = "annualreport" in head or (cover and "annualintegratedreport" in head[:140])
        if "reportandaccounts" in head[:100]:
            add("document_type","annual_report","report_title",text[:120],3)
        if annual and (cover or any('annualreport' in compact(l) for l in raw[:3])):
            add("document_type","annual_report","report_heading",text[:150],3 if cover else 2)
        if "contents" in head[:100] and "financialstatements" in head:
            add("document_type","annual_report","contents_hint",text[:180],1)
        if cover and re.search(r"\b(invoice|prospectus|quarterly results|interim report)\b",text[:150],re.I):
            add("document_type","other","cover_heading",text[:150],3)
        # Confirm a cover abbreviation only with the same issuer in an address.
        for address in re.finditer(r"(?im)to the members of[ \t]+([\w &.,()-]{2,90}? limited)\b",text):
            alias = compact(address[1])[:-7]+"ltd"
            if any(compact(v["value"])==alias for _,v in options["company"].values()):
                add("company",address[1],"members_address",address[0],3)
        for i, line in enumerate(raw[:35]):
            if len(line)>180:
                continue
            preceding = raw[i-1] if i else ""
            name = ANCHOR.sub("",line,count=1)
            if re.fullmatch(r"[a-z0-9][\w&.,'’() -]{0,95}\s+(?:limited|ltd\.?)",name,re.I):
                anchor = ANCHOR.match(line) or ANCHOR.match(preceding)
                if (anchor or (cover and i<12) or "corporateinformation" in head[:100]) and not re.search(
                        r"\b(?:for|by|and the|from|with)\b|(?:\b[a-z]\s+){2,}",name,re.I):
                    add("company",name,"identity_heading",line,3 if anchor or number==1 else 2)
            clean = normalize(line)
            if (cover and i<14 or i<3 and annual) and not re.search(
                    r"stock|exch?g|exchange|ref\.|filing|^bse|^nse|comparative",clean,re.I):
                title_year = ("annualreport" in compact(clean) or RANGE.fullmatch(clean)
                              or FY.fullmatch(clean) or re.fullmatch(r"FY\s*"+RANGE.pattern,clean,re.I))
                # A running page header is not evidence for a year mentioned in the paragraph below.
                if title_year or (cover and FY.search(clean)) or re.match(r"^(?:financial year|fy)\s*\d",clean,re.I):
                    score = 1 if "previous" in clean.lower() else 3 if "annualreport" in compact(clean) or number==1 else 2
                    for match in RANGE.finditer(clean):
                        end = int(match[1])+1
                        if str(end).endswith(match[2]):
                            add("fiscal_year",end,"annual_range",line,score)
                    for year in FY.findall(clean):
                        add("fiscal_year",int(year),"fy_heading",line,score)
        declaration = re.search(
            r"(?:presentation currency(?:\s+of\s+the\s+(?:company|group))?|presented in|prepared in)\s*(?:is\s+)?(?:the\s+)?(Indian rupees?|INR|USD|EUR|GBP)\b",
            text,re.I)
        if declaration:
            code = declaration[1].upper()
            add("currency","INR" if code.startswith("INDIAN") else code,"currency_note",declaration[0],2)
        notation = re.search(r"Indian rupees?\s*\(\s*\x60\s*\)",text,re.I)
        if notation:
            add("currency","INR","explicit_rupee_notation",notation[0],2)
        if declaration:
            rounding = re.search(r"(?:rounded|expressed|amounts|figures)[^.]{0,90}?\b(crores?|lakhs?|millions?|billions?|thousands?)\b",
                                 text[declaration.start():declaration.end()+220],re.I)
            if rounding:
                add("unit",rounding[1].lower().rstrip("s"),"presentation_note",rounding[0],3)
        if candidate or cover or "independentauditor" in head:
            date_lines = [s for r in regions for s,_ in r.get("header",[])] if candidate else []
            date_lines += raw[:25]
            for i,line in enumerate(date_lines):
                if "year" in compact(line):
                    fragment = "\n".join(date_lines[i:i+3])
                    normalized = re.sub(r"\s","",normalize(fragment))
                    match = END.search(normalized)
                    numeric = re.search(r"yearend(?:ed|ing)(?:on)?(\d{1,2})[./-](\d{1,2})[./-](\d{4})",normalized,re.I)
                    if numeric and not match:
                        day,month,year = map(int,numeric.groups())
                        try:
                            period = date(year,month,day)
                        except ValueError:
                            continue
                        add("period_end",period.isoformat(),"numeric_year_end",fragment,2)
                        add("fiscal_year",year,"numeric_year_end",fragment,2)
                        break
                    if match:
                        score = 3 if cover and not candidate else 2 if candidate else 1
                        add("fiscal_year",int(match[1]),"year_ended",fragment,score)
                        add("period_end",match[1]+"-03-31","year_ended",fragment,score)
                        break
            for line in date_lines+raw[:20] if candidate or cover else []:
                if len(line)>125:
                    continue
                money = re.search(r"₹|\b(?:INR|Rs\.?|Indian rupees?|Rupees|USD|EUR|GBP)\b",line,re.I)
                unit = re.search(r"\b(crores?|lakhs?|millions?|billions?|thousands?)\b",line,re.I)
                if money and (unit or "currency" in line.lower() or line.strip().upper() in ("INR","USD","GBP","EUR","₹")):
                    code = money[0].upper()
                    add("currency",code if code in ("USD","EUR","GBP") else "INR","explicit_currency",line,3 if candidate else 2)
                if unit and (money or re.search(r"\bin\b|[(\x60]",line,re.I)):
                    add("unit",unit[0].lower().rstrip("s"),"scale_heading",line,3 if candidate else 2)

    fields = {}
    for row in trace:
        row["printed_page"] = next((s["printed_page"] for s in statements
                                     if s["pdf_page"]==row["pdf_page"] and s["region"]==row["region"]),None)
    for field in FIELDS:
        ranked = sorted(options[field].values(),key=lambda x:-x[0])
        if field == "period_end" and fields["fiscal_year"]["value"]:
            # Only break equal-strength date ties with an independently resolved FY.
            year = str(fields["fiscal_year"]["value"])
            ranked = [
                ((score, item["value"][:4] == year), item) for score,item in ranked]
            ranked.sort(key=lambda entry: entry[0], reverse=True)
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
    for scope in ("standalone","consolidated"):
        present = {s["kind"] for s in statements if s["scope"]==scope}
        warnings.extend("missing_"+scope+"_"+kind for kind in KINDS if kind not in present)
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
    return dict(discovery=trace,page_count=count, readable_text=readable if not issue else None, metadata=fields,
                statements=statements, warnings=warnings, status="UNSUPPORTED" if unsupported else "PENDING_REVIEW")
