export const base = (process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

export type Health = {
  status: "ok" | "degraded";
  db: "ok";
  fts5: boolean;
  agent_configured: boolean;
};

export async function getHealth(signal: AbortSignal): Promise<Health | "database_error"> {
  const response = await fetch(base + "/api/v1/health", {
    cache: "no-store", signal: AbortSignal.any([signal, AbortSignal.timeout(6000)])
  });
  const data = await response.json();
  if (response.status === 503 && data.code === "database_unavailable") return "database_error";
  if (!response.ok || data.db !== "ok" || typeof data.fts5 !== "boolean" ||
      typeof data.agent_configured !== "boolean" || data.status !== (data.fts5 ? "ok" : "degraded")) {
    throw new Error("Invalid health response");
  }
  return data;
}
export interface Report {
  id: number; company: string; report_year: number; url: string; sha256: string;
}
export interface Passage {
  report_id: number; company: string; report_year: number; source_url: string;
  pdf_page: number; printed_page: string | null; chunk_id: number;
  section: string | null; excerpt: string; score: number;
}

async function list<T>(path: string): Promise<T[]> {
  const response = await fetch(base + "/api/v1/" + path, {
    cache: "no-store", signal: AbortSignal.timeout(12000)
  });
  if (!response.ok) throw new Error(response.status === 422 ?
    "Use up to 32 search terms." : "Library unavailable.");
  const data = await response.json();
  if (!Array.isArray(data)) throw new Error("Invalid response");
  return data;
}

export const reports = () => list<Report>("reports");
export const pdfUrl = (id: number, page?: number) =>
  base + "/api/v1/reports/" + id + "/pdf" + (page ? "#page=" + page : "");
export function search(q: string, company: string, year: string) {
  const params = new URLSearchParams({ q });
  if (company) params.set("company", company);
  if (year) params.set("report_year", year);
  return list<Passage>("search?" + params);
}

export interface ComparisonCitation {
  fact_id: number; candidate_id: number; company: string; metric: string;
  fiscal_year: number; period_end: string; amount_crore: string;
  currency: string; unit: string; scope: string; report_id: number; report_year: number;
  sha256: string; source_url: string; pdf_page: number; printed_page: string | null;
  raw_label: string; raw_value: string; year_header: string; bbox: number[];
  reviewed_at: string; correction_note: string | null; decision: "approve" | "correct";
  validation_reason: string;
}

export interface ComparisonMetric {
  formula_id: string; formula: string; status: "available" | "unavailable";
  unit: "crore" | "percent" | "percentage_points"; currency: string | null;
  value: string | null; display: string | null; inputs: Record<string, number>;
  missing: string[]; warnings: string[]; reason: string | null; explanation: string | null;
}

export interface Comparison {
  companies: string[]; fiscal_year: number; previous_fiscal_year: number;
  status: "complete" | "partial" | "unavailable"; reason: string | null;
  rows: { company: string; name: string; metrics: Record<string, ComparisonMetric>;
    gaps: Record<string, string> }[];
  citations: Record<string, ComparisonCitation>;
  rankings: Record<string, { status: "ranked" | "tie" | "unavailable"; leaders: string[];
    explanation: string; reason: string | null }>;
  limitations: string[];
}

export async function compareCompanies(companies: [string, string], fiscalYear: number): Promise<Comparison> {
  const params = new URLSearchParams({ companies: companies.join(","), fiscal_year: String(fiscalYear) });
  const response = await fetch(base + "/api/v1/compare?" + params, {
    cache: "no-store", signal: AbortSignal.timeout(12000)
  });
  if (!response.ok) throw new Error("Comparison unavailable (" + response.status + ")");
  const data = await response.json();
  if (!Array.isArray(data?.rows) || !data.citations || !data.rankings) {
    throw new Error("Invalid comparison response");
  }
  return data;
}
