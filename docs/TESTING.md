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

## Day 2 / Module 3 checkpoint
Preflight 24 passed. Final offline pytest 73 passed in 9.12 seconds, including synthetic reversed columns, split rows, note references, missing and ambiguous evidence, malformed amounts, scope and metric exclusions, transaction rollback, review constraints, facts API and strict evaluation. Fixed grouped Decimal conversion before the first successful run and candidate_id response mapping detected by the synthetic approved-facts test. pip check passed. npm ls, lint, typecheck and production build passed (4/4 pages).

Both live archives and local originals matched SHA-256. SQLite integrity ok, no foreign-key violations or mismatched FTS bodies. Companies/reports/pages/chunks/FTS unchanged at 2/2/705/2683/2683. Health, companies, reports, search and facts returned 200. Facts returned [] with or without the tested filters. Invalid company and fiscal year returned 422. Swagger schema includes /facts.

Extractor 1.0 selected INFY PDF 276 and TCS PDF 181. Four proposals per issuer across both metrics and March 2024/2025. Two TCS revenue cells have glyph_recovered. No other warnings. Reruns recomputed identical evidence. Coverage 8/8. No reviewed facts. Accuracy pending.

### Separate evaluation gate
The local provisional CSV was transcribed visually before extractor output. Original SHA-256 4FFF3A3153F45D2E11211E02D6C7E45A752D479E4D67D771F7B5E9BBEE10ED74 (Windows file bytes). Columns are company, metric, period_end, expected, currency, unit, scope, sha256, source_url, pdf_page, printed_page, raw_label, verification. Only after explicit independent user confirmation may the corresponding verification fields become human_approved. Keep corrections to the reference documented separately from prediction history.

Run python -m eval.evaluate_extraction --version 1.0 from the root with the project interpreter. All eight references must be approved to score. Missing, duplicate or unresolved raw slots fail. Key by company, metric and period, require exact monetary value, scope, unit, currency, hash, URL and both page references. Coverage counts single parsed extracted slots separately. The reviewed aggregate stays pending until all slots have reviewed amounts. This narrow benchmark cannot establish general accuracy.

## Module 3 completion | 2027-01-01
Version 1.0 evaluation after explicit user approval returned coverage 8/8, strict raw accuracy 8/8 and reviewed accuracy 8/8. Each issuer contributed revenue and group profit for both March year-ends. No corrections. The TCS recovery warnings remain. This measures only the two reviewed report versions. The evaluator reads the approved CSV offline. Fresh imports need independent printed labels and reviews.

Backend pytest passed 73 tests in 4.93s. pip check and SQLite integrity passed, with zero foreign-key violations and zero FTS body mismatches. The live API returned all eight facts matching the database including raw evidence. Each company-year filter returned two, FY2023 returned none and an invalid company returned 422. Health and search passed.

## Day 2 / Module 4 verification

Preflight 73 tests passed. Final python -m pytest -q passed 125 tests in 13.75 seconds, including 52 new cases. Synthetic unit tests cover Decimal precision, negative and zero baselines, invalid evidence, mismatches and ties. Temporary database tests exercise the actual view, review triggers, missing inputs, partial rows, filters, evidence and HTTP errors. An extra probe found that equivalent recurring ratios could receive different precision with padded amounts. Fixed by using a shared context and verified with a regression test. No code coverage percentage measured.

pip check, npm ls, lint, typecheck and Next production build passed (4/4 static pages). Chromium verified the overview connection, library search, browser fetch to /compare with eight citations and the Swagger operation. This was an ad hoc browser check.

Live FY2025 vs FY2024 verification used Fraction ratios independently calculated from the eight /facts records. All 22 values agreed within 1e-50 and all two-decimal displays and eight rankings matched. Both company orders returned identical JSON. FY2024 and FY2026 were partial with four sources each. FY2023 and FY2030 were unavailable. Both archive hashes matched. SQLite integrity ok, foreign-key violations zero, FTS search functional, unchanged evidence fingerprint before and after.

