BEGIN IMMEDIATE;
CREATE UNIQUE INDEX IF NOT EXISTS page_report_identity ON pages(id,report_id);
CREATE TABLE IF NOT EXISTS extraction_runs(
 id INTEGER PRIMARY KEY, report_id INTEGER NOT NULL REFERENCES reports(id),
 version TEXT NOT NULL, diagnostics TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(report_id,version), UNIQUE(id,report_id)
);
CREATE TABLE IF NOT EXISTS candidates(
 id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL, report_id INTEGER NOT NULL, page_id INTEGER NOT NULL,
 metric TEXT NOT NULL CHECK(metric IN ('revenue_from_operations','profit_for_year','profit_before_tax','total_expenses',
   'total_assets','total_liabilities','total_equity','operating_cash_flow','investing_cash_flow','financing_cash_flow')),
 period_end TEXT NOT NULL CHECK(period_end GLOB '[12][0-9][0-9][0-9]-03-31'),
 raw_label TEXT NOT NULL, raw_value TEXT NOT NULL, year_header TEXT NOT NULL,
 bbox TEXT NOT NULL, header_bbox TEXT NOT NULL, unit_header TEXT NOT NULL,
 parsed_value TEXT, extraction_status TEXT NOT NULL CHECK(extraction_status IN ('extracted','needs_review')),
 validation_reason TEXT NOT NULL,
 scope TEXT NOT NULL DEFAULT 'consolidated' CHECK(scope='consolidated'),
 currency TEXT NOT NULL DEFAULT 'INR' CHECK(currency='INR'),
 unit TEXT NOT NULL DEFAULT 'crore' CHECK(unit='crore'),
 FOREIGN KEY(page_id,report_id) REFERENCES pages(id,report_id),
 FOREIGN KEY(run_id,report_id) REFERENCES extraction_runs(id,report_id),
 UNIQUE(id,report_id,metric,period_end)
);
CREATE INDEX IF NOT EXISTS candidate_run ON candidates(run_id,metric,period_end);
CREATE TABLE IF NOT EXISTS reviews(
 candidate_id INTEGER PRIMARY KEY REFERENCES candidates(id),
 decision TEXT NOT NULL CHECK(decision IN ('approve','correct','reject')),
 correction TEXT, reason TEXT, reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK((decision='correct' AND length(trim(coalesce(reason,'')))>0 AND correction IS NOT NULL)
       OR (decision!='correct' AND correction IS NULL))
);
CREATE TABLE IF NOT EXISTS facts(
 id INTEGER PRIMARY KEY, candidate_id INTEGER UNIQUE NOT NULL REFERENCES reviews(candidate_id),
 report_id INTEGER NOT NULL REFERENCES reports(id), metric TEXT NOT NULL, period_end TEXT NOT NULL,
 amount_crore TEXT NOT NULL, UNIQUE(report_id,metric,period_end),
 FOREIGN KEY(candidate_id,report_id,metric,period_end)
   REFERENCES candidates(id,report_id,metric,period_end)
);
CREATE TRIGGER IF NOT EXISTS validate_fact BEFORE INSERT ON facts BEGIN
 SELECT CASE WHEN NOT EXISTS (
 SELECT 1 FROM candidates c JOIN reviews v ON v.candidate_id=c.id
 JOIN reports r ON r.id=c.report_id
 WHERE c.id=new.candidate_id AND r.active=1 AND
 ((v.decision='approve' AND c.extraction_status='extracted' AND c.parsed_value=new.amount_crore)
 OR (v.decision='correct' AND v.correction=new.amount_crore)))
 THEN RAISE(ABORT,'invalid review') END;
END;
CREATE TRIGGER IF NOT EXISTS reviewed_fact AFTER INSERT ON reviews
WHEN new.decision!='reject' BEGIN
 INSERT INTO facts(candidate_id,report_id,metric,period_end,amount_crore)
 SELECT id,report_id,metric,period_end,coalesce(new.correction,parsed_value)
 FROM candidates WHERE id=new.candidate_id;
END;
CREATE TRIGGER IF NOT EXISTS candidate_immutable BEFORE UPDATE ON candidates BEGIN
 SELECT RAISE(ABORT,'immutable prediction');
END;
CREATE TRIGGER IF NOT EXISTS review_immutable BEFORE UPDATE ON reviews BEGIN
 SELECT RAISE(ABORT,'immutable review');
END;
CREATE TRIGGER IF NOT EXISTS fact_immutable BEFORE UPDATE ON facts BEGIN
 SELECT RAISE(ABORT,'immutable fact');
END;
CREATE VIEW IF NOT EXISTS financial_evidence AS
 SELECT c.*,co.code company,r.report_year,r.sha256,r.source_url,r.active,p.pdf_page,p.printed_page,
 x.version extraction_version,x.created_at,v.decision,v.reviewed_at,v.reason correction_note,
 f.amount_crore,f.id fact_id
 FROM candidates c JOIN extraction_runs x ON x.id=c.run_id JOIN reports r ON r.id=c.report_id
 JOIN companies co ON co.id=r.company_id JOIN pages p ON p.id=c.page_id
 LEFT JOIN reviews v ON v.candidate_id=c.id LEFT JOIN facts f ON f.candidate_id=c.id;
CREATE TRIGGER IF NOT EXISTS keep_prediction BEFORE DELETE ON candidates BEGIN
 SELECT RAISE(ABORT,'immutable prediction');
END;
CREATE TRIGGER IF NOT EXISTS keep_review BEFORE DELETE ON reviews BEGIN
 SELECT RAISE(ABORT,'immutable review');
END;
CREATE TRIGGER IF NOT EXISTS keep_fact BEFORE DELETE ON facts BEGIN
 SELECT RAISE(ABORT,'immutable fact');
END;
COMMIT;
