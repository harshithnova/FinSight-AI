import { base } from "./api";

type Meta<T> = { value: T | null; confidence: string };
export type DocumentRecord = {
  id: string;
  filename: string;
  sha256: string;
  page_count: number | null;
  size: number;
  status: "PENDING_REVIEW" | "UNSUPPORTED" | "FAILED";
  duplicate: boolean;
  warnings: string[];
  metadata: {
    company: Meta<string>;
    fiscal_year: Meta<number>;
    period_end: Meta<string>;
    unit: Meta<string>;
    currency: Meta<string>;
    document_type: Meta<string>;
  };
};
export type Cell = {
  inputs?: Cell[];
  amount_crore: string | null;
  raw_label: string;
  raw_value: string;
  year_header: string;
  pdf_page: number;
  printed_page: string | null;
  currency: string;
  unit: string;
  region: string;
  context: string;
  bbox: number[];
  method: string;
  glyph_recovered: boolean;
};
export type Fact = {
  slot: string;
  revision: string;
  metric: string;
  period_end: string;
  state:
    | "VALIDATED"
    | "APPROVED"
    | "NEEDS_REVIEW"
    | "REJECTED"
    | "PENDING_REVIEW";
  source: Cell | null;
  choices?: Cell[];
  reasons: string[];
  warnings: string[];
  original: {
    fiscal_year: number;
    status: string;
    amount_crore: string | null;
    selected: string | null;
    evidence: (Cell & { id: string })[];
  };
  check?: { state: string; delta?: string; tolerance?: string } | null;
  correction_reason?: string;
};
export type EventRow = {
  id: number;
  at: string;
  slot: string;
  action: string;
  reason: string | null;
  result: Fact;
};
export type Entry = { doc: DocumentRecord; items: Fact[] | null };
export const root = base + "/api/v1/documents";
export const company = (d: DocumentRecord) =>
  d.metadata.company.value || "Unidentified company";
export const pdf = (id: string, page?: number) =>
  root + "/" + encodeURIComponent(id) + "/pdf" + (page ? "#page=" + page : "");
export const label = (s: string) =>
  s
    .replace(/_/g, " ")
    .toLowerCase()
    .replace(/^./, (v) => v.toUpperCase());
export const metric = (key: string) =>
  key === "profit_for_year" ? "Group profit after tax" : label(key);
export const source = (item: Fact) =>
  item.source ??
  item.original.evidence.find((e) => e.id === item.original.selected);
export const missing = (item: Fact) =>
  !source(item) && item.original.status === "missing";
export const closed = (f: Fact) =>
  f.state === "APPROVED" || f.state === "REJECTED";
export const status = (d: DocumentRecord) =>
  d.status === "PENDING_REVIEW" ? "Processed" : label(d.status);
export function step({ doc, items }: Entry) {
  if (doc.status !== "PENDING_REVIEW") return status(doc);
  if (!items) return "Extract";
  if (items.some((f) => f.state === "PENDING_REVIEW")) return "Validate";
  if (items.every(closed)) return "Reviewed";
  return "Review";
}
export function amount(value?: string | null) {
  if (value == null) return "—";
  const [whole, decimal] = value.split(".");
  return (
    BigInt(whole)
      .toLocaleString("en-IN")
      .replace(/^0$/, whole === "-0" ? "-0" : "0") +
    (decimal ? "." + decimal : "")
  );
}

async function call<T>(
  path: string,
  body?: object,
  allowMissing = false,
): Promise<T> {
  const response = await fetch(root + path, {
    cache: "no-store",
    signal: AbortSignal.timeout(body ? 200000 : 30000),
    ...(body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {}),
  });
  const data = await response.json();
  if (!response.ok) {
    if (
      allowMissing &&
      response.status === 404 &&
      data.code === "no_current_extraction"
    )
      return null as T;
    throw Error(data.message || "Request failed. Refresh and retry.");
  }
  return data;
}
export const queue = (id: string) =>
  call<Fact[] | null>("/" + id + "/review?include_final=true", undefined, true);
export async function entry(id: string): Promise<Entry> {
  const doc = await call<DocumentRecord>("/" + encodeURIComponent(id));
  return { doc, items: await queue(doc.id) };
}
export async function documents(): Promise<Entry[]> {
  const entries: Entry[] = [];
  for (let page = 1; ; page++) {
    const docs = await call<DocumentRecord[]>("?limit=20&page=" + page);
    entries.push(
      ...(await Promise.all(
        docs.map(async (doc) => ({ doc, items: await queue(doc.id) })),
      )),
    );
    if (docs.length < 20) return entries;
  }
}
export const events = (id: string) =>
  call<EventRow[]>("/" + id + "/review/history");
export const review = (id: string, operation: string, body: object = {}) =>
  call<Fact[]>("/" + id + "/review/" + operation, body);
export const extract = (id: string) => call<unknown>("/" + id + "/extract", {});

export async function upload(file: File, progress: (percent: number) => void) {
  if (!/\.pdf$/i.test(file.name) || !file.size || file.size > 100 * 1024 * 1024)
    throw Error("Choose a non-empty PDF up to 100 MB.");
  if (!(await file.slice(0, 1024).text()).includes("%PDF-"))
    throw Error("This file has no PDF header.");
  return new Promise<DocumentRecord>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", root + "/upload");
    xhr.timeout = 240000;
    xhr.responseType = "json";
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) progress(Math.floor((e.loaded * 100) / e.total));
    };
    xhr.upload.onload = () => progress(100);
    xhr.onerror = xhr.ontimeout = () =>
      reject(Error("Upload interrupted. Check the connection and retry."));
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300 && xhr.response?.id)
        resolve(xhr.response);
      else
        reject(
          Error(
            xhr.response?.message ||
              "Upload failed. Check this PDF and try again.",
          ),
        );
    };
    const body = new FormData();
    body.append("file", file);
    xhr.send(body);
  });
}
