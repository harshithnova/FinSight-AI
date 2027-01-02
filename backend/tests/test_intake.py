"""Private intake only. All files and databases are synthetic and temporary."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import sqlite3

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.db.connection import connect
from backend.app.db.library import initialize
from backend.app.ingestion import intake
from backend.app.ingestion.metadata import detect
from backend.app.main import create_app

URL = "/api/v1/documents"
COVER = "Orchard Systems Limited\nAnnual Report 2024-25"
PL = "Consolidated Statement of Profit and Loss\nINR crore\nYear ended 31 March 2025\n2024\nRevenue\nExpenses"


def pdf(*texts, password=False):
    with pymupdf.open() as doc:
        for text in texts:
            page = doc.new_page()
            if text:
                page.insert_text((35,35),text)
            else:
                page.draw_rect((40,40,500,600),fill=(.1,.2,.3))
        if password:
            return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner",user_pw="test")
        return doc.tobytes()


@pytest.fixture
def api(tmp_path):
    cfg = Settings(_env_file=None, database_path=tmp_path/"test.db",upload_dir=tmp_path/"intake")
    with connect(cfg.database_path) as db:
        initialize(db)
        intake.initialize(db)
        intake.initialize(db)
        with db:
            db.execute("INSERT INTO companies VALUES(1,'AA','Existing Limited')")
    with TestClient(create_app(cfg),base_url="http://127.0.0.1",client=("127.0.0.1",1)) as client:
        yield client,cfg


def send(api,data,name="different company FY2001.pdf"):
    return api[0].post(URL+"/upload",files={"file":(name,data,"application/pdf")})


def test_upload(api):
    c,cfg = api
    data = pdf(COVER,PL)
    response=send(api,data)
    assert response.status_code==201,response.text
    item=response.json()
    assert item["sha256"]==hashlib.sha256(data).hexdigest()
    assert item["status"]=="PENDING_REVIEW" and item["page_count"]==2
    assert "storage_key" not in item and str(cfg.upload_dir) not in response.text
    assert item["metadata"]["company"]["value"]=="Orchard Systems Limited"
    assert item["metadata"]["fiscal_year"]["value"]==2025
    assert item["metadata"]["period_end"]["value"]=="2025-03-31"
    assert item["metadata"]["currency"]["value"]=="INR"
    assert item["metadata"]["unit"]["value"]=="crore"
    assert item["statements"][0]["pdf_page"]==2
    path=URL+"/"+item["id"]
    assert c.get(path).json()==item
    assert c.get(path+"/status").json()["review_required"]
    assert PL.splitlines()[0]==c.get(path+"/evidence").json()["statements"][0]["text"]
    again=send(api,data,"another.pdf")
    assert again.status_code==200 and again.json()["duplicate"] and again.json()["id"]==item["id"]
    assert c.get(URL).json()==[item]
    with connect(cfg.database_path) as db:
        assert db.execute("SELECT * FROM companies").fetchall()==[(1,"AA","Existing Limited")]
        assert db.execute("SELECT count(*) FROM intake_pages").fetchone()==(2,)
        for table in ("pages","reports","chunks","chunks_fts"):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone()==(0,)
        assert not db.execute("pragma foreign_key_check").fetchall()
    assert c.get("/api/v1/facts").json()==[]


def test_race(api):
    data=pdf(COVER,PL)
    with ThreadPoolExecutor(2) as pool:
        responses=list(pool.map(lambda _:send(api,data),range(2)))
    assert sorted(r.status_code for r in responses)==[200,201]
    assert len(list(api[1].upload_dir.iterdir()))==1


@pytest.mark.parametrize("name,data,status",[
    ("a.txt",b"test",415),("../bad.pdf",b"test",422),("a.pdf",b"",422),
    ("a.pdf",b"not a pdf",422),("a.pdf",b"%PDF-1.7 corrupt %%EOF",422),
    ("a.pdf",b"%PDF-1.7 truncated",422)])
def test_reject(api,name,data,status):
    assert send(api,data,name).status_code==status
    assert not api[0].get(URL).json() and not list(api[1].upload_dir.glob("*"))


def test_limits(api):
    api[1].max_pdf_bytes=50
    assert send(api,b"x"*100).status_code==413
    assert send(api,b"x"*20000).status_code==413
    assert api[0].get(URL+"/invalid").status_code==422
    assert api[0].get(URL+"/"+"0"*32).status_code==404
    assert api[0].get(URL,headers={"Origin":"https://example.org"}).status_code==403
    assert api[0].post(URL+"/upload",json={}).status_code==415


@pytest.mark.parametrize("text,password,warning",[
    ("",False,"image_only_or_unreadable_text"),(COVER,True,"encrypted"),
    ("Invoice for non annual service payment",False,"annual_report_not_established")])
def test_unsupported(api,text,password,warning):
    item=send(api,pdf(text,password=password)).json()
    assert item["status"]=="UNSUPPORTED" and warning in item["warnings"]


@pytest.mark.parametrize("date",["2024-25","2024-2025","FY2025","FY 2024-25","Year ended 31 March 2025",
                                  "Financial year ended March 31, 2025"])
def test_dates(date):
    assert detect(["Annual Report\n"+date],1)["metadata"]["fiscal_year"]["value"]==2025


def test_ambiguity():
    result=detect([COVER+"\nOther Holdings Limited\nFY2023"],1)
    assert result["status"]=="PENDING_REVIEW"
    for field in ("company","fiscal_year"):
        assert result["metadata"][field]["value"] is None
        assert len(result["metadata"][field]["candidates"])==2
    assert "missing_unit" in result["warnings"] and "no_consolidated_statement" in result["warnings"]


@pytest.mark.parametrize("title,signal",[
    ("Balance Sheet","Assets"),("Statement of Profit and Loss","Revenue"),
    ("Cash Flow Statement","Operating activities"),("Statement of Changes in Equity","Equity share capital")])
def test_statements(title,signal):
    page="Standalone "+title+"\nParticulars\n"+signal
    result=detect([COVER,"Contents\n"+PL,"Independent Auditor's Report\n"+PL,page],4)
    assert [(x["pdf_page"],x["scope"]) for x in result["statements"]]==[(4,"standalone")]


def test_cleanup(api):
    with connect(api[1].database_path) as db:
        db.execute("CREATE TRIGGER inject BEFORE INSERT ON intake_pages BEGIN SELECT RAISE(ABORT,'test'); END")
    assert send(api,pdf(COVER)).status_code==503
    assert not list(api[1].upload_dir.iterdir())
    assert not api[0].get(URL).json()


def test_finance():
    assert detect(["Orchard Bank Limited\nAnnual Report FY2025"],1)["status"]=="UNSUPPORTED"


def test_low_page_budget(api):
    api[1].upload_max_pages=1
    response=send(api,pdf(COVER,PL)).json()
    assert response["status"]=="UNSUPPORTED" and "parser_limit" in response["warnings"]


def test_timeout(api,monkeypatch):
    def timeout(*args,**kwargs):
        raise intake.subprocess.TimeoutExpired("test",1)
    monkeypatch.setattr(intake.subprocess,"run",timeout)
    result=send(api,pdf(COVER)).json()
    assert result["status"]=="FAILED" and "parser_timeout" in result["warnings"]


def test_missing_metadata():
    info=detect(["Annual Report\nFinancial information"],1)
    assert info["status"]=="PENDING_REVIEW"
    assert info["metadata"]["company"]["confidence"]=="UNKNOWN"
    assert info["metadata"]["currency"]["value"] is None


def test_report_year_beats_comparative():
    result=detect([COVER,PL.replace("2025","2024")],2)
    assert result["metadata"]["fiscal_year"]["value"]==2025
    assert result["metadata"]["period_end"]["value"] is None
    assert "period_conflict" in result["warnings"]


def test_no_multipart_bypass(api):
    c,cfg=api
    cfg.max_pdf_bytes=100
    headers={"Content-Type":"multipart/form-data; boundary=abc"}
    response=c.post(URL+"/upload",headers=headers,content=iter([b"--abc\\r\\n"+b"x"*20000]))
    assert response.status_code==413
    assert c.post(URL+"/upload",files=[("file",("a.pdf",b"a")),("file",("b.pdf",b"b"))]).status_code==422


def test_empty_page(api):
    with pymupdf.open() as doc:
        doc.new_page()
        assert send(api,doc.tobytes()).status_code==422


def test_actual_raster(api):
    with pymupdf.open() as doc:
        page=doc.new_page()
        pixels=pymupdf.Pixmap(pymupdf.csRGB,pymupdf.IRect(0,0,100,100),False)
        pixels.clear_with(127)
        page.insert_image(page.rect,pixmap=pixels)
        item=send(api,doc.tobytes()).json()
        assert item["readable_text"] is False and item["status"]=="UNSUPPORTED"


def test_comparative_year_is_not_primary():
    fields=detect([COVER,"Previous period FY2024"],2)["metadata"]
    assert fields["fiscal_year"]["value"]==2025
    assert len(fields["fiscal_year"]["candidates"])==2


def test_inherited_scope():
    result=detect([COVER,"Independent Auditor's Report\nStandalone Financial Statements",
                   "Balance Sheet\nAs at March 31\nAssets\nLiabilities"],3)
    statement=result["statements"][0]
    assert statement["scope"]=="standalone" and statement["scope_page"]==2
    assert statement["confidence"]=="MEDIUM"
def test_filing_and_rounding():
    pages = ["STOCK. EXG/ AG/ 2030-31", "Integrated Annual Report 2029‑30",
             "Life cycle study for financial year 2021-22",
             "Consolidated Statement of Profit and Loss\nYear ended 30.06.2030\nRevenue\nExpenses",
             "Presented in INR and all values are rounded-off to the nearest lakhs"]
    fields = detect(pages,len(pages))["metadata"]
    assert [fields[k]["value"] for k in ("fiscal_year","period_end","unit","currency")] == [
        2030,"2030-06-30","lakh","INR"]
    assert fields["fiscal_year"]["candidates"][0]["text"] == pages[1]
    assert len(fields["fiscal_year"]["candidates"][0]["supporting"]) == 2


def test_comparatives_and_notes():
    table = "Consolidated Statement of Profit and Loss\nYear ended March 31, {}\nExpenses"
    pages = [COVER,table.format(2024),table.format(2025),
             "Notes to the Consolidated Financial Statements\nBalance Sheet\nAs at\nDeferred tax assets",
             "Contents\n"+PL, "Independent Auditor's Report\n"+PL]
    result = detect(pages,len(pages))
    assert result["metadata"]["period_end"]["value"]=="2025-03-31"
    assert "alternative_period_end" in result["warnings"]
    assert [s["pdf_page"] for s in result["statements"]]==[2,3]
    assert "missing_standalone_balance_sheet" in result["warnings"]


def test_spread(api):
    with pymupdf.open() as doc:
        p=doc.new_page(width=1100,height=800)
        for i in range(16):
            p.insert_text((60+i*30,30),"Nav")
        p.insert_text((30,770),"68")
        p.insert_text((1050,770),"69")
        p.insert_text((40,80),"Standalone Balance Sheet\nAs at\nAssets\nLiabilities")
        p.insert_text((600,80),"Standalone Statement of\nProfit and Loss\nYear ended\nExpenses")
        item=send(api,doc.tobytes()).json()
    assert [(s["region"],s["printed_page"],s["kind"]) for s in item["statements"]]==[
        ("left","68","balance_sheet"),("right","69","profit_loss")]
    assert all(s["bbox"] for s in item["statements"])


@pytest.mark.parametrize("title,body",[
    ("Statement of Changes in Equity","Particulars\nEquity share capital\nOther equity"),
    ("Statement of Cash Flows","Particulars\nYear ended\nFinancing activities")])
def test_following_table(title,body):
    pages=["Consolidated "+title+"\n"+body,title+" (Contd.)\n"+body,body,"Notes\nAccounting policies",body]
    pages[1]="Consolidated "+pages[1]
    hits=detect(pages,len(pages))["statements"]
    assert [s["pdf_page"] for s in hits]==[1,2,3]
    assert hits[-1]["method"]=="adjacent_table"


def test_reprocess(api):
    from backend.app.ingestion.reprocess import reprocess
    data=pdf(COVER,PL)
    uid=send(api,data).json()["id"]
    with connect(api[1].database_path) as db:
        db.row_factory=sqlite3.Row
        with db:
            db.execute("UPDATE intake_documents SET version='old', analysis='{}'")
        for _ in range(2):
            assert reprocess(db,api[1],uid,persist=True)["statements"]
        assert db.execute("SELECT analysis FROM intake_analysis_history").fetchall()[0][0]=="{}"
        assert db.execute("SELECT count(*) FROM intake_analysis_history").fetchone()[0]==1
        with db:
            db.execute("UPDATE intake_documents SET sha256='changed'")
        with pytest.raises(ValueError,match="integrity"):
            reprocess(db,api[1],uid,persist=True)
