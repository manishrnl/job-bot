import type {
  ApplicationsData,
  AuthState,
  DashboardData,
  JobTask,
  JobTaskRequest,
  StatusUpdateResult,
} from "./types";

const DASHBOARD_CACHE_KEY = "jobbot-dashboard-cache";
const APPLICATIONS_CACHE_KEY = "jobbot-applications-cache";

function readCache<T>(key: string): T | null {
  try {
    const value = window.sessionStorage.getItem(key);
    return value ? JSON.parse(value) as T : null;
  } catch {
    return null;
  }
}

function writeCache<T>(key: string, value: T): void {
  try {
    window.sessionStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Cache storage is optional; the in-memory page state remains usable.
  }
}

let dashboardMemoryCache: DashboardData | null = null;
let applicationsMemoryCache: ApplicationsData | null = null;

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

export function getDashboard(forceRefresh = false): Promise<DashboardData> {
  if (!forceRefresh) {
    if (dashboardMemoryCache) return Promise.resolve(dashboardMemoryCache);
    const cached = readCache<DashboardData>(DASHBOARD_CACHE_KEY);
    if (cached) {
      dashboardMemoryCache = cached;
      return Promise.resolve(cached);
    }
  }
  return requestJson<DashboardData>("/api/dashboard").then((result) => {
    dashboardMemoryCache = result;
    writeCache(DASHBOARD_CACHE_KEY, result);
    return result;
  });
}

export function invalidateApplicationCaches(): void {
  applicationsMemoryCache = null;
  try {
    window.sessionStorage.removeItem(APPLICATIONS_CACHE_KEY);
  } catch {
    // Cache storage is optional.
  }
}

export function getAllApplications(forceRefresh = false): Promise<ApplicationsData> {
  if (!forceRefresh) {
    if (applicationsMemoryCache) return Promise.resolve(applicationsMemoryCache);
    const cached = readCache<ApplicationsData>(APPLICATIONS_CACHE_KEY);
    if (cached) {
      applicationsMemoryCache = cached;
      return Promise.resolve(cached);
    }
  }
  const query = new URLSearchParams({
    search: "",
    filter: "ALL",
    page: "1",
    page_size: "10000",
    sort: "Date",
    direction: "desc",
  });
  return requestJson<ApplicationsData>(`/api/applications?${query.toString()}`).then((result) => {
    applicationsMemoryCache = result;
    writeCache(APPLICATIONS_CACHE_KEY, result);
    return result;
  });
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

export function getAuthStatus(): Promise<AuthState> {
  return requestJson<AuthState>("/api/auth/status");
}

export function authenticate(
  action: "login" | "signup",
  username: string,
  password: string,
): Promise<AuthState> {
  return requestJson<AuthState>(`/api/auth/${action}`, {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export function resetLocalAccount(confirmation: string): Promise<AuthState> {
  return requestJson<AuthState>("/api/auth/reset", {
    method: "POST",
    body: JSON.stringify({ confirmation }),
  });
}

export function changePassword(currentPassword: string, newPassword: string): Promise<{ ok: boolean }> {
  return requestJson<{ ok: boolean }>("/api/auth/password", {
    method: "POST",
    body: JSON.stringify({ currentPassword, newPassword }),
  });
}

export function updateProfilePicture(imageDataUrl: string): Promise<AuthState> {
  return requestJson<AuthState>("/api/auth/profile/picture", {
    method: "PUT",
    body: JSON.stringify({ imageDataUrl }),
  });
}

export function removeProfilePicture(): Promise<AuthState> {
  return requestJson<AuthState>("/api/auth/profile/picture", { method: "DELETE" });
}

export function logout(): Promise<{ ok: boolean }> {
  return requestJson<{ ok: boolean }>("/api/auth/logout", { method: "POST" });
}

export function getTasks(): Promise<JobTask[]> {
  return requestJson<JobTask[]>("/api/tasks");
}

export function getTask(id: string): Promise<JobTask> {
  return requestJson<JobTask>(`/api/tasks/${encodeURIComponent(id)}`);
}

export function startTask(request: JobTaskRequest): Promise<JobTask> {
  return requestJson<JobTask>("/api/tasks", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export function completeLoginTask(id: string): Promise<JobTask> {
  return requestJson<JobTask>(`/api/tasks/${encodeURIComponent(id)}/complete-login`, {
    method: "POST",
  });
}

export function cancelTask(id: string): Promise<JobTask> {
  return requestJson<JobTask>(`/api/tasks/${encodeURIComponent(id)}/cancel`, {
    method: "POST",
  });
}

export function stopLocalServices(): Promise<{ ok: boolean }> {
  return requestJson<{ ok: boolean }>("/api/system/shutdown", { method: "POST" });
}
