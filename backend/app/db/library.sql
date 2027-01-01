CREATE TABLE IF NOT EXISTS companies(
 id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reports(
 id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL REFERENCES companies(id),
 report_year INTEGER NOT NULL, source_url TEXT NOT NULL, local_key TEXT UNIQUE NOT NULL,
 sha256 TEXT NOT NULL UNIQUE, fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 active INTEGER NOT NULL CHECK(active IN (0,1))
);
CREATE UNIQUE INDEX IF NOT EXISTS current_report ON reports(company_id,report_year) WHERE active=1;
CREATE TABLE IF NOT EXISTS pages(
 id INTEGER PRIMARY KEY, report_id INTEGER NOT NULL REFERENCES reports(id),
 pdf_page INTEGER NOT NULL CHECK(pdf_page>0), printed_page TEXT, raw_text TEXT NOT NULL,
 UNIQUE(report_id,pdf_page)
);
CREATE TABLE IF NOT EXISTS chunks(
 id INTEGER PRIMARY KEY, page_id INTEGER NOT NULL REFERENCES pages(id),
 ordinal INTEGER NOT NULL, body TEXT NOT NULL, section TEXT, UNIQUE(page_id,ordinal)
);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(body);
CREATE TRIGGER IF NOT EXISTS chunk_insert AFTER INSERT ON chunks BEGIN
 INSERT INTO chunks_fts(rowid,body) VALUES(new.id,new.body);
END;
CREATE TRIGGER IF NOT EXISTS chunk_delete AFTER DELETE ON chunks BEGIN
 DELETE FROM chunks_fts WHERE rowid=old.id;
END;
CREATE TRIGGER IF NOT EXISTS chunk_update AFTER UPDATE ON chunks BEGIN
 DELETE FROM chunks_fts WHERE rowid=old.id;
 INSERT INTO chunks_fts(rowid,body) VALUES(new.id,new.body);
END;
