"use client";
import { includeApproved } from "../../../lib/workspace";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useRef, useState } from "react";
import {
  ChevronDown,
  ArrowLeft,
  ExternalLink,
  History,
  ListChecks,
  FileText,
  X,
} from "lucide-react";
import { Heading, Load, Panel } from "../../ui/shared";
import { reports } from "../../../lib/api";
import {
  amount,
  closed,
  company,
  entry,
  events,
  extract,
  label,
  metric,
  missing,
  pdf,
  review,
  source,
  status,
  type Entry,
  type Fact,
} from "../../../lib/documents";
import "../documents.css";

export default function ReviewPage() {
  const { id } = useParams<{ id: string }>();
  const [version, reload] = useState(0);
  const load = useCallback(() => entry(id), [id]);
  return (
    <div className="docs">
      <Link className="action back" href="/documents">
        <ArrowLeft />
        Documents
      </Link>
      <Load key={version} load={load}>
        {(data) => (
          <Workspace data={data} reload={() => reload((v) => v + 1)} />
        )}
      </Load>
    </div>
  );
}

function SourceLink({ id, page }: { id: string; page?: number }) {
  return (
    <a
      className="action"
      target="_blank"
      rel="noopener noreferrer"
      href={pdf(id, page)}
    >
      {page ? "PDF page " + page : "Open PDF"}
      <ExternalLink />
    </a>
  );
}

function Log({ id }: { id: string }) {
  const load = useCallback(() => events(id), [id]);
  return (
    <Load load={load}>
      {(rows) =>
        rows.length ? (
          <ol className="reviewLog">
            {rows
              .slice()
              .reverse()
              .map((e) => (
                <li key={e.id}>
                  <strong>
                    {label(e.action)} · {metric(e.result.metric)} · FY
                    {e.result.original.fiscal_year}
                  </strong>
                  <p>
                    {e.at} UTC · {label(e.result.state)} · ₹{" "}
                    {amount(source(e.result)?.amount_crore)} crore
                  </p>
                  {e.reason && <p>{e.reason}</p>}
                </li>
              ))}
          </ol>
        ) : (
          <p>No decisions recorded.</p>
        )
      }
    </Load>
  );
}

