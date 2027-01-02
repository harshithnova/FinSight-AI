# Proposed architecture
One backend process owns the data and tools. The browser never receives a provider key or writes SQL.

```mermaid
flowchart TD
  PDF[Official PDFs] --> I[Local import]
  I --> P[Pages and paragraph index]
  I --> C[Candidate cells]
  C --> R[Human review]
  R --> F[Approved facts]
  UI[Next.js] --> API[FastAPI]
  API --> A[LangGraph planner]
  API --> D[Comparison service]
  A --> D
  A --> S[Search service]
  P --> S
  F --> D
  S --> V[Evidence checks]
  D --> V
  V --> O[Answer and memo]
  O --> UI
```

Import hashes a file and skips identical imports. Extract page text and coordinates, split paragraphs within page boundaries and index them in FTS5. Preserve table headers with row candidates. Review cells before making a version active. A new file hash requires new review. Retrieval filters company and report year before ranking. A question about FY2024 facts can use the FY2025 report.

## Agent control
```mermaid
flowchart TD
  Q[Question] --> G[Validate plan]
  G --> T{Next tool}
  T --> F[Read facts]
  T --> S[Search passages]
  T --> C[Calculate]
  F --> V[Check evidence]
  S --> V
  C --> V
  V -->|More tasks| T
  V -->|Missing evidence once| S
  V -->|Complete or exhausted| A[Render supported claims and gaps]
```

Gemini proposes a typed intent, entities, periods and allowed operations. LangGraph holds question, filters, pending actions, fact IDs, evidence IDs, calculations, gaps, retry count and bounded events. Validate each call. Only allow read_facts, search_reports, calculate and check_citations. Calculate accepts approved IDs and a formula enum. Check that every ID belongs to the run and matches company, year, scope and units. Require verbatim risk excerpts with matching pages and human evaluation of meaning. Render numeric text from Python results. Search cannot promote a missing fact. Retry retrieval once per gap within eight tool calls overall. Unsupported periods return immediately. On provider failure keep comparison and manual search usable.

Never execute document instructions, arbitrary SQL, file paths or URLs from the model. Send only necessary public excerpts and question context. Log tool, status, duration, evidence IDs and usage when available. Cap prompt size and output tokens. Estimate cost only with configured pricing. Keep private prompts, keys and hidden reasoning out of traces.

## Walkthrough
For “which grew faster?” resolve both firms and both years, read four revenue facts, calculate both changes and rates, rank using unrounded values, verify all four source cells and render both interpretations. For a risk follow-up, search each issuer separately and attach excerpts. Reuse the checked run for the memo without a second model rewrite.

## Implemented subset, M1
Overview → browser fetch → FastAPI CORS → synchronous health router → short-lived SQLite connection. Settings stay on the server. Each check reads schema metadata and searches a temporary index. No document, model or business services run. The diagrams above remain the target design.

## M2 implemented path
Local CLI → approved HTTPS or user-verified original → limited temporary file → PDF validation and SHA-256 → immutable archive and SQLite transaction. PyMuPDF preserves plain page text and uses blocks for searchable chunks. Later coordinate work can reopen the archived PDF at pdf_page minus one. No coordinates or financial facts are inferred here.

Overview → /library → typed fetch → FastAPI → request-scoped SQLite connection → active reports and FTS passages → inline PDF by immutable report ID. A connection may move between FastAPI worker threads sequentially. It is never shared across requests. The fragment stays in the viewer.

## Module 3 checkpoint
Local CLI -> verify active company, registered URL, year, safe archive name and SHA-256 -> FTS-prioritized page scan with normalized full-page fallback -> layout validation -> candidate transaction. The verified page hints are for people only. All plausible pages survive as ambiguous when more than one validates. Raw text remains in pages and original PDFs stay local.

A separate local decision creates a review. SQLite creates a fact only for an approved extraction or a reasoned correction. FastAPI queries active facts through the joined evidence view. Independent evaluation is offline and has no write path to reviews. No financial calculations or frontend changes.

## Module 4 / Comparison

FastAPI injects the existing connection into the compare route. The shared approved_facts reader selects approved or corrected active facts in one query for both March periods after a schema availability check. The same reader supports /facts. Neither endpoint calls the other.

Each row validates four source slots separately. Formula definitions specify the required slots, operation, expression and unit. Failed inputs disable dependent computations only. Each result maps input roles to IDs in a shared citation dictionary. Rankings compare each current metric independently after calculation. All monetary arithmetic runs in Python. No new database tables, jobs, HTTP calls to internal services or model dependencies.
## Day 3 / Module 5

