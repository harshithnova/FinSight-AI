export const base = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

export type Health = {
  status: "ok" | "degraded";
  db: "ok";
  fts5: boolean;
  agent_configured: boolean;
};

export async function getHealth(
  signal: AbortSignal,
): Promise<Health | "database_error"> {
  const response = await fetch(base + "/api/v1/health", {
    cache: "no-store",
    signal: AbortSignal.any([signal, AbortSignal.timeout(6000)]),
  });
  const data = await response.json();
  if (response.status === 503 && data.code === "database_unavailable")
    return "database_error";
  if (
    !response.ok ||
    data.db !== "ok" ||
    typeof data.fts5 !== "boolean" ||
    typeof data.agent_configured !== "boolean" ||
    data.status !== (data.fts5 ? "ok" : "degraded")
  ) {
    throw new Error("Invalid health response");
  }
  return data;
}
export interface Report {
  id: number;
  company: string;
  report_year: number;
  url: string;
  sha256: string;
}
export interface Passage {
  report_id: number;
  company: string;
  report_year: number;
  source_url: string;
  pdf_page: number;
  printed_page: string | null;
  chunk_id: number;
  section: string | null;
  excerpt: string;
  score: number;
}

async function list<T>(path: string): Promise<T[]> {
  const response = await fetch(base + "/api/v1/" + path, {
    cache: "no-store",
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok)
    throw new Error(
      response.status === 422
        ? "Use up to 32 search terms."
        : "Library unavailable.",
    );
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
  fact_id: number;
  candidate_id: number;
  company: string;
  metric: string;
  fiscal_year: number;
  period_end: string;
  amount_crore: string;
  currency: string;
  unit: string;
  scope: string;
  report_id: number;
  report_year: number;
  sha256: string;
  source_url: string;
  pdf_page: number;
  printed_page: string | null;
  raw_label: string;
  raw_value: string;
  year_header: string;
  bbox: number[];
  reviewed_at: string;
  correction_note: string | null;
  decision: "approve" | "correct";
  validation_reason: string;
}

export interface ComparisonMetric {
  formula_id: string;
  formula: string;
  status: "available" | "unavailable";
  unit: "crore" | "percent" | "percentage_points";
  currency: string | null;
  value: string | null;
  display: string | null;
  inputs: Record<string, number>;
  missing: string[];
  warnings: string[];
  reason: string | null;
  explanation: string | null;
}

export interface Comparison {
  companies: string[];
  fiscal_year: number;
  previous_fiscal_year: number;
  status: "complete" | "partial" | "unavailable";
  reason: string | null;
  rows: {
    company: string;
    name: string;
    metrics: Record<string, ComparisonMetric>;
    gaps: Record<string, string>;
  }[];
  citations: Record<string, ComparisonCitation>;
  rankings: Record<
    string,
    {
      status: "ranked" | "tie" | "unavailable";
      leaders: string[];
      explanation: string;
      reason: string | null;
    }
  >;
  limitations: string[];
}

export async function compareCompanies(
  companies: [string, string],
  fiscalYear: number,
): Promise<Comparison> {
  const params = new URLSearchParams({
    companies: companies.join(","),
    fiscal_year: String(fiscalYear),
  });
  const response = await fetch(base + "/api/v1/compare?" + params, {
    cache: "no-store",
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok)
    throw new Error("Comparison unavailable (" + response.status + ")");
  const data = await response.json();
  if (!Array.isArray(data?.rows) || !data.citations || !data.rankings) {
    throw new Error("Invalid comparison response");
  }
  return data;
}
export type ResearchRequest = {
  question: string;
  companies?: ("INFY" | "TCS")[];
  fiscal_year?: number;
};
export type ResearchStatus =
  | "complete"
  | "partial"
  | "unavailable"
  | "failed"
  | "clarification_required";
export interface ResearchEvent {
  sequence: number;
  node: string;
  status: string;
  duration_ms: number;
  task?: string;
  tool?: string;
  query?: string;
  retry?: number;
  description?: string;
  evidence?: string[];
}
export interface ResearchRun {
  run_id: string;
  status: ResearchStatus;
  summary: string[];
  citations: string[];
  missing: string[];
  warnings: string[];
  limitations: string[];
  scope: {
    companies: string[];
    year: number;
    metrics: string[];
    include_previous: boolean;
    searches: string[];
    source: boolean;
  } | null;
  plan: {
    id: string;
    tool: string;
    companies: string[];
    year: number;
    metrics: string[];
    query: string;
    depends_on: string[];
  }[];
  findings: Record<
    string,
    Pick<Comparison, "rows" | "rankings" | "citations"> & {
      intent: string;
      year: number;
      status: ResearchStatus;
      passages: Passage[];
      verified: boolean;
      missing: string[];
    }
  >;
  execution: {
    duration_ms: number;
    tool_calls: number;
    failed_calls: number;
    successful_calls: number;
    retrieval_retries: number;
    verified_citations: number;
    unavailable_tasks: number;
    usage: {
      model: string;
      requests: number;
      retries: number;
      total_tokens: number | null;
      provider_ms: number;
      tool_ms: number;
    };
  };
}

async function researchJson<T>(
  path: string,
  body?: ResearchRequest,
): Promise<T> {
  const response = await fetch(base + "/api/v1/" + path, {
    cache: "no-store",
    signal: AbortSignal.timeout(130000),
    ...(body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {}),
  });
  if (!response.ok)
    throw new Error("Research unavailable (" + response.status + ")");
  return response.json();
}

export const submitResearch = (body: ResearchRequest) =>
  researchJson<ResearchRun>("research", body);
export const getRun = (id: string) =>
  researchJson<ResearchRun>("runs/" + encodeURIComponent(id));
export const getRunEvents = (id: string) =>
  researchJson<ResearchEvent[]>("runs/" + encodeURIComponent(id) + "/events");
export type Summary = {
  run_id: string;
  created_at: string;
  status: ResearchStatus;
  companies: string[];
  fiscal_year: number | null;
  metrics: string[];
  duration_ms: number;
  citations: number;
  documents: boolean;
};
export const recent = (page = 1, limit = 10) =>
  researchJson<Summary[]>("runs?page=" + page + "&limit=" + limit);
export type Format = "executive" | "detailed";
export type PublicationScope = {
  run_id: string;
  title: string;
  year: number;
  companies: string[];
  status: "partial" | "complete";
  researched_at: string;
};
export type Publication = PublicationScope & {
  id: string;
  report_type: Format;
  created_at: string;
  file_size: number;
  version: string;
  page_count: number;
  preview_url: string;
  download_url: string;
};
export const publications = () =>
  researchJson<Publication[]>("research-reports");
export const publication = (id: string) =>
  researchJson<Publication>("research-reports/" + encodeURIComponent(id));
export const eligibility = (id: string) =>
  researchJson<PublicationScope>(
    "runs/" + encodeURIComponent(id) + "/publication",
  );
export async function publish(
  id: string,
  report_type: Format,
): Promise<Publication> {
  const response = await fetch(
    base + "/api/v1/runs/" + encodeURIComponent(id) + "/reports",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ report_type }),
      signal: AbortSignal.timeout(90000),
    },
  );
  if (!response.ok)
    throw Error(
      response.status === 409
        ? "Cannot verify the publication or fit the memo. Check sources or try detailed format."
        : "Publication unavailable. Check the local service and retry.",
    );
  return response.json();
}
