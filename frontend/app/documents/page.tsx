"use client";
import Link from "next/link";
import { useRef, useState } from "react";
import {
  ArrowRight,
  CloudUpload,
  FileText,
  Search,
  Upload,
} from "lucide-react";
import { Heading, Load, Select } from "../ui/shared";
import {
  closed,
  company,
  documents,
  status,
  step,
  upload,
  type Entry,
} from "../../lib/documents";
import "./documents.css";

export default function Documents() {
  const input = useRef<HTMLInputElement>(null);
  const [version, refresh] = useState(0);
  const [drag, over] = useState(false);
  const [percent, progress] = useState<number | null>(null);
  const [error, fail] = useState("");
  const [saved, setSaved] = useState<Entry["doc"]>();
  const [retry, setRetry] = useState<File>();
  async function send(files: File[]) {
    if (percent !== null) return;
    setSaved(undefined);
    fail("");
    setRetry(undefined);
    if (files.length !== 1) return fail("Choose one PDF at a time.");
    progress(0);
    try {
      setSaved(await upload(files[0], progress));
      refresh((n) => n + 1);
    } catch (e) {
      fail((e as Error).message);
      setRetry(files[0]);
    } finally {
      progress(null);
    }
  }
  return (
    <div className="docs">
      <Heading
        title="Documents"
        subtitle="Upload annual reports, check financial statements and review source evidence."
      >
        <button
          className="primary"
          disabled={percent !== null}
          onClick={() => input.current?.click()}
        >
          <Upload />
          Upload annual report
        </button>
      </Heading>
      <div className="stack">
        <input
          ref={input}
          type="file"
          accept=".pdf,application/pdf"
          hidden
          aria-label="Annual report PDF"
          onChange={(e) => {
            if (e.target.files?.length) void send(Array.from(e.target.files));
            e.target.value = "";
          }}
        />
        <div
          className={"dropZone" + (drag ? " over" : "")}
          onDragOver={(e) => {
            e.preventDefault();
            over(true);
          }}
          onDragLeave={() => over(false)}
          onDrop={(e) => {
            e.preventDefault();
            over(false);
            void send(Array.from(e.dataTransfer.files));
          }}
        >
          <CloudUpload />
          {percent === null ? (
            <div>
              <strong>
                Drop an annual report here or{" "}
                <button
                  className="browse"
                  onClick={() => input.current?.click()}
                >
                  browse files
                </button>
              </strong>
              <p>
                One PDF up to 100 MB · Company and reporting period detected
                automatically
              </p>
            </div>
          ) : (
            <div role="status">
              <strong>
                {percent === 100
                  ? "Detecting company and statements…"
                  : "Uploading PDF · " + percent + "%"}
              </strong>
              <progress
                value={percent === 100 ? undefined : percent}
                max={100}
              />
            </div>
          )}
        </div>
        {error && (
          <div className="notice line" role="alert">
            {error}
            {retry && (
              <button onClick={() => send([retry])}>Retry upload</button>
            )}
          </div>
        )}
        {saved && (
          <div className="surface padded line" role="status">
            <strong>
              {saved.duplicate ? "Already uploaded" : "Upload complete"} ·{" "}
              {company(saved)}
            </strong>
            <Link className="action" href={"/documents/" + saved.id}>
              Open document <ArrowRight />
            </Link>
          </div>
        )}
        <Load key={version} load={documents}>
          {(rows) => <Register entries={rows} />}
        </Load>
      </div>
    </div>
  );
}

function Register({ entries }: { entries: Entry[] }) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("");
  const rows = entries.filter(
    (e) =>
      (!filter || filter === step(e)) &&
      [company(e.doc), e.doc.filename, e.doc.metadata.fiscal_year.value]
        .join(" ")
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  return (
    <section className="surface">
      <div className="line padded">
        <h2>
          <FileText />
          Annual reports{" "}
          <small>
            {rows.length} of {entries.length}
          </small>
        </h2>
        <div className="inline docFilters">
          <label>
            <Search />
            <input
              type="search"
              aria-label="Search documents"
              placeholder="Company, file or year"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <Select label="Document status" value={filter} change={setFilter}>
            <option value="">All statuses</option>
            <option value="Extract">Awaiting extraction</option>
            <option value="Validate">Awaiting validation</option>
            <option value="Review">Awaiting review</option>
            <option>Reviewed</option>
            <option>Unsupported</option>
            <option>Failed</option>
          </Select>
        </div>
      </div>
      {!rows.length ? (
        <p className="padded">
          {entries.length
            ? "No matching reports. Try another search or status."
            : "Upload a report to start your document register."}
        </p>
      ) : (
        <table className="register">
          <thead>
            <tr>
              {[
                "Company / file",
                "Year",
                "Processing",
                "Extraction",
                "Human review",
                "Action",
              ].map((t) => (
                <th key={t}>{t}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((e) => {
              const { doc: d, items } = e,
                year = d.metadata.fiscal_year.value;
              const done = items?.filter(closed).length || 0;
              return (
                <tr key={d.id}>
                  <td>
                    <Link href={"/documents/" + d.id}>{company(d)}</Link>
                    <small>{d.filename}</small>
                  </td>
                  <td data-label="Year">{year ? "FY" + year : "Unknown"}</td>
                  <td data-label="Processing">
                    <span
                      className="docState"
                      data-tone={d.status === "PENDING_REVIEW" ? "ok" : "warn"}
                    >
                      {status(d)}
                    </span>
                  </td>
                  <td data-label="Extraction">
                    {items
                      ? items.filter((i) => i.original.amount_crore !== null)
                          .length +
                        " / " +
                        items.length +
                        " values"
                      : "Not extracted"}
                  </td>
                  <td data-label="Human review">
                    {items ? (
                      <div className="humanProgress">
                        {done} / {items.length} reviewed
                        <progress max={items.length} value={done} />
                      </div>
                    ) : (
                      "Not started"
                    )}
                  </td>
                  <td>
                    <Link className="action" href={"/documents/" + d.id}>
                      {["Unsupported", "Failed", "Reviewed"].includes(step(e))
                        ? "View"
                        : step(e)}
                      <ArrowRight />
                    </Link>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </section>
  );
}
