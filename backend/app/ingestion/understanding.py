"""Optional bounded second opinion. Only local evidence may establish a page."""
import hashlib
import json
import logging
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, ValidationError

from ..agent.models import Usage
from ..agent.provider import Gemini
from ..agent.tools import Failure
from . import document_prompt as prompt
from .metadata import VERSION, KINDS, compact, detect


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidate: str
    kind: Literal["balance_sheet","profit_loss","cash_flows","changes_equity"]
    scope: Literal["consolidated","standalone","unknown"]
    status: Literal["identified","rejected","unresolved"]
    evidence: list[str]


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decisions: list[Decision]


def preview(path, number):
    with TemporaryDirectory() as folder:
        out = Path(folder)/"preview.jpg"
        subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("pdf_worker.py")),
                        str(path), "preview", str(out), str(number)], check=True, timeout=10,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if out.stat().st_size > 500000:
            raise ValueError
        return out.read_bytes()


def identity(row):
    return row["pdf_page"], row["region"], row["kind"]


def prepare(result, payload):
    """Give each candidate document-local evidence IDs. Keep near misses out of facts."""
    selected = {identity(s):s for s in result["statements"]}
    batch = {}
    pages = payload["pages"]
    seen = set()
    for index, row in enumerate(result["discovery"]):
        n, side, kind = key = identity(row)
        ref = f"p{n}-{side}-{index}"
        row["id"] = ref
        hit = selected.get(key)
        if hit and row["reason"]!="selected":
            continue
        if key in seen:
            continue
        seen.add(key)
        if hit:
            hit.update(origin="deterministic", evidence_ids=[ref+":h",ref+":t"])
            conflict = any(other["scope"]==hit["scope"] and other["kind"]==kind
                           and abs(other["pdf_page"]-n)>1 and not other["possible_continuation"]
                           for other in selected.values()) and not hit["possible_continuation"]
            if conflict:
                result["warnings"].append("conflicting_statement_"+ref)
            if not conflict and hit["scope"]!="unknown" and hit["method"]=="heading_and_structure":
                continue
        elif row["reason"] not in ("alternate_heading","weak_structure","weak_balance_sheet"):
            continue
        elif not any(w.endswith("_"+kind) and w.startswith("missing_") for w in result["warnings"]):
            continue
        region = next((r for r in payload.get("layouts",[[]]*len(pages))[n-1] if r["region"]==side),{})
        body = region.get("body") or pages[n-1]
        lines = [s.strip()[:110] for s in body.splitlines() if s.strip()]
        terms = KINDS[kind][1]
        samples = [s for s in lines if any(t in compact(s) for t in terms) or re.search(r"\d[\d,]+\.\d+",s)]
        row["table_sample"]=samples[:10]
        batch[ref] = dict(candidate=ref, heading={ref+":h":row["heading"]},
                          table={ref+":t":samples[:10]}, layout={k:v for k,v in row.items() if k!="table_sample"},
                          previous_statement=[s["text"][:130] for s in selected.values() if s["kind"]==kind and
                                              (s["pdf_page"]==n-1 or (s["pdf_page"]==n and side=="right" and s["region"]=="left"))][:2],
                          nearby=[pages[i][:140] for i in (n-2,n) if 0<=i<len(pages)],
                          section=pages[n-1][:140])
    return batch


def verify(answer, batch, result):
    """Validate the complete response before merging any classifications."""
    choices = {d.candidate:d for d in answer.decisions}
    if len(choices)!=len(answer.decisions) or choices.keys()!=batch.keys():
        raise ValueError
    accepted = []
    for ref, d in choices.items():
        item = batch[ref]
        row = item["layout"]
        if set(d.evidence)!={ref+":h",ref+":t"} or d.kind!=row["kind"]:
            raise ValueError
        if d.status!="identified":
            continue
        scope = d.scope
        if scope=="unknown" or row["scope"] not in ("unknown",scope):
            raise ValueError
        title = compact(row["heading"])
        section = compact(item["section"])
        explicit = [s for s in ("standalone","consolidated") if title.startswith(s) or
                    s+"accounts" in section or s+"financialstatements" in section]
        prior = [s for s in result["statements"] if (s["pdf_page"]==row["pdf_page"]-1 or (row["region"]=="right" and s["region"]=="left" and s["pdf_page"]==row["pdf_page"]))
                 and s["kind"]==d.kind and s["scope"]==scope]
        continuation = "repeated_table_columns" in row["signals"] or "other_equity_continued" in row["signals"]
        if explicit and explicit!=[scope]:
            raise ValueError
        if "conflicting_statement_"+ref in result["warnings"]:
            raise ValueError
        if continuation:
            if not prior or row["numbers"]<4 or not any(item["table"].values()):
                raise ValueError
        elif (not explicit or row["numbers"]<6 or len(row["years"])<2 or
              len(set(row["signals"]) & set(KINDS[d.kind][1]))<2 or
              not any(t in title for t in KINDS[d.kind][0]) or
              any(x in section for x in ("contents","auditor","notesto","accountingpolicies","subsidiaries"))):
            raise ValueError
        accepted.append((row,d))
    for row,d in accepted:
        hit = next((s for s in result["statements"] if identity(s)==identity(row)),None)
        if hit is None:
            hit = dict(kind=d.kind,pdf_page=row["pdf_page"],region=row["region"],
                       printed_page=row.get("printed_page"),text=row["heading"],signals=row["signals"],
                       method="validated_proposal",review_required=True,confidence="MEDIUM",
                       possible_continuation=False,bbox=row.get("bbox"))
            result["statements"].append(hit)
        hit.update(origin="gemini_assisted",scope=d.scope,evidence_ids=d.evidence)
        missing = "missing_"+d.scope+"_"+d.kind
        if missing in result["warnings"]:
            result["warnings"].remove(missing)
        if d.scope=="consolidated" and "no_consolidated_statement" in result["warnings"]:
            result["warnings"].remove("no_consolidated_statement")


