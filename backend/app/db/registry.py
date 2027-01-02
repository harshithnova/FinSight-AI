"""Request-local issuer registry. Historical importer identities remain addressable."""
import hashlib
import re
from collections import defaultdict

from ..ingestion.sources import SOURCES
from ..extraction.layout import compact


def registered(db):
    names={code: source[0] for code,source in SOURCES.items()}
    if db is not None and db.execute("SELECT 1 FROM sqlite_master WHERE name='companies'").fetchone():
        names.update(db.execute("SELECT code,name FROM companies"))
    return names


def workspace(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='financial_evidence'").fetchone():
        return []
    entries={}
    for code,name,period,digest in db.execute("""SELECT DISTINCT company,name,period_end,sha256
        FROM financial_evidence JOIN companies ON companies.code=company
        WHERE active=1 AND fact_id IS NOT NULL AND decision IN ('approve','correct')
        ORDER BY name,period_end DESC"""):
        item=entries.setdefault(code,dict(code=code,name=name,years=[],reports=[]))
        year=int(period[:4])
        if year not in item["years"]:
            item["years"].append(year)
        if digest not in item["reports"]:
            item["reports"].append(digest)
    return list(entries.values())


def aliases(db):
    index=defaultdict(set)
    for code,name in registered(db).items():
        for full in (name,SOURCES.get(code,(name,))[0]):
            base=re.sub(r"\s+(?:limited|ltd\.?)$","",full,flags=re.I)
            keys=[code,full,base]
            if base.lower().endswith(" india"):
                keys.append(base[:-6])
            if len(base.split())>=2:
                keys.append("".join(w[0] for w in full.split() if w.isalpha()))
            for key in keys:
                if len(key)>=2:
                    index[key.lower()].add(code)
    return index


def registration(db,doc,name):
    existing=[c for c,n in db.execute("SELECT code,name FROM companies") if compact(n)==compact(name)]
    if len(existing)>1:
        from ..ingestion.intake import UploadError
        raise UploadError(409,"ambiguous_identity","Select an existing company code to disambiguate the issuer.")
    if existing:
        return existing[0]
    symbols=set()
    for text, in db.execute("SELECT raw_text FROM intake_pages WHERE document_id=? AND pdf_page<=10",(doc["id"],)):
        symbols.update(re.findall(r"(?im:^\s*NSE\s+(?:trading\s+)?(?:symbol|scrip code)\s*[:\-]\s*)([A-Z][A-Z0-9_-]{1,19})\s*(?=\n|$)",text))
    if len(symbols)==1 and not symbols.intersection(registered(db)):
        return symbols.pop()
    return "ID"+hashlib.sha256(compact(name).encode()).hexdigest()[:12].upper()


def index_report(db,uid,rid):
    from ..ingestion.chunking import chunks
    for page,text in db.execute("SELECT pdf_page,raw_text FROM intake_pages WHERE document_id=?",(uid,)):
        db.execute("INSERT OR IGNORE INTO pages(report_id,pdf_page,raw_text) VALUES(?,?,?)",(rid,page,text))
        pid,original=db.execute("SELECT id,raw_text FROM pages WHERE report_id=? AND pdf_page=?",(rid,page)).fetchone()
        if original!=text:
            raise ValueError("Conflicting archived page")
        if db.execute("SELECT 1 FROM chunks WHERE page_id=?",(pid,)).fetchone():
            continue
        db.executemany("INSERT INTO chunks(page_id,ordinal,body) VALUES(?,?,?)",
                       ((pid,i,body) for i,body in enumerate(chunks(text))))


def backfill(db,settings):
    """Index previously promoted uploads only, preserving cited page identities."""
    from ..core.config import ROOT
    with db:
        db.execute("BEGIN IMMEDIATE")
        for uid,rid,digest in db.execute("""SELECT d.id,r.id,r.sha256 FROM intake_documents d
            JOIN reports r ON r.sha256=d.sha256 AND r.local_key='intake/'||d.storage_key
            WHERE r.active=1 AND EXISTS(SELECT 1 FROM facts f WHERE f.report_id=r.id)
            AND NOT EXISTS(SELECT 1 FROM chunks c JOIN pages p ON p.id=c.page_id WHERE p.report_id=r.id)"""):
            if not re.fullmatch("[a-f0-9]{32}",uid):
                raise ValueError("Invalid archive identity")
            path=ROOT/settings.upload_dir/(uid+".pdf")
            if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
                raise ValueError("Invalid archive digest")
            index_report(db,uid,rid)
