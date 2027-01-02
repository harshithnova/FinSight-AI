"use client";
import { Actions } from "../reports/actions";
import { workspace } from "../../lib/workspace";
import { duration } from "../ui/format";
import {
  Suspense,
  useLayoutEffect,
  useCallback,
  useRef,
  useState,
} from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  ArrowUpRight,
  ChevronDown,
  FileText,
  Workflow,
  ChartColumn,
  Percent,
  ShieldCheck,
  Scale,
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
  [
    "Comparative research",
    Scale,
    "Compare selected companies by revenue growth and net profit margin.",
  ],
  ["Financial performance", ChartColumn, "Compare all selected companies."],
  [
    "Profitability",
    Percent,
    "Which selected company has the highest net margin?",
  ],
  [
    "Business risks",
    ShieldCheck,
    "Identify documented business risks for the selected companies.",
  ],
] as const;
const reasons: Record<string, string> = {
  missing_previous_value: "The previous fiscal year has no approved input.",
  missing_current_value: "No approved input for the requested year.",
  no_passages: "No supporting passage found.",
  invalid_scope: "The plan did not match the request. Try simpler wording.",
  year_required_or_conflict:
    "Specify one fiscal year that matches your filter.",
  company_required: "Select approved companies or use their names.",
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
                <time title={e.duration_ms + " ms"}>
                  {duration(e.duration_ms)}
                </time>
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
    <div className={Object.keys(r.findings).length ? "researchGrid" : "stack"}>
      <div className="stack runMeta">
        <section className="surface padded stack">
          <h3>Research brief</h3>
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
            <span title={x.duration_ms + " ms"}>{duration(x.duration_ms)}</span>{" "}
            · {x.usage.requests} model requests{" "}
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
        <Actions key={r.run_id} run={r} />
        <Timeline id={r.run_id} />
      </div>
      <div className="stack results">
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
    </div>
  );
}
function Composer() {
  return <Load load={workspace}>{(w) => <ResearchForm w={w} />}</Load>;
}
function ResearchForm({ w }: { w: Awaited<ReturnType<typeof workspace>> }) {
  const [q, set] = useState(""),
    [company, filter] = useState(w.codes.length ? "both" : ""),
    [year, period] = useState(w.year ? String(w.year) : ""),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  const [run, save] = useState<ResearchRun>();
  const lock = useRef(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const [invalid, warn] = useState(false);
  useLayoutEffect(() => {
    const el = input.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = Math.min(230, el.scrollHeight + 2) + "px";
    }
  }, [q]);
  async function send() {
    if (lock.current) return;
    if (!q.trim()) {
      warn(true);
      input.current?.focus();
      return;
    }
    lock.current = true;
    wait(true);
    fail("");
    save(undefined);
    try {
      save(
        await submitResearch({
          question: q.trim(),
          companies:
            company === "both" ? w.codes : company ? [company] : undefined,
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
        noValidate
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
            ref={input}
            rows={2}
            aria-describedby="composerHelp"
            aria-invalid={invalid}
            onBlur={() => warn(!q.trim())}
            onKeyDown={(e) => {
              if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
                e.preventDefault();
                void send();
              }
            }}
            required
            maxLength={600}
            placeholder="Ask about financial performance, growth or disclosed risks…"
            value={q}
            onChange={(e) => {
              warn(false);
              fail("");
              set(e.target.value);
            }}
          />
          {invalid && (
            <p role="alert" className="validation">
              Enter a research question before submitting.
            </p>
          )}
          <div className="line composerControls">
            <div className="inline">
              <Select label="Companies" value={company} change={filter}>
                <option value="">Company from question</option>
                {w.codes.length > 0 && (
                  <option value="both">Workspace ({w.codes.length})</option>
                )}
                {w.issuers.map(({ code: c, name }) => (
                  <option value={c} key={c}>
                    {name}
                  </option>
                ))}
              </Select>
              <Select label="Year" value={year} change={period}>
                <option value="">Year from question</option>
                <Years years={w.years} />
              </Select>
            </div>
            <button className="primary" disabled={busy || !q.trim()}>
              {busy ? "Research in progress…" : "Run research"} <ArrowUpRight />
            </button>
          </div>
          <p id="composerHelp" className="line">
            <span>
              Public questions only · Uses Gemini quota · Saved locally
            </span>
            <span>Ctrl / ⌘ + Enter to run</span>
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
          <section className="suggestions">
            <h2>Suggested questions</h2>
            {suggestions.map(([category, Icon, s]) => (
              <button
                key={s}
                className="suggest"
                onClick={() => {
                  set(s);
                  warn(false);
                  fail("");
                  filter("");
                  period("");
                  document.getElementById("question")?.focus();
                }}
              >
                <span>
                  <Icon />
                  {category}
                  <ArrowUpRight />
                </span>
                {s}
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
