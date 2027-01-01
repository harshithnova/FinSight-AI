import re
import sqlite3


def search(db, q, company=None, report_year=None, limit=5):
    # Only literal terms or double-quoted groups enter MATCH.
    terms = []
    for phrase, word in re.findall(r'"([^"]+)"|([^\W_]+)', q):
        tokens = re.findall(r"[^\W_]+", phrase or word)
        if tokens:
            terms.append('"' + " ".join(tokens) + '"')
    if not terms:
        return []
    if len(terms) > 32 or not 1 <= limit <= 10:
        raise ValueError("invalid search")
    # Prefer a complete line (often a section heading) over inline references.
    heading = " ".join(q.strip().strip('"').lower().split())
    cursor = db.cursor()
    cursor.row_factory = sqlite3.Row
    rows = cursor.execute("""
        SELECT r.id report_id,co.code company,r.report_year,r.source_url,p.pdf_page,
               p.printed_page,c.id chunk_id,c.section,c.body excerpt,bm25(chunks_fts) score
        FROM chunks_fts JOIN chunks c ON c.id=chunks_fts.rowid
        JOIN pages p ON p.id=c.page_id JOIN reports r ON r.id=p.report_id
        JOIN companies co ON co.id=r.company_id
        WHERE chunks_fts MATCH ? AND r.active=1 AND (? IS NULL OR co.code=?)
          AND (? IS NULL OR r.report_year=?)
        ORDER BY instr(char(10) || lower(c.body) || char(10),
                       char(10) || ? || char(10)) > 0 DESC, score,c.id
    """, (" AND ".join(terms), company, company, report_year, report_year, heading))
    seen = set()
    hits = []
    for row in rows:
        key = row["report_id"], row["pdf_page"]
        if key not in seen:
            seen.add(key)
            hits.append(dict(row))
            if len(hits) == limit:
                break
    return hits
