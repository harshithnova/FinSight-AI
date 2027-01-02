"""Run with python -m frontend.tests.documents against the local UI.
Intercept every API request and use an isolated FastAPI app with synthetic PDFs.
"""
from pathlib import Path
import tempfile
from urllib.parse import urlsplit

import pymupdf
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from backend.app.core.config import Settings
from backend.app.main import create_app


def example():
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((30,40),"Example Limited\nAnnual Report 2029-30")
        page=pdf.new_page()
        page.insert_text((30,40),"Consolidated Statement of Profit and Loss\nYear ended March 31, 2030\nINR crore")
        for x,y,t in [(400,100,"2030"),(500,100,"2029"),(30,130,"Total expenses"),
                      (400,130,"150"),(500,130,"140"),(30,160,"Revenue from operations"),
                      (400,160,"230"),(500,160,"210")]:
            page.insert_text((x,y),t)
        return pdf.tobytes()


def check(page,api,folder):
    def intercept(route):
        r=route.request
        url=urlsplit(r.url)
        headers={k:v for k,v in r.headers.items() if k in ("content-type","origin")}
        res=api.request(r.method,url.path+"?"+url.query,content=r.post_data_buffer,headers=headers)
        route.fulfill(status=res.status_code,body=res.content,headers={
            "access-control-allow-origin":"http://localhost:3000",
            "content-type":res.headers.get("content-type","application/json")})
    page.context.route("**/api/v1/**",intercept)
    page.set_default_timeout(30000)
    expect.set_options(timeout=18000)
    page.on("pageerror",lambda err:print(str(err)[:120],flush=True))
    page.goto("http://localhost:3000/documents")
    button=lambda name: page.get_by_role("button",name=name,exact=True)
    file=page.locator("input[type=file]")
    expect(page.get_by_text("Upload a report to start",exact=False)).to_be_visible()
    file.set_input_files(dict(name="bad.pdf",mimeType="application/pdf",buffer=b"bad"))
    expect(page.locator(".docs [role=alert]")).to_contain_text("PDF header")
    payload=example()
    file.set_input_files(dict(name="sample.pdf",mimeType="application/pdf",buffer=payload))
    expect(page.get_by_text("Upload complete",exact=False)).to_be_visible(timeout=30000)
    page.locator(".dropZone").evaluate("""(el,bytes)=>{
        const dt=new DataTransfer();
        dt.items.add(new File([new Uint8Array(bytes)],"second.pdf",{type:"application/pdf"}));
        el.dispatchEvent(new DragEvent("drop",{dataTransfer:dt,bubbles:true}));
    }""",list(payload))
    expect(page.get_by_text("Already uploaded",exact=False)).to_be_visible()
    expect(page.locator(".register tbody tr")).to_have_count(1)
    page.get_by_role("searchbox").fill("Nobody")
    expect(page.get_by_text("No matching reports",exact=False)).to_be_visible()
    page.get_by_role("searchbox").fill("")
    page.get_by_label("Document status").select_option("Reviewed")
    expect(page.get_by_text("No matching reports",exact=False)).to_be_visible()
    page.get_by_label("Document status").select_option("Extract")
    page.get_by_role("link",name="Extract").click()
    button("Extract financials").click()
    button("Validate").click()
    expect(page.get_by_text("Validation complete.")).to_be_visible(timeout=30000)
    expect(page.locator(".sourceBox")).to_contain_text("230")
    button("Revalidate").click()
    expect(button("Revalidate")).to_be_enabled(timeout=30000)
    url=page.get_by_role("link",name="PDF page 2").get_attribute("href")
    assert api.get(urlsplit(url).path).content==payload
    button("Correct").click()
    page.locator("dialog[open] select").first.select_option("0")
    page.locator("dialog[open] textarea").fill("Rechecked source")
    button("Correct and revalidate").click()
    expect(page.get_by_text("Correction revalidated.",exact=False)).to_be_visible(timeout=30000)
    button("Approve").click()
    button("Cancel").click()
    assert api.get("/api/v1/facts").json()==[]
    button("Approve").click()
    page.get_by_label("Company code").fill("EX")
    page.get_by_label("Official report URL").fill("https://example.org/report.pdf")
    confirm=button("Confirm approval")
    confirm.click()
    assert api.get("/api/v1/facts").json()==[]
    page.get_by_role("checkbox",name="I checked",exact=False).check()
    confirm.click()
    expect(page.get_by_text("Approval recorded.")).to_be_visible(timeout=30000)
    assert len(api.get("/api/v1/facts").json())==1
    for year in (2030,2029):
        page.get_by_label("Select Total expenses FY"+str(year)).check()
    button("Approve selected (2)").click()
    page.get_by_role("checkbox",name="I checked",exact=False).check()
    confirm.click()
    expect(page.locator("dialog[open]")).to_have_count(0,timeout=30000)
    assert len(api.get("/api/v1/facts").json())==3
    button("Revenue from operations FY2029 Validated").click()
    button("Reject").click()
    page.locator("dialog[open] textarea").fill("Synthetic rejection")
    button("Reject fact").click()
    expect(page.get_by_text("Rejection recorded.")).to_be_visible(timeout=30000)
    button("History").click()
    expect(page.get_by_text("Synthetic rejection")).to_be_visible()
    page.keyboard.press("Escape")
    page.reload()
    expect(button("Revenue from operations FY2029 Rejected")).to_be_visible()
    for width in [1440,1024,390,375]:
        page.set_viewport_size({"width":width,"height":850})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),width
    page.locator(".back").click()
    expect(page.get_by_text("4 / 20 reviewed")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    review=urlsplit(url).path.removesuffix("/pdf")+"/review"
    assert len(api.get(review).json())==16
    assert len(api.get(review+"?include_final=true").json())==20
    assert len(api.get(review+"?state=APPROVED").json())==3
    assert api.get(urlsplit(url).path,headers={"Origin":"https://outside.example"}).status_code==403
    page.set_viewport_size({"width":1440,"height":900})
    page.goto("http://localhost:3000/")
    expect(page.locator(".companyChoices input")).to_be_checked()
    expect(page.locator(".highlight")).to_contain_text("Example Limited")
    button("Clear selection").click()
    expect(page.locator(".highlight")).to_have_count(0)
    button("Select all").click()
    page.get_by_label("Fiscal year").select_option("2029")
    page.reload()
    expect(page.get_by_label("Fiscal year")).to_have_value("2029")
    expect(page.locator(".companyChoices input")).to_be_checked()
    # Deliberately damage only the temporary fixture to verify the digest guard.
    fixture=api.app.state.settings.upload_dir
    assert fixture.is_absolute() and fixture.parent==Path(folder)
    next(fixture.glob("*.pdf")).write_bytes(b"invalid")
    assert api.get(urlsplit(url).path).status_code==409
    print("PASS isolated upload, duplicate, filtering, extraction, validation, evidence, correction, confirmation, approval, bulk, rejection, history, responsive")


with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    cfg=Settings(_env_file=None,database_path=Path(folder)/"test.db",upload_dir=Path(folder)/"pdf",
                 document_gemini=False,gemini_api_key="")
    with TestClient(create_app(cfg),base_url="http://127.0.0.1",client=("127.0.0.1",1)) as local:
        browser=pw.chromium.launch(channel="chromium")
        check(browser.new_page(service_workers="block"),local,folder)
        browser.close()
