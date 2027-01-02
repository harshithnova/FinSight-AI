"use client";
import { useCallback, useState } from "react";
import Link from "next/link";
import { ArrowRight, Table2 } from "lucide-react";
import { compareCompanies } from "../../lib/api";
import { Chart, Highlights, Table, Findings } from "./financial";
import { Heading, Load, Select } from "./shared";

import { HistoryList } from "./history";

import { workspace, remember } from "../../lib/workspace";

export default function Dashboard({ compare = false }: { compare?: boolean }) {
  return (
    <Load load={workspace}>
      {(w) => <Overview compare={compare} initial={w} />}
    </Load>
  );
}
function Overview({
  compare,
  initial,
}: {
  compare: boolean;
  initial: Awaited<ReturnType<typeof workspace>>;
}) {
  const { issuers, years } = initial;
  const [year, setYear] = useState(initial.year);
  const [codes, setCodes] = useState(initial.codes);
  const [q, search] = useState("");
  function update(next: string[], fy = year) {
    setCodes(next);
    setYear(fy);
    remember({ codes: next, year: fy });
  }
  const load = useCallback(() => compareCompanies(codes, year), [codes, year]);
  return (
    <>
      <Heading
        title={compare ? "Company comparison" : "Executive overview"}
        subtitle="Approved consolidated financials · INR crore · Year ended 31 March"
      >
        {years.length > 0 && (
          <Select
            label="Fiscal year"
            value={year}
            change={(v) => update(codes, Number(v))}
          >
            {years.map((y) => (
              <option key={y} value={y}>
                FY{y}
              </option>
            ))}
          </Select>
        )}
      </Heading>
      <section className="surface padded companyPicker">
        <div className="line">
          <h2>Companies · {codes.length} selected</h2>
          <Link className="action" href="/documents">
            Upload report <ArrowRight />
          </Link>
        </div>
        {issuers.length ? (
          <>
            <div className="inline">
              <input
                type="search"
                aria-label="Search approved companies"
                placeholder="Search company or code"
                value={q}
                onChange={(e) => search(e.target.value)}
              />
              <button
                className="outline"
                onClick={() => update(issuers.map((i) => i.code))}
              >
                Select all
              </button>
              <button
                className="outline"
                disabled={!codes.length}
                onClick={() => update([])}
              >
                Clear selection
              </button>
            </div>
            <div className="companyChoices">
              {issuers
                .filter((i) =>
                  (i.name + " " + i.code)
                    .toLowerCase()
                    .includes(q.trim().toLowerCase()),
                )
                .map((i) => (
                  <label key={i.code}>
                    <input
                      type="checkbox"
                      checked={codes.includes(i.code)}
                      onChange={(e) =>
                        update(
                          e.target.checked
                            ? [...codes, i.code]
                            : codes.filter((c) => c !== i.code),
                          !codes.length && !i.years.includes(year)
                            ? i.years[0]
                            : year,
                        )
                      }
                    />
                    {i.name} <small>{i.code}</small>
                  </label>
                ))}
            </div>
            {!issuers.some((i) =>
              (i.name + " " + i.code)
                .toLowerCase()
                .includes(q.trim().toLowerCase()),
            ) && <p>No companies match your search.</p>}
            {!codes.length && (
              <p>
                Choose a company for an overview or select several to compare.
              </p>
            )}
          </>
        ) : (
          <p>Upload an annual report and approve verified values to begin.</p>
        )}
      </section>
      {!!codes.length && (
        <Load load={load} key={[year, ...codes].join(",")}>
          {(data) => {
            const d = data;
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
                    {codes.length > 1 && <Findings data={data} year={year} />}
                    <div className="split">
                      <Chart data={data} year={year} />
                      <HistoryList compact codes={codes} year={year} />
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
      )}
    </>
  );
}
