"use client";
import { useState, useCallback } from "react";
import { Files, FileText, Search } from "lucide-react";
import { reports, search } from "../../lib/api";
import { Load, Heading, Pdf, Select, names, Issuer } from "../ui/shared";

export default function Library() {
  const [q, set] = useState(""),
    [company, filter] = useState(""),
    [year, period] = useState(""),
    [term, submit] = useState("");
  const load = useCallback(
    () => search(term, company, year),
    [term, company, year],
  );
  return (
    <>
      <Heading
        title="Document Library"
        subtitle="Search annual reports and verify passages on their original pages."
      />
      <Load load={reports}>
        {(items) => (
          <div className="stack">
            <form
              className="surface padded stack"
              onSubmit={(e) => {
                e.preventDefault();
                submit(q.trim());
              }}
            >
              <label htmlFor="terms">
                <Search />
                Keywords or quoted phrase
              </label>
              <div className="inline">
                <input
                  type="search"
                  id="terms"
                  required
                  maxLength={200}
                  placeholder={'Try "foreign exchange"'}
                  value={q}
                  onChange={(e) => {
                    set(e.target.value);
                    submit("");
                  }}
                />
                <Select label="Company" value={company} change={filter}>
                  <option value="">All companies</option>
                  {[...new Set(items.map((r) => r.company))].map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </Select>
                <Select label="Report year" value={year} change={period}>
                  <option value="">All years</option>
                  {[...new Set(items.map((r) => r.report_year))].map((y) => (
                    <option key={y} value={y}>
                      FY{y}
                    </option>
                  ))}
                </Select>
                <button disabled={!q.trim()} className="primary">
                  Search
                </button>
              </div>
            </form>
            {term && (
              <section className="surface">
                <h2 className="padded">Matching passages</h2>
                <Load key={[company, year, term].join(":")} load={load}>
                  {(hits) =>
                    hits.length ? (
                      hits.map((h) => (
                        <article className="passage" key={h.chunk_id}>
                          <div className="line">
                            <h3>
                              {h.company} · FY{h.report_year} · PDF {h.pdf_page}
                              {h.printed_page && " · Printed " + h.printed_page}
                            </h3>
                            <Pdf id={h.report_id} page={h.pdf_page} />
                          </div>
                          <p className="excerpt">{h.excerpt}</p>
                        </article>
                      ))
                    ) : (
                      <p className="empty">
                        No matching passages. Try fewer keywords or change the
                        filters.
                      </p>
                    )
                  }
                </Load>
              </section>
            )}
            <section className="surface">
              <h2 className="padded">
                <Files />
                Annual reports
              </h2>
              {!items.some(
                (r) =>
                  (!company || r.company === company) &&
                  (!year || String(r.report_year) === year),
              ) && <p className="empty">No reports for this selection.</p>}
              {items
                .filter(
                  (r) =>
                    (!company || r.company === company) &&
                    (!year || String(r.report_year) === year),
                )
                .map((r) => (
                  <article className="line passage" key={r.id}>
                    <div>
                      <h3>
                        <FileText />
                        {names[r.company]} · FY{r.report_year}
                      </h3>
                      <div className="inline">
                        <Issuer code={r.company} /> Annual report · PDF · #
                        {r.id}
                      </div>
                    </div>
                    <Pdf id={r.id} />
                  </article>
                ))}
            </section>
          </div>
        )}
      </Load>
    </>
  );
}
