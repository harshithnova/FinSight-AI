"use client";
import { useState } from "react";
import Link from "next/link";
import { History, ArrowRight, ChevronRight, ChevronLeft } from "lucide-react";
import { recent, Summary } from "../../lib/api";
import { Load, human, Select, names } from "./shared";
import { duration } from "./format";
import { title } from "./financial";

function subject(r: Summary) {
  const metric =
    r.metrics.length > 2
      ? "Financial performance"
      : r.metrics.map(title).join(" & ");
  const topic = [metric, r.documents ? "Risk disclosures" : ""]
    .filter(Boolean)
    .join(" + ");
  const when = new Date(r.created_at).toLocaleTimeString("en-GB");
  return (
    topic ||
    (r.status === "clarification_required"
      ? "Scope clarification"
      : human(r.status) + " run") +
      " · " +
      when
  );
}
export function Badge({ status }: { status: string }) {
  return <span className={"badge " + status}>{human(status)}</span>;
}
const latest = () => recent(1, 3);
async function allRuns() {
  const items = new Map<string, Summary>();
  for (let page = 1; page <= 100000; page++) {
    const batch = await recent(page, 50);
    const size = items.size;
    batch.forEach((r) => items.set(r.run_id, r));
    if (batch.length < 50 || items.size === size) break;
  }
  return [...items.values()];
}
function Records({ items, compact }: { items: Summary[]; compact: boolean }) {
  const [page, setPage] = useState(1),
    [q, setQ] = useState(""),
    [company, setCompany] = useState(""),
    [status, setStatus] = useState(""),
    [order, setOrder] = useState("Newest first");
  const filtered = items.filter(
    (r) =>
      (!company || r.companies.includes(company)) &&
      (!status || r.status === status) &&
      [
        subject(r),
        ...r.companies,
        ...r.companies.map((c) => names[c]),
        ...r.metrics.map(title),
        human(r.status),
        r.fiscal_year ? "FY" + r.fiscal_year : "",
      ]
        .join(" ")
        .toLowerCase()
        .includes(q.trim().toLowerCase()),
  );
  if (order === "Oldest first") filtered.reverse();
  const pages = Math.ceil(filtered.length / 10);
  if (!items.length)
    return (
      <div className="empty">
        No saved research yet.{" "}
        <Link className="action" href="/research">
          Start research
        </Link>
      </div>
    );
  return (
    <>
      {!compact && (
        <div className="filters inline padded">
          <input
            type="search"
            placeholder="Search by company, metric or year"
            aria-label="Search saved research"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setPage(1);
            }}
          />
          <Select
            label="Filter company"
            value={company}
            change={(c) => {
              setCompany(c);
              setPage(1);
            }}
          >
            <option value="">All companies</option>
            {[...new Set(items.flatMap((r) => r.companies))].map((c) => (
              <option key={c}>{c}</option>
            ))}
          </Select>
          <Select
            label="Filter status"
            value={status}
            change={(c) => {
              setStatus(c);
              setPage(1);
            }}
          >
            <option value="">All statuses</option>
            {[...new Set(items.map((r) => r.status))].map((c) => (
              <option key={c} value={c}>
                {human(c)}
              </option>
            ))}
          </Select>
          <Select
            label="Date order"
            value={order}
            change={(c) => {
              setOrder(c);
              setPage(1);
            }}
          >
            <option>Newest first</option>
            <option>Oldest first</option>
          </Select>
        </div>
      )}
      {!compact && (
        <div className="histHead">
          <span>Research</span>
          <span>Status</span>
          <span>Date</span>
          <span>Sources</span>
          <span>Duration</span>
        </div>
      )}
      {!filtered.length && (
        <div className="empty">No research matches these filters.</div>
      )}
      {filtered.slice((page - 1) * 10, page * 10).map((r) => (
        <Link
          key={r.run_id}
          href={"/research?id=" + r.run_id}
          className="historyItem"
        >
          <div>
            <strong>{subject(r)}</strong>
            {(r.companies.length > 0 || r.fiscal_year) && (
              <p>
                {r.companies.join(" · ")}
                {r.fiscal_year && " / FY" + r.fiscal_year}
              </p>
            )}
          </div>
          <Badge status={r.status} />
          <time>
            {new Date(r.created_at).toLocaleDateString("en-GB", {
              day: "numeric",
              month: "short",
              year: "numeric",
              ...(!compact && { hour: "2-digit", minute: "2-digit" }),
            })}
          </time>
          {!compact && (
            <>
              <span className="count">{r.citations}</span>
              <span title={r.duration_ms + " ms"}>
                {duration(r.duration_ms)}
              </span>
            </>
          )}
          <ChevronRight />
        </Link>
      ))}
      {!compact && pages > 1 && (
        <div className="line padded">
          <button
            className="outline"
            disabled={page === 1}
            onClick={() => setPage(page - 1)}
          >
            <ChevronLeft />
            Previous
          </button>
          Page {page} of {pages}
          <button
            className="outline"
            disabled={page >= pages}
            onClick={() => setPage(page + 1)}
          >
            Next
            <ChevronRight />
          </button>
        </div>
      )}
    </>
  );
}
export function HistoryList({
  compact = false,
  codes,
  year,
}: {
  compact?: boolean;
  codes?: string[];
  year?: number;
}) {
  return (
    <section
      className={"surface history " + (compact ? "compact" : "fullHistory")}
    >
      {compact && (
        <div className="line padded">
          <h2>
            <History />
            Recent research
          </h2>
          <Link className="action" href="/history">
            View all <ArrowRight />
          </Link>
        </div>
      )}
      <Load load={compact && !codes ? latest : allRuns}>
        {(items) => (
          <Records
            compact={compact}
            items={
              codes
                ? items.filter(
                    (i) =>
                      i.fiscal_year === year &&
                      i.companies.some((c) => codes.includes(c)),
                  )
                : items
            }
          />
        )}
      </Load>
    </section>
  );
}
