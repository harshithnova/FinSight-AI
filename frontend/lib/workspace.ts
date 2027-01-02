import { base } from "./api";

type Issuer = {
  code: string;
  name: string;
  years: number[];
  reports: string[];
};
export type Selection = { codes: string[]; year: number };
const key = "finsight.selection.v1";
export function remember(selection: Selection) {
  localStorage.setItem(key, JSON.stringify(selection));
}
export async function workspace() {
  const response = await fetch(base + "/api/v1/workspace", {
    cache: "no-store",
  });
  if (!response.ok) throw Error("Unable to load approved companies.");
  const issuers: Issuer[] = await response.json();
  const years = [...new Set(issuers.flatMap((i) => i.years))].sort(
    (a, b) => b - a,
  );
  let saved: Partial<Selection> = {};
  try {
    saved = JSON.parse(localStorage.getItem(key) || "{}") ?? {};
  } catch {}
  const year = years.find((y) => y === saved.year) ?? years[0] ?? 0;
  const codes = issuers
    .filter((i) => Array.isArray(saved.codes) && saved.codes.includes(i.code))
    .map((i) => i.code);
  return { issuers, years, codes, year };
}
export async function includeApproved(hash: string) {
  const w = await workspace();
  const company = w.issuers.find((i) => i.reports.includes(hash));
  if (company) {
    const year = w.codes.length ? w.year : company.years[0];
    if (company.years.includes(year))
      remember({ year, codes: [...new Set([...w.codes, company.code])] });
  }
}
