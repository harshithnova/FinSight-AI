"use client";
import { useState, useCallback } from "react";
import Link from "next/link";
import { History, ArrowRight, ChevronRight, ChevronLeft } from "lucide-react";
import { recent, Summary } from "../../lib/api";
import { Load, human } from "./shared";
import { title } from "./financial";

function subject(r: Summary) {
  const m = r.metrics.map(title);
  return (
    (m.length > 2 ? "Financial performance" : m.join(" & ")) +
      (r.documents ? (m.length ? " + risks" : "Risk disclosures") : "") ||
    "Research request"
  );
}
export function Badge({ status }: { status: string }) {
  return <span className={"badge " + status}>{human(status)}</span>;
}
export function HistoryList({ compact = false }: { compact?: boolean }) {
  const [page, set] = useState(1);
  const load = useCallback(
    () => recent(page, compact ? 3 : 10),
    [page, compact],
  );
  return (
    <section className={"surface history " + (compact ? "compact" : "")}>
      <div className="line padded">
        <h2>
          <History />
          {compact ? "Recent research" : "Saved runs"}
        </h2>
        {compact && (
          <Link className="action" href="/history">
            View all <ArrowRight />
          </Link>
        )}
      </div>
      <Load key={page} load={load}>
        {(records) => (
          <>
            {!records.length && (
              <div className="empty">
                {page === 1 ? (
                  <>
                    No saved research yet.{" "}
                    <Link className="action" href="/research">
                      Start research
                    </Link>
                  </>
                ) : (
                  "No more research runs."
                )}
              </div>
            )}
            {records.map((r) => (
              <Link
                key={r.run_id}
                href={"/research?id=" + r.run_id}
                className="historyItem"
              >
                <div>
                  <strong>{subject(r)}</strong>
                  <p>
                    {r.companies.join(" · ")}{" "}
                    {r.fiscal_year && " / FY" + r.fiscal_year}
                  </p>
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
                  <p>
                    {r.citations} sources · {r.duration_ms} ms
                  </p>
                )}
                <ChevronRight />
              </Link>
            ))}
            {!compact && (
              <div className="line padded">
                <button
                  className="outline"
                  disabled={page === 1}
                  onClick={() => set(page - 1)}
                >
                  <ChevronLeft />
                  Previous
                </button>
                Page {page}
                <button
                  className="outline"
                  disabled={records.length < 10}
                  onClick={() => set(page + 1)}
                >
                  Next
                  <ChevronRight />
                </button>
              </div>
            )}
          </>
        )}
      </Load>
    </section>
  );
}
