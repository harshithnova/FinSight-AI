# File map
|Current path|Purpose and consumer|
|---|---|
|AGENTS.md|Permanent rules read by Codex before each module|
|.gitignore|Git exclusions for local state and secrets|
|docs/PROJECT_SPEC.md|Product scope drives roadmap and acceptance|
|docs/ARCHITECTURE.md|Data and control flow used by API and agent|
|docs/ROADMAP.md|Module order and exit checks drive progress|
|docs/PROGRESS.md|Current evidence and blockers read at startup|
|docs/FILE_MAP.md|This index, updated with each changed responsibility|
|docs/API_CONTRACTS.md|Shared backend and frontend shapes derived from schema|
|docs/DATABASE.md|Relationships for import, review and retrieval|
|docs/DECISIONS.md|Reasons and alternatives for dependency reviews|
|docs/DATA_SOURCES.md|Official inputs and normalization rules for import and testing|
|docs/LEARNING_NOTES.md|Concepts for daily review based on implemented modules|
|docs/INTERVIEW.md|Viva and demo built from learning and measured results|
|docs/TESTING.md|Acceptance cases and scoring used at module gates|

## Proposed paths only
|Path|Depends on and serves|
|---|---|
|backend/app/main.py and api/|Wire settings and routes to services for the browser|
|backend/app/db/|SQLite schema and repositories used by ingestion and tools|
|backend/app/ingestion/|Reads data/raw and writes pages, chunks and candidates via db|
|backend/app/services/|Review, search, finance and evidence checks shared by routes and tools|
|backend/app/agent/|State, planner and tools call services and produce verified runs|
|backend/tests/ and eval/|Offline tests, isolated key, question set and scoring|
|frontend/app/|Compare, research, sources and print routes use shared components|
|frontend/components/ and frontend/lib/api.ts|Chart, evidence and typed HTTP client consume API contracts|
|backend/requirements.txt and frontend/package*.json|Runtime and test dependency manifests for setup and CI|
|.env.example and README.md|Placeholder settings and verified Windows setup steps|
|.github/workflows/|Offline checks after local verification|

## Implemented in M1 (supersedes corresponding proposals)

|Path|Dependencies and use|
|---|---|
|README.md|Setup, run and check commands using both manifests|
|backend/requirements.txt|Direct versions for pip in .venv|
|backend/.env.example and frontend/.env.example|Defaults for Settings and the browser client respectively|
|backend/app/core/config.py|Pydantic Settings resolves the root and reads server configuration|
|backend/app/main.py|Uvicorn imports app. create_app wires Settings, CORS and router for tests and local use|
|backend/app/api/health.py|FastAPI router uses probe and Pydantic models to return health or a safe failure|
|backend/app/db/connection.py|sqlite3 connection lifetime, schema and FTS5 checks used by health|
|backend/tests/test_health.py|pytest fixtures and HTTPX2-backed TestClient exercise app and database|
|frontend/package.json and package-lock.json|npm scripts, direct versions and resolved tree for ci|
|frontend/app/layout.tsx|Next root document loads globals.css|
|frontend/app/globals.css|Tailwind and responsive shell styles for layout and page|
|frontend/app/page.tsx|React state and effect render health from lib/api.ts and handle retry|
|frontend/lib/api.ts|Browser fetch validates API JSON and applies a timeout|
|frontend/next.config.ts|Next development display settings|
|frontend/tsconfig.json|TypeScript strict compiler options used by Next and tsc|
|frontend/postcss.config.mjs|PostCSS loads Tailwind for Next|
|frontend/eslint.config.mjs|ESLint runs Next and TypeScript rules|

## M2 implemented files

|Path|Purpose, dependencies and callers|
|---|---|
|backend/app/ingestion/sources.py|CLI importer uses the two-source registry, HTTPX2 streaming, hashlib and PyMuPDF validation for remote and local bytes|
|backend/app/ingestion/chunking.py|index_pages uses deterministic single-page paragraph and word splitting|
|backend/app/ingestion/importer.py|PowerShell module entry point uses Settings, connect, source acquisition, PyMuPDF and chunking to version reports, rebuild or switch reviewed versions|
|backend/app/db/library.sql|SQLite tables, unique indexes and FTS triggers loaded by initialize|
|backend/app/db/library.py|API and importer schema bootstrap, CLI counts and rebuild using sqlite3|
|backend/app/db/search.py|Reusable parameterized FTS query and page deduplication for the library router|
|backend/app/api/library.py|FastAPI dependency opens a request connection, calls search and serves typed metadata and inline evidence|
|backend/tests/test_library.py|pytest uses temporary PyMuPDF fixtures, HTTPX2 mock transport and TestClient for offline regression|
|frontend/app/library/page.tsx|Overview links to this React route using frontend/lib/api.ts for active reports, search and PDF URLs|
|Existing integration|main.py registers library and handlers. config.py and backend/.env.example add storage and limits. connection.py supports sequential FastAPI worker handoff. globals.css styles controls. requirements.txt pins PyMuPDF.|

