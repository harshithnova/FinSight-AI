# FinSight AI

A financial research workspace designed to connect historical comparisons to evidence in company reports. Day 1, Module 1 delivers a local service overview. It checks API reachability, SQLite, full-text search and optional key presence. Module 2 adds local PDF import, full-text retrieval and a document library. Module 3 adds deterministic extraction and reviewed facts. Comparisons and AI calls remain future work. No investment advice.

## Windows setup

Use Python 3.12 with SQLite FTS5, Node.js 20.9+ (tested with 26.12), npm and Git. Open the repository root in VS Code. In PowerShell run once

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix frontend ci
```

Defaults work without environment files. For overrides copy backend/.env.example to backend/.env and frontend/.env.example to frontend/.env.local if absent. Restart after edits and rebuild for production.

|Setting|Meaning|
|---|---|
|APP_ENV|Backend environment label, development by default|
|DATABASE_PATH|Absolute or repository-relative SQLite path, default data/finsight.sqlite3. Keep custom files outside version control|
|FRONTEND_ORIGIN|Exact allowed browser origin, default http://localhost:3000|
|GEMINI_API_KEY|Optional backend-only secret. Presence does not validate provider access|
|NEXT_PUBLIC_API_BASE_URL|Public FastAPI origin without route suffix, default http://127.0.0.1:8000|

## Run from two root terminals

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

```powershell
npm.cmd --prefix frontend run dev
```

Open [Overview](http://localhost:3000), [API docs](http://127.0.0.1:8000/docs) and [health JSON](http://127.0.0.1:8000/api/v1/health). Stop the API with Ctrl+C, refresh the status and verify unknown results. Restart it and select Retry.

## Verify

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend ls --depth=0
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
```

FastAPI serves typed JSON through Uvicorn. SQLite uses Python's standard library. Next.js App Router renders React with TypeScript and Tailwind CSS. See [file map](docs/FILE_MAP.md) and [test record](docs/TESTING.md).

## Document library (Day 1, Module 2)

From the repository root in PowerShell, install the pinned requirements as above. Use the following commands individually. The first tries both official sites. The next two select one issuer each.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m backend.app.ingestion.importer
& $py -m backend.app.ingestion.importer --company INFY
& $py -m backend.app.ingestion.importer --company TCS
```

If a site rejects automation, use the [approved issuer links](docs/DATA_SOURCES.md). Verify the issuer and FY2024-25 on the original PDF before assigning a code. The local importer relies on your source identification. For manually saved originals in Downloads run

```powershell
& $py -m backend.app.ingestion.importer --company INFY --local "$HOME\Downloads\INFY_FY2025.pdf"
& $py -m backend.app.ingestion.importer --company TCS --local "$HOME\Downloads\TCS_FY2025.pdf"
```

Run the same command again to check duplicate status. Both paths archive a validated copy with its hash under RAW_DIR (data/raw). MAX_PDF_BYTES defaults to 104857600. CHUNK_SIZE defaults to 1200 characters and CHUNK_OVERLAP to 150. Keep overlap nonnegative and below size. Changes apply to new imports only.

Open [Document library](http://localhost:3000/library) with both services running. Search keywords or a quoted phrase, filter by company and report year, then open a PDF page. A match can be a contents entry or a standalone disclosure. Always inspect the original. Printed labels remain unknown unless independently reviewed for that file hash.

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/search?q=risk%20management&company=INFY&report_year=2025&limit=3'
& $py -m backend.app.ingestion.importer --rebuild
```

Rebuild restores FTS from stored chunks. New hashes for an existing period stay pending. Inspect the archived PDF against the official source. Only after review switch the active version with the full digest from the import summary.

```powershell
$hash = Read-Host 'Reviewed SHA-256'
& $py -m backend.app.ingestion.importer --activate-reviewed $hash
```

Keep PDFs and SQLite local. No OCR, financial table interpretation, model or unrestricted ingestion endpoint is included.

## Day 2 / Module 3 completed