|Metric|INFY|TCS|
|---|---:|---:|
|Revenue FY2024 / FY2025, INR crore|153670 / 162990|240893 / 255324|
|Group profit FY2024 / FY2025, INR crore|26248 / 26750|46099 / 48797|
|Revenue change / growth|9320 / 6.06%|14431 / 5.99%|
|Profit change / growth|502 / 1.91%|2698 / 5.85%|
|Net margin FY2024 / FY2025|17.08% / 16.41%|19.14% / 19.11%|
|Margin change, percentage points|-0.67|-0.02|

INFY ranked higher in percentage revenue growth. TCS ranked higher for the other seven metrics, including a smaller margin decline. No aggregate ranking. Results apply to these two historical report versions.
## Day 3 / Module 5

Baseline pytest 125 passed. Independent eight-cell coverage, raw accuracy and reviewed accuracy each 8/8. Final pytest 181 passed (39.87 s), including 56 new offline cases. Use python -m pytest -q from the activated project environment. Fixtures use synthetic SQLite data, mock clients and SDK response objects. Tests cover invalid calls, retries, injection, missing years, conflicting metrics, approvals, altered sources, calculations, rankings and fallback. pip check, npm ls, lint, typecheck and production build (4/4 static pages) passed.

Before and after, SQLite integrity ok, zero FK failures, same financial evidence fingerprint and two archive digests. Eight active facts, two reports, 705 pages and 2683 indexed chunks. TestClient verified health, search, PDF retrieval, facts, complete 2025, partial 2024 and unavailable 2023 comparisons.

Live checks used the CLI run function with query_only, Gemini 3.1 Flash-Lite, prompt m5.1, no retries. One models.get plus four generate_content requests. No further model requests after tightening local metric checks. Token columns are input / output / total. Times are milliseconds for provider / tools.

|Public question|Selection and observed result|Evidence|Tokens|Time|
|---|---|---|---|---|
|TCS FY2025 revenue|read_facts complete, INR 255324 crore|verified fact 5|1137 / 30 / 1167|5125 / 31|
|Higher FY2025 percentage revenue growth|compare_companies complete, INFY 6.06%, TCS 5.99%|verified 1, 2, 5, 6|1145 / 37 / 1182|2375 / 16|
|Infosys FY2020 revenue|read_facts unavailable, missing_current_value|no value or citation|1138 / 30 / 1168|1797 / 0|
|Infosys FY2025 foreign exchange risk|search_reports complete, extractive only|verified PDF 304 chunk 1154 and PDF 225 chunk 843|1145 / 32 / 1177|1328 / 31|

All invoked verify_citations. Page 304 describes the Group while 225 uses Company wording. Do not merge scopes. 4694 reported tokens, cost unknown. Tests show these routes on these prompts only. Live failure handling and the other tools were tested offline. To repeat a live check after confirming quota, see README.
## Day 3 / Module 6

Preflight main 8a96e8c matched GitHub, 181 tests passed. Final 243 passed in 22.46 s including 62 new offline cases. Synthetic SQLite and injected planners exercise routes, scope, recovery, maximum six-task path, budgets, partial failures, replay, timeout, validation and rollback. pip check, npm ls, lint, typecheck and production build (4/4) passed. SQLite integrity ok, no FK failures. Same approved evidence fingerprint and archives, eight facts, two reports, 705 pages, 2683 chunks. Reference coverage, raw and reviewed each 8/8. Health, search, PDFs, facts and comparison regressions passed.

Live FastAPI TestClient with a real Gemini 3.1 Flash-Lite planner and one attempt per invocation. Three generations total, zero SDK retries. No further calls after the local API hardening. Token columns are input/output/total. Time is in ms through finalization before SQLite commit, separate from provider time.