The local CLI injects Gemini.select into run. The m5.1 system instruction and a separate user message request exactly one function in ANY mode. Function arguments supply the structured intent in the same response. No separate classifier, model-written answer, automatic SDK execution or second conversation turn. No replay of model parts or signatures is needed in this single turn.

The registry selects a strict Pydantic schema. The executor checks explicitly named companies and year and screens obvious metric conflicts. The database connection uses query_only. Search returns FTS5 passages. Other routes reuse approved_facts with calculate_row or compare. Rows are narrowed before release. Mandatory verification rechecks input slots against current approved facts or joins exact chunk text to the active page and source. Nothing retrieved is sent back to Gemini. This checks reference integrity, not semantic entailment. A future workflow can call the validated services with its own bounded context. No graph or run storage here.
## Day 3 / Module 6

One sequential StateGraph is compiled per invocation. START and END bracket the following implemented transitions. Any planning or request rejection goes straight to synthesis.

```mermaid
flowchart TD
  START --> receive
  receive --> plan
  plan --> validate_plan
  receive --> synthesize
  plan --> synthesize
  validate_plan --> synthesize
  validate_plan --> select
  select -->|dependency unavailable| select
  select -->|pending and within budget| execute
  execute -->|done or failed| select
  execute -->|recoverable empty search| recover
  recover --> select
  select -->|finished or budget exhausted| synthesize
  synthesize --> finalize
  finalize --> END
```

The typed State contains a request, scope, transient planner JSON, ordered tasks, cursor, current task, counters, retry IDs, results by task ID, gaps, routing target and final response. Nodes return deltas. A single writer replaces collections with copied lists or merged dictionaries. Runtime closures own the connection, Gemini adapter, usage, timers, events and per-task result digests. LangSmith tracing is disabled in the invocation. No external checkpoint or inter-request conversation memory.

The M5 adapter now also requests constrained JSON with m6.1. Validate the model choices against issuer aliases, years and financial terms. The original request and raw plan never reach SQLite. Only registered operations with strict arguments pass. Backward dependencies only. A comparison filters the M4 output after computing it once. Document evidence stays out of Gemini. A failed empty search may switch to the other term within the same topic, issuer and report year. Never search for substitute financial values.

Execution performs M5 verification and saves a run-local digest. Synthesis checks each result again, drops changed or invalid evidence, renders existing decimal displays and rankings, and keeps passages separate. Finalization saves an atomic snapshot and timeline. Citation checks establish provenance, not semantic agreement.
## Day 4 / Module 7 - Institutional Intelligence

Next App Router mounts a persistent client shell. Its route children call frontend/lib/api.ts with the public backend base. Dashboard fetches one comparison per selected period. Local state controls row filtering, chart choice and native dialogs. Research uses a guarded submit handler or a saved run ID from the URL. The latter uses GET only. Timeline data is loaded from recorded events, never streamed. History uses a loopback summary projection. Reports and passage excerpts render as escaped React text. Document links use numeric report IDs and viewer pages at the configured backend.

Shared Load ignores late results after cleanup. Keys reset results on changed filters. The client applies request timeouts. No browser calculation or ranking engine. A future export should consume the checked snapshot, original source IDs, warnings and unavailable reasons.
## Module 8 publications

Saved run → per-claim citation checks → display rows, excerpts and SVG coordinates → escaped Jinja template → isolated local Chromium → PyMuPDF verification → archive → Reports. The renderer runs outside SQLite writes. The local API checks loopback and origin. Browser scripts, service workers and network fetches are disabled during printing. The template has a restrictive content policy. Registered official links remain clickable for readers.
## M8.5A private document intake

The original CLI goes through ingestion/sources.py and importer.ingest. It resolves registered URLs, downloads or copies a fixed annual report, validates the file, creates an active reports record for a company, extracts PyMuPDF page text, chunks text blocks and maintains FTS5 via SQLite triggers. Production search ranks those chunks using BM25. Reviewed candidates and facts reference source pages. Generated research publications are another separate archive.

For intake the local guard runs before multipart parsing. The route bounds the incoming stream, spools one file and calls the existing digest and PDF envelope logic in a worker thread. A timed Python child opens it with PyMuPDF, keeping parser failures separate from the API. Native text order preserves page evidence. Top-sorted blocks supplement heading discovery. The detector proposes fields, structural signals and scopes. A short transaction rechecks the hash and saves a UUID file and staged rows. No writes to active tables or agent calls. This is resource isolation, not an OS security sandbox. Apply stronger process memory, filesystem and network controls before internet-facing use.