Extraction uses the active hash-checked FY2025 archives. From the project root in PowerShell run

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m backend.app.extraction.cli extract
& $py -m backend.app.extraction.cli extract --company INFY
& $py -m backend.app.extraction.cli extract --company TCS
& $py -m backend.app.extraction.cli list
& $py -m backend.app.extraction.cli list --id 1
& $py -m eval.evaluate_extraction --version 1.0
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/facts?company=INFY&fiscal_year=2025'
```

Use extract to initialize the financial schema after ingestion. Each run records page diagnostics and missing slots. List shows raw text, coordinates in PDF points, year header, source identity, warning and evidence URL. No key is needed to extract. Only the offline evaluator reads the approved eval/financial_gold.csv. The reviewed local database contains eight facts. Fresh checkouts require separate imports, verified page labels and human decisions. Never seed facts from the CSV. See docs/TESTING.md for the independent review gate.

Only a human who has checked the original statement, period, amount and units should choose ONE decision per candidate. Decisions are final for that candidate. Never use reference matches as authorization. Example syntax using a selected ID follows.

```powershell
$idToReview = Read-Host 'Candidate ID checked in the original PDF'
& $py -m backend.app.extraction.cli approve --id $idToReview
& $py -m backend.app.extraction.cli reject --id $idToReview --reason 'Enter evidence issue'
& $py -m backend.app.extraction.cli correct --id $idToReview --value (Read-Host 'Verified amount') --reason (Read-Host 'Correction reason')
```

Use correction only for a verified amount on otherwise correct evidence. Reject wrong context. The API returns [] when no approved active facts exist. No growth, comparison or agent services are included.

## Day 2 / Module 4 comparison

Use the startup commands above and open [Swagger](http://127.0.0.1:8000/docs) or [FY2025 comparison](http://127.0.0.1:8000/api/v1/compare?companies=TCS,INFY&fiscal_year=2025). A fresh checkout needs local approved facts. The evaluation CSV never supplies runtime inputs.

```powershell
$root = 'http://127.0.0.1:8000/api/v1'
$data = Invoke-RestMethod "$root/compare?companies=TCS,INFY&fiscal_year=2025"
$data.rows | ForEach-Object { $_.company; $_.metrics.revenue_growth }
$data.citations.'5'
Invoke-RestMethod "$root/compare?companies=INFY,TCS&fiscal_year=2024"
```

The API computes consolidated March-year amounts, changes, growth, margins and metric-specific rankings from reviewed facts. Follow each inputs ID to citations for the period, raw evidence and source. See docs/API_CONTRACTS.md for partial results and docs/TESTING.md for live checks. The frontend has a typed client. The visual comparison screen is deferred.
## Day 3 / Module 5

### Day 3 / Module 5 - one historical question
From the repository root use the existing virtual environment. Keep GEMINI_API_KEY in ignored backend/.env. Health only checks presence. The first two commands are offline with respect to Gemini. The last explicitly sends one public question to Google and may consume quota. Confirm your project's tier first.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m pytest backend/tests/test_agent.py -q
.\.venv\Scripts\python.exe -m backend.app.agent.cli --live "What was TCS revenue in FY2025?"
```

The local CLI needs the populated library and reviewed facts for supported answers. Use one named issuer (both for comparison), an explicit four-digit year and one metric or topic. Never include secrets or private content. JSON shows verified input references, gaps and usage. See docs/TESTING.md for observed calls. No public model proxy or UI changes.
## Day 3 / Module 6

### Day 3 / Module 6 - local research
Keep the backend bound to loopback. Start it from the repository root with the populated reviewed library and ignored backend/.env. Use public questions only. POST sends the question and scoped filters to Gemini. Confirm the project quota before testing. Saved runs and their events can be read offline.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In a second PowerShell window or via http://127.0.0.1:8000/docs

```powershell
$api = "http://127.0.0.1:8000/api/v1"
$body = @{question="Compare TCS and Infosys revenue growth and net profit margins in FY2025. Identify one documented business risk for each company and provide supporting citations."; companies=@("TCS","INFY"); fiscal_year=2025} | ConvertTo-Json
$r = Invoke-RestMethod "$api/research" -Method Post -ContentType application/json -Body $body
$r.summary
Invoke-RestMethod "$api/runs/$($r.run_id)"
Invoke-RestMethod "$api/runs/$($r.run_id)/events"
```

Use one March year and named issuers or explicit filters. Check missing, warnings and the individual finding sources. No public deployment or private prompts.
## Day 4 / Module 7 - Institutional Intelligence