|Run|Outcome|Tokens|Provider / run ms|Events|
|---|---|---|---|---|
|4b0d196b842846f69350d82bd411fa8a|m6.1 invalid_scope, zero tools|266/463/729|2609/2625|5|
|da02284752ba4b9e8ff2c0b31d2b7b6c|m6.2 complete FY2025|320/263/583|2047/2125|15|
|8abb15a6d12a4340be719246fe6ff714|m6.2 partial FY2024|279/131/410|1953/1968|9|

Primary question in README. compare_companies returned INFY 6.06% revenue growth, 16.41% net margin and TCS 5.99%, 19.11%. Input facts 1,2,3,5,6,7. search_reports for Infosys currency risk returned PDF 225/843 and 304/1154 (page/chunk). Group excerpt on page 304 includes "the Group is exposed to foreign exchange risk". TCS cybersecurity risk search returned 91/1755 and 90/1750. The former mentions "cybersecurity, sanctions compliance and human rights" and separate talent scarcity risk. Read the surrounding text before characterizing it. No retrieval retries. Three final checks passed. Ten distinct references, twelve claim links, 16 ms total tool time.

Secondary question: Compare TCS and Infosys financial performance for FY2024 and explain what growth information is unavailable. One comparison, four sources, no retries, sub-millisecond-resolution tool time recorded as 0 ms. FY2024 INFY and TCS margins 17.08% and 19.14%. Growth unavailable with missing_previous_value. Both snapshots replayed identically. Local Swagger HTTP 200 and completed run history verified over loopback. Reported tokens across three requests 1722. Cost unknown. These two successful examples are not a general accuracy estimate.
## Day 4 / Module 7 - Institutional Intelligence

On 6d2d24e 243 backend tests passed. After adding the listing test, 244 passed. pip check, frontend npm ls --depth=0, lint, typecheck and Next production build (7/7 static pages) passed. SQLite integrity ok, no foreign key violations, matching evidence fingerprint and report hashes, eight approved facts, 705 pages, 2683 chunks, three saved runs. Existing search, PDF, health, facts and comparison checks passed.

With both dev servers and original local history available, run python frontend/tests/workspace.py using a Python installation with Playwright and Chromium. The script uses the existing complete and partial records and intercepts all POSTs. Chromium passed six viewport checks (1440, 1280, 1024, 768, 390 and 375) across the five routes and saved detail with no page overflow or default chart label collisions. Tested mobile navigation, keyboard evidence activation, Escape and focus restoration, route changes, back, forward, reload, fiscal filters, company filter, chart changes, formula inputs, search and exact page PDF access, empty results, history events, unknown ID, empty history, error recovery and duplicate submit prevention. Submission outcomes were isolated browser fixtures.

Separate one-off browser verification forwarded the form POST to a temporary FastAPI test client with synthetic SQLite facts and an injected fake planner. A simulated TimeoutError verified the timeout message. No live Gemini generations or new real research runs. Screenshots of ten views reviewed locally. Refined article length, citation labels, event visibility, mobile table hints and chart labels. No formal WCAG audit or cross-browser certification. Mobile tables scroll within their own region. Test fixtures and screenshots do not populate production data.
## Module 7.1 workspace refinement

Module 7.1 verification passed. pip check, 244 pytest tests, npm ls --depth=0, lint, typecheck and Next production build succeeded. SQLite integrity and foreign keys passed. Verified 2 reports, 705 pages, 2683 indexed chunks and 8 facts against the API. Comparison returned complete, partial and unavailable for FY2025, FY2024 and FY2023 respectively.

Run python frontend/tests/workspace.py with both development servers running and saved complete and partial runs available. Chromium passed at 1920, 1440, 1366, 1280, 1024, 768, 390 and 375 pixels wide. Checked navigation, keyboard commands, drawer focus, PDF access, highlighting, history filters, recorded events, whitespace validation, duplicate submission prevention and recovery. All research submissions intercepted. Zero live Gemini generations.
## Module 8 publications

