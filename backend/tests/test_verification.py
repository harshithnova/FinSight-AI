"""Review integration uses only synthetic local reports."""
import json
import sqlite3

from fastapi.testclient import TestClient
import pymupdf
import pytest

from backend.app.core.config import Settings
from backend.app.extraction.verification import errors, reconcile
from backend.app.main import create_app


def test_accounting():
    def parts(*amounts):
        return [dict(amount_crore=v) if v else None for v in amounts]
    assert reconcile(parts("4.01","5.00","9.00"))["state"]=="pass"
    assert reconcile(parts("4.00","5.00","8.00"))["state"]=="fail"
    assert reconcile(parts("4.00",None,"8.00"))["state"]=="unresolved"
    assert reconcile(parts("3","-7","4","0"))["state"]=="pass"
    assert reconcile(parts("3","-7","4","6"))["state"]=="fail"


@pytest.mark.parametrize("field,value,issue",[
    ("currency","USD","currency_or_scale"),("unit","million","currency_or_scale"),
    ("scope","standalone","scope_or_statement"),("decoded","7","amount_mismatch")])
def test_source_checks(field,value,issue):
    meta=dict(currency="INR",unit="crore",fiscal_year=2030,period_end="2030-03-31")
    item=dict(metric="total_assets",fiscal_year=2030,amount_crore="1")
    source=dict(scope="consolidated",currency="INR",unit="crore",statement="balance_sheet",
                decoded="1",amount_crore="1")
    assert not errors(item,source,meta)
    assert errors(item,None,meta)==["missing_source"]
    assert "period" in errors(item,source,dict(meta,period_end="2030-06-30"))
    assert issue in errors(item,{**source,field:value},meta)


@pytest.fixture
def api(tmp_path):
    cfg=Settings(_env_file=None,database_path=tmp_path/"test.db",upload_dir=tmp_path/"stage",
                 document_gemini=False,gemini_api_key="")
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((30,40),"Example Limited\nAnnual Report 2029-30")
        for heading,label in [("Consolidated Statement of Profit and Loss","Total expenses"),
                              ("Consolidated notes to accounts","Total revenue from operations")]:
            p=pdf.new_page()
            p.insert_text((30,40),heading+"\nYear ended March 31, 2030\nINR crore")
            for x,y,value in [(400,100,"2030"),(500,100,"2029"),(30,130,label),
                              (400,130,"150"),(500,130,"140")]:
                p.insert_text((x,y),value)
        data=pdf.tobytes()
    with TestClient(create_app(cfg),base_url="http://127.0.0.1",client=("127.0.0.1",1)) as c:
        root="/api/v1/documents/"
        item=c.post(root+"upload",files={"file":("report.pdf",data,"application/pdf")}).json()
        path=root+item["id"]
        result=c.post(path+"/extract")
        assert result.status_code==200
        db=sqlite3.connect(cfg.database_path)
        try:
            yield c,path+"/review",db
        finally:
            db.close()


def pick(items,slot="total_expenses-2030"):
    item=next(i for i in items if i["slot"]==slot)
    return dict(slot=slot,revision=item["revision"])


def approve(*targets):
    return dict(confirm="APPROVE",targets=targets,company_code="EX",source_url="https://example.org/report.pdf")


def test_review(api):
    c,url,db=api
    assert len(c.get(url+"?state=PENDING_REVIEW").json())==20
    items=c.post(url+"/validate").json()
    first=pick(items)
    assert len(c.get(url+"?state=VALIDATED").json())==2
    assert c.get("/api/v1/facts").json()==[]
    assert c.post(url+"/approve",json={"targets":[first]}).status_code==422
    corrected=c.post(url+"/correct",json=dict(targets=[first],reason="checked row",choice=0)).json()
    assert c.post(url+"/approve",json=approve(first)).status_code==409
    target=pick(corrected)
    missing=pick(items,"total_assets-2030")
    assert c.post(url+"/approve",json=approve(target,missing)).status_code==409
    assert c.get("/api/v1/facts").json()==[]
    assert c.post(url+"/reject",json=dict(targets=[missing],reason=" ")).status_code==422
    assert c.post(url+"/reject",json=dict(targets=[missing],reason="absent")).status_code==200
    assert c.post(url+"/approve",json=approve(missing)).status_code==409
    assert db.execute("select count(*) from chunks").fetchone()[0]==0
    for _ in range(2):
        assert c.post(url+"/approve",json=approve(target)).status_code==200
    facts=c.get("/api/v1/facts?company=EX").json()
    assert len(facts)==1 and facts[0]["amount_crore"]=="150"
    assert db.execute("select count(*) from chunks").fetchone()[0]==3
    assert c.get(url+"/evidence/total_assets-2030").json()["item"]["state"]=="REJECTED"
    assert sum(x["action"]=="approve" for x in c.get(url+"/history").json())==1


