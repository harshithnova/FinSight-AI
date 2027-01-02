from pathlib import Path
from threading import BoundedSemaphore

import pymupdf
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from playwright.sync_api import sync_playwright

from .publication import PublicationError, chart
from .insights import comparisons, risks

templates = Environment(loader=FileSystemLoader(Path(__file__).parent),
                        autoescape=True, undefined=StrictUndefined)
slots = BoundedSemaphore(2)


def layout(meta, view, limit=6):
    memo = meta["report_type"] == "executive"
    labels = list(dict.fromkeys(r["label"] for r in view["rows"]))
    visible = [r for r in view["rows"] if not memo or r["label"] in labels[:limit]]
    selected = {i for r in visible for i in r["links"]}
    disclosures = risks(view["excerpts"])
    selected.update(i for e in disclosures for i in e["links"])
    view = dict(view, bars=chart(visible))
    return templates.get_template("publication.html").render(
        **view, disclosures=disclosures, groups=list(comparisons(visible)),
        reasons={e['n']: e['scope'] for e in view['excerpts']}, m=meta, memo=memo, selected=selected, visible=visible)


def render(meta, view):
    with slots, sync_playwright() as pw:
        browser = pw.chromium.launch(chromium_sandbox=True, timeout=20000)
        try:
            page = browser.new_page(java_script_enabled=False, offline=True, service_workers="block")
            page.route("**/*", lambda route: route.abort())
            page.set_default_timeout(15000)
            for limit in (6, 3, 2, 1):
                html = layout(meta, view, limit)
                page.set_content(html)
                pdf = page.pdf(format="A4", prefer_css_page_size=True, print_background=True)
                with pymupdf.open(stream=pdf, filetype="pdf") as doc:
                    if meta["report_type"] == "executive" and len(meta["companies"])<=3 and len(doc) != 1:
                        continue
                    if not len(doc) or not all(p.get_text().strip() for p in doc):
                        raise PublicationError("PDF verification failed.", 503)
                    return html, pdf, len(doc)
        finally:
            browser.close()
    raise PublicationError("Memo exceeds one page. Choose the detailed report.")