Final Module 8 run on Windows with Python 3.12 and Chromium. From the root use .venv/Scripts/python -m pytest -q. All 271 tests passed in 45.40 seconds including 27 publication cases. pip check and npm ls passed. Frontend lint, typecheck and Next production build passed. SQLite integrity and foreign keys passed with 8 approved facts, two reports, 705 pages and 2683 chunks.

Run .venv/Scripts/python frontend/tests/workspace.py and .venv/Scripts/python frontend/tests/publications.py against both servers with a saved complete comparison with disclosures and a partial run. The workspace suite passed at eight widths. Publication checks passed on desktop and mobile including keyboard retry, pending state, format changes, embedded preview, attachment download, empty results and return navigation. The latter writes local publications if missing. No live model generations.

PyMuPDF verified the FY2025 memo (one A4 page, eight official link annotations) and detailed report (three A4 pages, ten links), selectable percentages, rupee glyph, pages and file hashes. Inspected every rasterized page. Revised memo selection to keep comparable rows together. Rechecked all eligible saved runs after correcting recurring decimal validation for 72 significant digits. The FY2024 partial memo endpoint returned 200. Tests include concurrent reuse, historical sources, citation tampering, long labels and oversized content.
## Module 8.1 report quality

Module 8.1 passed 280 pytest cases in 66.16 seconds, pip check, npm ls, ESLint, typecheck, production build and both Chromium suites. Inspected all three final pages and verified all 9 memo and 10 detailed link targets against run citations. Confirmed A4 bounds, selectable values, 0.07 and 2.70 percentage point spreads, historical hashes and SQLite integrity. No live generation requests.
## M8.5A private document intake

Run .venv/Scripts/python -m pytest -q from the project root. Final suite passed 314 tests in 115.98 s including 34 synthetic intake cases. Covers malformed files, encrypted and raster documents, byte and page budgets, timeout, duplicates including concurrency, dates, ambiguity, evidence, rollback, isolation and schema reuse. pip check, npm ls, lint, typecheck, frontend production build and eight-width Chromium workspace regression passed. No live model requests.

Both approved originals returned 201 in live intake and isolated tests with neutral filenames. A renamed duplicate returned 200. Both are annual reports for FY2025 ending 31 March, INR crore. Infosys has 369 pages. Its consolidated balance sheet, profit and loss, equity changes and cash flow candidates are 274, 276, 278 and 283. Standalone candidates are 194, 196, 198 and 203. TCS has 336 pages. Its consolidated starts are 180, 181, 182 and 184 and standalone starts are 252, 253, 254 and 256. Pages 185 and 257 are possible cash flow continuations. Statement IDs here are PDF viewer numbers. These are candidates, not approved financial evidence.

Initially missed the spaced FY range and an equity heading stored after the body. Added range matching and alternate heading order. A temporary verification connection needed explicit closing on Windows. Rerun passed. The isolated database contained 705 staged pages with zero production reports, companies or FTS rows. Live production counts remained 2 companies, 2 annual reports, 705 pages, 2683 indexed chunks, 8 reviewed facts, 6 runs and 4 publications. No third approved annual report was available.

## M8.5A.1

### validation of detector 8.5A.2

Each field counts once. Compare legal names ignoring case and use exact physical PDF page sets including statement table continuations. Exclude notes, reserves narrative and signatures alone. Printed labels are separate evidence. References below come from inspection of the original reports. AP and BP were reprocessed in place. Regression results for TCS and Infosys are fresh parses only. Their before scores apply this same rubric to stored results.

| Report | Before | After |
|---|---|---|
| Asian Paints | 13/16 (81.25%) | 16/16 (100%) |
| Berger Paints | 5/16 (31.25%) | 16/16 (100%) |
| TCS | 16/16 (100%) | 16/16 (100%) |
| Infosys | 8/16 (50%) | 16/16 (100%) |

### Asian Paints Limited