Start the loopback backend and run npm.cmd --prefix frontend ci followed by npm.cmd --prefix frontend run dev. Open http://localhost:3000. Overview and Compare use approved data from the local library. Choose a value to inspect the formula and PDF evidence. Use Research History to reopen a run without another model request. Only deliberate research submission sends a question to the configured provider. Use public questions. System status and Swagger are available in navigation.

See docs/DESIGN_SYSTEM.md for the UI rules and docs/TESTING.md for browser checks. The presentation layer needs a populated local database for the historical results. No export implementation yet.
## Module 8 publications

Open Research History, select a complete or useful partial run, choose Executive memo or Detailed report and select Generate report. The Reports workspace at /reports lists saved publications with preview, download and a link back to research. Generation is local and makes no provider call.

From the project root in PowerShell, install the pinned requirements and matching Chromium runtime once.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m pip check
```

Use the existing startup commands. GENERATED_DIR defaults to data/generated_reports relative to the project. Keep the database and PDF directory together in private backups. Local Windows storage must support hard links. Chromium uses local fonts. Verify the rupee glyph on new hosts.
## Module 8.1 report quality

The Reports library shows template versions. Generate from the original research again to obtain version 1.1. The archive keeps existing version 1.0 PDFs. An evidence gap means the saved text does not support a reliable quotation.
## M8.5A private document intake

The private staging API accepts digitally generated English annual reports for Indian non-financial businesses. Install the pinned backend requirements, run the existing backend and use Swagger at http://127.0.0.1:8000/docs or PowerShell from the project root.

```powershell
$base = 'http://127.0.0.1:8000/api/v1/documents'
$upload = curl.exe -sS -F "file=@data/raw/INFY_FY2025.pdf" "$base/upload" | ConvertFrom-Json
Invoke-RestMethod "$base/$($upload.id)/evidence"
```

Keep UPLOAD_DIR private and outside the web root. Defaults are data/intake, MAX_PDF_BYTES=104857600 (shared with approved ingestion), UPLOAD_MAX_PAGES=1200 and UPLOAD_TIMEOUT_SECONDS=120. Use local hard-link capable storage. Intake never approves a company, indexes passages or calculates figures.

## M8.5A.1

Run `.\.venv\Scripts\python -m backend.app.ingestion.reprocess <document-id>` from the root for a fresh staged analysis. Replace the placeholder with a UUID. Add `--save` to archive the previous version and update detection only. Duplicate upload continues to return stored analysis. See docs/TESTING.md for field results.

## M8.5A.2 hybrid document understanding

From the project root, run `.\.venv\Scripts\python -m backend.app.ingestion.reprocess <uuid>` to preview. Add `--save` to archive an older version and persist the new one. Upload duplicates still return the existing record. Use only approved reports. Document classification defaults to local Python. Setting DOCUMENT_GEMINI=true allows sending selected excerpts to Google even during a preview. DOCUMENT_IMAGES=true also permits a bounded preview for unreadable documents. See docs/TESTING.md and docs/ARCHITECTURE.md before enabling either.

## M8.5B staged financial extraction

POST /api/v1/documents/{uuid}/extract then GET /api/v1/documents/{uuid}/candidates locally. This saves 20 unapproved consolidated slots for the detected FY and prior FY. Run `.\.venv\Scripts\python -m eval.evaluate_staged` from the root to score the six existing archives. Missing totals stay missing. DOCUMENT_GEMINI is opt-in for ambiguous cell selection.

## M8.5C financial verification and human approval

Local review lives at /api/v1/documents/{id}/review. POST /validate then GET the queue and /evidence/{slot}. POST /correct or /reject with a reason. POST /approve requires explicit slot revisions and confirmation. See docs/API_CONTRACTS.md before any promotion. Automated validation never approves.

## M8.5D document onboarding and review

Open http://localhost:3000/documents with both local servers running. Upload a PDF or open a staged report. Choose Extract financials and Validate when available. Review each source before selecting facts. The Document Library remains the search view for published sources.

## M8.5E dynamic workspace

Open Documents, upload an official consolidated annual report, extract and validate. Inspect the cells, choose eligible years or values and confirm only those you have checked. Registration reuses the company when possible. Without a URL the reviewer must confirm the upload is official. The local PDF remains the evidence. Use View on Dashboard to choose approved companies and year. Run research from AI Research and export a verified result from saved research. No selection is required on first visit.
