"use client";
import { useCallback, useState } from "react";
import Link from "next/link";
import { ArrowRight, Table2 } from "lucide-react";
import { compareCompanies } from "../../lib/api";
import { Chart, Highlights, Table, Findings } from "./financial";
import { Heading, Load, Select, Years } from "./shared";
import { pair } from "./format";
import { HistoryList } from "./history";

export default function Dashboard({ compare = false }: { compare?: boolean }) {
  const [year, setYear] = useState(2025);
  const [code, setCode] = useState("");
  const load = useCallback(() => compareCompanies(pair, year), [year]);
  return (
    <>
      <Heading
        title={compare ? "Company comparison" : "Executive overview"}
        subtitle="Consolidated financials · INR crore · Year ended 31 March"
      >
        {compare && (
          <Select label="Companies" value={code} change={setCode}>
            <option value="">Both companies</option>
            {pair.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </Select>
        )}
        <Select
          label="Fiscal year"
          value={year}
          change={(y) => setYear(Number(y))}
        >
          <Years />
        </Select>
      </Heading>
      <Load load={load} key={year}>
        {(d) => {
          const data = code
            ? { ...d, rows: d.rows.filter((r) => r.company === code) }
            : d;
          return (
            <div className={compare ? "stack analysis" : "stack executive"}>
              {d.status !== "complete" && (
                <div className="notice">
                  {d.status === "partial"
                    ? "Partial coverage. Some inputs are missing for FY" +
                      year +
                      " or FY" +
                      (year - 1) +
                      "."
                    : "No approved data for FY" +
                      year +
                      " or FY" +
                      (year - 1) +
                      "."}{" "}
                  Select a dash for details.
                </div>
              )}
              {!compare && <Highlights data={data} year={year} />}
              {!compare && (
                <>
                  <Findings data={data} year={year} />
                  <div className="split">
                    <Chart data={data} year={year} />
                    <HistoryList compact />
                  </div>
                </>
              )}
              <section className="surface">
                <div className="line padded">
                  <h2>
                    <Table2 />
                    {compare ? "Financial metrics" : "Financial snapshot"}
                  </h2>
                  {!compare ? (
                    <Link className="action" href="/compare">
                      Explore comparison <ArrowRight />
                    </Link>
                  ) : (
                    <span>Cr = crore · pp = percentage points</span>
                  )}
                </div>
                <Table year={year} data={data} compact={!compare} />
              </section>
              {compare && <Chart data={data} year={year} />}
            </div>
          );
        }}
      </Load>
    </>
  );
}