| Field | Expected | Before | After | Status | Evidence |
|---|---|---|---|---|---|
| Company | Asian Paints Limited | Asian Paints Limited | Asian Paints Limited | Pass | PDF 172 |
| FY | 2025 | 2025 | 2025 | Pass | PDF 1 |
| Period end | 2025-03-31 | 2025-03-31 | 2025-03-31 | Pass | PDF 178 |
| Type | annual_report | annual_report | annual_report | Pass | PDF 1 |
| Currency | INR | INR | INR | Pass | PDF 178 |
| Unit | crore | crore | crore | Pass | PDF 178 |
| Pages | 282 | 282 | 282 | Pass | PDF page tree |
| Readable | Yes | Yes | Yes | Pass | Native PDF text |
| Consolidated balance sheet | 222 | 222 | 222 | Pass | PDF 222, printed 440–441 |
| Consolidated profit and loss | 223 | 223 | 223 | Pass | PDF 223, printed 442–443 |
| Consolidated equity changes | 224 | 224 | 224 | Pass | PDF 224, printed 444–445 |
| Consolidated cash flows | 225–226 | 225 | 225–226 | Fail → Pass | PDF 225–226, printed 446–448 |
| Standalone balance sheet | 177 | 177 | 177 | Pass | PDF 177, printed 350 |
| Standalone profit and loss | 177 | — | 177 | Fail → Pass | PDF 177, printed 351 |
| Standalone equity changes | 178 | 178 | 178 | Pass | PDF 178, printed 352 |
| Standalone cash flows | 178–179 | — | 178–179 | Fail → Pass | PDF 178–179, printed 353–355 |

### Berger Paints India Limited

| Field | Expected | Before | After | Status | Evidence |
|---|---|---|---|---|---|
| Company | Berger Paints India Limited | Berger Paints India Limited | Berger Paints India Limited | Pass | PDF 1 |
| FY | 2025 | — | 2025 | Fail → Pass | PDF 2 |
| Period end | 2025-03-31 | — | 2025-03-31 | Fail → Pass | PDF 204 |
| Type | annual_report | annual_report | annual_report | Pass | PDF 2 |
| Currency | INR | INR | INR | Pass | PDF 156 |
| Unit | crore | — | crore | Fail → Pass | PDF 156 |
| Pages | 262 | 262 | 262 | Pass | PDF page tree |
| Readable | Yes | Yes | Yes | Pass | Native PDF text |
| Consolidated balance sheet | 205 | — | 205 | Fail → Pass | PDF 205, printed 404 |
| Consolidated profit and loss | 205 | — | 205 | Fail → Pass | PDF 205, printed 405 |
| Consolidated equity changes | 206 | — | 206 | Fail → Pass | PDF 206, printed 406–407 |
| Consolidated cash flows | 207 | — | 207 | Fail → Pass | PDF 207, printed 408 |
| Standalone balance sheet | 154 | — | 154 | Fail → Pass | PDF 154, printed 302 |
| Standalone profit and loss | 154 | — | 154 | Fail → Pass | PDF 154, printed 303 |
| Standalone equity changes | 155 | — | 155 | Fail → Pass | PDF 155, printed 304–305 |
| Standalone cash flows | 156 | — | 156 | Fail → Pass | PDF 156, printed 306 |

### Tata Consultancy Services Limited

| Field | Expected | Before | After | Status | Evidence |
|---|---|---|---|---|---|
| Company | Tata Consultancy Services Limited | Tata Consultancy Services Limited | Tata Consultancy Services Limited | Pass | PDF 167 |
| FY | 2025 | 2025 | 2025 | Pass | PDF 1 |
| Period end | 2025-03-31 | 2025-03-31 | 2025-03-31 | Pass | PDF 181 |
| Type | annual_report | annual_report | annual_report | Pass | PDF 1 |
| Currency | INR | INR | INR | Pass | PDF 186 |
| Unit | crore | crore | crore | Pass | PDF 180 |
| Pages | 336 | 336 | 336 | Pass | PDF page tree |
| Readable | Yes | Yes | Yes | Pass | Native PDF text |
| Consolidated balance sheet | 180 | 180 | 180 | Pass | PDF 180, printed 178 |
| Consolidated profit and loss | 181 | 181 | 181 | Pass | PDF 181, printed 179 |
| Consolidated equity changes | 182 | 182 | 182 | Pass | PDF 182, printed 180 |
| Consolidated cash flows | 184–185 | 184–185 | 184–185 | Pass | PDF 184–185, printed 182–183 |
| Standalone balance sheet | 252 | 252 | 252 | Pass | PDF 252, printed 250 |
| Standalone profit and loss | 253 | 253 | 253 | Pass | PDF 253, printed 251 |
| Standalone equity changes | 254 | 254 | 254 | Pass | PDF 254, printed 252 |
| Standalone cash flows | 256–257 | 256–257 | 256–257 | Pass | PDF 256–257, printed 254–255 |

