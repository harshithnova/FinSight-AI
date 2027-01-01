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
