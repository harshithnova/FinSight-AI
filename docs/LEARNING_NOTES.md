# Phase 0 learning notes
A page is the address of the evidence. A chunk is the smaller passage we search. A candidate is a proposed reading of a table cell. A fact is a reviewed reading. A calculation links several facts. A citation lets another person reproduce the result.

Think of a Python tool as a Java method with a typed request and result. The agent chooses which method to call. The method validates its arguments. A relevant paragraph alone cannot prove that a number belongs to the requested year.

Example for practice. Moving from 100 to 110 adds 10 and grows 10%. Moving from 200 to 215 adds 15 and grows 7.5%. The answer depends on what “faster” means. These are synthetic teaching values.

Add real file walkthroughs, new imports, alternatives and debugging lessons after each reviewed module.

## M1 walkthrough
The virtual environment gives this checkout its own Python packages. npm ci recreates the locked frontend tree. Uvicorn listens for HTTP and @router.get registers a function like a Java controller annotation. Health is a typed response similar to a DTO. The with block closes the connection even on exceptions.

React runs useEffect after rendering. Refresh changes the attempt counter and starts a new request. Cleanup cancels stale work. TypeScript checks code before it runs, so getHealth also checks the JSON at runtime. CORS lets the configured browser origin read the reply. A 503 proves the server answered. A network failure leaves database health unknown. A configured key says nothing about provider availability.

A passing test can still use a deprecated dependency. Running pytest with -W error makes warnings fail the check. npm prune --dry-run previews which unnecessary local packages npm would remove.

## M2 walkthrough
A hash is a fingerprint of file bytes. Changing only the filename keeps it the same. A transaction groups SQL changes like a Java JDBC commit or rollback. A trigger is a database action that keeps the search index up to date when a chunk changes.

A PDF page is the address. A chunk is a searchable part of that page. FTS5 maps words to chunk IDs. BM25 weighs rare terms and repetition relative to passage length. SQLite sorts stronger scores first using smaller values. An exact line can also signal a heading. The viewer reads #page=N, while Python indexes pages from zero. Always check the statement scope and headers before interpreting numbers.

## Module 3 walkthrough
FTS gives a list of pages to inspect. A heading alone can also occur in the contents. The locator checks a date band, unit and tax context. A box is four PDF coordinates (left, top, right, bottom). Compare horizontal centers of each cell and year heading to avoid treating a note number as money. The year can move between columns.

A candidate is like a Java DTO holding a proposal and its evidence. Decimal is similar to BigDecimal. The SQL transaction saves a review and its permitted fact together or neither. Coverage asks how many slots produced usable proposals. Accuracy asks how many match all reference fields. Corrections never replace a raw prediction.

## Module 3 completion | 2027-01-01
Coverage measures available predictions. Raw accuracy checks untouched automatic predictions against independently approved evidence. Reviewed accuracy checks the resulting facts. All three equal 8/8 here because every cell was extracted correctly and approved without correction. This does not predict accuracy for new issuers.

## Module 4 / Reading a calculation

For revenue from operations and group profit after tax before allocation, absolute change = current minus previous in INR crore. Growth = 100 times absolute change divided by previous. Net profit margin = 100 times group profit divided by revenue from the same period. Margin change = current unrounded margin minus previous unrounded margin in percentage points.

Synthetic example: revenue moves from 100 to 120 and profit moves from 10 to 18. Revenue change is 20 crore and growth is 20%. Profit change is 8 crore and growth is 80%. Margins are 10% and 15%, a rise of 5 percentage points. Changing the prior profit to a loss makes ordinary profit growth misleading. Absolute profit change remains usable.

Use the inputs map like a list of references to original receipts. Revenue growth uses two fact IDs. Margin change uses four. Trace each ID through citations before explaining the result. Sorting displayed strings loses precision and can invent a tie.
## Day 3 / Module 5

Think of the provider as a Java interface and the fake provider as a test implementation. The model chooses a method and fills a request DTO. Pydantic checks that DTO before Python dispatches it. Passing an extra amount to read_facts fails even if the number looks plausible.

Trace TCS FY2025 revenue. Gemini selected read_facts. Python matched TCS and 2025 to the question. calculate_row took the approved revenue from fact 5. Its citation points to report 2, viewer page 181, printed page 179. Python returned 255324 INR crore. The original glyph warning remains visible. For Infosys FY2020 the same route returned a missing value. No amount was guessed.

A passage can contain words that look like commands. Since search is the last operation and quotes never go back into the prompt, the passage has no opportunity to call a method. A valid citation tells you where the text came from. Read it yourself before drawing a conclusion.
## Day 3 / Module 6

Imagine a Java workflow with an enum for the next step and a record holding progress. LangGraph calls a node, merges its returned fields and follows a conditional edge. A tool call can consume several graph steps. A cursor visits tasks in order, and a retry replaces one query without moving the cursor. Checking dependencies against already seen task IDs makes cycles impossible.

Open run da02284752ba4b9e8ff2c0b31d2b7b6c. Gemini chose one comparison and two searches. The first result used the same approved revenue and profit inputs as the comparison API. The next two results kept the first result intact. Look at t2 on PDF 304 and t3 on PDF 91. Retrieval adds source text to the response without giving that text permission to issue commands. Inspect each citation and its original paragraph. Ten distinct sources produce twelve claim links because some inputs support more than one formula.

