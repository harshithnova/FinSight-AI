# Proposed HTTP contracts
Base /api/v1. JSON unless specified. Fiscal years are integers denoting March year-end. Company codes TCS and INFY. All examples describe planned behavior.

|Method and path|Input|Success|
|---|---|---|
|GET /health|none|status, db, fts5, agent_configured|
|GET /companies|none|items with code, name and available periods|
|GET /reports|optional company|items with id, company, report_year, url, sha256|
|GET /reports/{id}/pdf|known report ID only|application/pdf. Viewer appends #page=N|
|GET /search|q, company, report_year, limit 1–10|ranked excerpts with citation objects|
|GET /facts|company, fiscal_year|reviewed facts with metric, value, unit, scope and citation|
|GET /compare|companies=TCS,INFY and fiscal_year=2025|rows, changes, growth, margins, rankings, citations and gaps|
|POST /research|JSON question, companies array, fiscal_year|run_id, status, claims, calculations, citations, gaps|
|GET /runs/{id}/events|run ID|ordered tool events with status and timing|
|GET /runs/{id}/memo|checked run ID|printable one-page HTML with sources and limitations|

Citation fields include id, report_id, source_url, company, report_year, pdf_page, printed_page (nullable), excerpt and optional fact_id, raw_label, year_header, raw_value, bbox. Calculations return formula, input IDs, citation IDs, decimal string value and display unit. A claim carries text, kind and citation IDs. Distinguish measured results and management statements.

Example request to POST /research
```json
{"question":"Which company grew faster?","companies":["TCS","INFY"],"fiscal_year":2025}
```
Missing data is a valid response with status partial or unavailable, null affected values and explicit gaps. Never coerce to zero. Empty search returns an empty list. Use 404 for unknown resources, 422 for malformed filters, 409 for an unfinished memo and 503 for provider outage. Error body contains code, message and request_id. Ingestion and review are local commands only.

## Implemented in M1
GET /api/v1/health takes no arguments. HTTP 200 returns {"status":"ok","db":"ok","fts5":true,"agent_configured":false} with the final flag reflecting a nonblank key. Missing FTS5 yields status degraded and fts5 false. Database errors return HTTP 503 with code database_unavailable, safe message and request_id. The client treats missing checks as unknown. Other routes above are planned.

## M2 implemented GET routes under /api/v1
- /companies returns an array of code, name and periods (active report years).
- /reports accepts optional company INFY or TCS and returns active id, company, report_year, url and sha256.
- /reports/{id}/pdf returns inline application/pdf for a stored version, including archived versions. Append #page=N. 404 for absent or unsafe file.
- /search requires q (1–200 characters, up to 32 terms or quoted groups), optional company, report_year (1900–9999) and limit (1–10, default 5). Returns a flat array with report_id, company, report_year, source_url, pdf_page, printed_page, chunk_id, section, excerpt and score. Empty matches return []. Exact standalone lines precede ascending BM25 and chunk ID. One result per page.
- Invalid filters return 422 and storage failures 503 with code, message and request_id. Health is unchanged. Ingestion is CLI only.

## Module 3 / GET /api/v1/facts
Optional company (INFY or TCS) and fiscal_year (1900 through 9999, March year-end). HTTP 200 array of approved or corrected active facts only, ordered by company, period and metric. [] for unavailable records. Invalid filters return 422. Library failures use 503. No review endpoints.

Fact includes fact_id, candidate_id, company, metric, fiscal_year, period_end, amount_crore (exact decimal string), currency, unit, scope, report_id, sha256, source_url, pdf_page, nullable printed_page, raw_label, raw_value, year_header, bbox, reviewed_at and nullable correction_note. The raw value survives correction. No unreviewed candidates are exposed.

## Module 3 completion | 2027-01-01
The reviewed local database returned eight active facts and two per company and fiscal year combination for INFY and TCS in FY2024 and FY2025. These counts describe this snapshot only.

## Module 4 / GET /api/v1/compare

Required companies=TCS,INFY and fiscal_year=2025. Trim and uppercase two distinct ASCII alphabetic codes. Rows and companies are sorted by code. Missing parameters, duplicate or malformed codes and years outside 1900-9999 return 422. Unknown well-formed codes return 404. Storage failures use 503. Errors use code, message and request_id.

HTTP 200 includes companies, fiscal_year, previous_fiscal_year, status, reason, rows, rankings, citations and limitations. Complete means all row metrics were computed. Partial retains any usable inputs from either year. Unavailable means no usable inputs. No matching approved records yields unsupported_period. FY2024 retains current values without FY2023. FY2026 retains prior FY2025 values. FY2023 has neither in the reviewed snapshot.