### Infosys Limited

| Field | Expected | Before | After | Status | Evidence |
|---|---|---|---|---|---|
| Company | Infosys Limited | Infosys Limited | Infosys Limited | Pass | PDF 56 |
| FY | 2025 | 2025 | 2025 | Pass | PDF 1 |
| Period end | 2025-03-31 | 2025-03-31 | 2025-03-31 | Pass | PDF 196 |
| Type | annual_report | annual_report | annual_report | Pass | PDF 1 |
| Currency | INR | INR | INR | Pass | PDF 194 |
| Unit | crore | crore | crore | Pass | PDF 194 |
| Pages | 369 | 369 | 369 | Pass | PDF page tree |
| Readable | Yes | Yes | Yes | Pass | Native PDF text |
| Consolidated balance sheet | 274–275 | 274 | 274–275 | Fail → Pass | PDF 274–275, printed 302–303 |
| Consolidated profit and loss | 276–277 | 276 | 276–277 | Fail → Pass | PDF 276–277, printed 304–305 |
| Consolidated equity changes | 278–281 | 278 | 278–281 | Fail → Pass | PDF 278–281, printed 306–309 |
| Consolidated cash flows | 283–284 | 283 | 283–284 | Fail → Pass | PDF 283–284, printed 311–312 |
| Standalone balance sheet | 194–195 | 194 | 194–195 | Fail → Pass | PDF 194–195, printed 222–223 |
| Standalone profit and loss | 196–197 | 196 | 196–197 | Fail → Pass | PDF 196–197, printed 224–225 |
| Standalone equity changes | 198–202 | 198 | 198–202 | Fail → Pass | PDF 198–202, printed 226–230 |
| Standalone cash flows | 203–204 | 203 | 203–204 | Fail → Pass | PDF 203–204, printed 231–232 |

### Failure analysis

- Asian Paints PDF 177 has “Balance Sheet” and “Statement of Profit and Loss” on opposite sides. PDF 178 pairs “Statement of Changes In Equity” and “Statement of Cash Flows”. The first return in statement() hid both right sides. “Statement of Cash Flows (Contd.)” on 179 and its consolidated counterpart on 226 failed the exact suffix check. printed() previously returned only 441 for the 440–441 spread on 222. Split at corroborated margins and inspect each half. During development the “Balance Sheet” tax columns on 197 and 241 exposed a need for a notes heading veto.
- Berger PDF 1 “STOCK. EXG/ AG/ 2025-26” tied with PDF 2 “Integrated Annual Report 2024-25” in detect(). The historical “Financial Year 2022-2023” on 109 added noise. An unresolved year suppressed the March 31, 2025 period on 204. Filter filing references and prefer report titles. “Presented in INR and all values are rounded-off to the nearest crores” on 156/207 was beyond the heading scan. Read explicit presentation notes. All eight tables were missed by statement() because “Statutory / Financial / Statements / Corporate” navigation pushed titles to lines 15–17 beyond nine. Read upper visual lines and check local table structure.
- Infosys table starts were correct. Exact matching missed continued titles and untitled “Particulars ... Equity share capital ... Other equity” on 199, 201–202, 279 and 281 and financing rows on 204. Use repeated headings or compatible columns adjacent to one prior table. Exclude 282. TCS 183/255 describe reserves. Fragmented “Y ear en d ed” columns include comparative years. Use the independently resolved FY only to break a period tie. Retain alternatives.
- All reports still flag continuation review. TCS retains alternative fiscal year and date. These four known reports measure regression only. Unnumbered spreads, ambiguous section context, rotated or scanned content and unusual currencies still need review.

