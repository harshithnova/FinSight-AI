"use client";
import { Suspense, useCallback, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  ArrowUpRight,
  ChevronDown,
  FileText,
  Workflow,
  ScanSearch,
} from "lucide-react";
import {
  pdfUrl,
  getRun,
  getRunEvents,
  ResearchRun,
  submitResearch,
} from "../../lib/api";
import { Load, Heading, human, Panel, Pdf, Select, Years } from "../ui/shared";
import { Badge } from "../ui/history";
import { PassageDetail, Table, title } from "../ui/financial";

const suggestions = [
  "Compare TCS and Infosys revenue growth and net profit margins in FY2025.",
  "Identify one documented business risk for TCS and one for Infosys in FY2025.",
  "Compare TCS and Infosys financial performance for FY2024 and explain what growth information is unavailable.",
];
const reasons: Record<string, string> = {
  missing_previous_value: "The previous fiscal year has no approved input.",
  missing_current_value: "No approved input for the requested year.",
  no_passages: "No supporting passage found.",
  invalid_scope: "The plan did not match the request. Try simpler wording.",
  year_required_or_conflict:
    "Specify one fiscal year that matches your filter.",
  company_required: "Specify Infosys or TCS.",
  missing_key: "Gemini is not configured.",
  rate_limited: "Provider limit reached. Try later.",
  timeout: "Provider timed out.",
  unsupported_request: "Outside the supported research scope.",
};
function Timeline({ id }: { id: string }) {
  const events = useCallback(() => getRunEvents(id), [id]);
  return (
    <details className="surface timeline">
      <summary>
        <Workflow />
        Execution timeline
        <ChevronDown />
      </summary>
      <Load load={events}>
        {(list) => (
          <ol>
            {list.map((e) => (
              <li key={e.sequence}>
                <b>{e.sequence}</b>
                <div>
                  <strong>{human(e.tool || e.node)}</strong>
                  <p>
                    {e.description} {e.task} {e.query}{" "}
                    {e.retry ? " · Retry " + e.retry : ""}{" "}
                    {e.evidence && " · " + e.evidence.length + " references"}
                  </p>
                </div>
                <span>{human(e.status)}</span>
                <time>{e.duration_ms} ms</time>
              </li>
            ))}
          </ol>
        )}
      </Load>
    </details>
  );
}
function Findings({ r }: { r: ResearchRun }) {
  const x = r.execution;
  return (
    <div className="stack">
      <section className="surface padded stack">
        <div className="line">
          <h2>
            {r.scope
              ? r.scope.companies.join(" / ") + " · FY" + r.scope.year
              : "Research result"}
          </h2>
          <Badge status={r.status} />
        </div>
        <p>
          {x.verified_citations} sources · {x.tool_calls} operations ·{" "}
          {x.duration_ms} ms · {x.usage.requests} model requests{" "}
          {x.usage.total_tokens != null &&
            " · " + x.usage.total_tokens + " tokens"}
        </p>
        {r.missing.map((g) => {
          const code = g.split(":").pop()!;
          return (
            <div className="notice" key={g}>
              {reasons[code] || human(code)}
            </div>
          );
        })}
        {!!r.warnings.length && (
          <p>Evidence notes · {r.warnings.map(human).join(", ")}</p>
        )}
        <div>
          {r.limitations.map((l) => (
            <p key={l}>{l}</p>
          ))}
        </div>
      </section>
      <Timeline id={r.run_id} />
      {Object.entries(r.findings).map(([task, f]) => (
        <section className="surface" key={task}>
          <div className="line padded">
            <h2>
              {f.intent === "document_search"
                ? "Report disclosures"
                : human(f.intent)}{" "}
              · {task}
            </h2>
            <Badge status={f.status} />
          </div>
          {f.rows.length > 0 && (
            <>
              {Object.entries(f.rankings).map(([name, rank]) => (
                <p className="rankNote" key={name}>
                  {title(name)} ·{" "}
                  {rank.status === "ranked"
                    ? "Higher for " + rank.leaders.join(", ")
                    : human(rank.status)}
                  . {rank.explanation}
                </p>
              ))}
              <Table data={f} year={f.year!} />
              <div className="padded inline">
                {Object.values(f.citations).map((c) => (
                  <a
                    key={c.fact_id}
                    href={pdfUrl(c.report_id, c.pdf_page)}
                    target="_blank"
                    rel="noopener"
                    className="sourceLink"
                  >
                    [{c.fact_id}] {c.company} · FY{c.fiscal_year}{" "}
                    {c.metric.startsWith("revenue") ? "revenue" : "profit"} ↗
                  </a>
                ))}
              </div>
            </>
          )}
          {f.passages.map((h) => (
            <article className="passage" key={h.chunk_id}>
              <h3>
                <FileText />
                {h.company} · Annual report · FY{h.report_year}
              </h3>
              <p className="excerpt preview">
                {h.excerpt.replace(/\s+/g, " ")}
              </p>
              <div className="line">
                <Panel
                  title="Report evidence"
                  styleName="action"
                  trigger={
                    "Read full passage · #" +
                    h.chunk_id +
                    " · page " +
                    h.pdf_page
                  }
                >
                  <PassageDetail hit={h} />
                </Panel>
                <Pdf id={h.report_id} page={h.pdf_page} />
              </div>
            </article>
          ))}
        </section>
      ))}
      <div>
        Run <code>{r.run_id}</code>
      </div>
    </div>
  );
}
function Composer() {
  const [q, set] = useState(""),
    [company, filter] = useState(""),
    [year, period] = useState(""),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  const [run, save] = useState<ResearchRun>();
  const lock = useRef(false);
  async function send() {
    if (lock.current || !q.trim()) return;
    lock.current = true;
    wait(true);
    fail("");
    save(undefined);
    try {
      save(
        await submitResearch({
          question: q.trim(),
          companies:
            company === "both"
              ? ["INFY", "TCS"]
              : company === "INFY" || company === "TCS"
                ? [company]
                : undefined,
          fiscal_year: year ? Number(year) : undefined,
        }),
      );
    } catch (e) {
      fail(
        e instanceof Error && e.name === "TimeoutError"
          ? "Request timed out. Check history before submitting again."
          : "Could not complete the request. Check the filters and backend connection.",
      );
    } finally {
      wait(false);
      lock.current = false;
    }
  }
  return (
    <div className="stack">
      <form
        className="surface padded composer"
        onSubmit={(e) => {
          e.preventDefault();
          void send();
        }}
      >
        <fieldset disabled={busy}>
          <label htmlFor="question">
            <ScanSearch />
            Research question
          </label>
          <textarea
            id="question"
            required
            maxLength={600}
            placeholder="Ask about financial performance, growth or disclosed risks…"
            value={q}
            onChange={(e) => set(e.target.value)}
          />
          <div className="line">
            <div className="inline">
              <Select label="Companies" value={company} change={filter}>
                <option value="">Company from question</option>
                <option value="both">Both companies</option>
                <option>INFY</option>
                <option>TCS</option>
              </Select>
              <Select label="Year" value={year} change={period}>
                <option value="">Year from question</option>
                <Years />
              </Select>
            </div>
            <button className="primary" disabled={busy || !q.trim()}>
              {busy ? "Research in progress…" : "Run research"} <ArrowUpRight />
            </button>
          </div>
          <p>
            Public questions only. Submitting uses Gemini quota and saves the
            result locally.
          </p>
        </fieldset>
      </form>
      <div role="status">
        {error ||
          (busy
            ? "Waiting for the completed run. Events will appear with the result."
            : "")}
      </div>
      {run ? (
        <Findings key={run.run_id} r={run} />
      ) : (
        !busy && (
          <section className="surface padded">
            <h2>Suggested questions</h2>
            {suggestions.map((s) => (
              <button
                key={s}
                className="suggest"
                onClick={() => {
                  set(s);
                  filter("");
                  period("");
                  document.getElementById("question")?.focus();
                }}
              >
                {s}
                <ArrowUpRight />
              </button>
            ))}
          </section>
        )
      )}
    </div>
  );
}
function Research() {
  const id = useSearchParams().get("id");
  const load = useCallback(() => getRun(id!), [id]);
  return (
    <>
      <Heading
        title={id ? "Saved research" : "AI Research"}
        subtitle={
          id
            ? "Recorded findings and supporting evidence"
            : "Analyse financial statements and disclosures from official reports."
        }
      >
        {id && (
          <Link className="outline" href="/research">
            New research
          </Link>
        )}
      </Heading>
      {id ? (
        <Load key={id} load={load}>
          {(r) => <Findings r={r} />}
        </Load>
      ) : (
        <Composer />
      )}
    </>
  );
}
export default function Page() {
  return (
    <Suspense fallback="Loading…">
      <Research />
    </Suspense>
  );
}
