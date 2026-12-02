import type {
  ApplicationsData,
  DashboardData,
  StatusUpdateResult,
} from "./types";

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    cache: "no-store",
    ...init,
    headers: {
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const message =
      typeof payload === "object" &&
      payload !== null &&
      "error" in payload &&
      typeof payload.error === "string"
        ? payload.error
        : `Request failed (${response.status}).`;
    throw new Error(message);
  }
  return payload as T;
}

export function getDashboard(): Promise<DashboardData> {
  return requestJson<DashboardData>("/api/dashboard");
}

export function getApplications(params: {
  search: string;
  filter: string;
  page: number;
  pageSize: number;
  sort: string;
  direction: "asc" | "desc";
}): Promise<ApplicationsData> {
  const query = new URLSearchParams({
    search: params.search,
    filter: params.filter,
    page: String(params.page),
    page_size: String(params.pageSize),
    sort: params.sort,
    direction: params.direction,
  });
  return requestJson<ApplicationsData>(`/api/applications?${query.toString()}`);
}

export function updateStatus(
  id: string,
  status: string,
  version: string,
): Promise<StatusUpdateResult> {
  return requestJson<StatusUpdateResult>("/api/applications/status", {
    method: "PATCH",
    body: JSON.stringify({ id, status, version }),
  });
}