def understand(payload, settings, path, digest, previous=None, provider=None, base=None):
    result = detect(**payload) if base is None else base
    batch = prepare(result,payload)
    audit = result["understanding"] = dict(prompt=prompt.VERSION,model=settings.gemini_model,
        state="not_needed",requests=0,retries=0,tokens=None,unbatched=max(0,len(batch)-settings.document_batch_size))
    image = None
    raster = (settings.document_images and not result["readable_text"] and payload["pages"]
              and not payload.get("issue"))
    if not batch and not raster:
        if any(w.startswith(("missing_consolidated","missing_standalone")) for w in result["warnings"]):
            audit["state"]="no_candidate"
        return result
    if not settings.document_gemini:
        audit["state"]="disabled"
        return result
    if not settings.agent_configured and provider is None:
        audit["state"]="missing_key"
        result["warnings"].append("document_missing_key")
        return result
    usage = Usage(request_id=uuid4().hex,model=settings.gemini_model,prompt_version=prompt.VERSION)
    try:
        batch = dict(list(batch.items())[:settings.document_batch_size])
        if raster:
            image = preview(path,1)
            batch = {"scan":dict(candidate="scan",heading={"scan:h":"image heading"},
                                 table={"scan:t":"image table"},layout={"pdf_page":1})}
        evidence = json.dumps(batch,ensure_ascii=False)
        cache = hashlib.sha256(json.dumps([digest,VERSION,prompt.VERSION,settings.gemini_model,
                                           evidence,bool(image)]).encode()).hexdigest()
        audit.update(cache_key=cache,candidates=list(batch))
        old = (previous or {}).get("understanding") or {}
        if old.get("cache_key")==cache and old.get("response"):
            raw = old["response"]
            audit["cache_hit"]=True
        else:
            cfg = settings.model_copy(update={"gemini_max_retries":min(settings.gemini_max_retries,
                                                                       settings.document_max_requests-1)})
            raw = (provider or Gemini(cfg)).document(evidence,usage,prompt.SYSTEM,Answer.model_json_schema(),image)
        answer = Answer.model_validate_json(raw)
        if raster:
            if len(answer.decisions)!=1 or answer.decisions[0].candidate!="scan" or set(answer.decisions[0].evidence)!={"scan:h","scan:t"}:
                raise ValueError
            audit["state"]="image_review_only"
        else:
            verify(answer,batch,result)
            audit["state"]="verified" if all(d.status=="identified" for d in answer.decisions) else "review"
        audit["response"]=answer.model_dump_json()
    except Failure as error:
        audit["state"]=str(error) if str(error) in {
            "missing_key","timeout","network_error","temporary_provider_error","rate_limited","invalid_output",
            "invalid_credentials","model_unavailable","permission_denied","safety_refusal","research_timeout"} else "provider_error"
    except ValidationError:
        audit["state"]="invalid_output"
    except ValueError:
        audit["state"]="evidence_conflict"
    except Exception:
        audit["state"]="provider_error"
    audit.update(requests=usage.requests,retries=usage.retries,tokens=usage.total_tokens,
                 input_tokens=usage.input_tokens,output_tokens=usage.output_tokens)
    if audit["state"]!="verified" or audit["unbatched"]:
        result["warnings"].append("document_review_required")
    logging.getLogger(__name__).info("Document classification %s requests=%d",audit["state"],usage.requests)
    return result