Backend suite passed 320 tests including six new cases. pip check, npm ls, lint, typecheck and production build passed. SQLite integrity and foreign keys passed. Fingerprints matched for 1,249 intake pages and production companies, reports, pages, chunks, FTS, facts, runs and research reports. No model requests.

Renamed duplicate POSTs returned HTTP 200, existing IDs and fresh evidence for 15 and 10 statement regions. Four distinct hashes remained.
Workspace browser checks passed at eight widths after backend startup. Publication browser checks passed.

## M8.5A.2 hybrid document understanding

### Benchmark design and results

Replayed 54a47e2 (detector 8.5A.2) on all original archives and compared with 8.5A.3 Python and opt-in hybrid. Same 16-field rubric above. Printed scores require exact label sets for each scope and kind. False positives count unique incorrect scope/kind/physical-page tuples including unknown scope. Discovery recall uses kind and physical page before scope assignment, counting a spread once per kind. Original code exposed only returned candidates so A measures emitted candidates, not internal rejected hypotheses. No blind holdout remains.

|Report|A /16|B /16|C /16|A printed /8|A false positives|A discovered|A/B/C seconds|C live requests and tokens|
|---|---|---|---|---|---|---|---|---|
|Infosys|16|16|16|8|0|21/21|6.06 / 5.12 / 6.17|1, 3886|
|TCS|16|16|16|8|0|10/10|4.14 / 4.26 / 6.41|0|
|Asian Paints|16|16|16|8|0|10/10|4.22 / 5.14 / 7.17|0|
|Berger Paints|16|16|16|8|0|8/8|4.84 / 5.72 / 5.16|0|
|ITC|7|16|16|0|2|0/12|2.95 / 3.36 / 4.03|0|
|Mahindra|5|16|16|0|2|1/10|3.81 / 4.88 / 7.12|1, 1067|

A scored 44/48 metadata, 16/24 consolidated and 16/24 standalone. B and C each achieved 48/48 metadata, 24/24 consolidated, 24/24 standalone, 48/48 printed sets, 71/71 discovered and zero false positives. A/B timings include in-process parsing and detection. C additionally includes archive verification, isolated worker and staging writes. Timing differences cannot be attributed solely to Gemini.

ITC and Mahindra originally scored 12/32 when unseen. Exact title matching rejected inline date clauses. ITC PDF 156 has a 22 pt title versus an 8 pt employee-benefit column on 203. Page 166 is a policy sentence. Page 158 has a vertical 21 pt equity heading. The old currency declaration missed intervening company/group wording. Mahindra 148 has 1188 x 774 point spreads with printed numerals at 46.4% and 96.9% of the width. The previous outer margin test missed the first. Accounts headers failed scope recognition. Bare Rupees crores failed the money gate. PDF 231 was a subsidiary column. The abbreviated cover name failed strict matching until corroborated by an auditor address. The parser reached all pages. Discovery, context, selection and continuation failures explain the misses.

Live structured text review used gemini-3.1-flash-lite with document-1, batch limit 6, maximum 1 request per document, output cap 1536 and zero retries. Infosys PDF 199, 201, 202, 204, 279 and 281 used 3358 input and 528 output tokens. Mahindra 149 right used 1002 and 65. Both responses passed local checks. No field score changed. Image review, provider faults, injection and inconsistent IDs are offline tests. All six persisted in private staging with matching hashes, prior JSON archived, unchanged raw page and production fingerprints, SQLite integrity ok and no foreign key violations.