## Module 3

|Path|Role and caller|
|---|---|
|backend/app/extraction/layout.py|Pipeline calls read_rows on PyMuPDF pages, identify for statement checks, extract for cells and amount for exact decimal parsing. Review also uses amount.|
|backend/app/extraction/pipeline.py|CLI calls migrate, verify and run. Uses existing Settings, source registry, FTS search, stored pages and layout parser. Checks prior predictions on repeat.|
|backend/app/extraction/cli.py|Local argparse entry for extract, list and explicit review commands using connect and the pipeline.|
|backend/app/db/financial.sql|migrate loads additive tables, identity constraints, review triggers and financial_evidence view.|
|backend/app/api/facts.py|Router registered in main.py uses library.DB, Code and Pydantic to return reviewed facts.|
|backend/tests/test_extraction.py|pytest synthetic tables, temporary PDF ingestion, SQLite, TestClient and evaluator checks.|
|eval/evaluate_extraction.py|Independent offline scorer reads local CSV and queries SQLite read-only via the connection helper.|
|eval/financial_gold.csv|Approved eight-cell benchmark for offline evaluation only. Visual transcription precedes extractor output. Application code has no access path to it.|

## Module 4 files

|File|Responsibility, dependencies and caller|
|---|---|
|backend/app/db/facts.py|Shared SQLite approved_facts query used by api/facts.py and services/comparison.py. Returns reviewed amounts and joined evidence in batches.|
|backend/app/services/financial_calculations.py|Pure Decimal change, growth, margin, margin_change and display helpers. Called by the comparison engine.|
|backend/app/services/financial_validation.py|Checks slots and source compatibility using the existing metric definitions and issuer registry. Called by calculate_row.|
|backend/app/services/comparison.py|compare reads one fact snapshot. calculate_row assembles evidence and formulas. ranking compares unrounded values. Callable directly or through the router.|
|backend/app/api/comparison.py|Query validation and Pydantic response models. Reuses Fact and the library connection and error format. Registered in main.py.|
|backend/tests/test_comparison.py|Pure calculations and compatibility tests plus TestClient integration with synthetic temporary SQLite records.|
|frontend/lib/api.ts|Comparison types and compareCompanies for future UI consumers. Uses the existing public base URL and performs no financial arithmetic.|
## Day 3 / Module 5

|Path|Responsibility and callers|
|---|---|
|backend/app/core/config.py, backend/.env.example|Settings and placeholders for CLI and provider. SecretStr stays server-side.|
|backend/requirements.txt|Installs google-genai for provider and offline SDK response fixtures.|
|backend/app/agent/models.py|Pydantic contracts, aliases from SOURCES, tool registry, usage and grounded answer. Reuses API Row, Ranking, Citation and Hit. Imported by provider, tools and CLI.|
|backend/app/agent/provider.py|Gemini SDK adapter, versioned system instructions, declarations, response parsing, transient retry and usage. Injected by CLI.|
|backend/app/agent/tools.py|execute validates selection, calls existing search, approved_facts, calculate_row or compare and checks active evidence with verify_citations. Called by run.|
|backend/app/agent/cli.py|PowerShell entry point. Creates query-only connection via connect, calls provider and executor, emits status, evidence and safe usage.|
|backend/tests/test_agent.py|pytest offline failures, grounding and security with SDK objects and synthetic test_comparison fixtures.|
## Day 3 / Module 6

