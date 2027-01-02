"""Synthetic onboarding through reviewed facts, research, FTS and printed reports."""
from unittest.mock import MagicMock
import pymupdf

from backend.app.api.research import planner
from backend.app.core.config import Settings
from backend.tests.test_research import task, plan, doc
from backend.tests.test_verification import api, pick


def test_optional_registration(api):
    c,url,db=api
    assert c.get("/api/v1/workspace").json()==[]
    items=c.post(url+"/validate").json()
    body=dict(confirm="APPROVE",targets=[pick(items)])
    assert c.post(url+"/approve",json=body).status_code==409
    assert c.post(url+"/approve",json=dict(body,confirm_official=True)).status_code==200
    issuer,=c.get("/api/v1/workspace").json()
    assert issuer["code"].startswith("ID") and issuer["years"]==[2030]
    result=c.get("/api/v1/compare",params=dict(companies=issuer["code"],fiscal_year=2030)).json()
    assert result["rows"][0]["metrics"]["total_expenses"]["value"]=="150"
    assert result["rows"][0]["metrics"]["net_margin"]["value"] is None
    url=next(iter(result["citations"].values()))["source_url"]
    assert c.get(url).content.startswith(b"%PDF")


def test_approved_multi_company(api,tmp_path):
    c,_,db=api
    cfg=c.app.state.settings
    cfg.generated_dir=tmp_path/"reports"
    cfg.gemini_api_key=Settings(_env_file=None,gemini_api_key="mock-private").gemini_api_key
    fake=MagicMock()
    c.app.dependency_overrides[planner]=lambda:fake
    for i,name in enumerate(["Cobalt Systems","Amber Industries","Jade Textiles"]):
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((30,40),name+" Limited\nAnnual Report 2029-30\nCurrency risk "+name)
            p=pdf.new_page()
            p.insert_text((30,40),"Consolidated Statement of Profit and Loss\nYear ended March 31, 2030\nINR crore")
            for x,y,t in [(400,100,"2030"),(500,100,"2029"),(30,130,"Revenue from operations"),
                          (400,130,str(150+i)),(500,130,"140"),(30,160,"Profit for the year"),
                          (400,160,"25"),(500,160,"24")]:
                p.insert_text((x,y),t)
            item=c.post("/api/v1/documents/upload",files={"file":("test.pdf",pdf.tobytes(),"application/pdf")}).json()
        url="/api/v1/documents/"+item["id"]
        assert c.post(url+"/extract").status_code==200
        values=c.post(url+"/review/validate").json()
        targets=[pick(values,f["slot"]) for f in values if f["state"]=="VALIDATED"]
        assert len(targets)==4
        assert c.post(url+"/review/approve",json=dict(confirm="APPROVE",confirm_official=True,targets=targets)).status_code==200
    codes=sorted(r["code"] for r in c.get("/api/v1/workspace").json())
    assert len(codes)==3
    for size in [1,2,3]:
        result=c.get("/api/v1/compare",params=dict(companies=",".join(codes[:size]),fiscal_year=2030)).json()
        assert len(result["rows"])==size and result["status"]=="complete"
    def ask(question):
        return c.post("/api/v1/research",json=dict(question=question,fiscal_year=2030)).json()
    fake.plan.return_value=plan(doc(1,codes[0],year=2030))
    run=ask(codes[0]+" currency risk")
    assert run["status"]=="complete",run.get("missing")
    assert {h["company"] for h in run["findings"]["t1"]["passages"]}=={codes[0]}
    for size in [1,3]:
        fake.plan.return_value=plan(task(1,"read_facts" if size==1 else "compare_companies",
                                        codes[:size],["revenue"],year=2030))
        run=ask(codes[0]+" revenue" if size==1 else "Compare Cobalt Systems, Amber Industries and Jade Textiles revenue")
        assert run["status"]=="complete",run.get("missing")
        for kind in ["executive","detailed"]:
            export=c.post("/api/v1/runs/"+run["run_id"]+"/reports",json={"report_type":kind})
            assert export.status_code==200,export.text[:150]
            with pymupdf.open(stream=c.get(export.json()["download_url"]).content,filetype="pdf") as pdf:
                text="".join(p.get_text() for p in pdf)
                assert all(code in text for code in codes[:size])
                assert all(p.get_text().strip() for p in pdf)
