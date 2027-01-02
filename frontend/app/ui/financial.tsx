"use client";
import { useState } from "react";
import {
  BookOpen,
  ChevronRight,
  ChartNoAxesColumn,
  ArrowUpRight,
  ArrowDownRight,
} from "lucide-react";
import { Comparison, ComparisonMetric as Metric, Passage } from "../../lib/api";
import { human, Panel, Pdf, Select, Issuer, series } from "./shared";

export type Data = Pick<Comparison, "rows" | "citations" | "rankings">;
export const titles: Record<string, string> = {
  profit_before_tax: "Profit before tax",
  total_expenses: "Total expenses",
  total_assets: "Total assets",
  total_equity: "Total equity",
  total_liabilities: "Total liabilities",
  operating_cash_flow: "Operating cash flow",
  investing_cash_flow: "Investing cash flow",
  financing_cash_flow: "Financing cash flow",
  revenue: "Revenue",
  profit: "Group profit",
  net_margin: "Net profit margin",
  revenue_growth: "Revenue growth",
  profit_growth: "Profit growth",
  revenue_change: "Revenue change",
  profit_change: "Profit change",
  margin_change: "Margin change",
};
export const title = (k: string) =>
  titles[k.replace("previous_", "")] || human(k);
import { amount } from "./format";
function unit(m: Metric) {
  return m.unit === "percent" ? "%" : m.unit === "crore" ? "Cr" : "pp";
}
function show(m: Metric) {
  if (m?.display == null) return "—";
  const u = unit(m);
  return (
    (u === "Cr" ? "₹" : "") +
    amount(m.display, u === "Cr") +
    (u === "%" ? "" : " ") +
    u
  );
}
export function PassageDetail({ hit }: { hit: Passage }) {
  return (
    <>
      <h3>
        {hit.company} · FY{hit.report_year} annual report
      </h3>
      <p>
        PDF page {hit.pdf_page}
        {hit.printed_page && " · Printed " + hit.printed_page} · Chunk{" "}
        {hit.chunk_id}
      </p>
      <p className="excerpt">{hit.excerpt}</p>
      <Pdf id={hit.report_id} page={hit.pdf_page} />
    </>
  );
}
type Props = { data: Data; code: string; k: string; year: number };
export function Value({
  data,
  code,
  k,
  year,
  styleName = "",
  children,
}: { styleName?: string; children?: React.ReactNode } & Props) {
  const m = data.rows.find((r) => r.company === code)!.metrics[k];
  const period = year - Number(k.startsWith("previous_"));
  const label = code + " " + title(k) + " FY" + period;
  const inputs = Object.entries(m.inputs);
  const formula = m.formula.replace(
    /previous profit|previous revenue|previous|current|profit|revenue/g,
    (t) => {
      const key =
        t === "previous" || t === "current"
          ? (t === "previous" ? "previous_" : "") + k.split("_")[0]
          : t.replace(" ", "_");
      return data.citations[m.inputs[key]]?.amount_crore ?? t;
    },
  );
  return (
    <Panel
      title="Source evidence"
      label={
        label +
        " " +
        (m.display === null ? "unavailable" : show(m)) +
        " · View evidence"
      }
      styleName={"value " + styleName}
      trigger={
        children ?? (
          <>
            {show(m)}
            <ChevronRight />
          </>
        )
      }
    >
      <div className="focusMetric">
        <small>
          {m.formula.includes(" ") ? "Calculated metric" : "Financial fact"}
        </small>
        <h2>{title(k)}</h2>
        <h1>{m.display === null ? "Unavailable" : show(m)}</h1>
        <p>
          {code} · FY{period} · Consolidated
        </p>
      </div>
      {m.explanation && <p className="notice">{m.explanation}</p>}
      {m.formula.includes(" ") && (
        <>
          <h3>Calculation</h3>
          <code>{m.formula}</code>
          {m.value !== null && (
            <code>
              {formula} = {show(m)}
            </code>
          )}
          <p>Python calculation · rounded for display</p>
        </>
      )}
      {inputs.length > 0 && (
        <h3>
          {m.formula.includes(" ")
            ? "Calculation inputs"
            : "Statement evidence"}
        </h3>
      )}
      {inputs.map(([key, id]) => {
        const f = data.citations[id];
        return (
          <article key={key} className="source">
            <h3>
              <BookOpen />
              {title(key)} · FY{f.fiscal_year}
            </h3>
            <strong>INR {amount(f.amount_crore)} crore</strong>
            <p>
              {f.company} · {f.scope} · Fact #{id}
            </p>
            <dl>
              {[
                ["Original label", f.raw_label],
                ["Raw cell", f.raw_value],
                ["Year header", f.year_header],
                ["Report", "FY" + f.report_year + " annual report"],
                [
                  "Page",
                  "PDF " +
                    f.pdf_page +
                    (f.printed_page ? " · Printed " + f.printed_page : ""),
                ],
              ].map(([t, v]) => (
                <div key={t}>
                  <dt>{t}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>
            {f.validation_reason !== "ok" && (
              <p className="notice">
                Source warning · {human(f.validation_reason)}
              </p>
            )}
            <Pdf id={f.report_id} page={f.pdf_page} />
          </article>
        );
      })}
      {!inputs.length && <p>No supporting facts available for this period.</p>}
    </Panel>
  );
}
const groups: [string, string[]][] = [
  [
    "Financial scale",
    ["revenue", "previous_revenue", "profit", "previous_profit"],
  ],
  [
    "Growth",
    ["revenue_change", "revenue_growth", "profit_change", "profit_growth"],
  ],
  [
    "Statement totals",
    Object.keys(titles).filter(
      (k) =>
        k.includes("total_") ||
        k.includes("cash_flow") ||
        k === "profit_before_tax",
    ),
  ],
  ["Profitability", ["net_margin", "previous_net_margin", "margin_change"]],
];
export function Table({
  data,
  year,
  compact = false,
}: {
  data: Data;
  year: number;
  compact?: boolean;
}) {
  const { rows, rankings } = data;
  const sections: [string, string[]][] = compact
    ? [["", ["revenue", "profit", "revenue_growth", "net_margin"]]]
    : groups;
  return (
    <>
      <p className="hint">Scroll across for all columns →</p>
      <div
        className="scroll"
        tabIndex={0}
        role="region"
        aria-label="Financial metrics"
      >
        <table>
          <thead>
            <tr>
              <th>Financial metric</th>
              {rows.map((r) => (
                <th key={r.company}>
                  <Issuer code={r.company} />
                </th>
              ))}
              {rows.length > 1 && <th>Higher value</th>}
            </tr>
          </thead>
          {sections.map(([label, keys]) => {
            const available = keys.filter((k) => rows[0].metrics[k]);
            if (!available.length) return null;
            return (
              <tbody key={label}>
                {label && (
                  <tr>
                    <th colSpan={rows.length + 2} className="section">
                      {label}
                    </th>
                  </tr>
                )}
                {available.map((k) => {
                  const rank = rankings[k];
                  return (
                    <tr key={k}>
                      <th scope="row">
                        {title(k)}{" "}
                        <small>
                          FY{year - Number(k.startsWith("previous_"))}
                        </small>
                      </th>
                      {rows.map((r) => (
                        <td
                          key={r.company}
                          className={
                            rank?.status === "ranked" &&
                            rank.leaders.includes(r.company)
                              ? "winner"
                              : ""
                          }
                        >
                          <Value
                            data={data}
                            code={r.company}
                            k={k}
                            year={year}
                          />
                        </td>
                      ))}
                      {rows.length > 1 && (
                        <td>
                          {rank?.status === "tie" ? (
                            "Tie"
                          ) : rank?.leaders[0] ? (
                            <Issuer code={rank.leaders[0]} />
                          ) : rank ? (
                            "Unavailable"
                          ) : (
                            "—"
                          )}
                        </td>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            );
          })}
        </table>
      </div>
    </>
  );
}
export function Highlights({ data, year }: { data: Data; year: number }) {
  return (
    <div className="highlights">
      {data.rows.map((r) => {
        const g = r.metrics.revenue_growth;
        const down = g.display?.startsWith("-");
        return (
          <section className={"surface highlight " + r.company} key={r.company}>
            <div className="inline">
              <span className="ticker">{r.company}</span>
              <h3>{r.name}</h3>
            </div>
            <div className="figures">
              {["revenue", "profit", "net_margin"].map((k) => (
                <div key={k}>
                  <p>{k === "net_margin" ? "Net margin" : title(k)}</p>
                  <Value code={r.company} k={k} year={year} data={data}>
                    {show(r.metrics[k])}
                  </Value>
                </div>
              ))}
            </div>
            <Value
              code={r.company}
              k="revenue_growth"
              year={year}
              data={data}
              styleName="growth"
            >
              <span
                className={!g.display ? "" : down ? "negative" : "positive"}
              >
                {g.display &&
                  g.display !== "0.00" &&
                  (down ? <ArrowDownRight /> : <ArrowUpRight />)}
                {show(g)}
              </span>{" "}
              Revenue growth YoY
            </Value>
          </section>
        );
      })}
    </div>
  );
}

export function Chart({ data, year }: { data: Data; year: number }) {
  const [key, set] = useState("revenue");
  const { rows } = data;
  const prior = "previous_" + key;
  const periods = rows[0].metrics[prior] ? [prior, key] : [key];
  const values = rows
    .flatMap((r) => periods.map((k) => r.metrics[k].value))
    .filter((v) => v !== null)
    .map(Number)
    .filter(Number.isFinite);
  const peak = Math.max(...values.map(Math.abs), 0.01);
  const power = 10 ** Math.floor(Math.log10(peak));
  const step =
    [1, 2, 2.5, 3, 4, 5, 6, 8, 10, 15, 20, 25]
      .map((s) => (s * power) / 10)
      .find((n) => n >= peak / 5) ?? peak;
  const floor = Math.min(0, Math.floor(Math.min(...values) / step)) * step;
  const top = Math.max(0, Math.ceil(Math.max(...values) / step)) * step;
  const range = top - floor || 1;
  const pct = (n: number) => (100 * n) / range + "%";
  const measure = unit(rows[0].metrics[key]);
  return (
    <section className="surface chart" style={{ overflowX: "auto" }}>
      <div className="line">
        <h2>
          <ChartNoAxesColumn />
          Financial comparison
        </h2>
        <Select label="Chart metric" value={key} change={set}>
          {Object.keys(titles)
            .filter((k) => rows[0].metrics[k])
            .map((k) => (
              <option key={k} value={k}>
                {title(k)}
              </option>
            ))}
        </Select>
      </div>
      <div className="line legend">
        <span>
          {measure === "Cr"
            ? "INR crore"
            : measure === "pp"
              ? "Percentage points"
              : "Percent (%)"}
        </span>
        <div className="inline">
          {rows.map((r) => (
            <Issuer key={r.company} code={r.company} />
          ))}
        </div>
      </div>
      {!values.length ? (
        <p className="empty">
          No values for {title(key).toLowerCase()} in this period.
        </p>
      ) : (
        <div
          className="plot"
          style={{ minWidth: rows.length > 2 ? rows.length * 164 : undefined }}
        >
          {Array.from(
            { length: Math.round((top - floor) / step) + 1 },
            (_, i) => {
              const n = floor + i * step;
              return (
                <div
                  key={i}
                  className={"axis " + (Math.abs(n) < step / 2 ? "zero" : "")}
                  style={{ bottom: pct(i * step) }}
                >
                  <span>
                    {n.toLocaleString("en-IN", { maximumFractionDigits: 4 })}
                  </span>
                </div>
              );
            },
          )}
          {periods.map((k) => (
            <div className="period" key={k}>
              <strong>FY{year - Number(k === prior)}</strong>
              {rows.map((r) => {
                const m = r.metrics[k],
                  n = Number(m.value);
                return (
                  <div
                    key={r.company}
                    style={
                      { "--series": series(r.company) } as React.CSSProperties
                    }
                    className={"column " + r.company}
                  >
                    {m.value === null || !Number.isFinite(n) ? (
                      <span className="absent">N/A</span>
                    ) : (
                      <div
                        className="bar"
                        style={{
                          height: pct(Math.abs(n)),
                          bottom: pct(Math.min(0, n) - floor),
                        }}
                      >
                        <Value
                          data={data}
                          code={r.company}
                          year={year}
                          k={k}
                          styleName={"plotButton" + (n < 0 ? " below" : "")}
                        >
                          <b>
                            {amount(m.display!, measure === "Cr")}
                            {measure === "Cr" ? "" : measure}
                          </b>
                          <span className="tip">
                            {r.company} · {show(m)}
                            <br />
                            FY{year - Number(k === prior)} · Open source
                          </span>
                        </Value>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      )}
      <div className="caption">
        Select a bar or table value to inspect its source.
      </div>
    </section>
  );
}

export function Findings({ data, year }: { data: Data; year: number }) {
  return (
    <section className="surface findings">
      <div className="line padded">
        <h2>Key findings</h2>
        <span>FY{year} · Higher value by metric</span>
      </div>
      <div className="leaders">
        {[
          ["revenue", "Revenue leader"],
          ["revenue_growth", "Fastest revenue growth"],
          ["net_margin", "Highest net margin"],
          ["profit_growth", "Fastest profit growth"],
        ].map(([k, label]) => {
          const rank = data.rankings[k];
          return (
            <div key={k}>
              <p>{label}</p>
              {rank?.leaders.length ? (
                rank.leaders.map((code) => (
                  <Value key={code} k={k} data={data} code={code} year={year}>
                    <Issuer code={code} />
                    {rank.status === "tie" ? "Tie · " : ""}
                    {show(
                      data.rows.find((r) => r.company === code)!.metrics[k],
                    )}
                    <ChevronRight />
                  </Value>
                ))
              ) : (
                <span>Unavailable</span>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
