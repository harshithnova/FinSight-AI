"""Synthetic runs only. Browser printing has no network access."""
import hashlib
import json
from uuid import uuid4

import pymupdf
import pytest

from backend.app.services import renderer
from backend.app.services.publication import amount, chart
from backend.tests.test_comparison import database
from backend.tests.test_research import ask, env, passages, plan, task, doc

ROOT = "/api/v1/research-reports"


@pytest.fixture
def publication(env, tmp_path):
    client, db, fake, settings = env
    settings.generated_dir = tmp_path / "publications"
    passages(db, text='Foreign exchange risk. <script>alert(1)</script><img src="file:///private">')
    run = ask(env)
    assert run["status"] == "complete"
    return client, db, settings.generated_dir, run, "/api/v1/runs/" + run["run_id"]


@pytest.mark.parametrize("value,unit,expected", [
    ("1234567.00","crore","\u20b912,34,567 Cr"), ("-1234.50","crore","-\u20b91,234.50 Cr"),
    ("0.00","crore","\u20b90 Cr"), ("-0.10","percentage_points","-0.10 pp"), ("2.00","percent","2.00%")])
def test_format(value, unit, expected):
    assert amount(value,unit) == expected


def test_chart():
    bars = chart([dict(company="TEST",label="growth",value=x) for x in ("-1","2","0")])
    assert [(b["x"],b["width"]) for b in bars] == [(75,75),(150,150),(150,0)]


def post(client, url, kind="executive"):
    return client.post(url+"/reports",json={"report_type":kind})


@pytest.mark.parametrize("kind",["executive","detailed"])
def test_publication(publication, kind):
    c, db, folder, run, url = publication
    assert c.get(ROOT).json() == []
    db.execute("UPDATE reports SET active=0")
    db.commit()
    response = post(c,url,kind)
    assert response.status_code == 200, response.text
    meta = response.json()
    assert c.get(ROOT+"/"+meta["id"]).json() == meta == c.get(ROOT).json()[0]
    assert post(c,url,kind).json() == meta
    assert len(list(folder.iterdir())) == 1
    pdf = c.get(meta["download_url"])
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.headers["content-disposition"].startswith("attachment")
    assert pdf.content.startswith(b"%PDF") and len(pdf.content)==meta["file_size"]
    assert hashlib.sha256(pdf.content).hexdigest()==meta["sha256"]
    assert c.get(meta["preview_url"]).content == pdf.content
    with pymupdf.open(stream=pdf.content,filetype="pdf") as document:
        assert len(document)==meta["page_count"]
        if kind=="executive":
            assert len(document)==1
        text=" ".join(p.get_text() for p in document)
        assert "25.00%" in text and "Higher" in text and "\u20b9" in text
        assert "mock-private" not in text
        assert any(p.get_links() for p in document)
    html=c.get(url+"/memo").text
    assert "<script>" not in html and "file:///private" not in html
    assert "Evidence gap" in html
    # Unsafe passages are now omitted. Also exercise escaping of displayed content.
    from backend.app.api.publications import prepare
    import sqlite3
    db.row_factory=sqlite3.Row
    view,metadata=prepare(db,run["run_id"])
    view["limits"].append("<script>alert(1)</script>")
    escaped=renderer.layout(meta,view)
    assert "&lt;script&gt;" in escaped and "<script>" not in escaped
    assert html.count("Revenue from operations FY2025")==2
    file=next(folder.iterdir())
    file.write_bytes(b"invalid")
    assert c.get(meta["download_url"]).status_code==409
    file.unlink()
    assert c.get(meta["preview_url"]).status_code==410


@pytest.mark.parametrize("status",["failed","unavailable","clarification_required","running"])
def test_ineligible(publication,status):
    c,db,folder,run,url=publication
    db.execute("UPDATE runs SET status=?",(status,))
    db.commit()
    assert post(c,url).status_code==409 and not folder.exists()


@pytest.mark.parametrize("bad",["missing","page","slot","claim","empty","value","source"])
def test_bad_evidence(publication,bad):
    c,db,folder,r,url=publication
    answer=r["findings"]["t1"]
    metric=answer["rows"][0]["metrics"]["revenue_growth"]
    ref=next(iter(answer["citations"].values()))
    if bad=="missing": r={}
    if bad=="page": ref["pdf_page"]+=1
    if bad=="slot": metric["inputs"].pop("revenue")
    if bad=="claim": db.execute("DELETE FROM citations WHERE run_id=?",(r["run_id"],))
    if bad=="empty": r["findings"]={}
    if bad=="value": metric["display"]="19.00"
    if bad=="source": ref["source_url"]="file:///private"
    db.execute("UPDATE runs SET snapshot=?",(json.dumps(r),))
    db.commit()
    assert post(c,url).status_code==409 and c.get(ROOT).json()==[]


def test_failure(publication,monkeypatch):
    c,db,folder,r,url=publication
    def fail(*args):
        raise RuntimeError("private")
    monkeypatch.setattr(renderer,"render",fail)
    response=post(c,url)
    assert response.status_code==503 and "private" not in response.text
    assert not folder.exists() and not c.get(ROOT).json()
    assert post(c,url,"other").status_code==422
    assert post(c,"/api/v1/runs/"+uuid4().hex).status_code==404
    assert c.get(ROOT+"/invalid/download").status_code==422
    assert c.get(ROOT+"/"+uuid4().hex).status_code==404