Each company row has company, name, gaps and metrics. Metrics include revenue, previous_revenue, profit, previous_profit, revenue_change, profit_change, revenue_growth, profit_growth, net_margin, previous_net_margin and margin_change. Each entry includes formula_id, formula, status, unit, currency, full Decimal value and display strings, inputs, missing, warnings, reason and explanation. Unavailable values are null. Units are crore (INR), percent or percentage_points. Previous slots use previous_fiscal_year. Each input maps a named slot to a numeric fact ID. Look up its string key in citations to read the Fact fields plus report_year, decision and validation_reason. Open /reports/{report_id}/pdf#page={pdf_page}.

Rankings omit the three previous-year slots. Each contains status (ranked, tie or unavailable), leaders, reason and explanation. Fewer than two comparable values yields no leaders. A higher negative margin change means a smaller decline. No universal score.
## Day 3 / Module 5

No new HTTP route. CLI --live accepts one question (600 characters by default). Result has live, status, usage and answer. Errors have null answer and a fixed code. Answers carry intent, year, status, missing, rows, rankings, citations, passages and verified. A verified flag indicates checked supporting references, never blanket validation of a document claim. Unavailable data can have no references. A CLI exit of zero indicates a structured outcome, including clarification or unavailable.

|Function|Arguments|Intent|
|---|---|---|
|read_facts|company, year, revenue or profit metric|financial_fact_lookup|
|calculate_metrics|company, year, metric|financial_calculation|
|compare_companies|two distinct companies, year, optional metric (default all)|company_comparison|
|search_reports|company, report year, query (1-160 chars, up to 20 words), limit 1-3|document_search|
|verify_citations|same as read_facts, resolves evidence internally|source_verification|
|clarify / unsupported|missing field / empty object|clarification_required / unsupported_request|

Use year 1900-9999 and INFY or TCS. Derived metrics are revenue_change, profit_change, revenue_growth, profit_growth, net_margin and margin_change. Returned evidence retains the comparison citation or library Hit shape. No direct source IDs, external URLs, monetary operands or expressions accepted. The verification step operates exclusively on the current tool result. Unknown codes, unexpected fields and multiple calls fail closed.
## Day 3 / Module 6

Loopback only. Local frontend and same-origin Swagger allowed. POST /api/v1/research accepts a JSON question of 1-600 characters, optional companies array of one or two INFY/TCS identifiers and optional fiscal_year integer 1900-9999. Example in README. Malformed body 422, nonlocal 403. Unknown valid UUID 404. Storage errors 503.

HTTP 200 includes run_id, status (complete, partial, unavailable, failed or clarification_required), scope, validated plan, summary, findings keyed by task ID, missing, warnings, limitations, citations and execution. Findings reuse M5 Answer including metric inputs, rankings, fact references and exact passage hits. Resolve fact:N and chunk:N inside the same run only. The plan reflects final search terms. Events retain each attempt. Scope includes available query alternatives. A partial result may contain prior data without growth. Inspect per-metric status.

GET /api/v1/runs/{id} reads a snapshot. GET /api/v1/runs/{id}/events returns sequence, node, status, duration_ms and optional task, tool, description, query, retry and evidence. These endpoints do not resume execution. No UI or streaming.
## Day 4 / Module 7 - Institutional Intelligence

GET /api/v1/runs?page=1&limit=10 uses the existing local research router guard. Page range 1-100000 and limit 1-50. Returns an array ordered by created_at then id descending. Each entry includes run_id, created_at, status, companies, fiscal_year (nullable), metrics, duration_ms, citations (distinct count), documents (search task present). Empty library or exhausted page returns []. No prompts, raw provider payloads or result bodies. Out of range returns 422. Remote access returns 403. No writes to runs or provider calls. Existing UUID detail and events routes unchanged.
## Module 8 publications

All paths below use /api/v1 and the local research guard. Annual reports retain GET /reports.

|Method and route|Result|
|---|---|
|GET /runs/{id}/publication|Eligibility and saved scope with research time|
|GET /runs/{id}/memo|Printable checked HTML. Reuses archived executive HTML when present|
|POST /runs/{id}/reports|JSON body `{"report_type":"executive"}` or `{"report_type":"detailed"}`. Returns new or existing metadata|
|GET /research-reports|All publication metadata newest first. UI filters before paging ten at a time|
|GET /research-reports/{id}|Title, run, companies, year, timestamps, status, version, size, pages, SHA-256 and links|
|GET /research-reports/{id}/preview|Inline application/pdf|
|GET /research-reports/{id}/download|Attachment application/pdf|

Invalid format or UUID returns 422. Unknown resources return 404. Ineligible, inconsistent or oversized memos and integrity conflicts return 409. Missing files return 410. Renderer failure returns 503. The browser can open the PDF separately when embedding is unsupported.
## Module 8.1 report quality

