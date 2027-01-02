"""Versioned staged predictions. Never read or populate approved facts."""
from collections import defaultdict
import hashlib
import json
import logging
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict

from ..agent.models import Usage
from ..agent.provider import Gemini
from ..core.config import ROOT
from ..ingestion.intake import UploadError, initialize
from . import cell_prompt
from .tables import KINDS, normalize

VERSION = "8.5D.1"


class Choices(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cell_ids: list[str]


class Candidate(BaseModel):
    metric: str
    fiscal_year: int
    status: Literal["missing","invalid","ambiguous","pending_review"]
    method: str | None
    selected: str | None
    amount_crore: str | None
    evidence: list[dict]


class Extraction(BaseModel):
    document_id: str
    sha256: str
    company: str | None
    detection_version: str
    version: str
    scope: Literal["consolidated"]
    reporting_evidence: dict
    issues: list[str]
    usage: dict
    candidates: list[Candidate]


def source(db,uid):
    initialize(db)
    row=db.execute("SELECT * FROM intake_documents WHERE id=?", (uid,)).fetchone()
    if not row:
        raise UploadError(404,"unknown_document","Check the uploaded document ID.")
    db.execute("""CREATE TABLE IF NOT EXISTS intake_extractions(
        document_id TEXT NOT NULL REFERENCES intake_documents(id),
        version TEXT NOT NULL, analysis_hash TEXT NOT NULL,
        result TEXT NOT NULL CHECK(json_valid(result)),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(document_id, version, analysis_hash))""")
    key=(uid,VERSION,hashlib.sha256((row["sha256"]+row["version"]+row["analysis"]).encode()).hexdigest())
    return row,key


def cached(db,key):
    hit=db.execute("""SELECT result FROM intake_extractions WHERE
                    document_id=? AND version=? AND analysis_hash=?""",key).fetchone()
    return json.loads(hit[0]) if hit else None


def read_archive(settings,row,args):
    folder=ROOT/settings.upload_dir
    path=folder/(row["id"]+".pdf")
    if path.name!=row["storage_key"] or path.is_symlink() or not path.is_file():
        raise UploadError(409,"archive_unavailable","Verify the staged archive.")
    with TemporaryDirectory(dir=folder) as tmp:
        work=Path(tmp)
        shutil.copyfile(path,work/"report.pdf")
        with (work/"report.pdf").open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=row["sha256"]:
                raise UploadError(409,"archive_changed","Archive digest mismatch.")
        (work/"request.json").write_text(json.dumps(args),"utf8")
        try:
            subprocess.run([sys.executable,"-I",str(Path(__file__).with_name("table_worker.py")),tmp],
                           check=True,timeout=settings.upload_timeout_seconds,stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            return json.loads((work/"result.json").read_text("utf8"))
        except (subprocess.SubprocessError,OSError,ValueError):
            raise UploadError(422,"table_read_failed","Cannot verify statement tables.") from None


def choose(ambiguous,settings,provider=None,archive=None,context=()):
    usage=Usage(request_id=uuid4().hex,model=settings.gemini_model,prompt_version=cell_prompt.VERSION)
    info=dict(state="not_needed",requests=0,prompt=cell_prompt.VERSION,model=usage.model)
    if not ambiguous:
        return {},info
    info["slots"]=[f"{m}-{y}" for m,y in ambiguous]
    if provider is None and not (settings.document_gemini and settings.agent_configured):
        return {},dict(info,state="unavailable")
    if sum(map(len,ambiguous.values()))>24:
        return {},dict(info,state="limit")
    allowed={c["id"]:(key,c) for key,group in ambiguous.items() for c in group}
    fields=("id","metric","fiscal_year","raw_label","context","row","year_header","pdf_page",
            "statement","region","bbox","header_bbox")
    batch=[{k:c[k][:240] if isinstance(c[k],str) else c[k] for k in fields} for _,c in allowed.values()]
    for entry,(_,cell) in zip(batch,allowed.values()):
        entry["adjacent_rows"]=[
            {"page":other["pdf_page"],"label":other["raw_label"][:100],"header":other["year_header"][:60]}
            for other in context if other["statement"]==cell["statement"]
            and other["scope"]=="consolidated" and other["fiscal_year"]==cell["fiscal_year"]
            and abs(other["pdf_page"]-cell["pdf_page"])==1 and other["method"]!="derived"
        ][:3]
    selected={}
    try:
        client=provider or Gemini(settings.model_copy(update={"gemini_max_retries":0}))
        images=[]
        if archive and settings.document_images and settings.gemini_model.startswith("gemini-"):
            from ..ingestion.understanding import preview
            for _,c in allowed.values():
                if c.get("glyph_recovered") or "\ufffd" in c["raw_label"]:
                    images.append(preview(archive,c["pdf_page"]))
                    info["image_page"]=c["pdf_page"]
                    break
        raw=client.document(json.dumps(batch),usage,cell_prompt.SYSTEM,Choices.model_json_schema(),*images)
        for token in Choices.model_validate_json(raw).cell_ids:
            key,c=allowed[token]
            if key in selected or c["scope"]!="consolidated" or c["statement"]!=KINDS[key[0]]:
                raise ValueError
            if normalize(c["decoded"],c["currency"],c["unit"])!=c["amount_crore"]:
                raise ValueError
            selected[key]=c
        info["state"]="selected" if selected else "unresolved"
    except Exception:
        logging.getLogger(__name__).warning("Cell selection unavailable or invalid")
        selected={}
        info["state"]="failed"
    info.update(requests=usage.requests,tokens=usage.total_tokens)
    return selected,info


def assemble(found,year,settings,provider=None,archive=None):
    groups=defaultdict(list)
    for i,c in enumerate(found):
        if c["scope"]!="consolidated" or c["statement"]!=KINDS.get(c["metric"]):
            continue
        c["id"]=f"cell_{i}"
        groups[c["metric"],c["fiscal_year"]].append(c)
    uncertain={}
    for k,g in groups.items():
        direct=[c for c in g if c["method"]!="semantic_candidate"]
        groups[k]=g=direct or g
        if (len(g)>1 or not direct) and all(c["amount_crore"] is not None for c in g):
            uncertain[k]=g
    choices,usage=choose(uncertain,settings,provider,archive,found)
    output=[]
    for name in KINDS:
        for fy in (year,year-1):
            key=name,fy
            g=groups[key]
            cell=g[0] if len(g)==1 and key not in uncertain else choices.get(key)
            status="pending_review"
            if not g:
                status="missing"
            elif not cell:
                status="ambiguous"
            elif cell["amount_crore"] is None:
                status="invalid"
                cell=None
            output.append(dict(metric=name,fiscal_year=fy,status=status,evidence=g,
                method=("gemini_selection" if key in choices else cell["method"]) if cell else None,
                selected=cell["id"] if cell else None,amount_crore=cell["amount_crore"] if cell else None))
    return output,usage


def extract(db,settings,uid,*,retrieve=False):
    row,key=source(db,uid)
    existing=cached(db,key)
    if existing:
        return existing
    if retrieve:
        raise UploadError(404,"no_extraction","Run extraction first.")
    analysis=json.loads(row["analysis"])
    meta={k:v["value"] for k,v in analysis["metadata"].items()}
    year=meta["fiscal_year"]
    if row["status"]!="PENDING_REVIEW" or not year or meta["document_type"]!="annual_report":
        blockers=[]
        if row["status"]!="PENDING_REVIEW":
            blockers.append("report status "+row["status"])
        if not year:
            blockers.append("missing or conflicting fiscal year")
        if meta["document_type"]!="annual_report":
            blockers.append("annual report title not confirmed")
        raise UploadError(409,"unresolved_report","Check the cover and reporting dates. Blocked by "+", ".join(blockers))
    statements=[s for s in analysis["statements"] if s["scope"]=="consolidated"
                and s["kind"] in KINDS.values()]
    found,issues=read_archive(settings,row,dict(statements=statements,year=year,currency=meta["currency"],unit=meta["unit"]))
    candidates,usage=assemble(found,year,settings,archive=ROOT/settings.upload_dir/row["storage_key"])
    result=Extraction(document_id=uid,sha256=row["sha256"],company=meta["company"],
                      detection_version=row["version"],version=VERSION,scope="consolidated",
                      reporting_evidence={k:analysis["metadata"][k] for k in ("currency","unit","period_end")},
                      issues=issues,usage=usage,candidates=candidates)
    with db:
        db.execute("""INSERT INTO intake_extractions(document_id,version,analysis_hash,result)
                      VALUES(?,?,?,?) ON CONFLICT DO NOTHING""",(*key,result.model_dump_json()))
    return cached(db,key)
