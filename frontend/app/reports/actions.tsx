"use client";
import { useCallback, useState, useRef } from "react";
import Link from "next/link";
import { FileText, Download } from "lucide-react";
import {
  type Format,
  type Publication,
  type ResearchRun,
  eligibility,
  publish,
  base,
} from "../../lib/api";
import { Load } from "../ui/shared";

export function Links({ item }: { item: Publication }) {
  return (
    <div className="pubLinks">
      <Link className="action" href={"/reports?id=" + item.id}>
        Preview report
      </Link>
      <a className="action" href={base + item.download_url}>
        <Download />
        Download PDF
      </a>
    </div>
  );
}
export function Actions({ run }: { run: ResearchRun }) {
  const load = useCallback(() => eligibility(run.run_id), [run.run_id]);
  const [kind, setKind] = useState<Format>("executive");
  const [report, setReport] = useState<Publication>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const lock = useRef(false);
  async function generate() {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setError("");
    try {
      setReport(await publish(run.run_id, kind));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Publication failed. Retry.");
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  if (
    !["partial", "complete"].includes(run.status) ||
    !Object.values(run.findings).some(
      (f) => f.verified && (f.passages.length || f.rows.length),
    )
  )
    return <p>Reports require completed research with verified evidence.</p>;
  return (
    <section className="surface padded stack">
      <h3>
        <FileText /> Publish research
      </h3>
      <Load load={load}>
        {(data) => (
          <>
            <div>
              <strong>{data.title}</strong>
              <p>
                {data.companies.join(" / ")} · {data.researched_at.slice(0, 10)}
              </p>
            </div>
            {data.status === "partial" && (
              <div className="notice">
                Partial research. Missing information will be flagged in the
                publication.
              </div>
            )}
            <select
              aria-label="Report format"
              disabled={busy}
              value={kind}
              onChange={(e) => {
                setKind(e.target.value as Format);
                setReport(undefined);
                setError("");
              }}
            >
              <option value="executive">Executive memo · A4</option>
              <option value="detailed">Detailed report</option>
            </select>
            {report ? (
              <Links item={report} />
            ) : (
              <button
                type="button"
                className="primary"
                disabled={busy}
                onClick={generate}
              >
                {busy
                  ? "Preparing PDF…"
                  : error
                    ? "Retry report"
                    : "Generate report"}
              </button>
            )}
            {error && <p role="alert">{error}</p>}
          </>
        )}
      </Load>
    </section>
  );
}
