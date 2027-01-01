"""Local end-to-end publication checks using existing saved research."""
from pathlib import Path
import tempfile
from playwright.sync_api import sync_playwright, expect

ROOT = "http://localhost:3000"
API = "http://127.0.0.1:8000/api/v1/"
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chromium")
    p = browser.new_page(viewport={"width":1366,"height":768}, service_workers="block")
    p.set_default_timeout(20000)
    calls = []
    def guard(route):
        if route.request.method == "POST":
            calls.append(route.request.url)
            if not route.request.url.endswith("/reports"):
                return route.abort()
        route.continue_()
    p.context.route("**/api/v1/research",guard)
    p.context.route("**/runs/*/reports",guard)
    history=p.request.get(API+"runs").json()
    full=next(r for r in history if r["documents"] and r["status"]=="complete")
    partial=next(r for r in history if r["status"]=="partial")
    def shot(name):
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        p.screenshot(path=str(Path(tempfile.gettempdir())/(name+".png")))
    p.route("**/api/v1/research-reports",lambda route:route.fulfill(json=[]))
    p.goto(ROOT+"/reports")
    expect(p.locator(".empty")).to_contain_text("No research reports")
    p.unroute("**/api/v1/research-reports")
    p.goto(ROOT+"/research?id="+partial["run_id"])
    expect(p.get_by_text("Partial research.",exact=False)).to_be_visible()
    p.goto(ROOT+"/research?id="+full["run_id"])
    pending = []
    p.route("**/runs/*/reports",lambda route:pending.append(route),times=1)
    p.get_by_text("Generate report",exact=True).click()
    expect(p.get_by_text("Preparing PDF",exact=False)).to_be_disabled()
    for _ in range(100):
        if pending:
            break
        p.wait_for_timeout(50)
    pending[0].fulfill(status=503,json={})
    retry=p.get_by_text("Retry report",exact=True)
    retry.focus()
    p.keyboard.press("Enter")
    p.get_by_text("Preview report",exact=True).wait_for()
    p.get_by_label("Report format").select_option("detailed")
    p.get_by_text("Generate report",exact=True).click()
    p.get_by_text("Preview report",exact=True).click()
    p.locator("object").wait_for()
    p.wait_for_timeout(800)
    shot("pubpreview")
    with p.expect_download() as download:
        p.get_by_text("Download PDF",exact=True).click(no_wait_after=True)
    assert download.value.path().read_bytes().startswith(b"%PDF")
    p.locator("aside a[href='/reports']").click()
    p.locator(".pubRow").first.wait_for()
    shot("publibrary")
    p.get_by_label("Filter format").select_option("executive")
    p.get_by_label("Search reports").fill("INFY")
    p.set_viewport_size({"width":375,"height":812})
    p.locator(".pubRow").first.wait_for()
    shot("pubmobile")
    p.get_by_text("Open original research",exact=True).first.click()
    p.get_by_label("Report format").wait_for()
    assert all(url.endswith("/reports") for url in calls)
    print("PASS publication navigation, formats, empty, partial, retry, preview, download, mobile",len(calls))
    browser.close()
