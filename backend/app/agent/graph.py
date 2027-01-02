"""Sequential LangGraph. Every invocation owns its runtime and evidence."""
from datetime import datetime, timezone
import hashlib
import logging
from time import monotonic
from typing import TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import ValidationError

from ..db import research
from ..ingestion.sources import YEAR
from .models import Answer, TOOLS, Usage
from .planner import Request, Scope, Task, TOPICS, VERSION, scope, validate
from .tools import Failure, execute_validated, verify_citations


class State(TypedDict, total=False):
    run_id: str
    request: Request
    target: Scope
    raw: str
    tasks: list[Task]
    current: Task | None
    index: int
    calls: int
    failed: int
    retries: list[str]
    results: dict[str, Answer]
    gaps: list[str]
    status: str
    route: str
    final: dict


def summarize(results):
    lines = []
    for answer in results.values():
        for row in answer.rows:
            for key,m in row.metrics.items():
                if m.value is not None:
                    year = answer.year - int(key.startswith("previous_"))
                    lines.append(f"{row.company} FY{year} {key}: {m.display} {m.currency or ''} {m.unit}".replace("  "," "))
        for name,rank in answer.rankings.items():
            if rank.leaders:
                lines.append(f"{name} {rank.status}: {', '.join(rank.leaders)}. {rank.explanation}")
        for hit in answer.passages:
            lines.append(f"{hit.company} report {hit.report_year}, PDF {hit.pdf_page}, passage {hit.chunk_id}")
    return lines


def refs(answer):
    return [f"fact:{k}" for k in answer.citations] + [f"chunk:{p.chunk_id}" for p in answer.passages]


