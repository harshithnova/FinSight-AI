"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { reports, pdfUrl, search, type Report, type Passage } from "../../lib/api";

export default function Library() {
  const [items, setItems] = useState<Report[]>([]);
  const [hits, setHits] = useState<Passage[] | null>(null);
  const [company, setCompany] = useState("");
  const [year, setYear] = useState("");
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    reports().then(data => { if (active) setItems(data); })
      .catch(() => { if (active) setError("Could not load reports."); })
      .finally(() => { if (active) setBusy(false); });
    return () => { active = false; };
  }, []);

  async function run() {
    setBusy(true);
    setError("");
    setHits(null);
    try {
      setHits(await search(query.trim(), company, year));
    } catch (e) {
      setError(e instanceof Error && e.message.startsWith("Use up") ?
        e.message : "Could not search reports. Check the API connection.");
    } finally {
      setBusy(false);
    }
  }

  const visible = items.filter(item => (!company || item.company === company) &&
    (!year || String(item.report_year) === year));
  return <>
    <header><nav className="flex items-center justify-between">
      <Link href="/" className="brand flex items-center gap-3">
        <span className="logo"><i/><i/><i/></span>FinSight AI</Link>
      <Link className="docs" href="/">Overview</Link>
    </nav></header>
    <main className="library">
      <section className="hero">
        <small>Source documents</small>
        <h1>Document library</h1>
        <p>Search annual reports. Open the original page to verify each passage.</p>
      </section>
      <form className="panel" onSubmit={e => { e.preventDefault(); void run(); }}>
        <fieldset disabled={busy || !items.length} className="flex flex-wrap items-end gap-3">
          <label className="grow">Keywords or quoted phrase
            <input type="search" required maxLength={200} value={query} placeholder="Risk management"
              onChange={e => { setQuery(e.target.value); setHits(null); }} /></label>
          <label>Company<select value={company} onChange={e => { setCompany(e.target.value); setHits(null); }}>
            <option value="">All companies</option>
            {[...new Set(items.map(r => r.company))].map(c => <option key={c}>{c}</option>)}
          </select></label>
          <label>Report year<select value={year} onChange={e => { setYear(e.target.value); setHits(null); }}>
            <option value="">All years</option>
            {[...new Set(items.map(r => r.report_year))].map(y => <option key={y}>{y}</option>)}
          </select></label>
          <button disabled={!query.trim()}>Search</button>
        </fieldset>
      </form>
      <section aria-live="polite">
        {busy && <p>Loading…</p>}
        {error && <div className="error">{error}
          <button onClick={() => items.length ? void run() : window.location.reload()}>Retry</button></div>}
        {hits && <><h2>Matching passages</h2>
          {!hits.length && <p>No passages found. Try fewer words or change filters.</p>}
          {hits.map(h => <article className="panel" key={h.chunk_id}>
            <small>{h.company} · FY{h.report_year} · PDF page {h.pdf_page}
              {h.printed_page && " · Printed page " + h.printed_page}</small>
            <p className="my-4 whitespace-pre-line wrap-anywhere">{h.excerpt}</p>
            <a className="docs" href={pdfUrl(h.report_id, h.pdf_page)} target="_blank" rel="noopener">
              Open PDF page {h.pdf_page} ↗</a>
          </article>)}</>}
      </section>
      <section className="panel">
        <h2>Annual reports</h2>
        {!busy && !error && !visible.length && <p>No reports available for this selection.</p>}
        {visible.map(r => <div className="row flex flex-wrap justify-between gap-3" key={r.id}>
          <strong>{r.company} · FY{r.report_year}</strong>
          <a className="docs" href={pdfUrl(r.id)} target="_blank" rel="noopener">Open original report ↗</a>
        </div>)}
      </section>
    </main>
  </>;
}
