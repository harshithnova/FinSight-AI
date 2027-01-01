"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { base, getHealth, type Health } from "../lib/api";

const services = [
  ["Backend API", "FastAPI", "M4 5h16v5H4z M4 14h16v5H4z M7 7.5h1 M7 16.5h1"],
  ["Database", "SQLite", "M4 6a8 3 0 1 0 16 0a8 3 0 1 0-16 0 M4 6v12a8 3 0 0 0 16 0V6 M4 12a8 3 0 0 0 16 0"],
  ["Full-text search", "SQLite FTS5", "M17 10a7 7 0 1 1-14 0a7 7 0 1 1 14 0 M15 15l6 6"],
  ["AI configuration", "Gemini · Optional", "M10 3Q11 11 18 12Q11 13 10 21Q9 13 2 12Q9 11 10 3 M19 3v6 M16 6h6"]
];

function Icon({ path }: { path: string }) {
  return <svg aria-hidden width="22" height="22" viewBox="0 0 24 24" stroke="currentColor"
    fill="none" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={path}/></svg>;
}

export default function Overview() {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<Health | "loading" | "offline" | "database_error">("loading");
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    getHealth(signal).then(result => {
      if (!signal.aborted) setState(result);
    }).catch(() => {
      if (!signal.aborted) setState("offline");
    });
    return () => controller.abort();
  }, [attempt]);

  const busy = state === "loading";
  const error = state === "offline" ? "Could not verify the API. Check the server and allowed origin."
    : state === "database_error" ? "Database check failed. Check the SQLite path and permissions."
    : typeof state === "object" && !state.fts5 ? "Full-text search is unavailable." : "";
  const labels = typeof state === "object" ?
    ["Connected", "Available", state.fts5 ? "Available" : "Unavailable",
      state.agent_configured ? "Configured" : "Not configured"] :
    state === "database_error" ? ["Connected", "Unavailable", "Unknown", "Unknown"] :
    busy ? services.map(() => "Checking…") : ["Unverified", "Unknown", "Unknown", "Unknown"];

  return <>
    <header><nav aria-label="Workspace" className="flex items-center justify-between">
      <a className="brand flex items-center gap-3" href="#overview">
        <span className="logo"><i/><i/><i/></span>FinSight AI</a>
      <a className="docs" href={base + "/docs"}>API docs ↗</a>
    </nav></header>
    <main id="overview">
      <section className="hero">
        <div aria-hidden className="art">{Array.from({length: 25}, (_, i) =>
          <i key={i} style={{transform: "rotate(" + (i * 3) + "deg)"}}/>)}</div>
        <small>Research workspace</small>
        <h1>Platform overview</h1>
        <p>Check the services behind FinSight AI’s financial research tools.</p>
      </section>
      <section className="panel" aria-labelledby="status">
        <div className="flex items-center justify-between gap-2">
          <h2 id="status">System status</h2>
          <button disabled={busy} onClick={() => { setState("loading"); setAttempt(attempt + 1); }}>
            <Icon path="M20 10a8 8 0 1 0 0 5 M20 4v6h-6"/>
            {busy ? "Checking" : error ? "Retry" : "Refresh"}
          </button>
        </div>
        <div aria-live="polite">
          {error && <p className="error">{error}</p>}
          {services.map(([title, detail, path], i) =>
            <div className="row flex items-center gap-4" key={title}>
              <span className="icon"><Icon path={path}/></span>
              <div className="grow"><strong>{title}</strong><p>{detail}</p></div>
              <span className="pill" data-state={labels[i]}>{labels[i]}</span>
            </div>)}
        </div>
      </section>
      <footer className="flex flex-wrap items-center gap-4">
        <Link className="docs" href="/library">Document library →</Link> <small>Upcoming</small> Company comparison <b>·</b> AI research
      </footer>
    </main>
  </>;
}
