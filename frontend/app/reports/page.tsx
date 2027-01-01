"use client";
import { Suspense, useCallback, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { FileText } from "lucide-react";
import {
  base,
  publication,
  publications,
  type Publication,
} from "../../lib/api";
import { Heading, Load, human } from "../ui/shared";
import { Links } from "./actions";

function Context({ item: r }: { item: Publication }) {
  return (
    <div>
      <p>
        {r.companies.join(" / ")} · {human(r.report_type)} · {human(r.status)}
      </p>
      <p>
        v{r.version} / {r.created_at.slice(0, 10)} · {r.page_count}{" "}
        {r.page_count === 1 ? "page" : "pages"} ·{" "}
        {(r.file_size / 1024).toFixed(1)} KB
      </p>
      <Link className="action" href={"/research?id=" + r.run_id}>
        Open original research
      </Link>
    </div>
  );
}
function Archive({ items }: { items: Publication[] }) {
  const [q, search] = useState(""),
    [kind, filter] = useState(""),
    [page, go] = useState(0);
  const rows = items.filter(
    (r) =>
      (!kind || r.report_type === kind) &&
      [r.title, ...r.companies, r.status]
        .join(" ")
        .toLowerCase()
        .includes(q.trim().toLowerCase()),
  );
  if (!items.length)
    return (
      <section className="surface empty">
        No research reports yet.{" "}
        <Link className="action" href="/history">
          Generate one from saved research
        </Link>
      </section>
    );
  return (
    <section className="surface">
      <div className="filters inline padded">
        <input
          type="search"
          aria-label="Search reports"
          placeholder="Search by title, ticker, year or status"
          value={q}
          onChange={(e) => {
            search(e.target.value);
            go(0);
          }}
        />
        <select
          aria-label="Filter format"
          value={kind}
          onChange={(e) => {
            filter(e.target.value);
            go(0);
          }}
        >
          <option value="">All formats</option>
          <option value="executive">Executive memo</option>
          <option value="detailed">Detailed report</option>
        </select>
      </div>
      {!rows.length && <div className="empty">No matching publications.</div>}
      {rows.slice(page * 10, page * 10 + 10).map((r) => (
        <article className="pubRow padded" key={r.id}>
          <div>
            <h2>
              <FileText />
              {r.title}
            </h2>
            <Context item={r} />
          </div>
          <Links item={r} />
        </article>
      ))}
      {rows.length > 10 && (
        <div className="line padded">
          <button disabled={!page} onClick={() => go(page - 1)}>
            Previous
          </button>
          Page {page + 1}
          <button
            disabled={(page + 1) * 10 >= rows.length}
            onClick={() => go(page + 1)}
          >
            Next
          </button>
        </div>
      )}
    </section>
  );
}
function Reports() {
  const id = useSearchParams().get("id");
  const load = useCallback(() => publication(id || ""), [id]);
  if (id)
    return (
      <Load key={id} load={load}>
        {(r) => (
          <>
            <Heading title={r.title} subtitle="Publication preview">
              <Link className="outline" href="/reports">
                Back to reports
              </Link>
            </Heading>
            <section className="surface padded stack">
              <div className="pubRow">
                <Context item={r} />
                <div className="pubLinks">
                  <a
                    className="action"
                    target="_blank"
                    rel="noopener noreferrer"
                    href={base + r.preview_url}
                  >
                    Open in new tab
                  </a>
                  <a className="primary" href={base + r.download_url}>
                    Download PDF
                  </a>
                </div>
              </div>
              <object
                className="pubViewer"
                aria-label="PDF preview"
                type="application/pdf"
                data={base + r.preview_url}
              >
                Use the open or download links above to view this PDF.
              </object>
            </section>
          </>
        )}
      </Load>
    );
  return (
    <>
      <Heading
        title="Reports"
        subtitle="Financial publications from saved research"
      >
        <Link className="outline" href="/history">
          Research history
        </Link>
      </Heading>
      <Load load={publications}>{(items) => <Archive items={items} />}</Load>
    </>
  );
}
export default function Page() {
  return (
    <Suspense fallback={<p>Loading publications…</p>}>
      <Reports />
    </Suspense>
  );
}