Publication metadata version identifies the layout in the library. Existing IDs still return original bytes. POST reuses a publication only for the same run, format and template version.
## M8.5A private document intake

Requests use /api/v1 and the existing loopback client, host and origin checks. Only metadata and evidence are exposed. No local storage path or raw PDF download.

|Method and path|Result|
|---|---|
|POST /documents/upload|Multipart field file. 201 new document including terminal status or 200 duplicate with the first filename and ID.|
|GET /documents|Newest first, page starts at 1 and limit defaults to 10 with maximum 50.|
|GET /documents/{document_id}|UUID lookup returns Document with digest, size, timestamps, detection version, analysis and review flag.|
|GET /documents/{document_id}/status|Status, update time, warnings and review flag.|
|GET /documents/{document_id}/evidence|Metadata with candidate excerpts, statement scopes, signals and possible continuations.|

413 means the body or file limit was exceeded, 415 indicates wrong format, 422 indicates invalid multipart, PDF, filename or parameters. Unknown documents return 404, non-local access 403 and contention or storage failures 503. Missing metadata and conflicting candidates require review. Encrypted, unreadable, oversized page sets and suspected financial institutions are unsupported. A timeout records FAILED. Never treat a 201 response as approval.

## M8.5A.1

Document candidates may include `supporting` evidence with method, text and page references. Statements add `region` (full, left, right) and optional heading `bbox` in PDF page points. Multiple regions can share a physical page. Older analyses default to full and empty support. Missing statement warnings distinguish scope and kind.

## M8.5A.2 hybrid document understanding

Upload, list, detail and evidence responses add discovery diagnostics and understanding (state, prompt version, configured model, requests, retries, token counts when available and bounded evidence references). Statements include origin and evidence_ids. Older results default to empty discovery and absent understanding. A configured model does not establish execution. Check requests. Verified means local classification checks passed, never financial approval. Provider failure leaves the Python result available.

## M8.5B staged financial extraction

Local POST /api/v1/documents/{document_id}/extract and GET /api/v1/documents/{document_id}/candidates return Extraction with source digest, version, reporting evidence, issues, usage and per-year candidates. GET returns 404 before extraction. POST returns 409 for unresolved report identity or changed archive. States are missing, invalid, ambiguous and pending_review. amount_crore is an exact string or null. Repeated calls return the saved run including original usage.

## M8.5C financial verification and human approval

Prefix /api/v1/documents/{document_id}/review (local only). GET the prefix for non-final slots or filter with ?state=VALIDATED. POST /validate checks the saved grid. GET /evidence/{slot} returns original, choices, selected source, reporting metadata, warnings and revision. GET /history returns all decisions including earlier snapshots.

Actions require targets, an array of objects with slot and revision copied from the current queue. POST /approve accepts 1?20 distinct targets and confirm equal to APPROVE. First promotion of a new report also requires company_code and an official source_url supplied by the reviewer. Verify issuer and URL yourself. Replaying the original approved revision does not duplicate a fact. POST /reject requires one target and reason. POST /correct requires one target, reason and either choice (zero-based index in choices) or source_page (one-based PDF page) with optional region full, left or right. Supplemental evidence must have a consolidated dated table, reporting scale, both year headers and a unique explicit supported total. Corrections revalidate without approval. Stale or blocked actions return 409. The existing /facts endpoint exposes only active approvals. Existing comparison and research coverage is unchanged.

## M8.5D document onboarding and review

GET /api/v1/documents/{document_id}/pdf serves the local staged PDF inline after path and SHA-256 checks with no-store caching. A digest mismatch gives 409. GET /api/v1/documents/{document_id}/review?include_final=true returns the complete grid including approved and rejected slots. An explicit state filter takes precedence. Existing queue defaults and action contracts remain unchanged.

## M8.5D.1 extraction reliability

Extraction version 8.5D.1 adds optional method derived with inputs (two complete evidence objects) and formula total_assets - total_equity. The page anchor points to assets. Use both inputs for citations. The proposal has no reported raw value or cell box. Review returns balance_not_independent and prevents approval. A blocked extraction returns 409 unresolved_report with specific fields. The existing frontend renders the server message.

## M8.5E dynamic workspace

GET /api/v1/workspace returns code, name, years and reports (hashes) for approved active companies. GET /api/v1/compare accepts one or more distinct codes. Statement totals are included when extended facts exist. Review approve retains explicit targets, revisions and APPROVE. company_code and source_url are optional. New uploads without a URL require confirm_official=true. A local /api/v1/documents/{id}/pdf citation represents a reviewer-confirmed upload, not an independently verified web address. Existing registered report metadata wins. Planner 6.3 supports multiple companies in one comparison within the existing task budget.