def test_partial(publication,env):
    c,db,folder,r,url=publication
    env[2].plan.return_value=plan(task(1,year=2024,metrics=["revenue","profit","revenue_growth","profit_growth","net_margin"]))
    run=ask(env,"Compare TCS and Infosys financial performance for FY2024 and explain what growth information is unavailable.")
    url="/api/v1/runs/"+run["run_id"]
    assert run["status"]=="partial"
    assert "Incomplete coverage" in c.get(url+"/memo").text


def test_disclosure(publication,env):
    env[2].plan.return_value=plan(doc(1,"INFY"))
    run=ask(env,"Infosys currency risk FY2025")
    assert run["status"]=="complete"
    html=env[0].get("/api/v1/runs/"+run["run_id"]+"/memo").text
    assert "Business risks" in html and "Financial performance" not in html


def test_long_memo_fails_closed(publication):
    c,db,folder,r,url=publication
    r["limitations"]=["Important limitation " * 800]
    db.execute("UPDATE runs SET snapshot=?",(json.dumps(r),))
    db.commit()
    assert post(c,url).status_code==409
    assert not folder.exists()


def test_concurrent_publication(publication):
    from concurrent.futures import ThreadPoolExecutor
    c,db,folder,r,url=publication
    with ThreadPoolExecutor(2) as pool:
        results=list(pool.map(lambda _:post(c,url),range(2)))
    assert all(res.status_code==200 for res in results)
    assert results[0].json()==results[1].json()
    assert len(list(folder.iterdir()))==1


def test_claim_must_match_saved_inputs(publication):
    c,db,folder,r,url=publication
    metric=r["findings"]["t1"]["rows"][0]["metrics"]["revenue_growth"]
    metric.update(value="24",display="24.00")
    db.execute("UPDATE runs SET snapshot=?",(json.dumps(r),))
    db.commit()
    assert post(c,url).status_code==409


def test_long_labels_escape(publication):
    from backend.app.api.publications import prepare
    import sqlite3
    c,db,folder,r,url=publication
    db.row_factory=sqlite3.Row
    view,meta=prepare(db,r["run_id"])
    meta.update(report_type="detailed",id="test",created_at="2027-01-01",version="test")
    view["names"]=["<unknown>" * 40]
    view["sources"][0]["ref"].raw_label="Label " * 40
    html,pdf,n=renderer.render(meta,view)
    assert "&lt;unknown&gt;" in html and n>=2
    with pymupdf.open(stream=pdf,filetype="pdf") as doc:
        assert all(0<=word[0]<word[2]<=page.rect.width for page in doc for word in page.get_text("words"))
def test_recurring_comparison_precision():
    from decimal import Decimal, localcontext
    from backend.app.services.publication import FORMULAS, verify_amount
    spec = FORMULAS["net_margin"]
    inputs = [Decimal("1"), Decimal("3")]
    with localcontext() as ctx:
        ctx.prec = 72
        saved = spec.compute(*inputs)
    verify_amount(spec, inputs, saved)
def test_comparison_uses_saved_precision():
    from backend.app.services.insights import comparisons
    rows = [dict(company=c, label="Revenue growth", exact=v, links=refs, unit="percent", lead=lead)
            for c,v,refs,lead in [("AA","3.004",[1,2],"Higher"),("BB","2.996",[3,4],"")]]
    group, = comparisons(rows)
    assert "0.01 percentage points" in group["sentence"]
    assert group["refs"]==[1,2,3,4] and group["leader"]=="AA"


def test_scope_priority():
    from backend.app.services.insights import risks
    entries = [dict(company="AA",n=1,text="The Company faces credit risk."),
               dict(company="AA",n=2,text="Annual Report 2025\n\nThe Group is exposed to\ncredit risk.\n\n2025 888")]
    finding, = risks(entries)
    assert finding["quote"]=="The Group is exposed to credit risk."
    assert finding["links"]==[2] and finding["scope"]=="Group disclosure"
    assert "\n" in entries[1]["text"]


@pytest.mark.parametrize("text",[
    "The Group is exposed to opportunity and risk.",
    "The Company faces grow th risk.",
    "The Group faces credit risk in",
    "Opportunities will strengthen resilience.",
    "2025 Group risk 1 2 3.",
    "The Company faces <script>risk</script>.",
])
def test_exclude_uncertain_passages(text):
    from backend.app.services.insights import disclosure
    assert disclosure(text)[1] is None


def test_immutable_versions(publication, monkeypatch):
    from backend.app.api import publications
    c,db,folder,run,url=publication
    first=post(c,url).json()
    data=c.get(first["download_url"]).content
    monkeypatch.setattr(publications,"VERSION","next")
    second=post(c,url).json()
    assert first["id"]!=second["id"]
    assert data==c.get(first["download_url"]).content
    assert len(list(folder.iterdir()))==2