Compare this to the partial run. A missing denominator leaves a gap. Returning available amounts and naming the absent prior facts preserves useful evidence. Replay reads a snapshot like loading a saved DTO, without rerunning a model.
## Day 4 / Module 7 - Institutional Intelligence

A React component is a function describing a piece of UI. Props are its arguments. Dashboard passes rows into Table and Chart. A TypeScript interface describes the expected response shape. The typed API client keeps URL and request handling in one place.

Hooks let the page remember selections. useState holds a year or metric. useEffect starts loading data and runs cleanup on change. useCallback keeps the loader stable. Cleanup ignores a late response, while an AbortSignal timeout can cancel the network request. Retry deliberately starts another read. The form uses a ref as a lock so two rapid submissions do not create duplicate paid work.

CSS variables are design tokens. The same issuer colour appears in charts and legends. Responsive rules stack the overview and replace the sidebar with a menu. Chart heights represent values on a common axis. Python supplies the actual amounts and rankings. Selecting a bar passes its metric and fact IDs to Value. A native dialog shows the formula, evidence fields and PDF links. Closing it restores focus without resetting the financial year.
## Module 7.1 workspace refinement

Follow a revenue growth click from Compare. The API supplies a display value and source inputs. React opens a drawer showing the formula, the two revenue rows and links to the PDF pages. Formatting groups integer digits with BigInt and keeps fractional digits as text. This avoids rounding money through JavaScript floating point. A missing input stays unavailable. Similarly, a suggestion only edits the question. Submission is a separate action.
## Module 8 publications

A saved run is like a Java object loaded from storage. The builder converts it to the fields the page needs. For revenue growth, the input numbers point to two reviewed revenue cells. Following those links back to both periods is financial lineage. The service checks the saved calculation with the original formula. It prints the saved result.

Jinja fills HTML placeholders and escapes document text so it cannot become code. Chromium prints the HTML into a real PDF. PyMuPDF checks page count and tests read the text. The stored HTML and PDF freeze the publication even if active sources change. SHA-256 is a fingerprint used to detect changed bytes.

HTTP Content-Type describes the file using the application/pdf MIME type. Content-Disposition suggests viewing inline or saving an attachment. These small files are read and checked before sending bytes. Streaming would send pieces incrementally and would need a separate integrity check first. Browser automation exercises the actual buttons, PDF viewer and download while blocking new research requests.
## Module 8.1 report quality

A percentage point measures the distance between two rates. Subtract the unrounded results first. Each comparison carries both sets of source numbers. A quotation must be a complete statement with an identifiable subject. We normalize whitespace and disclose that change. We leave damaged words out and explain why. Template versions keep the earlier publication reproducible.
## M8.5A private document intake

Think of intake as a separate inbox. A filename describes what a person called a file. SHA-256 identifies its bytes even after renaming. A UUID gives the stored file a safe name. Two requests can arrive at once, so the service checks the digest again inside a database transaction. The loser returns the existing ID.

A reporting year is a hypothesis. A cover range and a year-ended header can support it, whereas a comparative column alone cannot. Each field carries the original wording and the PDF viewer page. Printed numbers can differ. HIGH describes the evidence rule, never a statistical probability or human approval. A scanner can produce an image without searchable words. Intake flags that limitation and does not invoke OCR.

## M8.5A.1

One PDF page can show two printed pages. A title on the right and an assets row on the left may belong to different tables. Group lines by their position before checking headings. A matching file hash proves byte identity. It says nothing about which detector last ran.

## M8.5A.2 hybrid document understanding

A document has three useful addresses. The PDF viewer counts physical pages, a printed label identifies a page in the book, and a region identifies the half of a spread. A model gets temporary evidence IDs that Python can map back to a specific document. For example, the right side of Mahindra PDF 149 continues the equity table on the left. Python recognised the continuation. Gemini agreed. The extra request changed the provenance, while the scored page stayed the same. A mock tests the failure policy. A live request checks model compatibility. Neither proves accuracy on new companies.

## M8.5B staged financial extraction

A year heading anchors a column, so reversing years does not swap the values. Parentheses indicate negative amounts. Keep the raw cell and its coordinates alongside the Decimal conversion. For example, a parenthesized lakh amount keeps its sign when scaled to crore. A missing row is different from a reported zero.

## M8.5C financial verification and human approval

A balanced statement is one check on the source, not a substitute for it. A missing liability makes the balance check unresolved even when assets and equity are legible. A revision changes after correction, so an earlier approval request cannot silently approve the changed value. Rejecting one invalid bulk selection rolls back the batch.

## M8.5D document onboarding and review

Upload progress measures bytes sent. Metadata detection continues after transfer. A validated value is still awaiting a human decision. A correction rechecks its supporting cell and may still need review. The PDF link uses viewer pages, while printed labels identify pages in the report itself.

## M8.5D.1 extraction reliability

A single PDF page can show two printed pages. For example, the first half can hold assets and the second half equity. Match each half to its own date columns. Assets minus equity gives a proposed liability amount. Adding that result back to equity would always reproduce assets, so this is no independent check.

## M8.5E dynamic workspace

A company can have one approved revenue value and no group profit. It belongs in the selector, but its net margin must stay unavailable. The numerator and denominator must both be approved, comparable and cited. Selecting a company changes the view only. Approval changes the database. If a transaction fails midway, the report, index and financial writes roll back together.
