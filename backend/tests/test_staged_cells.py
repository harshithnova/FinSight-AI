"""Synthetic financial statements. No live services or production database."""
import json
import sqlite3

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app
from backend.app.extraction.layout import Cell
from backend.app.extraction.staged import assemble
from backend.app.extraction.tables import normalize, cells, metric

CFG = Settings(_env_file=None, gemini_api_key="")
S = dict(kind="profit_loss",scope="consolidated",pdf_page=2,printed_page="47",region="left")


def line(*values):
    return [Cell(v,(x,1,x+10,9)) for x,v in zip((5,200,400,500),values) if v]


def sample():
    rows=[line("Notes",None,"2028-29","FY2030"),line("Revenue from"),
          line("operations","11","(1,23,456.07)","5,678"),
          line("Profit before exceptional items and tax",None,"20","30"),
          line("Profit for the year attributable to owners",None,"99","99"),
          line("Profit for the year (I)",None,"0","1,00")]
    return list(cells(rows,S,2030,"INR","crore"))


@pytest.mark.parametrize("raw,unit,expected",[
    ("(1,23,456.78)","crore","-123456.78"),("0","crore","0"),
    ("-12.15","lakh","-0.1215"),("INR 12,345.678","million","1234.5678")])
def test_amount(raw,unit,expected):
    assert normalize(raw,"INR",unit)==expected


@pytest.mark.parametrize("raw,currency,unit",[("1,00","INR","crore"),("-","INR","lakh"),
    ("123","USD","million"),("111","INR",None)])
def test_invalid(raw,currency,unit):
    with pytest.raises(ValueError):
        normalize(raw,currency,unit)


def test_year_evidence_and_scope():
    found=sample()
    assert len(found)==4 and found[0]["amount_crore"]=="-123456.07"
    assert found[0]["fiscal_year"]==2029 and found[0]["year_header"]=="2028-29"
    assert found[0]["raw_label"]=="Revenue from\noperations" and found[0]["bbox"][0]==400
    assert found[1]["amount_crore"]=="5678" and found[1]["printed_page"]=="47"
    assert found[2]["amount_crore"]=="0" and found[3]["amount_crore"] is None
    out,_=assemble(found,2030,CFG)
    assert len(out)==20 and sum(x["status"]=="invalid" for x in out)==1
    assert not list(cells([line("Revenue from operations",None,"10","12")],S,2030,"INR","crore"))
    assert not list(cells([line("Standalone",None,"2029","2030"),line("Total expenses",None,"1","2")],
                          S,2030,"INR","crore"))
    assert not metric("Total equity and liabilities","balance_sheet")
    assert not metric("Profit before exceptional items and tax","profit_loss")
    assert not metric("Net cash used in investing activities","balance_sheet")
    assert metric("Net cash flows from / (used in) operating activities (A)","cash_flows")=="operating_cash_flow"


@pytest.mark.parametrize("reply,expected",[
    ('{"cell_ids":["cell_1"]}',"pending_review"),('{"cell_ids":["cell_999"]}',"ambiguous"),
    ('{"cell_ids":["cell_0","cell_1"]}',"ambiguous"),("bad","ambiguous"),
    ('{"cell_ids":["cell_0"],"value":5}',"ambiguous")])
def test_selection(reply,expected):
    class Provider:
        def document(self,text,usage,prompt,schema):
            assert "amount_crore" not in text and "raw_value" not in text
            usage.requests+=1
            return reply
    item=sample()[0]
    second=dict(item,decoded="27",raw_value="27",amount_crore="27",row=7)
    out,usage=assemble([item,second],2030,CFG,Provider())
    selected=next(x for x in out if x["evidence"])
    assert selected["status"]==expected and usage["requests"]==1
    assert selected["amount_crore"]==("27" if expected=="pending_review" else None)


def test_isolated_api(tmp_path):
    cfg=Settings(_env_file=None,database_path=tmp_path/"test.db",upload_dir=tmp_path/"stage",
                 document_gemini=False,gemini_api_key="")
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((30,40),"Example Limited\nAnnual Report 2029-30")
        p=pdf.new_page()
        p.insert_text((30,40),"Consolidated Statement of Profit and Loss\nYear ended March 31, 2030\nINR crore")
        for x,y,value in [(400,100,"2030"),(500,100,"2029"),(30,130,"Revenue from operations"),
                          (400,130,"150"),(500,130,"140")]:
            p.insert_text((x,y),value)
        data=pdf.tobytes()
    with TestClient(create_app(cfg),base_url="http://127.0.0.1",client=("127.0.0.1",1)) as api:
        root="/api/v1/documents/"
        item=api.post(root+"upload",files={"file":("neutral.pdf",data,"application/pdf")}).json()
        url=root+item["id"]
        assert api.get(url+"/candidates").status_code==404
        result=api.post(url+"/extract")
        assert result.status_code==200,result.text[:120]
        assert result.json()==api.post(url+"/extract").json()==api.get(url+"/candidates").json()
        assert {c["amount_crore"] for c in result.json()["candidates"]}=={"150","140",None}
    db=sqlite3.connect(cfg.database_path)
    try:
        assert db.execute("select count(*) from intake_extractions").fetchone()[0]==1
        for table in ("facts","companies","reports","chunks"):
            if db.execute("select 1 from sqlite_master where name=?",(table,)).fetchone():
                assert db.execute("select count(*) from "+table).fetchone()[0]==0
    finally:
        db.close()