type Action = "approve" | "reject" | "correct";
type Task = { action: Action; targets: Fact[] };
const metrics = [
  "revenue_from_operations",
  "total_expenses",
  "profit_before_tax",
  "profit_for_year",
  "total_assets",
  "total_liabilities",
  "total_equity",
  "operating_cash_flow",
  "investing_cash_flow",
  "financing_cash_flow",
];
const groups: Record<string, string> = {
  revenue_from_operations: "Profit and loss",
  total_assets: "Balance sheet",
  operating_cash_flow: "Cash flows",
};
function Workspace({ data, reload }: { data: Entry; reload: () => void }) {
  const { doc, items: initial } = data;
  const id = doc.id,
    meta = doc.metadata,
    year = meta.fiscal_year.value;
  const [items, setItems] = useState(initial);
  const [busy, setBusy] = useState("");
  const [error, fail] = useState("");
  const [message, notify] = useState("");
  const [slot, focus] = useState("");
  const [picked, pick] = useState<string[]>([]);
  const [task, ask] = useState<Task>();
  const dialog = useRef<HTMLDialogElement>(null);
  const evidence = useRef<HTMLDivElement>(null);
  const rows = items ?? [];
  const selected =
    rows.find((i) => i.slot === slot) ??
    rows.find(
      (i) => i.metric === metrics[0] && i.original.fiscal_year === year,
    ) ??
    rows[0];
  const eligible = rows.filter((i) => i.state === "VALIDATED");
  const approved = rows.filter((i) => i.state === "APPROVED").length;
  function selection(label: string, values: Fact[]) {
    const slots = values.map((v) => v.slot);
    return (
      <label key={label}>
        <input
          type="checkbox"
          disabled={!!busy || !slots.length}
          checked={!!slots.length && slots.every((s) => picked.includes(s))}
          onChange={(e) =>
            pick(
              e.target.checked
                ? [...new Set([...picked, ...slots])]
                : picked.filter((s) => !slots.includes(s)),
            )
          }
        />
        {label}
      </label>
    );
  }
  const checked = rows.filter(
    (i) => picked.includes(i.slot) && i.state === "VALIDATED",
  );
  const pending = items?.some((i) => i.state === "PENDING_REVIEW");
  function open(action: Action, targets: Fact[]) {
    fail("");
    notify("");
    ask({ action, targets });
    dialog.current?.showModal();
  }
  async function run(operation: string, body: object = {}) {
    if (busy) return;
    setBusy(
      operation === "extract"
        ? "Extracting financial statements…"
        : operation === "validate"
          ? "Verifying source cells…"
          : "Saving decision…",
    );
    fail("");
    notify("");
    try {
      if (operation === "extract") {
        await extract(id);
        const fresh = await entry(id);
        setItems(fresh.items);
        notify(
          "Extraction complete. Validate the candidates to enable review.",
        );
      } else {
        setItems(await review(id, operation, body));
        if (operation === "approve")
          await includeApproved(doc.sha256).catch(() =>
            fail("Approved. Select the company on the dashboard."),
          );
        notify(
          (
            {
              approve: "Approval recorded.",
              reject: "Rejection recorded.",
              correct: "Correction revalidated. Approval is separate.",
              validate: "Validation complete.",
            } as Record<string, string>
          )[operation],
        );
      }
      pick([]);
      dialog.current?.close();
    } catch (e) {
      fail(
        (e as Error).message +
          " Refresh to check the latest status before retrying.",
      );
    } finally {
      setBusy("");
    }
  }
  const notice = error && (
    <div className="notice line" role="alert">
      {error}
      <button onClick={reload}>Refresh</button>
    </div>
  );
  return (
    <>
      <Heading
        title={company(doc)}
        subtitle={[
          year ? "FY" + year : "Unknown year",
          meta.period_end.value,
          doc.page_count && doc.page_count + " pages",
          status(doc),
        ]
          .filter(Boolean)
          .join(" · ")}
      >
        <SourceLink id={id} />
        <Panel
          title="Review history"
          styleName="outline"
          trigger={
            <>
              <History />
              History
            </>
          }
        >
          <Log id={id} />
        </Panel>
      </Heading>
      <div className="stack">
        <details className="surface padded docMeta">
          <summary>
            <FileText />
            {doc.filename} · Document details{" "}
            {doc.warnings.length > 0 && "(" + doc.warnings.length + " flags)"}
          </summary>
          <p>
            {meta.document_type.value && label(meta.document_type.value)} ·{" "}
            {meta.currency.value || "Currency unknown"} ·{" "}
            {meta.unit.value || "Unit unknown"} ·{" "}
            {(doc.size / 1048576).toFixed(2)} MB
          </p>
          <p>SHA-256 · {doc.sha256}</p>
          {doc.warnings.map((w) => (
            <p key={w}>{label(w)}</p>
          ))}
        </details>
        {!task && notice}
        {(busy || message) && <p role="status">{busy || message}</p>}
        {!items ? (
          <section className="surface padded line">
            <div>
              <h2>Financial extraction</h2>
              <p>
                {doc.status === "PENDING_REVIEW"
                  ? "Extract two years of consolidated figures from the detected statements."
                  : "Review the document flags. Upload a readable, supported PDF to continue."}
              </p>
            </div>
            {doc.status === "PENDING_REVIEW" && (
              <button
                className="primary"
                disabled={!!busy}
                onClick={() => run("extract")}
              >
                Extract financials
              </button>
            )}
          </section>
        ) : (
          <>
            <div className="line surface padded summaryLine">
              <div className="inline">
                {(
                  [
                    "PENDING_REVIEW",
                    "VALIDATED",
                    "NEEDS_REVIEW",
                    "APPROVED",
                    "REJECTED",
                  ] as const
                ).map((s) => (
                  <span key={s}>
                    <strong>{rows.filter((i) => i.state === s).length}</strong>{" "}
                    {s === "PENDING_REVIEW" ? "Pending" : label(s)}
                  </span>
                ))}
                <span>
                  <strong>{rows.filter(missing).length}</strong> Missing
                  (included)
                </span>
              </div>
              <button
                className={pending ? "primary" : "outline"}
                disabled={!!busy}
                onClick={() => run("validate")}
              >
                <ListChecks />
                {pending ? "Validate" : "Revalidate"}
              </button>
            </div>
            <div className="surface padded stack">
              <div className="line">
                <strong>
                  {rows.length} values / {eligible.length} validated /{" "}
                  {rows.filter((i) => i.state === "NEEDS_REVIEW").length}{" "}
                  require review / {approved} approved
                </strong>
                <progress
                  aria-label="Approval progress"
                  value={approved}
                  max={rows.length || 1}
                />
                {approved > 0 && (
                  <Link className="action" href="/">
                    View on Dashboard
                  </Link>
                )}
              </div>
              <div className="selectionTools">
                {selection("Select all eligible", eligible)}
                {[year, (year ?? 0) - 1].map((y) =>
                  selection(
                    "FY" + y,
                    eligible.filter((i) => i.original.fiscal_year === y),
                  ),
                )}
                <button
                  className="outline"
                  disabled={!picked.length || !!busy}
                  onClick={() => pick([])}
                >
                  Clear selection
                </button>
              </div>
            </div>
            <div className="reviewGrid">
              <section className="surface metricSheet">
                <div className="line padded">
                  <div>
                    <h2>Consolidated financials</h2>
                    <p>INR crore · Select a value for evidence</p>
                  </div>
                  <button
                    className="primary"
                    disabled={!checked.length || !!busy}
                    onClick={() => open("approve", checked)}
                  >
                    Approve selected ({checked.length})
                  </button>
                </div>
                <table>
                  <thead>
                    <tr>
                      <th>Metric</th>
                      <th>FY{year}</th>
                      <th>FY{(year ?? 0) - 1}</th>
                    </tr>
                  </thead>
                  {metrics.map((m) => (
                    <tbody key={m}>
                      {groups[m] && (
                        <tr>
                          <th className="group" colSpan={3}>
                            {groups[m]}
                          </th>
                        </tr>
                      )}
                      <tr>
                        <th scope="row">{metric(m)}</th>
                        {[year, (year ?? 0) - 1].map((y) => {
                          const f = rows.find(
                            (i) =>
                              i.metric === m && i.original.fiscal_year === y,
                          );
                          if (!f) return <td key={y}>Unavailable</td>;
                          const title = metric(m) + " FY" + y;
                          return (
                            <td
                              key={y}
                              className={
                                selected?.slot === f.slot ? "chosen" : ""
                              }
                            >
                              <div className="valuePick">
                                {f.state === "VALIDATED" && (
                                  <input
                                    type="checkbox"
                                    aria-label={"Select " + title}
                                    disabled={!!busy}
                                    checked={picked.includes(f.slot)}
                                    onChange={(e) =>
                                      pick(
                                        e.target.checked
                                          ? [...picked, f.slot]
                                          : picked.filter((k) => k !== f.slot),
                                      )
                                    }
                                  />
                                )}
                                <button
                                  aria-label={title + " " + label(f.state)}
                                  aria-pressed={selected?.slot === f.slot}
                                  onClick={() => {
                                    focus(f.slot);
                                    if (window.innerWidth < 1100)
                                      evidence.current?.scrollIntoView({
                                        block: "start",
                                      });
                                  }}
                                >
                                  <strong>
                                    {missing(f)
                                      ? "Missing"
                                      : amount(source(f)?.amount_crore)}
                                    {source(f)?.method === "derived" &&
                                      " (derived)"}
                                  </strong>
                                  <State item={f} />
                                </button>
                              </div>
                            </td>
                          );
                        })}
                      </tr>
                    </tbody>
                  ))}
                </table>
              </section>
              <div ref={evidence} className="surface padded sourceBox">
                {selected && (
                  <Evidence item={selected} id={id} busy={!!busy} open={open} />
                )}
              </div>
            </div>
          </>
        )}
      </div>
      <dialog
        className="decision"
        ref={dialog}
        aria-label="Review decision"
        onCancel={(e) => {
          if (busy) e.preventDefault();
        }}
        onClose={() => {
          ask(undefined);
          fail("");
        }}
      >
        {task && (
          <Decision
            task={task}
            data={data}
            busy={busy}
            close={() => dialog.current?.close()}
            run={run}
          >
            {notice}
          </Decision>
        )}
      </dialog>
    </>
  );
}