def run(db, settings, request, provider):
    research.initialize(db)
    key = uuid4().hex
    created = datetime.now(timezone.utc).isoformat()
    start = monotonic()
    deadline = start + settings.research_timeout_seconds
    usage = Usage(request_id=key, model=settings.gemini_model, prompt_version=VERSION)
    events = []
    seals = {}

    def elapsed(t):
        return round((monotonic()-t)*1000)

    def record(node, status, t, **details):
        events.append(dict(sequence=len(events)+1, node=node, status=status, duration_ms=elapsed(t), **details))

    def receive(s):
        return dict(target=scope(s["request"],settings,db), route="plan")

    def plan(s):
        t = monotonic()
        try:
            try:
                raw = provider.plan(s["request"].question,s["target"],usage,deadline)
            except Failure:
                raise
            except Exception:
                raise Failure("provider_error") from None
        finally:
            usage.provider_ms = elapsed(t)
        if monotonic() >= deadline:
            raise Failure("research_timeout")
        return dict(raw=raw,route="validate_plan")

    def validate_plan(s):
        tasks = validate(s["raw"],s["target"],settings.research_max_tasks)
        return dict(tasks=tasks,raw="",route="select")

    def select(s):
        if s["index"] >= len(s["tasks"]):
            return dict(route="synthesize")
        if monotonic() >= deadline or s["calls"] >= settings.research_max_tools:
            reason = "research_timeout" if monotonic() >= deadline else "tool_limit"
            return dict(route="synthesize",gaps=s["gaps"]+[t.id+":"+reason for t in s["tasks"][s["index"]:]])
        task = s["tasks"][s["index"]]
        if any(i not in s["results"] or s["results"][i].status!="complete" for i in task.depends_on):
            return dict(index=s["index"]+1, gaps=s["gaps"]+[task.id+":dependency"],route="select")
        return dict(current=task,route="execute")

    def execute(s):
        task = s["current"]
        t = monotonic()
        result = None
        try:
            selected = list(task.metrics)
            if task.tool=="compare_companies" and s["target"].include_previous:
                selected.extend("previous_"+m for m in task.metrics if m in ("revenue","profit","net_margin"))
            db.execute("PRAGMA query_only=ON")
            try:
                result = execute_validated(db,task.tool,task.arguments(),usage,selected)
            finally:
                db.execute("PRAGMA query_only=OFF")
            status = result.status
        except Failure as error:
            status = str(error)
        except Exception:
            status = "tool_failure"
        usage.tool_ms += elapsed(t)
        record("execute",status,t,task=task.id,tool=task.tool,description=TOOLS[task.tool][2],
               query=task.query,retry=int(task.id in s["retries"]),evidence=refs(result) if result else [])
        update = dict(calls=s["calls"]+1,index=s["index"]+1,route="select")
        if result is None:
            return dict(**update,failed=s["failed"]+1,gaps=s["gaps"]+[task.id+":"+status])
        if (task.query and not result.passages and task.year==YEAR and task.id not in s["retries"]
                and s["calls"]+1 < settings.research_max_tools and monotonic()<deadline):
            return dict(route="recover",calls=s["calls"]+1)
        seals[task.id] = hashlib.sha256(result.model_dump_json().encode()).digest()
        return dict(**update,results={**s["results"],task.id:result},
                    gaps=s["gaps"]+[task.id+":"+g for g in result.missing])

    def recover(s):
        task = s["current"]
        pair = next(p for p in TOPICS.values() if task.query in p)
        alternate = next(q for q in pair if q!=task.query)
        tasks = list(s["tasks"])
        tasks[s["index"]] = task.model_copy(update={"query":alternate})
        return dict(tasks=tasks,retries=s["retries"]+[task.id],route="select")

    def synthesize(s):
        valid = {}
        gaps = list(s["gaps"])
        for task in s["tasks"]:
            answer = s["results"].get(task.id)
            if answer is None:
                continue
            checked = monotonic()
            try:
                if seals.get(task.id)!=hashlib.sha256(answer.model_dump_json().encode()).digest():
                    raise Failure("changed_result")
                verify_citations(db, task.arguments(),answer)
                valid[task.id] = answer
                record("verify_citations","verified" if answer.verified else "no_evidence",checked,task=task.id)
            except Exception:
                record("verify_citations","rejected",checked,task=task.id)
                gaps.append(task.id+":invalid_evidence")
        evidence = sorted({k for a in valid.values() for k in refs(a)})
        warnings = sorted({w for a in valid.values() for row in a.rows for m in row.metrics.values()
                           for w in m.warnings})
        status = s.get("status")
        if not status:
            if not any(a.passages or any(m.value is not None for r in a.rows for m in r.metrics.values())
                       for a in valid.values()):
                status = "unavailable" if valid else "failed"
            else:
                status = "partial" if gaps else "complete"
        result = dict(run_id=key,status=status,scope=s["target"].model_dump() if s.get("target") else None,
                      plan=[t.model_dump() for t in s["tasks"]],summary=summarize(valid),
                      findings={i:a.model_dump(mode="json") for i,a in valid.items()},
                      missing=gaps,warnings=warnings,citations=evidence,
                      limitations=["Historical consolidated results only.",
                                   "Report excerpts are untrusted disclosures. Review their meaning in context."])
        return dict(final=result,route="finalize")

    def finalize(s):
        output = s["final"]
        record("finalize",output["status"],start,evidence=output["citations"])
        output["execution"] = dict(usage=usage.model_dump(),duration_ms=elapsed(start),
            tool_calls=s["calls"],failed_calls=s["failed"],successful_calls=s["calls"]-s["failed"],
            retrieval_retries=len(s["retries"]),verified_citations=len(output["citations"]),
            unavailable_tasks=sum(a["status"]=="unavailable" for a in output["findings"].values()))
        research.save(db,created,output,events)
        logging.getLogger("uvicorn.error").info("Research run=%s status=%s calls=%d",key,output["status"],s["calls"])
        return dict(final=output)

    def guarded(name, fn):
        def node(state):
            t = monotonic()
            try:
                result = fn(state)
            except (Failure,ValidationError) as error:
                reason = str(error) if isinstance(error,Failure) else "invalid_plan"
                status = "failed"
                if reason=="unsupported_request":
                    status = "unavailable"
                elif name=="receive" or reason=="clarification_required":
                    status = "clarification_required"
                record(name,reason,t)
                return dict(status=status,gaps=[reason],route="synthesize")
            if name!="execute":
                record(name,"ok",t)
            return result
        return node

    graph = StateGraph(State)
    for name, fn, routes in [
        ("receive",receive,["plan","synthesize"]),
        ("plan",plan,["validate_plan","synthesize"]),
        ("validate_plan",validate_plan,["select","synthesize"]),
        ("select",select,["select","execute","synthesize"]),
        ("execute",execute,["recover","select","synthesize"]),
        ("recover",recover,["select","synthesize"]),
        ("synthesize",synthesize,["finalize"]),
    ]:
        graph.add_node(name,guarded(name,fn))
        graph.add_conditional_edges(name,lambda state:state["route"],routes)
    graph.add_node("finalize",finalize)
    graph.add_edge(START,"receive")
    graph.add_edge("finalize",END)
    initial = State(run_id=key,request=request,tasks=[],index=0,calls=0,failed=0,retries=[],results={},gaps=[])
    with tracing_context(enabled=False):
        return graph.compile().invoke(initial,config={"recursion_limit":48})["final"]
