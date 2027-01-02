"""Unseen layouts, synthetic cells and offline provider."""
from backend.app.extraction.layout import Cell
from backend.app.extraction.tables import cells, columns
from backend.app.extraction.verification import liabilities
from backend.app.extraction.staged import assemble
from backend.app.ingestion.metadata import statement, detect, printed
from backend.app.core.config import Settings


def line(*values):
    return [Cell(v,(x,0,x+15,10)) for x,v in zip((5,220,330),values) if v]


def test_integrated_title_plural_statement_and_page():
    assert detect(["Annual Integrated Report\n2031-32"],1)["metadata"]["document_type"]["value"]=="annual_report"
    assert printed("23\nIntegrated Annual Report")=="23"
    body="Consolidated Statements of Profit and Loss\nYear ended\nRevenue\nTotal expenses"
    assert statement({"region":"full"},body,None,[],[],1)[0]["scope"]=="consolidated"


def test_facing_grid_requires_matching_spread():
    prior=dict(region="left",pdf_page=7,scope="consolidated",kind="cash_flows")
    body="2031 2032 Financing activities net cash "+" 1 2"*6
    assert statement({"region":"right"},body,None,[prior],[],7)[0]["method"]=="facing_table"
    assert not statement({"region":"right"},body,None,[prior],[],8)


def grid(label,kind):
    rows=[line("", "Year ended March","Year ended March"),line("","31, 2031","31, 2032"),
          line(label,"(10)","12")]
    s=dict(kind=kind,scope="consolidated",pdf_page=5,printed_page="3",region="right")
    assert not columns([line("Convenience translation")]+rows,2032)
    return list(cells(rows,s,2032,"INR","million"))


def test_split_columns_and_cash_reference():
    a,b=grid("Net cash flows used in investing activities - [B]","cash_flows")
    assert a["amount_crore"]=="-1.0" and b["fiscal_year"]==2032
    assert "March" in b["year_header"]


def test_only_unique_matching_sources_derive():
    a=grid("Total assets","balance_sheet")[1]
    b=grid("Total equity (A)","balance_sheet")[0]
    b=dict(b,fiscal_year=2032,year_header=a["year_header"])
    args=dict(year=2032,unit="million")
    result,=liabilities([a,b],args)
    assert result["amount_crore"]=="2.2" and result["inputs"]==[a,b]
    for group in ([a],[a,a,b],[a,dict(b,unit="lakh")],[a,dict(b,fiscal_year=2031)],[a,b,result]):
        assert not list(liabilities(group,args))


def test_alternative_requires_selection():
    class Provider:
        def document(self,text,usage,prompt,schema):
            assert "Operating revenue" in text
            return '{"cell_ids":["cell_0"]}'
    group=grid("Operating revenue","profit_loss")
    cfg=Settings(_env_file=None,document_gemini=False)
    assert not any(c["selected"] for c in assemble(group,2032,cfg)[0])
    assert sum(bool(c["selected"]) for c in assemble(group,2032,cfg,Provider())[0])==1


def test_bounded_preview_and_neighbor_context(monkeypatch):
    from backend.app.ingestion import understanding

    class Provider:
        def document(self,text,usage,prompt,schema,image):
            assert "Total expenses" in text and image==b"preview"
            usage.requests+=1
            return '{"cell_ids":["cell_0"]}'

    monkeypatch.setattr(understanding,"preview",lambda path,page:b"preview")
    cfg=Settings(_env_file=None,document_images=True,gemini_model="gemini-test")
    group=grid("Operating revenue","profit_loss")
    group[0]["glyph_recovered"]=True
    other=dict(grid("Total expenses","profit_loss")[0],pdf_page=6)
    _,usage=assemble(group+[other],2032,cfg,Provider(),"synthetic")
    assert usage["requests"]==1 and usage["image_page"]==5 and usage["state"]=="selected"
