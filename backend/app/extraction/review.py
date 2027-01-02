"""Append-only local review decisions over immutable staged snapshots."""
import hashlib
import json
from decimal import Decimal

from ..db.promotion import conflict, identity, install, promote
from ..ingestion.intake import UploadError
from . import staged
from .layout import compact
from .tables import KINDS
from .verification import BALANCE, CASH, errors, reconcile


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def setup(db,uid):
    doc,key=staged.source(db,uid)
    db.execute("""CREATE TABLE IF NOT EXISTS intake_reviews(
        id INTEGER PRIMARY KEY, document_id TEXT NOT NULL REFERENCES intake_documents(id),
        snapshot TEXT NOT NULL, slot TEXT NOT NULL, action TEXT NOT NULL,
        payload TEXT NOT NULL CHECK(json_valid(payload)), reason TEXT, fact_id INTEGER UNIQUE,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    db.execute("CREATE INDEX IF NOT EXISTS review_slot ON intake_reviews(document_id,snapshot,slot,id)")
    run=staged.cached(db,key)
    if not run:
        raise UploadError(404,"no_current_extraction","Extract the current report first.")
    return doc,key,run,digest([key,run])


def current(db,uid,snapshot,run):
    items={}
    for original in run["candidates"]:
        slot=f'{original["metric"]}-{original["fiscal_year"]}'
        if slot in items:
            conflict("duplicate_slot")
        items[slot]=dict(slot=slot,snapshot=snapshot,original=original,metric=original["metric"],
                         period_end=str(original["fiscal_year"])+"-03-31",state="PENDING_REVIEW",
                         revision=digest([snapshot,slot]),source=None,reasons=[],warnings=[])
    for row in db.execute("""SELECT payload FROM intake_reviews WHERE document_id=? AND snapshot=?
                           ORDER BY id""",(uid,snapshot)):
        item=json.loads(row[0])
        items[item["slot"]]=item
    return items


def history(db,uid):
    return [dict(id=r["id"],slot=r["slot"],action=r["action"],reason=r["reason"],
                 at=r["created_at"],result=json.loads(r["payload"])) for r in db.execute(
                     "SELECT * FROM intake_reviews WHERE document_id=? ORDER BY id",(uid,))]


def record(db,uid,item,action,reason=None):
    item["revision"]=digest([action,item])
    db.execute("""INSERT INTO intake_reviews(document_id,snapshot,slot,action,payload,reason,fact_id)
                  VALUES(?,?,?,?,?,?,?)""",(uid,item["snapshot"],item["slot"],action,
                  json.dumps(item),reason,item.get("fact_id")))


def check_source(db,doc,run,analysis,meta):
    issues=[]
    if (run["sha256"]!=doc["sha256"] or run["document_id"]!=doc["id"] or
        run["company"]!=meta["company"] or not meta["company"] or run["scope"]!="consolidated"
        or doc["status"]!="PENDING_REVIEW" or meta["document_type"]!="annual_report"):
        issues.append("report_identity")
    for field in ("company","currency","unit","period_end","fiscal_year"):
        evidence=analysis["metadata"][field]
        if not evidence["value"] or not any(c["value"]==evidence["value"] for c in evidence["candidates"]):
            issues.append("unsupported_"+field)
    if run["detection_version"]!=doc["version"] or run["version"]!=staged.VERSION:
        issues.append("stale_version")
    if run["reporting_evidence"]!={k:analysis["metadata"][k] for k in ("period_end","currency","unit")}:
        issues.append("metadata_changed")
    company=analysis["metadata"]["company"]
    if not any(compact(meta["company"] or "") in compact(c["text"]) for c in company["candidates"]):
        issues.append("company_evidence")
    return issues


def validate(db,doc,run,meta,items,found,issues):
    # Compare all fields including raw text, coordinates, header and recovery provenance.
    for item in items.values():
        if item["state"] in ("REJECTED","APPROVED"):
            continue
        original=item["original"]
        options=[e for e in found if e["metric"]==item["metric"] and e["fiscal_year"]==original["fiscal_year"]]
        options=list({digest(e):e for e in options if not e.get("manual") or e==item.get("correction")}.values())
        selected=next((e for e in original["evidence"] if e["id"]==original["selected"]),None)
        e=item.get("correction") or ({k:v for k,v in selected.items() if k!="id"} if selected else None)
        value=e["amount_crore"] if item.get("correction") else original["amount_crore"]
        reasons=issues+errors(dict(original,amount_crore=value),e,meta)
        if e and e not in options:
            reasons.append("evidence_mismatch")
        if not item.get("correction") and (len(options)>1 or original["status"]=="ambiguous"):
            reasons.append("ambiguous")
        if not item.get("correction") and original["status"]!="pending_review":
            reasons.append(original["status"])
        warnings=["glyph_recovered"] if e and e["glyph_recovered"] else []
        if e and "subtotal" in e["method"]:
            warnings.append("implicit_subtotal")
        if item.get("correction") and e and e.get("manual"):
            warnings.append("supplemental_disclosure")
        item.update(source=e,choices=options,reasons=reasons,warnings=warnings,check=None)
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='facts'").fetchone():
            existing=db.execute("""SELECT f.id,f.amount_crore FROM facts f JOIN reports r ON r.id=f.report_id
                JOIN companies c ON c.id=r.company_id WHERE r.active AND
                (r.sha256=? OR lower(c.name)=lower(?)) AND f.metric=? AND f.period_end=?""",
                (doc["sha256"],meta["company"],item["metric"],item["period_end"])).fetchall()
            if existing:
                item["existing_fact_ids"]=[r[0] for r in existing]
                reasons.append("existing_fact" if value and all(Decimal(r[1])==Decimal(value) for r in existing)
                               else "conflicting_fact")
    for year in (meta["fiscal_year"],meta["fiscal_year"]-1):
        for names in (BALANCE,CASH):
            group=[items[f"{name}-{year}"] for name in names]
            parts=[i["source"] if i["state"]!="REJECTED" and not i["reasons"] else None for i in group]
            movement=[e for e in found if e["metric"]=="cash_movement" and e["fiscal_year"]==year]
            if names==BALANCE:
                if (group[2].get("source") or {}).get("method")=="derived":
                    check={"state":"not_independent"}
                else:
                    check=reconcile([parts[1],parts[2],parts[0]])
            else:
                total=movement[0] if len(movement)==1 else None
                check=reconcile(parts+[total],total)
            for item in group:
                if item["state"] in ("APPROVED","REJECTED"):
                    continue
                item["check"]=check
                if check["state"]!="pass":
                    item["reasons"].append(("balance_" if names==BALANCE else "cash_")+check["state"])
    for item in items.values():
        if item["state"] not in ("APPROVED","REJECTED"):
            item["state"]="NEEDS_REVIEW" if item["reasons"] else "VALIDATED"


def execute(db,settings,uid,action="validate",request=None):
    doc,key,run,snapshot=setup(db,uid)
    analysis=json.loads(doc["analysis"])
    meta={k:v["value"] for k,v in analysis["metadata"].items()}
    if not meta["fiscal_year"]:
        conflict("missing_period")
    statements=[s for s in analysis["statements"] if s["scope"]=="consolidated" and s["kind"] in KINDS.values()]
    args=dict(statements=statements,year=meta["fiscal_year"],currency=meta["currency"],unit=meta["unit"],verify=True)
    saved=current(db,uid,snapshot,run)
    pages={(i["correction"]["pdf_page"],i["correction"]["region"],i["correction"]["statement"])
           for i in saved.values() if i.get("correction",{}).get("manual")}
    if action=="correct" and request.source_page:
        target=saved.get(request.targets[0].slot)
        if not target or request.source_page>analysis["page_count"]:
            conflict("invalid_page")
        pages.add((request.source_page,request.region,KINDS[target["metric"]]))
    for page,side,kind in pages:
        statements.append(dict(pdf_page=page,region=side,kind=kind,scope="consolidated",
                               printed_page=None,manual=True))
    args["anchors"]={k:analysis["metadata"][k]["candidates"][:1] for k in ("company","currency","unit","period_end")}
    found,diagnostics=staged.read_archive(settings,doc,args)
    if action=="approve":
        # Do not initiate a legacy schema upgrade for an unvalidated or stale selection.
        for target in request.targets:
            prior=saved.get(target.slot)
            if not prior or not ((prior["state"]=="VALIDATED" and target.revision==prior["revision"])
                    or (prior["state"]=="APPROVED" and target.revision==prior.get("approved_revision"))):
                conflict("not_validated_or_stale")
        install(db)
    with db:
        db.execute("BEGIN IMMEDIATE")
        fresh=db.execute("SELECT * FROM intake_documents WHERE id=?",(uid,)).fetchone()
        if not fresh or dict(fresh)!=dict(doc) or digest([key,staged.cached(db,key)])!=snapshot:
            conflict("stale_document")
        items=current(db,uid,snapshot,run)
        old={k:digest(v) for k,v in items.items()}
        targets=[]
        for target in (request.targets if request else []):
            item=items.get(target.slot)
            if not item or item in targets:
                conflict("invalid_selection")
            if item["state"]=="APPROVED" and action=="approve" and item.get("approved_revision")==target.revision:
                continue
            if item["revision"]!=target.revision or item["state"] in ("REJECTED","APPROVED"):
                conflict("stale_or_final")
            if action=="approve" and item["state"]!="VALIDATED":
                conflict("not_validated")
            targets.append(item)
        if action=="correct":
            item=targets[0]
            if request.source_page:
                matched=[e for e in found if e.get("manual") and e["pdf_page"]==request.source_page
                         and e["region"]==request.region and e["metric"]==item["metric"]
                         and e["fiscal_year"]==item["original"]["fiscal_year"]]
                if len(matched)!=1:
                    conflict("unique_source_required")
                replacement=matched[0]
            else:
                if request.choice is None or request.choice>=len(item.get("choices",[])):
                    conflict("source_cell_required")
                replacement=item["choices"][request.choice]
            if replacement["amount_crore"] is None:
                conflict("invalid_source")
            item.update(correction=replacement,correction_reason=request.reason)
        if action=="reject":
            targets[0]["state"]="REJECTED"
        issues=check_source(db,doc,run,analysis,meta)
        issues.extend(x for x in diagnostics if x.startswith("unverified_"))
        identity(db,doc,meta)
        validate(db,doc,run,meta,items,found,issues)
        if action=="correct" and "evidence_mismatch" in targets[0]["reasons"]:
            conflict("stale_source")
        if action=="approve":
            for item in targets:
                if item["state"]!="VALIDATED" or digest(item)!=old[item["slot"]]:
                    conflict("changed_validation")
                item.update(approved_revision=item["revision"],state="APPROVED",
                            fact_id=promote(db,doc,meta,item,request))
        for slot,item in items.items():
            if digest(item)!=old[slot]:
                explicit=item in targets
                record(db,uid,item,action if explicit else "validate",request.reason if explicit else None)
        return list(items.values())