Final verification passed 334 pytest cases in 97.92 seconds, pip check, npm ls, lint, type checking, eight-page production build and Chromium workspace (eight widths) and publications. A missing import surfaced in cache replay and was restored. An earlier overlapping test run returned 422 in test_cleanup. The final suite passed without relaxing that assertion. After a browser connection failure both browser suites passed against the production build.

## M8.5B staged financial extraction

349 backend tests passed including 15 focused synthetic cases. pip check passed. Local TestClient POST, repeated POST and GET matched across all six staged reports. Six saved snapshots, unchanged source and production fingerprints, SQLite integrity ok, zero FK violations. No live model requests. Selection errors and success used mocks. Run python -m eval.evaluate_staged from the root. Correct / incorrect / missing counts out of 20 each were INFY 18/0/2, TCS 18/0/2, AP 16/0/4, BP 20/0/0, ITC 18/0/2 and MM 18/0/2. Exact amount, metric, FY, consolidated scope, INR crore and PDF/printed references required. Strict 108/120 including 12 unavailable direct totals. No blind generalization claim.

## M8.5C financial verification and human approval

360 backend tests passed, including 11 isolated verification cases. pip check clean. Synthetic approvals, rejection, corrections, invalid values, evidence tampering, stale revisions, duplicate approval, missing inputs, equation failures and transactional rollback covered. An in-memory copy retained all eight existing approved records and evidence through the schema upgrade. Production migration deferred until explicit promotion. Real runs used validation only. 80 validated, 40 require review (30 balance slots, 2 revenue gaps and 8 existing facts). No new approvals. Production and extraction fingerprints unchanged. Integrity ok and no FK violations.

## M8.5D document onboarding and review

TypeScript, ESLint, production build and 51 intake/verification tests passed. With the local UI running, use .venv/Scripts/python -m frontend.tests.documents for isolated Chromium upload, drag-and-drop duplicate, filters, extraction, validation, PDF access and integrity, correction, approval confirmation, bulk selection, rejection, history and responsive checks. Workspace Chromium passed at eight widths after preserving the Document Library command ordering. Read-only inspection of six reports retained 80 validated and 40 review-required slots. No production approvals or Gemini calls.

## M8.5D.1 extraction reliability

Run .venv/Scripts/python -m eval.evaluate_generalization from the root. Keep the earlier six-report benchmark unchanged. The new reference rows transcribe consolidated PDF cells in INR crore (million divided by ten where applicable). They are development checks without human sign-off. Compare amounts, units, periods, scopes and both pages. Count derived results separately using the two reference inputs. The 180-slot denominator includes missing values.

HUL PDF 185 right and 188 right lacked repeated headings. Bracketed A/B/C labels also hid cash subtotals. Wipro plural headings hid PDF 272 and 276-277. Exclude translated grids 384-385. Maruti PDF 1 used reversed title wording and PDF 199 split March from the date. Prior extraction selection required duplicate candidates, so missing rows never reached a model. Document logs show zero requests for the three uploads. No Maruti extraction snapshot existed before the gate was fixed. All nine new runs used deterministic paths.

366 backend tests passed. Frontend typecheck, lint, production build and isolated browser flow passed. Live review pages showed all nine grids. Repeat API calls retained nine current snapshots and eight historical runs. SQLite integrity and foreign keys passed. Original eight approved facts retained.

## M8.5E dynamic workspace

M8.5E verification passed 368 backend tests, frontend typecheck, ESLint and production build. Run .venv/Scripts/python -m frontend.tests.documents for the isolated upload and approval browser journey. Run .venv/Scripts/python frontend/tests/workspace.py against the development library for navigation, selection, unavailable metrics, history, eight viewport widths and retry. Research POSTs are intercepted. test_workspace.py uses a mocked planner with real database tools and Chromium executive and detailed PDF generation for one and three synthetic issuers. Existing two-company regression tests remain. No live Gemini calls. The initial approval fixture now asserts zero chunks before approval and three after two identical approvals. The previous live intake approval added 1,304 passages once, nine existing facts unchanged.
