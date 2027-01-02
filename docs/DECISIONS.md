# Proposed decisions
|Choice|How it helps and trade-off|
|---|---|
|Python 3.12, FastAPI, Uvicorn, Pydantic|Uvicorn serves HTTP, FastAPI maps routes to functions and Pydantic validates typed inputs and tool outputs. More structure than plain Flask|
|SQLite, sqlite3 and FTS5|One local file for joins and keyword search. Use parameterized SQL and transactions. Check FTS5 support on Windows. Defer SQLAlchemy and PostgreSQL until concurrency or migrations justify them. Keyword search misses synonyms, so try curated alternate terms once before considering vectors|
|PyMuPDF|Extract page text and positions with one parser. Add pdfplumber only if coordinates fail. No pandas for eight values. Review licensing before distribution|
|Python Decimal|Compute with decimal arithmetic and round only for display. Model arithmetic is difficult to audit|
|LangGraph and Gemini via google-genai|One stateful workflow with conditional tools, validation and a retry limit. More setup than fixed routing, but supports mixed questions. Check provider access on day one. Keep model configurable|
|Next.js, React, TypeScript, Tailwind and Recharts|Routes and components share typed data and styles. Recharts builds grouped bars. More setup than Streamlit, better control of the source drawer. Use native accessible controls first, defer shadcn/ui|
|Browser print styles|Save a checked HTML memo as PDF with no rendering server. Test A4 pagination in the demo browser|
|pytest and HTTPX2|Test calculations, fixtures and FastAPI routes without a live provider. Use frontend lint, type check, build and manual browser checks|
|GitHub Actions, optional Docker|Run offline checks in CI when a remote exists. Containerize only after local setup works. Defer hosting if storage or secrets are unresolved|

## M1 adopted
Use pydantic-settings for environment precedence, typed paths and secret masking. Use explicit connection closing because sqlite3 transaction context alone leaves connections open. Keep missing FTS5 visible separately from connectivity. Use native fetch with runtime validation and cancellation to handle malformed or stale responses. Use system fonts for offline builds. Defer live provider verification per Module 1 scope.

## M2
Use standalone PyMuPDF 1.28.2 for page text and blocks. The 2.3 bundle pulled in unnecessary layout and inference packages. Reuse HTTPX2. Reject redirects because only two complete URLs are approved. Three attempts maximum for transient errors, stop on long Retry-After or denial. Bound file size before in-memory validation to avoid Windows locks on malformed files.

Prefer 1200-character chunks with up to 150 characters of overlap to retain context while limiting repetition. Split at paragraphs, lines, spaces or finally character boundaries. SQLite FTS5 avoids an external index. An exact standalone line outranks inline mentions because BM25 alone buried the actual statement behind contents and notes. Within each group rank by BM25 then stable ID. Keep one hit per page. This hides some secondary matches and cannot resolve table semantics.

## Module 3
Existing PyMuPDF 1.28.2 exposes line boxes, glyph traces and embedded font maps. No new dependencies. Use exact normalized labels and position instead of token order. Horizontal distance to the matching year anchor must be below 43 percent of the column spacing and closer than a note header. Group lines within three vertical points. Join up to three label lines. Recovery requires a missing Unicode trace and unique digit mapping from a matching embedded typeface. Preserve raw and parsed evidence separately.

Decimal validates grouped strings before separators are removed. Missing markers stay unavailable. No unit conversions. Store a new run version for changed predictions. Prefer immutable one-shot review over a dashboard for this module.

## Module 4 / Exact amounts and comparable inputs

Use Decimal from validated fixed-point strings. Use a common working precision of at least 60 significant digits, increased to 10 times the longest input string length plus 12 when larger. The shared context prevents equivalent recurring fractions with differently padded inputs from receiving different precision. Multiplication precedes division. Margin change uses a common denominator so only one division is needed. Recurring fractions have finite working precision. Ranking uses the computed values before display rounding. All display strings use ROUND_HALF_UP to two decimals.

