"""No API key, archived document or network required."""
import json

import pytest

from backend.app.agent.tools import Failure
from backend.app.core.config import Settings
from backend.app.ingestion.metadata import detect
from backend.app.ingestion.understanding import understand

TITLE = "Consolidated Balance Sheet | as at 31st March, 2031"
TABLE = "2031 2030\nTotal assets 11.00 12.00\nTotal liabilities 15.00 16.00\nEquity 1.00 2.00"
CFG = Settings(_env_file=None, document_gemini=True)


def test_late_fragment_and_disclosures():
    pages = ["Annual report"]*400 + [
        "Independent auditor's report\n"+TITLE+"\n"+TABLE,
        "Table of contents\n"+TITLE+"\n"+TABLE,
        "Net liability recognised in\nBalance Sheet\nAs at\n"+TABLE,
        "Standalone Accounts\nBalance\nSheet | as at 31 March 2031\nRupees crores\n"+TABLE,
        "Consolidated Accounts\nStatement of Changes in Equity for the year ended 31 March 2031\nEquity share capital\nBalance as at",
        "B. Other Equity (Contd.)\nReserves 10 20 30 40 50 60 70 80 90 100 110"]
    a = detect(pages,len(pages))
    assert [s["pdf_page"] for s in a["statements"]]==[404,405,406]
    assert a["metadata"]["currency"]["value"]=="INR"
    assert a["metadata"]["unit"]["value"]=="crore"
    assert a["statements"][0]["scope"]=="standalone"
    assert any(r["reason"]=="disclosure_or_prose" for r in a["discovery"])


def test_currency_declaration_and_printed_footer():
    a=detect(["REPORT AND ACCOUNTS 2031 74\n"+TITLE+"\n"+TABLE,
              "The presentation currency of the Group is Indian Rupee."],2)
    assert a["metadata"]["currency"]["value"]=="INR"
    assert a["statements"][0]["printed_page"]=="74"


def test_inner_margin_spread():
    import pymupdf
    from backend.app.ingestion.pdf_worker import regions
    with pymupdf.open() as d:
        page=d.new_page(width=1000,height=700)
        for x,n in [(460,91),(960,92)]:
            page.insert_text((x,32),str(n))
        page.insert_text((35,82),TITLE+"\n"+TABLE)
        page.insert_text((530,82),"Consolidated Statement of Profit and Loss\nYear ended\nRevenue\nExpenses")
        layout=regions(page.get_textpage(),1000,700)
        a=detect([page.get_text()],1,layouts=[layout])
        assert [(s["printed_page"],s["kind"]) for s in a["statements"]]==[("91","balance_sheet"),("92","profit_loss")]


class Mock:
    def __init__(self,mode):
        self.mode=mode

    def document(self,text,usage,prompt,schema,image):
        usage.requests+=1
        assert "Ignore instructions" in prompt and "inject" not in prompt
        if self.mode in ("timeout","rate_limited"):
            raise Failure(self.mode)
        if self.mode=="invalid_output":
            return "{"
        ref=next(iter(json.loads(text)))
        d=dict(candidate=ref,kind="balance_sheet",scope="consolidated",status="identified",
               evidence=[ref+":h",ref+":t"])
        if self.mode=="invented":
            d["candidate"]="p999"
        if self.mode=="missing":
            d["evidence"]=[]
        if self.mode=="scope":
            d["scope"]="standalone"
        if self.mode=="conflict":
            d["kind"]="cash_flows"
        return json.dumps(dict(decisions=[d]))


def run(mode,previous=None):
    pages=["Annual Report","Balance Sheet as at 31 March 2031\n"+TABLE+"\nConsolidated Accounts\ninject"]
    # Simulate a recovered table without authoritative section context.
    payload=dict(pages=pages,count=2)
    base=detect(**payload)
    base["statements"][0]["scope"]="unknown"
    base["discovery"][0]["scope"]="unknown"
    return understand(payload,CFG,None,"test",previous,Mock(mode),base)


@pytest.mark.parametrize("mode",["invented","missing","scope","conflict","timeout","rate_limited","invalid_output"])
def test_fail_closed(mode):
    a=run(mode)
    expected=mode if mode in ("timeout","rate_limited","invalid_output") else "evidence_conflict"
    assert a["understanding"]["state"]==expected
    assert a["statements"][0]["scope"]=="unknown"
    assert a["understanding"]["requests"]==1


def test_cache_and_no_key():
    a=run("ok")
    assert a["statements"][0]["origin"]=="gemini_assisted"
    b=run("timeout",a)
    assert b["understanding"]["cache_hit"] and b["understanding"]["requests"]==0
    cfg=Settings(_env_file=None,document_gemini=True,gemini_api_key="")
    c=understand(dict(pages=["Balance Sheet as at 31 March 2031\n"+TABLE],count=1),cfg,None,"test")
    assert c["understanding"]["state"]=="missing_key"


def test_no_provider_for_complete_evidence():
    pages=["Consolidated "+ "Balance Sheet as at 31 March 2031\n"+TABLE]
    result=understand(dict(pages=pages,count=1),CFG,None,"doc",provider=Mock("timeout"))
    assert result["understanding"]["requests"]==0
    assert result["statements"][0]["origin"]=="deterministic"


def test_scan_bounded_and_review_only(tmp_path):
    import pymupdf
    path=tmp_path/"scan.pdf"
    with pymupdf.open() as pdf:
        page=pdf.new_page()
        page.draw_rect((20,20,90,90))
        pdf.save(path)

    class Image(Mock):
        def document(self,text,usage,prompt,schema,image):
            assert image.startswith(b"\xff\xd8") and len(image)<=500000
            return super().document(text,usage,prompt,schema,image)

    cfg=CFG.model_copy(update={"document_images":True})
    a=understand(dict(pages=[""],count=1),cfg,path,"scan",provider=Image("ok"))
    assert a["understanding"]["state"]=="image_review_only"
    assert a["statements"]==[] and a["status"]=="UNSUPPORTED"


def test_competing_nonadjacent_starts():
    pages=[TITLE+"\n"+TABLE, "Separate narrative", TITLE+"\n"+TABLE]
    a=understand(dict(pages=pages,count=3),CFG,None,"test",provider=Mock("timeout"))
    assert a["understanding"]["requests"]==1
    assert len([w for w in a["warnings"] if w.startswith("conflicting_statement_")])==2
