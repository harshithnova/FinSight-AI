# SQLite model
```mermaid
erDiagram
  COMPANY ||--o{ REPORT : publishes
  REPORT ||--o{ PAGE : contains
  PAGE ||--o{ CHUNK : indexes
  PAGE ||--o{ CANDIDATE : yields
  CANDIDATE ||--o| FACT : reviewed
  RUN ||--o{ EVENT : records
  RUN ||--o{ CITATION : uses
  PAGE ||--o{ CITATION : supports
  FACT o|--o{ CITATION : backs
  CHUNK o|--o{ CITATION : quotes
```

Each entity has an ID. Enable foreign keys on every connection.

|Entity|Fields and invariants beyond ID|
|---|---|
|company|unique code, name|
|report|company_id, fiscal_end, url, local_key, fetched_at, unique sha256, active. One active version per company and report period|
|page|report_id, pdf_number, printed_label nullable, text. Unique report and PDF number|
|chunk|page_id, ordinal, text, section. FTS5 rowid equals chunk ID. Rebuild index transactionally|
|candidate|page_id, raw_label, raw_value, header, bbox, proposed_metric, period_end, scope, currency, unit, parsed_value, status. Preserve original prediction including failed parses|
|fact|unique candidate_id, report_id, metric, period_end, scope, currency, unit, amount_crore integer, reviewed_at, correction_note. Unique report, metric, scope and period. Validate candidate page belongs to report. No silent fractional rounding|
|run|status, created_at, checked_result_json, model, usage. Freeze inputs and formulas for reproducibility|
|event|run_id, sequence, tool, duration_ms, status, safe metadata|
|citation|run_id, claim_id, page_id and exactly one of fact_id or chunk_id. Check page ownership. Derived claims reference all inputs|

Do not overwrite historical evidence. Store calculated values in the run snapshot only. Render the memo from that snapshot.

## M1 implementation
Only a local file and a connection-scoped temporary FTS5 probe exist. Every connection enables foreign keys. Reading main.sqlite_schema catches invalid files even if a constant SELECT would succeed. The proposed entities are pending.

## M2 implemented schema
companies → reports → pages → chunks via required foreign keys. Unique code, global SHA-256 and archive key, one active version per issuer/year via partial index, unique report/page and page/ordinal. fetched_at is UTC ingestion time for local copies. Pages retain one-based viewer number, nullable printed_page and raw_text. Section stays null. Sparse warning counts raw pages with fewer than 40 trimmed characters.

BEGIN IMMEDIATE serializes imports. Inserting, changing or deleting a chunk updates chunks_fts with rowid equal to chunk id via triggers. All versions remain indexed. Search filters active rows. Rebuild deletes and repopulates FTS in a transaction. A failed SQL import rolls back. File rename precedes commit, so an interrupted commit could leave an unreferenced hash file. Reimport validates and reuses it.

## Module 3 additive migration
financial.sql creates extraction_runs (unique report_id and version, UTC timestamp and JSON diagnostics), candidates (run, page and report composite references, raw label, value, header, amount and header boxes, unit context, period, metric, validation and exact decimal text), reviews (one explicit decision per candidate with timestamp and optional correction) and facts (one fact per report, period and metric). Scope, currency and unit are constrained to consolidated INR crore. Decimal text replaces the proposed integer representation to preserve fractions exactly.

Composite foreign keys bind page and run to the same report and fact to the same candidate, report, metric and period. A review trigger creates a fact in the same transaction. Rejections create no fact. Update and delete guards protect candidates, reviews and facts. The financial_evidence view joins provenance and decisions. Current queries require active reports. A new extractor version can add predictions without replacing existing decisions. Version activation in Module 2 and financial approval are independent.

## Module 3 completion | 2027-01-01
Local review snapshot has eight immutable candidates, eight approve decisions and eight facts. Candidate rows were compared before and after approval and remained identical. Reviews retain the approval reason and UTC timestamp. Neither the local database nor the PDFs are distributed in Git.

## Module 4 / Read path