|File|Role and dependencies|
|---|---|
|backend/app/agent/planner.py|Request, Scope, Task and Plan. Derives scope, checks ordered dependencies and converts to M5 typed arguments. Called by graph and provider.|
|backend/app/agent/graph.py|Per-request LangGraph StateGraph and deterministic synthesis. Uses planner, controlled executor, evidence verifier and research persistence. Called by research router.|
|backend/app/agent/provider.py|Shared SDK request and retry path for M5 selection and M6 JSON plans.|
|backend/app/agent/tools.py|Shared validated executor and narrow metric selection for CLI and graph.|
|backend/app/core/config.py and backend/.env.example|Budget fields consumed by graph and API adapter.|
|backend/app/db/research.py|SQLite schema, save and read functions used by graph and API.|
|backend/app/api/research.py|Loopback dependency, provider injection, result schema and three routes on existing DB dependency.|
|backend/app/main.py|Mounts research router and allows local JSON POST.|
|backend/requirements.txt|Pins LangGraph for backend.|
|backend/tests/test_research.py|Injected planner, temporary M4 database and FastAPI tests for graph, API and evidence.|
|frontend/lib/api.ts|ResearchRequest, ResearchRun, ResearchEvent and submitResearch/getRun/getRunEvents reuse comparison and passage interfaces for future views.|
## Day 4 / Module 7 - Institutional Intelligence

|Path|Purpose, dependencies and callers|
|---|---|
|frontend/app/layout.tsx, globals.css|App Router root loads local Inter, shared tokens, styles and Shell for every route.|
|frontend/app/ui/shell.tsx|Navigation and status using Next links, pathname, Lucide, getHealth and shared dialogs.|
|frontend/app/ui/shared.tsx|Load, Panel, Heading, Select, Years, Issuer, Pdf and label helpers for route components.|
|frontend/app/page.tsx, compare/page.tsx, ui/dashboard.tsx|Overview and comparison entry points use compareCompanies, shared financial components and recent history.|
|frontend/app/ui/financial.tsx|Chart, Highlights, Table, Value and PassageDetail use typed backend results, decimal strings and shared panels for Dashboard and research.|
|frontend/app/research/page.tsx|Composer, findings, saved ID lookup and timeline use research methods, financial views and history badges.|
|frontend/app/library/page.tsx|Report filters and FTS search via reports, search and Pdf.|
|frontend/app/history/page.tsx, ui/history.tsx|Paginated HistoryList uses recent and summary fields. Reused in compact mode on Overview.|
|frontend/lib/api.ts|Existing typed fetch methods plus Summary and recent used by HistoryList.|
|frontend/package.json, package-lock.json|npm dependencies for local typography and line icons.|
|frontend/tests/workspace.py|Standalone Python Playwright checks against running development servers. Intercepts POST.|
|backend/app/api/research.py, db/research.py|GET runs delegates to recent using the existing DB dependency and local guard.|
|backend/tests/test_research.py|Temporary SQLite and fake provider tests including pagination, privacy and access.|
## Module 7.1 workspace refinement

- frontend/app/ui/format.ts centralizes issuer codes, display names, decimal grouping and durations. shared.tsx reuses this metadata.
- ui/dashboard.tsx orders the overview and comparison views. ui/financial.tsx renders rankings, values, charts and evidence from API data.
- ui/shell.tsx owns keyboard commands and dialogs. ui/history.tsx filters and pages saved summaries.
- research/page.tsx handles suggestions, validation, results and recorded events. library/page.tsx renders reports and highlights matches as text. globals.css defines responsive layouts.
- frontend/tests/workspace.py exercises browser flows with intercepted submissions.
## Module 8 publications

|File|Responsibility and caller|
|---|---|
|backend/app/api/publications.py|Registered by main.py. Uses the existing DB dependency, research guard and Result model to validate requests and serve PDFs.|
|backend/app/services/publication.py|Called during API preparation. Checks historical citations, reviewed evidence, Module 4 formulas and rankings, then assembles display rows and chart scales.|
|backend/app/services/renderer.py|Called by composition. Uses Jinja, Playwright Chromium and PyMuPDF to print and verify.|
|backend/app/services/publication.html|Autoescaped shared print template loaded by renderer. Includes conditional tables, vector chart, disclosures and sources.|
|backend/app/db/publications.py|API storage layer. Initializes the archive schema, checks SHA-256 and publishes files without replacement.|
|frontend/app/reports/actions.tsx|Research results use this component and lib/api.ts for eligibility, formats, submission, retry and publication links.|
|frontend/app/reports/page.tsx|Shell destination. Uses typed metadata and shared controls for library, search, pagination and PDF preview.|
|backend/tests/test_publications.py|pytest synthetic research fixtures exercise storage, evidence, rendering and API errors.|
|frontend/tests/publications.py|Standalone Playwright check against local saved runs. Generates or reuses real exports and blocks research submission.|
## Module 8.1 report quality

backend/app/services/insights.py supplies canonical labels to publication.py and deterministic comparisons and scoped disclosure selection to renderer.py. It uses Decimal and Module 4 display rounding. publication.html renders citations and the appendix. The typed Reports page identifies publication versions.
## M8.5A private document intake

