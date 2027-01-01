# Evaluation protocol • no results yet
Freeze an independently checked answer key outside runtime. Score each expected company, metric and period once. Require exact value, correct scope, unit, header and source page. Missing, ambiguous or duplicate unresolved cells fail. Record raw correct / 8 before review and reviewed correct / 8 separately. Report wrong cells and corrections. Target 8/8 reviewed. This tiny benchmark cannot establish general accuracy.

Use Decimal for growth = 100 × (current / prior − 1), change = current − prior and margin = 100 × group profit / revenue. Round to two decimals only for display. Test reversed columns, Indian separators, wrong units, other income, standalone rows, shareholder profit, missing profit, zero denominator, missing prior year, ties and mismatched periods. Check duplicate import, exact page links, malformed filters and empty results.

## Ten supported questions
1. What was TCS FY2025 revenue?
2. What was Infosys FY2024 revenue?
3. Which had higher FY2025 revenue?
4. Which added more INR crore year over year?
5. Which had the higher percentage growth?
6. What was TCS FY2025 group profit?
7. What was Infosys FY2024 group profit?
8. Compare FY2025 net margins.
9. What business risk did TCS describe in its FY2025 report?
10. What risk did Infosys describe and how did its revenue change?

Manually open every cited page. Score a question supported only if complete and every material claim has matching evidence, including both years for growth. Report supported questions / 10 and supported claims / total claims. Count abstentions on supported questions as failures. Target 10/10. Record model, prompts, hashes, runtime, tool calls, retry counts and available token usage. Compare expected routes with observed tools.

Separately test FY2023 revenue, FY2024 growth lacking FY2023, unindexed company and missing profit for honest abstention. Inject harmless instruction-like document text into a fixture and verify it cannot control tools. Simulate invalid model output, timeout and repeated empty search. Verify caps and sanitized logs. Run offline pytest, UI checks and a separate live smoke test. Manually trace a figure, open the correct page and inspect A4 print preview.

## 2027-01-01 | Module 1 results
From the root, .venv Python pip check and direct imports passed after installation finished. python -m pytest -q in the virtual environment passed 6 tests covering exact JSON, OpenAPI, key handling, SQLite and FTS5, closure and foreign keys, corrupt database recovery, degraded search and CORS. Starlette warns about future HTTPX TestClient support.

In frontend, npm ls --depth=0 listed all direct packages and extraneous @emnapi/runtime and tslib. npm warned about ESLint 9 support. Installed React, import and accessibility plugins exclude ESLint 10. npm run lint and npm run typecheck produced no diagnostics. npm run build succeeded.

Live /docs returned 200. Local Playwright Chromium received 200 for overview and health, showed Connected, Available twice and Not configured. Simulated network loss on Refresh produced Unverified and three Unknown states. Retry after reconnect fetched 200 and restored Connected. No horizontal overflow at 320, 375, 768 or 1280 pixels. Used UTF-8 console output after an initial Windows logging encoding error. Browser check was ad hoc. Financial evaluation remains pending.

## Module 1 audit | 2027-01-01
Replaced deprecated HTTPX fallback with HTTPX2 2.18.4 for Starlette TestClient. Removed old HTTPX from .venv. Imports and pip check passed. python -m pytest -q -W error passed 6 tests in 1.62s. Live SQLite FTS5 probe passed. npm prune --offline removed extraneous tslib and @emnapi/runtime. npm ls --depth=0 was clean. Lint, typecheck and build exited 0 with 3/3 pages generated. Chromium confirmed HTTP 200 for overview and health, three unknown states offline and successful retry. ESLint 9 support warning remains.

## M2 | 2027-01-01
Module 1 preflight passed all six tests. Final python -m pytest -q passed 24 tests in 5.95s including offline synthetic fixtures, mocked HTTP, invalid files, duplicate and version handling, rollback, FTS triggers and rebuild, filters, ranking, missing files and traversal. A malformed PDF initially left a temporary directory on Windows. Bounded memory validation fixed it. pip check passed. Frontend npm ls, lint, typecheck and build passed (4/4 static pages).

Live verification was separate. Local import twice returned duplicate on repeat with unchanged totals of 2 companies, 2 reports, 705 pages, 2683 chunks and 2683 FTS rows. After --rebuild there were zero mismatched chunk bodies and zero foreign-key violations. Both HTTP PDF hashes matched. FY2024 filter returned no reports for risk. Chromium verified overview, both library filters, empty search, offline retry, 375px width and PDF tabs for foreign exchange at 304 and 272. Confirmed the rendered consolidated statement pages in Chromium and checked the two manually reviewed printed labels through the API.

First viewer pages for quoted FY2025 queries after heading priority, not verified financial facts

|Query|INFY|TCS|
|---|---:|---:|
|Revenue from operations|196|307|
|Consolidated Statement of Profit and Loss|276|181|
|Foreign exchange|304|272|
|Risk management|122|260|
|Artificial intelligence|28|311|
|Profit for the year|283|254|