function State({ item }: { item: Fact }) {
  const tone =
    item.state === "VALIDATED"
      ? "ok"
      : item.state === "APPROVED"
        ? "approved"
        : item.state === "REJECTED"
          ? "bad"
          : "warn";
  return (
    <span className="docState" data-tone={tone}>
      {label(item.state)}
    </span>
  );
}

function Evidence({
  item,
  id,
  busy,
  open,
}: {
  item: Fact;
  id: string;
  busy: boolean;
  open: (a: Action, t: Fact[]) => void;
}) {
  const e = source(item);
  const check = item.check;
  return (
    <div className="stack">
      <div>
        <p>Source evidence · FY{item.original.fiscal_year}</p>
        <h2>{metric(item.metric)}</h2>
        <div className="line">
          <strong className="bigValue">
            {e?.amount_crore != null
              ? "₹ " + amount(e.amount_crore) + " crore"
              : "Unavailable"}
          </strong>
          <State item={item} />
        </div>
      </div>
      {e?.method === "derived" ? (
        <div className="evidenceText">
          <strong>Derived liabilities · review required</strong>
          <p>
            Total assets minus total equity. This equation cannot independently
            verify the result.
          </p>
          {e.inputs?.map((input) => (
            <p key={input.raw_label + input.pdf_page}>
              {input.raw_label || input.context} · {input.raw_value}{" "}
              {input.unit} · {input.year_header}{" "}
              <SourceLink id={id} page={input.pdf_page} />
            </p>
          ))}
        </div>
      ) : e ? (
        <div className="evidenceText">
          <div className="line">
            <SourceLink id={id} page={e.pdf_page} />
            <small>
              Printed {e.printed_page ?? "unknown"} · {e.region}
            </small>
          </div>
          <p>
            {e.raw_label.replace(/(?:[.·]\s*){3,}$/u, "").trim() ||
              e.context ||
              "Unlabelled subtotal"}
          </p>
          <div className="line">
            <strong>{e.raw_value}</strong>
            <span>
              {e.currency} {e.unit}
            </span>
          </div>
          <p>Column · {e.year_header}</p>
          <p>
            {e.method === "row" ? "Direct statement row" : label(e.method)}
            {e.glyph_recovered ? " · Recovered digit" : ""}
          </p>
        </div>
      ) : (
        <p>No selected source cell. Check the PDF before correcting.</p>
      )}
      {item.original.evidence.length > 0 && (
        <details>
          <summary>
            Original extraction <ChevronDown />
          </summary>
          {item.original.evidence.map((c) => (
            <p key={c.id}>
              {c.raw_label || c.context} · {c.raw_value} · {c.year_header} · PDF{" "}
              {c.pdf_page}
            </p>
          ))}
        </details>
      )}
      {check && (
        <p>
          {item.metric.endsWith("cash_flow")
            ? "Cash reconciliation"
            : "Balance equation"}{" "}
          · {label(check.state)}
          {check.delta != null &&
            " · Difference " + check.delta + " (±" + check.tolerance + ")"}
        </p>
      )}
      {!!(item.reasons.length + item.warnings.length) && (
        <div className="notice">
          {[...item.reasons, ...item.warnings].map((r) => (
            <div key={r}>
              {(
                {
                  existing_fact: "Already recorded in approved facts",
                  balance_unresolved: "Balance check needs all three totals",
                  cash_unresolved: "Cash movement could not be reconciled",
                  missing_source: "No verified source cell",
                  missing: "Reported value unavailable",
                  glyph_recovered: "Digit recovered from the embedded font",
                  implicit_subtotal: "Unlabelled equity subtotal",
                  conflicting_fact: "Conflicts with a previously approved fact",
                } as Record<string, string>
              )[r] || label(r)}
            </div>
          ))}
        </div>
      )}
      {item.correction_reason && <p>Correction · {item.correction_reason}</p>}
      {!closed(item) && (
        <div className="inline">
          {item.state === "VALIDATED" && (
            <button
              className="primary"
              disabled={busy}
              onClick={() => open("approve", [item])}
            >
              Approve
            </button>
          )}
          {item.state !== "PENDING_REVIEW" && (
            <button
              className="outline"
              disabled={busy}
              onClick={() => open("correct", [item])}
            >
              Correct
            </button>
          )}
          <button
            className="outline reject"
            disabled={busy}
            onClick={() => open("reject", [item])}
          >
            Reject
          </button>
        </div>
      )}
    </div>
  );
}