No migration. The financial_evidence view supplies active facts with an explicit approve or correct decision. Money comes from facts.amount_crore. Candidate fields supply provenance only. March period_end selects the year even when the report was published later. The query excludes unreviewed and inactive values. Duplicate slots are unavailable. Growth, margin and margin change require a single report ID and hash per company calculation. Mixed report versions are rejected conservatively. Derived results are never persisted.
## Day 3 / Module 6

The idempotent research extension runs before planning. runs stores UUID hex, timestamps, terminal status and JSON snapshot including sanitized scope, verified results, usage and gaps. events uses (run_id, sequence) as primary key and a JSON payload. citations links run and claim to report, composite page/report and exactly one fact or chunk. A unique expression index prevents repeating a reference within a claim. Calculation claims use task.company.metric and retain each underlying fact ID. Passages use the task ID. Snapshots preserve historical references even if a new report later becomes active.

One short transaction saves all three sets after network work. Failure rolls back the entire snapshot. No question, planner prompt, credentials, hidden reasoning or full document is stored. No in-flight checkpoints. Keep the database private and local.
## Module 8 publications

research_reports stores a UUID primary key, run_id referencing runs.id, kind, template version, creation time, frozen HTML and JSON metadata. A unique run/kind/version key and creation index support reuse and listing. An update trigger protects the publication. The PDF filename derives only from the UUID. A fully written temporary file is hard-linked into the archive under a short write lock. Concurrent attempts can render twice but only one publication wins. Failures clean up working files. A process crash between linking and commit could leave an orphan. Verify backups before restoring missing or mismatched files.
## M8.5A private document intake

ingestion/intake.initialize applies idempotent CREATE IF NOT EXISTS statements. intake_documents has UUID hex id, unique SHA-256 and private storage_key, filename, size, status, version, created_at and updated_at. Its JSON analysis holds page count, readable_text, evidence, statement candidates and warnings. intake_pages uses (document_id,pdf_page) as primary key and references only intake_documents. raw_text is private, never copied to the production FTS index.

Transfer and processing are synchronous transient phases. Invalid bytes have no row. Valid staged files finish as PENDING_REVIEW, UNSUPPORTED or FAILED (parser timeout). Unsupported or failed hashes also deduplicate. There is no retry or deletion API. Working files are temporary. A short BEGIN IMMEDIATE recheck and unique hash serialize competing inserts. Rollback removes the new link. A process crash could leave an orphan requiring reconciliation. Staged files and the local database remain outside Git.

## M8.5A.1

`intake_analysis_history` stores prior JSON, status and archive time keyed by document ID (FK to intake_documents) and detector version. Replay checks size, SHA-256 and original page text. A conditional update and history insertion share one transaction. Same-version changes require a version bump.

## M8.5A.2 hybrid document understanding

No schema migration. intake_documents.analysis now carries discovery and understanding JSON. History preserves the previous JSON under the previous version. Raw text and PDFs stay unchanged. Reuse verified structured replies only for matching inputs. The saved request counts describe the original classification. A cache replay reports zero new requests without replacing the audit entry.

## M8.5B staged financial extraction

intake_extractions stores a JSON candidate snapshot keyed by staged document FK, extraction version and hash of the report digest, detection version and analysis. IDs are local to the snapshot. No link to production facts. A new detector analysis or extractor version creates a distinct entry.

## M8.5C financial verification and human approval

intake_reviews holds append-only event snapshots keyed by document, snapshot digest and metric-year slot, with revision, action, reason, evidence, checks, time and optional unique fact link. A new extraction snapshot invalidates prior selections while preserving their history. The existing candidates table now supports ten metrics and March fiscal periods. The promotion adapter lazily rebuilds its legacy CHECKs in a separate SQLite schema transaction with foreign key checks. The existing reviews trigger creates facts. A single transaction covers each selected batch, including new company, report and page references. No chunk insertion. New source URLs must be supplied by the human reviewer. Printed labels on shared spreads resolve from the individual review evidence.

## M8.5E dynamic workspace

No destructive migration. The report URL column can contain a local API path when an official upload is confirmed without an external URL. Reports retain the SHA-256 identity and intake link. The existing approval event retains raw evidence, original scale and printed page, including different printed pages on one physical page. db.registry.backfill(db, settings) indexes approved older intake reports with no chunks after archive verification. Existing pages are reused and financial rows are untouched.
