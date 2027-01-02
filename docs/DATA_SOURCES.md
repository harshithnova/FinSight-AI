# Source register
- [TCS integrated annual report FY2024–25](https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2024-25/ar/annual-report-2024-2025.pdf) • start at printed p. 179 per brief. Verify viewer page independently.
- [Infosys integrated annual report FY2024–25](https://www.infosys.com/investors/reports-filings/annual-report/annual/documents/infosys-ar-25.pdf) • locate consolidated Ind AS statement of profit and loss. Exclude standalone tables.
- Report year 2025 includes fiscal periods ending 31 March 2025 and 31 March 2024. Store download URL, timestamp, SHA-256, one-based PDF page, printed label if present, heading, row, column heading, raw text, coordinates and unit. Check the actual files before assigning page references. No local PDFs ingested yet.
- Use revenue from operations excluding other income and profit for the year after tax before allocation to owners and non-controlling interests. Reject shareholder-only profit. Consolidated INR crore only. Preserve Indian grouping in raw text, validate grouping before removing separators. A dash is missing until reviewed.
- Independently transcribe 2 firms × 2 years × 2 metrics into a separate test key with sources before inspecting automatic output. Never use this key to populate the database.
- Brief arithmetic check in INR crore, FY2024 to FY2025. TCS 240893 → 255324 (+14431, 5.99%). Infosys 153670 → 162990 (+9320, 6.06%). These expectations are for testing only.

## M2 verified local copies, FY2024-25
Both URLs above returned HTTP 403 to HTTPX2. User supplied manually downloaded originals. Copied from Downloads to data/raw, compared source and destination SHA-256, checked issuer and period in the PDFs, then imported with the registered official URLs. Hashes establish local identity, not independent issuer authentication.

|Code|Local input|SHA-256|Viewer pages|Chunks|Sparse viewer pages|
|---|---|---|---:|---:|---|
|INFY|INFY_FY2025.pdf|a2b9acdfbe79586ffdbe1780c4f14e5b2630743a4c81ee626f812f4c2fff1b44|369|1421|369|
|TCS|TCS_FY2025.pdf|62ace414871697ed4c7ef34fd235fc3c89ed6208a30afe5ff2e49b5260fd8a57|336|1262|1, 333, 334|

Consolidated statement title located on INFY viewer page 276 (printed 304) and TCS viewer page 181 (printed 179) from extracted headers. No global offset inferred. Chromium confirmed both printed labels. Only these two were entered in the local database by matching sha256 and pdf_page. Other labels remain null. Fresh imports require separate visual review. These are navigation checks only.

## Module 3 / Reference provenance
Rendered the two active archives listed above and transcribed the group rows directly from the consolidated statements before developing the parser. Both original files and archived copies matched registered hashes. The user explicitly approved all eight reference values on 2027-01-01. Only the verification fields changed to human_approved. Both TCS glyph recoveries were explicitly confirmed. The reference is separate from candidate decisions.

Accept Revenue from operations only. Exclude other income, total income and segment amounts. Accept Profit for the year following tax and before other comprehensive income or attribution. Exclude operating and pre-tax profit, shareholder and non-controlling allocations, comprehensive income, standalone and notes. TCS uses an embedded Rupee font and a missing digit mapping in its light typeface. Two revenue cells preserve a recovered-glyph warning.
## Module 8 publications

Publications use stored reviewed inputs and exact registered chunk bodies. A claim must match its run, task, source report, page and fact or chunk. Report identity remains valid after deactivation. Official URLs must match the source registry. Reused facts share numbers. An executive excerpt can be shortened and retain its detailed reference number. Historical report text may contain extraction spacing or overlapping passages. Read the linked annual report in context.
## Module 8.1 report quality

For the saved FY2025 comparison, Infosys PDF 304 provides an explicit group currency exposure. PDF 225 is company commentary. TCS PDF 91 contains damaged risk text and PDF 90 includes outlook language. Neither TCS passage supports a clean group risk quotation. This finding is limited to the saved passages.
## M8.5A private document intake

A locally supplied document is untrusted. Its claimed issuer, reporting period and labels cannot extend SOURCES. No original URL is inferred from its filename. Tests used only the two approved annual reports plus temporary synthetic documents. No new downloads.

## M8.5A.1

Existing private uploads only. Fresh parsing preserved archive bytes, identity and raw text. Statement locations in TESTING.md identify comparative fixtures, never approved inputs or runtime rules.

## M8.5A.2 hybrid document understanding

The six FY2025 private staging reports are now development examples. ITC PDF 156?161 and 250?255 correspond to printed 138?143 and 232?237. Mahindra PDF 148?150 and 185?188 correspond to printed 283?288 and 357?364. Printed 364 is notes. Physical 187 contains both equity and cash flows. ITC presentation currency is stated on 164 and 259. Mahindra's full legal name is in the auditor address on 180 and accounting policies on 151. No new production company or source was added.

## M8.5B staged financial extraction

The six local archives were inspected in rendered consolidated statement rows. The evaluation-only CSV binds 108 source cells to SHA-256, FY, physical and printed page. It is a development reference, without human approval. ITC uses the displayed pre-tax line and the final group profit including discontinued operations. Asian Paints PDF 223 shows separate operating revenue components. Only Berger PDF 205 presents an explicit total liabilities row among the six.

## M8.5C financial verification and human approval

FY2025 and FY2024 unresolved direct total liabilities for Infosys, TCS, Asian Paints, ITC and Mahindra. Asian Paints also lacks a direct revenue total on the identified P&L. No synthetic totals, new downloads or changes to extraction logic. Supplemental evidence requires an existing archived PDF page.