function Decision({
  task,
  data,
  busy,
  close,
  run,
  children,
}: {
  task: Task;
  data: Entry;
  busy: string;
  close: () => void;
  run: (op: string, body: object) => Promise<void>;
  children: React.ReactNode;
}) {
  const { action, targets } = task;
  const choices = targets[0].choices ?? [];
  const [choice, select] = useState("page");
  const title =
    action === "approve"
      ? "Confirm approval"
      : action === "reject"
        ? "Reject fact"
        : "Correct from source";
  return (
    <form
      className="stack padded"
      onSubmit={(event) => {
        event.preventDefault();
        const fields = new FormData(event.currentTarget);
        const body: Record<string, unknown> = {
          targets: targets.map(({ slot, revision }) => ({ slot, revision })),
        };
        if (action === "approve") {
          if (!fields.has("confirm")) return;
          body.confirm = "APPROVE";
          if (fields.has("company_code")) {
            body.confirm_official = true;
            if (fields.get("company_code"))
              body.company_code = fields.get("company_code");
            if (fields.get("source_url"))
              body.source_url = fields.get("source_url");
          }
        } else {
          body.reason = fields.get("reason");
          if (action === "correct") {
            if (choice === "page") {
              body.source_page = Number(fields.get("page"));
              body.region = fields.get("region");
            } else body.choice = Number(choice);
          }
        }
        void run(action, body);
      }}
    >
      <div className="line">
        <h2>{title}</h2>
        <button
          type="button"
          disabled={!!busy}
          onClick={close}
          aria-label="Close decision"
        >
          <X />
        </button>
      </div>
      <strong>{company(data.doc)}</strong>
      {action === "approve" && (
        <p>
          {targets.length} selected / FY
          {[...new Set(targets.map((f) => f.original.fiscal_year))].join(
            ", FY",
          )}{" "}
          / {targets.filter((f) => source(f)?.method === "derived").length}{" "}
          derived /{" "}
          {targets.flatMap((f) => f.warnings).join(", ") ||
            "No selection warnings"}
          . Unresolved values excluded.
        </p>
      )}
      <ul style={{ maxHeight: 180, overflowY: "auto" }}>
        {targets.map((f) => (
          <li className="line" key={f.slot}>
            {metric(f.metric)} · FY{f.original.fiscal_year}
            <strong>{amount(source(f)?.amount_crore)} INR crore</strong>
          </li>
        ))}
      </ul>
      {action === "approve" ? (
        <Load load={reports}>
          {(list) => (
            <>
              {!list.some((r) => r.sha256 === data.doc.sha256) && (
                <>
                  <p>
                    Registration reuses the issuer or assigns a code
                    automatically. Both fields are optional. Without a link,
                    citations open the uploaded PDF.
                  </p>
                  <label>
                    Company code
                    <input
                      name="company_code"
                      pattern="[A-Z][A-Z0-9_\-]{1,19}"
                      placeholder="Uppercase issuer code"
                    />
                  </label>
                  <label>
                    Official report URL
                    <input
                      type="url"
                      name="source_url"
                      placeholder="https://"
                    />
                  </label>
                </>
              )}
              <label className="confirm">
                <input type="checkbox" name="confirm" required />I checked the
                official report, company and sources and approve these{" "}
                {targets.length} selected{" "}
                {targets.length === 1 ? "fact" : "facts"} for production.
              </label>
            </>
          )}
        </Load>
      ) : (
        <>
          {action === "correct" && (
            <>
              <label>
                Evidence
                <select value={choice} onChange={(e) => select(e.target.value)}>
                  <option value="page">Supplemental disclosure page</option>
                  {choices.map((c, i) => (
                    <option key={i} value={i}>
                      PDF {c.pdf_page} · {c.raw_label || c.method} ·{" "}
                      {c.raw_value}
                    </option>
                  ))}
                </select>
              </label>
              {choice === "page" && (
                <>
                  <label>
                    PDF page
                    <input
                      name="page"
                      type="number"
                      required
                      min="1"
                      max={data.doc.page_count ?? undefined}
                    />
                  </label>
                  <label>
                    Page region
                    <select name="region">
                      <option value="full">Full page</option>
                      <option value="left">Left</option>
                      <option value="right">Right</option>
                    </select>
                  </label>
                </>
              )}
              <p>
                Only a verifiable source cell can replace a value. This will
                revalidate the report without approval.
              </p>
            </>
          )}
          <label>
            Reason
            <textarea name="reason" maxLength={500} required />
          </label>
        </>
      )}
      {children}
      <div className="inline">
        <button
          className="outline"
          type="button"
          disabled={!!busy}
          onClick={close}
        >
          Cancel
        </button>
        <button className="primary" disabled={!!busy}>
          {busy || (action === "correct" ? "Correct and revalidate" : title)}
        </button>
      </div>
    </form>
  );
}