def test_supplement(api):
    c,url,db=api
    items=c.post(url+"/validate").json()
    target=pick(items,"revenue_from_operations-2030")
    body=dict(targets=[target],reason="explicit total in notes",source_page=1)
    assert c.post(url+"/correct",json=body).status_code==409
    assert c.post(url+"/correct",json=dict(body,source_page=3)).status_code==200
    item=c.get(url+"/evidence/"+target["slot"]).json()["item"]
    assert item["original"]["status"]=="missing" and item["state"]=="VALIDATED"
    assert item["source"]["pdf_page"]==3 and item["source"]["amount_crore"]=="150"
    assert c.get("/api/v1/facts").json()==[]


def test_atomic_failure(api):
    c,url,db=api
    items=c.post(url+"/validate").json()
    body=approve(pick(items),pick(items,"total_expenses-2029"))
    from backend.app.db.promotion import install
    install(db)
    db.execute("""CREATE TRIGGER abort_test BEFORE INSERT ON facts WHEN NEW.period_end='2029-03-31'
                  BEGIN SELECT RAISE(ABORT,'simulated failure'); END""")
    assert c.post(url+"/approve",json=body).status_code==503
    for table in ("facts","companies","reports","candidates","reviews"):
        assert db.execute("SELECT count(*) FROM "+table).fetchone()[0]==0
    db.execute("DROP TRIGGER abort_test")
    assert c.post(url+"/approve",json=body).status_code==200
    assert len(c.get("/api/v1/facts").json())==2


def test_stale_snapshot_and_mismatch(api):
    c,url,db=api
    old=pick(c.post(url+"/validate").json())
    run=json.loads(db.execute("SELECT result FROM intake_extractions").fetchone()[0])
    target=next(x for x in run["candidates"] if x["metric"]=="total_expenses" and x["fiscal_year"]==2030)
    target["amount_crore"]="999"
    with db:
        db.execute("UPDATE intake_extractions SET result=?",(json.dumps(run),))
    assert c.post(url+"/approve",json=approve(old)).status_code==409
    c.post(url+"/validate")
    item=c.get(url+"/evidence/"+old["slot"]).json()["item"]
    assert "amount_mismatch" in item["reasons"] and item["state"]=="NEEDS_REVIEW"
    fixed=c.post(url+"/correct",json=dict(targets=[pick([item])],choice=0,reason="wrong original")).json()
    item=next(v for v in fixed if v["slot"]==old["slot"])
    assert item["state"]=="VALIDATED" and item["original"]["amount_crore"]=="999"


def test_legacy_expansion_preserves_reviews(api):
    from pathlib import Path
    from backend.app.db.promotion import install
    c,url,db=api
    ddl=(Path(__file__).parents[1]/"app/db/financial.sql").read_text(encoding="utf-8-sig")
    import re
    old=re.sub(r"CHECK[(]metric IN .*?[)][)]", "CHECK(metric IN ('revenue_from_operations','profit_for_year'))",
               ddl,count=1,flags=re.S)
    assert "total_assets" not in old
    db.executescript(old)
    db.executescript("""
        INSERT INTO companies VALUES(1,'EX','Example Limited');
        INSERT INTO reports(id,company_id,report_year,source_url,local_key,sha256,active)
            VALUES(1,1,2025,'https://example.org','old','old',1);
        INSERT INTO pages VALUES(1,1,1,'1','old');
        INSERT INTO extraction_runs(id,report_id,version,diagnostics) VALUES(1,1,'old','{}');
        INSERT INTO candidates(run_id,report_id,page_id,metric,period_end,raw_label,raw_value,
              year_header,bbox,header_bbox,unit_header,parsed_value,extraction_status,validation_reason)
            VALUES(1,1,1,'profit_for_year','2025-03-31','profit','7','2025','[]','[]','crore','7','extracted','ok');
        INSERT INTO reviews(candidate_id,decision) VALUES(1,'approve');
    """)
    before=db.execute("SELECT * FROM financial_evidence").fetchall()
    install(db)
    install(db)
    assert db.execute("SELECT * FROM financial_evidence").fetchall()==before
    assert db.execute("PRAGMA foreign_key_check").fetchall()==[]
    assert db.execute("PRAGMA foreign_keys").fetchone()[0]==1


def test_company_and_cell_tampering(api):
    c,url,db=api
    run=json.loads(db.execute("SELECT result FROM intake_extractions").fetchone()[0])
    run["company"]="Another Limited"
    candidate=next(v for v in run["candidates"] if v["metric"]=="total_expenses" and v["fiscal_year"]==2030)
    candidate["evidence"][0]["bbox"][0]+=5
    with db:
        db.execute("UPDATE intake_extractions SET result=?",(json.dumps(run),))
    items=c.post(url+"/validate").json()
    item=next(x for x in items if x["slot"]=="total_expenses-2030")
    assert {"report_identity","evidence_mismatch"} <= set(item["reasons"])
    assert c.post(url+"/approve",json=approve(pick(items))).status_code==409
    assert c.get("/api/v1/facts").json()==[]
