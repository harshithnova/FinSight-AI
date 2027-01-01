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