Only active reviewed consolidated INR crore March periods with matching company, canonical label, header, report, URL, hash and cell reference qualify. Negative revenue is invalid. Zero revenue remains a real amount but cannot be a denominator. A loss can produce a negative margin. Growth from prior loss is unavailable (negative_profit_baseline) while absolute change is retained. A zero baseline yields zero_denominator. Missing data never becomes zero. No additional dependency or frontend calculation.
## Day 3 / Module 5

Pinned google-genai 3.12.0, the only new direct dependency, for typed declarations, response parts, HTTP settings and usage metadata. Selected stable [Gemini 3.1 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) for low-latency routing and free-tier eligibility. The user confirmed project tier and quota for these tests. Access, model lifecycle and price can change. No model fallback or billing changes.

Use [function calling](https://ai.google.dev/gemini-api/docs/function-calling) as structured output. Python controls execution and exact financial strings. The configured key is explicitly passed with Vertex disabled. One client per CLI invocation, reused for retries and closed on exit. Default 20 s per attempt, 512 output tokens, zero retries. At most two configured retries for rate limits, timeouts, connectivity or selected 5xx responses. SDK attempts set to one. Exponential delay plus jitter respects Retry-After and aborts rather than waiting over 15 seconds. Permanent auth, permission and model errors stop. No automatic answer on failure. Use the existing deterministic APIs independently.

Usage includes correlation ID, model, prompt version, request and retry counts, provider and tool milliseconds, names and available prompt, candidate, total, thought and cache token counts. Counts come from the received response. No pricing configured, so cost remains null. CLI logs exclude prompt content, SDK exception text and secrets.
## Day 3 / Module 6

Pinned langgraph 1.3.6, the only new direct package, for the native [Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api). The transitive LangSmith library is used only to disable tracing. No hosted services or full LangChain install. Reuse Gemini 3.1 Flash-Lite for one plan, then run deterministic Python and extractive retrieval. The m6.1 live scope rejection led to a request-specific JSON schema with explicit task count and query alternatives in m6.2.

Limits default to six tasks, eight business attempts, one alternate retrieval per search, two maximum model attempts including retries (zero retries by default), 45 seconds, 48 graph steps, 600 question characters, 512 output tokens and two hits per search of at most 2000 characters each. No documents sent to Gemini. Gemini timeout is capped by the research timeout. The deadline is cooperative at node boundaries, not a hard interrupt of in-flight I/O or final safety checks. No transaction spans provider I/O. Final verification and saving still run on budget exhaustion.

Only run locally, without reverse proxies. Loopback, Host, Origin and request length checks are not authentication or a global quota. Scope uses conservative keyword and alias rules, so synonyms, mixed periods, unrelated topics or unknown issuers can confuse it. Risk topics are bounded to currency, cybersecurity, credit, liquidity and management queries. No automatic entailment test or proof that the top BM25 match is the best disclosure. No automatic cleanup of local history.
## Day 4 / Module 7 - Institutional Intelligence

Use @fontsource-variable/inter 6.0.3 for consistent offline typography and lucide-react 1.98.0 for line icons. Native modal dialogs manage focus and Escape. A CSS chart of labelled buttons is sufficient for two companies and up to two periods. Avoid a heavier chart dependency. Plot geometry uses finite numeric conversions only. Keep backend display strings for tooltips and tables, with Indian grouping via BigInt on the integer part. Only show years with inputs or explicit missing markers. Growth and changes without historical equivalents have only one period.

Saved titles describe normalized scope because original questions are intentionally absent. Reusing the existing snapshot avoids spending quota when history opens. The narrow SQLite projection uses pagination without a schema migration. A full last page can lead to an empty next page with a Previous action.
## Module 7.1 workspace refinement

Keep financial ranking and arithmetic on the server. Use a native dialog for command navigation. Derive library and history options from responses and constrain comparison to the supported pair. Load saved summaries in batches for cross-page filtering because the existing endpoint lacks full search filters. This increases initial history traffic as the archive grows. Consider server-side filtering before scaling.
## Module 8 publications

Playwright 1.60.0 prints selectable HTML and SVG in Chromium. Jinja2 3.1.6 provides strict variables and automatic escaping. This shares a layout with printable HTML at the cost of a browser installation. Existing PyMuPDF verifies output. Memo retries reduce metric groups, keeping company comparisons together. If essential content cannot fit, publication fails clearly. Change the template version when changing published layouts. Before multi-user deployment add authentication, per-user storage, retention, bounded job scheduling and server pagination.
## Module 8.1 report quality

Compare saved unrounded Decimal results and round the spread once. Preserve the original input IDs. Prefer explicit group exposure sentences over company commentary. Reject uncertain words, fragments and opportunity text rather than guessing corrections. A narrow English phrase filter can miss valid risks. Original source passages remain available in saved research.
## M8.5A private document intake

Use python-multipart 0.0.32 for Starlette's streaming parser with one UploadFile, no extra fields and 16 KiB body overhead. This allows a body cap before framework spooling even for chunked requests. Copy in 64 KiB blocks with a separate byte check. At most two in-flight submissions per process. Bound parsing by time, pages, 500000 cross-reference entries, 150000 characters per page and 12 million per file. Native memory spikes and slow network clients still need OS and server controls.

Candidates are evidence, never approvals. HIGH denotes strong identity or title anchors and explicit statement units. MEDIUM denotes secondary evidence such as report notes or statement dates. LOW denotes indirect clues or unresolved ties, UNKNOWN absence. The highest score wins only when unique. Retain up to 20 distinct options per field and flag truncation or alternatives. Fiscal year ranges must be consecutive. Only explicit March year-end text supplies a period end. Uncertain exact dates stay null. Statement headings require structural terms, skip common contents and auditor headers and may inherit nearby section scope. Inferred scope is marked for review. Consecutive matches are possible continuation pages.

## M8.5A.1

Use adjacent margin numbers plus landscape geometry to separate spreads. Keep native text for rotated tables. Break ties between dates only with a resolved fiscal year. Keep uncertain metadata reviewable. Future document understanding could consume unresolved fields with bounded snippets and coordinates, returning separate cited suggestions for human review.

## M8.5A.2 hybrid document understanding

Use deterministic detection first. Keep the research planner independent of uploaded text. A continuation without a title can inherit scope only from compatible adjacent evidence. Gemini cannot invent a page range because IDs map to existing single regions. Positive proposals need local corroboration. A negative response leaves a review flag. Never promote outputs to financial facts. Version prompt and detector separately. Avoid sending arbitrary documents by default.

## M8.5B staged financial extraction

Extract directly reported consolidated rows only. Exclude shareholder allocations, combined equity and liabilities, segment values and gross cash movements. Capture an unlabeled equity subtotal only with adjacent non-controlling interests and liabilities context. Preserve raw and decoded cells. The optional model selects existing IDs only. Missing totals are never inferred from arithmetic.

## M8.5C financial verification and human approval

The five statuses separate unexamined, machine-validated, blocked, rejected and approved candidates. Existing reviewed duplicates are blocked even if amounts match. Accept corrections only by selecting a re-read source cell or supplying a separate disclosure page with a unique supported total. No arithmetic substitutes for missing direct evidence. Retain local-only authorization. Explicit confirmation records an operator decision, without authenticated user attribution.

## M8.5D document onboarding and review

Separate onboarding from production library search. Count approvals and rejections as human decisions. Show missing values within status totals. Preserve decimal strings, including zero. Require deliberate selection and confirmation before sending approvals. Manual corrections reference existing cells or eligible disclosure pages, never typed amounts.

## M8.5D.1 extraction reliability

Use separate detector and extraction versions. Retain previous snapshots and reviews. Require both unique consolidated balance sheet inputs from one hash-checked archive, year and scale for a staged subtraction. Re-read the evidence at validation. Keep the balance group unresolved when its only check would repeat the formula. A reported total takes precedence. A missing aggregate revenue row stays missing.

## M8.5E dynamic workspace

Prefer exact normalized legal names and unique explicitly labelled NSE symbols. Otherwise assign an ID-prefixed internal code based on the normalized name. Initials are search hints only. Ambiguous matches require clarification. Do not silently merge renamed entities or replace a report for an active issuer-year. Prior importer sources remain available for historical compatibility. Derived balance proposals remain blocked until supported independently.
