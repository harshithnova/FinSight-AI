"""Atomic local snapshots. No writer lock while waiting for the planner."""
import json


def initialize(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS runs(
        id TEXT PRIMARY KEY, created_at TEXT NOT NULL, completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        status TEXT NOT NULL, snapshot TEXT NOT NULL CHECK(json_valid(snapshot)));
    CREATE TABLE IF NOT EXISTS events(
        run_id TEXT REFERENCES runs(id) NOT NULL, sequence INTEGER NOT NULL,
        payload TEXT NOT NULL CHECK(json_valid(payload)), PRIMARY KEY(run_id,sequence));
    CREATE TABLE IF NOT EXISTS citations(
        run_id TEXT REFERENCES runs(id) NOT NULL, claim TEXT NOT NULL,
        report_id INTEGER NOT NULL REFERENCES reports(id), page_id INTEGER NOT NULL,
        fact_id INTEGER REFERENCES facts(id), chunk_id INTEGER REFERENCES chunks(id),
        FOREIGN KEY(page_id,report_id) REFERENCES pages(id,report_id),
        CHECK((fact_id IS NULL) != (chunk_id IS NULL)));
    CREATE UNIQUE INDEX IF NOT EXISTS run_claim ON citations(run_id,claim,ifnull(fact_id,0),ifnull(chunk_id,0));
    """)


def save(db, created, result, events):
    key = result["run_id"]
    with db:
        db.execute("INSERT INTO runs(id,created_at,status,snapshot) VALUES(?,?,?,?)",
                   (key, created, result["status"], json.dumps(result)))
        db.executemany("INSERT INTO events VALUES(?,?,?)",
                       [(key, i, json.dumps(event)) for i,event in enumerate(events,1)])
        for task,answer in result["findings"].items():
            for row in answer["rows"]:
                for metric, item in row["metrics"].items():
                    for ref in item["inputs"].values():
                        claim = f"{task}.{row['company']}.{metric}"
                        db.execute("""INSERT INTO citations VALUES(?,?,?,
                            (SELECT c.page_id FROM facts f JOIN candidates c ON c.id=f.candidate_id
                             WHERE f.id=? AND f.report_id=?),?,NULL)""",
                            (key,claim,answer["citations"][str(ref)]["report_id"],ref,
                             answer["citations"][str(ref)]["report_id"],ref))
            for hit in answer["passages"]:
                db.execute("""INSERT INTO citations VALUES(?,?,?,
                    (SELECT page_id FROM chunks WHERE id=?),NULL,?)""",
                    (key,task,hit["report_id"],hit["chunk_id"],hit["chunk_id"]))


def read(db, key, timeline=False):
    if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='runs'").fetchone():
        return None
    row = db.execute("SELECT snapshot FROM runs WHERE id=?", (key,)).fetchone()
    if not row:
        return None
    if timeline:
        return [json.loads(r[0]) for r in db.execute(
            "SELECT payload FROM events WHERE run_id=? ORDER BY sequence", (key,))]
    return json.loads(row[0])


def recent(db, page, limit):
    """Project only safe listing fields. Never deserialize all stored passages."""
    if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='runs'").fetchone():
        return []
    cursor = db.execute("""
        SELECT id, created_at, status, json_extract(snapshot,'$.scope.companies'),
               json_extract(snapshot,'$.scope.year'),json_extract(snapshot,'$.scope.metrics'),
               json_extract(snapshot,'$.execution.duration_ms'),
               json_extract(snapshot,'$.execution.verified_citations'),
               EXISTS(SELECT 1 FROM json_each(runs.snapshot,'$.plan') p
                      WHERE json_extract(p.value,'$.tool')='search_reports')
        FROM runs ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?
    """, (limit,(page-1)*limit))
    return [dict(run_id=i,created_at=date,status=status,companies=json.loads(c or "[]"),
                 fiscal_year=y,metrics=json.loads(m or "[]"),duration_ms=d,citations=n,documents=bool(docs))
            for i,date,status,c,y,m,d,n,docs in cursor]