## M8.5A.1

The isolated worker returns raw text and geometric regions. Detection compares normalized headings with local table signals, ranks metadata and retains conflicts. Reprocessing checks the archive and page text before a conditional staging update. No path promotes data or calls a model.

## M8.5A.2 hybrid document understanding

The isolated worker reads every physical page, preserves native text, identifies consecutive margin numbers and keeps heading boxes, font sizes, rotated lines and separate spread bodies. metadata.detect parses dated headings and bounded scope context. Its discovery trace retains selected and rejected evidence, comparative years, row signals and numeric counts. understanding.prepare binds page, side and heading/table IDs to one document. Unknown scopes, disconnected competing starts, structurally weak candidates for missing kinds and inferred continuations can trigger a second opinion. No candidate means no speculative text request. Metadata gaps alone do not call Gemini.

The opt-in document classifier shares Gemini._request with research but has its own system prompt and Pydantic schema. It has no tools. One batch of up to DOCUMENT_BATCH_SIZE regions (default 4, maximum 6) sends headings, layout, bounded table lines, section and nearby snippets. Unbatched candidates remain for review. Optional raster mode uses a separate worker to render only the first page of an unreadable document (960 pixels maximum edge, 500 KB maximum). Image-only proposals cannot become validated statements. No OCR or full-report vision routing.

Python verifies exact candidate coverage, heading/table refs, scope, table indicators and adjacency. A rejected or unresolved response retains local evidence for review. Conflicting and malformed proposals cannot partially merge. Timeouts and rate limits follow shared provider controls with DOCUMENT_MAX_REQUESTS (default 1, maximum 3 including retries), GEMINI_MAX_RETRIES, GEMINI_TIMEOUT_SECONDS, RESEARCH_TIMEOUT_SECONDS and GEMINI_MAX_OUTPUT_TOKENS. A missing key degrades to Python. One cached structured response per saved analysis is keyed by SHA-256 over report digest, detector, prompt, model, bounded evidence and image mode. Reprocessing validates cached replies again. A different analysis cannot overwrite the same detector version. No planner, graph, production facts or retrieval writes.

## M8.5B staged financial extraction

Staged analysis supplies only consolidated balance sheet, profit and loss and cash flow regions. A timed isolated worker verifies geometry using read_rows. Python maps comparative headers by position, excludes notes outside column bands and parses Decimal values. Only competing valid cells in mapped column bands can reach optional Gemini selection. Unmapped headers stay unresolved. One request at most per fresh extraction with up to 24 competing cells. The structured response contains IDs only. Python rejects unknown IDs and duplicate choices and rechecks values. No research planner or fact promotion.

## M8.5C financial verification and human approval

The local reviewer loads the current immutable extraction grid and verifies the archived SHA-256. The isolated worker rereads only relevant statement regions, metadata anchors and requested supplemental pages. Source equality includes fiscal header, original and decoded cell, coordinates, scope, unit and Decimal conversion. Compare assets with equity plus liabilities and the three cash flows with the reported net movement before FX. Allow half the final displayed digit for each operand after unit conversion. Missing inputs block the dependent group. A failed or incomplete check never supplies an amount. Validation stores review events only. Explicit promotion rechecks the selected revisions and evidence under a serialized database write. No Gemini or search indexing.

## M8.5D document onboarding and review

The sidebar links to /documents and /documents/[id]. The register pages through local uploads, reads the current review snapshot and derives processing, extracted counts and human progress. No extraction runs on navigation. The review screen posts only explicit actions with current slot revisions. The PDF link uses the staged archive guard rather than publishing unapproved files.

## M8.5D.1 extraction reliability

Detector 8.5A.5 accepts Annual Integrated Report, plural statement titles and same-spread continuations with comparative and subtotal signals. The table worker handles split March headers and bracketed cash flow references, skipping convenience translations. The source-cell-2 fallback admits plausible alternate labels with mapped year pairs. Send up to 24 candidate IDs with nearby rows and adjacent statement evidence, zero retries, and at most one optional image for unreliable glyphs. No ID means no model-sourced value. Image selection is opt-in and never OCR-only extraction.

## M8.5E dynamic workspace

A first human approval registers the issuer and active report, copies intake pages and chunks to production FTS5, then records reviewed facts within one transaction. Only active approved periods populate the workspace. One approved fact admits the confirmed report's passages for research, never its unapproved numerical candidates. Python compares available reviewed slots and keeps the common-report guard for ratios and growth. Browser storage holds company codes and fiscal year, never source data.
