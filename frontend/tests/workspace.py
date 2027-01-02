"""Run with Python Playwright against both local dev servers. Every POST is intercepted."""
from playwright.sync_api import sync_playwright, expect

ROOT = "http://localhost:3000"
API = "http://127.0.0.1:8000/api/v1/"


def check(page):
    page.set_default_timeout(15000)
    posts = []
    fixture = {}
    faults = []

    def intercept(route):
        if route.request.method == "POST":
            posts.append(route.request.post_data_json)
            if fixture.get("error"):
                return route.fulfill(status=422, json={})
            return route.fulfill(json=fixture["answer"])
        route.continue_()

    page.context.route("**/*", intercept)
    page.on("pageerror", lambda e: faults.append(str(e)))
    history = page.request.get(API+"runs").json()
    saved = next(r for r in history if r["status"]=="complete" and r["documents"])
    run = page.request.get(API+"runs/"+saved["run_id"]).json()
    partial = next(r for r in history if r["status"]=="partial")
    data = page.request.get(API+"compare?companies=TCS,INFY&fiscal_year=2025").json()

    def go(path, locator):
        page.goto(ROOT+path, timeout=60000)
        page.locator(locator).first.wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), path

    go("/",".companyChoices")
    expect(page.locator(".highlight")).to_have_count(0)
    page.get_by_role("button",name="Select all",exact=True).click()
    count=page.locator(".companyChoices label").count()
    expect(page.locator(".highlight")).to_have_count(count)
    page.get_by_role("button",name="Clear selection",exact=True).click()
    for code in ("INFY","TCS"):
        page.locator(".companyChoices label").filter(has_text=code).locator("input").check()
    expect(page.locator(".highlight")).to_have_count(2)
    for width in [1920,1440,1366,1280,1024,768,390,375]:
        page.set_viewport_size({"width":width,"height":{1920:1080,1366:768,1280:800,1024:768,768:1024,390:844,375:812}.get(width,900)})
        for path, locator in [("/",".plotButton"),("/compare",".plotButton"),("/research","textarea"),
                              ("/library",".passage"),("/history",".historyItem"),
                              ("/research?id="+saved["run_id"],"summary")]:
            go(path,locator)
            if path in ["/","/compare"]:
                assert page.locator(".plotButton").count()==4
                assert page.evaluate("""()=>{const xs=[...document.querySelectorAll('.plotButton b')].map(x=>x.getBoundingClientRect());
                     return xs.every((x,i)=>x.left>=0&&x.right<=innerWidth&&xs.every((y,j)=>i===j||x.right<=y.left||y.right<=x.left||x.bottom<=y.top||y.bottom<=x.top))}"""), (width,path)
        print("responsive",width,flush=True)

    page.get_by_label("Open navigation").click()
    page.locator("dialog[open] nav").get_by_text("Compare", exact=True).click()
    page.locator(".plotButton").first.wait_for()
    page.locator(".plotButton").first.focus()
    page.keyboard.press("Enter")
    expect(page.locator("dialog[open]")).to_contain_text("Original label")
    page.keyboard.press("Escape")
    expect(page.locator(".plotButton").first).to_be_focused()
    page.set_viewport_size({"width":1440,"height":960})
    page.go_back()
    page.go_forward()
    page.reload()
    page.get_by_role("button",name="System status").click()
    expect(page.locator("dialog[open]")).to_contain_text("SQLite")
    page.keyboard.press("Escape")
    page.keyboard.press("Control+k")
    page.locator("dialog[open] input").fill("document")
    page.keyboard.press("Enter")
    expect(page).to_have_url(ROOT+"/library")
    page.keyboard.press("Control+k")
    page.keyboard.press("Escape")
    expect(page.locator("dialog[open]")).to_have_count(0)
    for href in ["/","/research","/library","/history","/compare"]:
        page.locator("aside a[href='"+href+"']").click()
        expect(page.locator("aside [aria-current]")).to_have_attribute("href",href)
    page.get_by_label("Chart metric").select_option("revenue_growth")
    expect(page.locator(".plotButton")).to_have_count(2)
    for row in data["rows"]:
        label = row["company"]+" Revenue growth FY2025 "+row["metrics"]["revenue_growth"]["display"]+"%"
        btn = page.locator(".plotButton[aria-label^='"+label+"']")
        btn.click()
        expect(page.locator("dialog[open]")).to_contain_text("Calculation")
        expect(page.locator("dialog[open] .source")).to_have_count(2)
        page.keyboard.press("Escape")
    page.locator(".companyChoices label").filter(has_text="TCS").locator("input").uncheck()
    page.get_by_label("Chart metric").select_option("revenue_growth")
    expect(page.locator(".plotButton")).to_have_count(1)
    page.get_by_label("Fiscal year").select_option("2024")
    expect(page.locator(".notice").first).to_contain_text("Partial coverage")
    assert page.locator("option[value='2023']").count()==0
    page.get_by_label("Chart metric").select_option("revenue_growth")
    expect(page.locator(".empty")).to_contain_text("No values")
    go("/library",".passage")
    page.get_by_label("Company",exact=True).select_option("INFY")
    page.get_by_label("Report year").select_option("2025")
    page.locator("#terms").fill('"foreign exchange"')
    page.locator("#terms").press("Enter")
    link=page.locator("article a[href*='#page=']").first
    link.wait_for()
    expect(page.locator("mark").first).to_be_visible()
    assert "/reports/1/pdf#page=" in link.get_attribute("href")
    assert page.request.get(link.get_attribute("href")).status==200
    page.locator("#terms").fill("Unmatchedxyzabcdef")
    page.locator("#terms").press("Enter")
    expect(page.locator(".empty")).to_contain_text("No matching")
    go("/history",".historyItem")
    page.get_by_label("Date order").select_option(label="Oldest first")
    page.get_by_label("Filter status").select_option("complete")
    page.get_by_label("Search saved research").fill("FY"+str(saved["fiscal_year"]))
    page.locator("a[href*='"+saved["run_id"]+"']").click()
    page.locator("summary").click()
    expect(page.locator(".timeline li")).to_have_count(len(page.request.get(API+"runs/"+saved["run_id"]+"/events").json()))
    page.get_by_role("button",name="Read full passage",exact=False).first.click()
    expect(page.locator("dialog[open]")).to_contain_text("PDF page")
    page.keyboard.press("Escape")
    go("/research?id="+partial["run_id"],".notice")
    go("/research?id="+"0"*32,"[role=alert]")
    page.route("**/runs?page=*",lambda route:route.fulfill(json=[]))
    go("/history",".empty")
    assert not posts
    go("/research","textarea")
    submit=page.get_by_role("button",name="Run research")
    expect(submit).to_be_disabled()
    page.locator("textarea").fill("   ")
    page.keyboard.press("Control+Enter")
    expect(page.locator(".validation")).to_be_visible()
    assert not posts
    page.locator(".suggest").first.click()
    assert page.locator("textarea").input_value() and not posts
    fixture["answer"]=run
    page.locator("form").evaluate("f=>{f.requestSubmit();f.requestSubmit()}")
    page.locator("summary").wait_for()
    assert len(posts)==1
    fixture["answer"]={**run,"status":"unavailable","findings":{},"missing":["missing_current_value"]}
    submit.click()
    expect(page.locator(".badge").first).to_have_text("Unavailable")
    fixture["error"]=True
    submit.click()
    expect(page.locator("[role=status]")).to_contain_text("Could not complete")
    page.route("**/compare?*",lambda route:route.abort())
    go("/","[role=alert] button")
    page.unroute("**/compare?*")
    page.get_by_text("Retry",exact=True).first.click()
    page.locator(".plotButton").first.wait_for()
    assert not faults, faults
    assert len(posts)==3
    print("PASS: navigation, comparison, evidence, library, history, isolated POST, recovery")


if __name__=="__main__":
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        check(browser.new_page(service_workers="block"))
        browser.close()