|File|Responsibility and caller|
|---|---|
|backend/app/api/documents.py|FastAPI router registered by main.py. Shared local guard and DB dependency, streamed Starlette multipart parser, typed status, metadata and evidence responses.|
|backend/app/ingestion/intake.py|Called by documents. Initializes staging tables, copies with limits, runs the worker, detects metadata and atomically links the archive file.|
|backend/app/ingestion/pdf_worker.py|Standalone PyMuPDF child of intake.analyze. Checks PDF structure, counts pages and returns bounded native text and visually sorted headers.|
|backend/app/ingestion/metadata.py|Pure Python detect and statement functions called by intake. No SQL, network or LLM.|
|backend/app/ingestion/sources.py|Shared copy_envelope calculates the digest and verifies PDF markers. Existing copy_pdf retains the approved importer's additional validation.|
|backend/tests/test_intake.py|Synthetic PDF, metadata, storage, API, rollback, isolation and duplicate tests with temporary SQLite.|

## M8.5A.1

`ingestion/pdf_worker.py` provides layout to `ingestion/metadata.py`. `ingestion/reprocess.py` uses `intake.analyze`, the existing connection and detector for explicit UUID replay. `ingestion/intake.py` initializes history. Paths are relative to backend/app. `api/documents.py` exposes evidence. `backend/tests/test_intake.py` covers spreads, dates, notes and replay.

## M8.5A.2 hybrid document understanding

backend/app/ingestion/document_prompt.py holds the exact document-1 instructions and six synthetic examples. understanding.py prepares bounded evidence, verifies Answer/Decision objects and records fallback usage. pdf_worker.py supplies layout and isolated preview. metadata.py emits deterministic evidence. intake.py and reprocess.py invoke understand on new bytes or verified archives. agent/provider.py supplies Gemini.document via the shared request client. core/config.py and backend/.env.example configure opt-in. api/documents.py exposes provenance. backend/tests/test_understanding.py uses synthetic pages and mocked providers.

## M8.5B staged financial extraction

backend/app/extraction/tables.py matches labels, year bands and scales. table_worker.py isolates PyMuPDF and calls layout.read_rows. staged.py handles archive checks, selection, persistence and responses. cell_prompt.py defines source-cell-1. api/documents.py exposes local endpoints. backend/tests/test_staged_cells.py supplies synthetic tests. eval/evaluate_staged.py scores saved runs against eval/staged_cells.csv independently of runtime code.

## M8.5C financial verification and human approval

backend/app/api/verification.py defines local review routes and action models, registered in main.py. extraction/review.py binds revisions to staged snapshots and records events. extraction/verification.py verifies cells and reconciles statements via extraction/table_worker.py. db/promotion.py adapts db/financial.sql and inserts explicit reviews. db/facts.py retains printed references per cell. api/facts.py accepts registered code formats. api/library.py serves approved staged reports locally. backend/tests/test_verification.py covers synthetic transitions and rollback.

## M8.5D document onboarding and review

frontend/app/ui/shell.tsx adds Documents. frontend/app/documents/page.tsx lists uploads and handles PDF transfer. [id]/page.tsx in that directory renders the grid, evidence, history and confirmation forms. documents.css scopes responsive styling. frontend/lib/documents.ts wraps the existing base URL and document API. backend/app/api/documents.py serves local verified bytes and verification.py supports full snapshots. frontend/tests/documents.py intercepts API calls with temporary FastAPI data.

## M8.5D.1 extraction reliability

ingestion/metadata.py recognizes title variants and facing tables. extraction/tables.py maps split dates and labels, table_worker.py collects source cells and verification.py proposes liabilities. staged.py and cell_prompt.py constrain optional semantic selection. review.py blocks circular validation. frontend/lib/documents.ts and the document detail page expose both input links. backend/tests/test_generalization.py uses synthetic layouts. eval/evaluate_generalization.py reads staged_cells.csv and additional_cells.csv against local snapshots.

## M8.5E dynamic workspace

backend/app/db/registry.py resolves names, aliases, stable IDs, approved years and indexing. db/promotion.py handles atomic registration. api/library.py exposes workspace data. services/comparison.py and financial_validation.py read approved inputs via db/facts.py. agent/planner.py, models.py and tools.py validate dynamic research. services/publication.py, renderer.py and publication.html build saved exports. frontend/lib/workspace.ts persists the selection shared by dashboard.tsx and research/page.tsx. documents/[id]/page.tsx manages explicit approvals. backend/tests/test_workspace.py exercises synthetic approvals through exports.
