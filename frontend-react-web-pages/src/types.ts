export type CellValue = string | number | boolean | null;

export interface ApplicationRow {
  id: string;
  excel_row: number;
  values: Record<string, CellValue>;
  links: Record<string, string>;
}

export interface DashboardSummary {
  total: number;
  appliedToday: number;
  appliedThisWeek: number;
  appliedThisMonth: number;
  averageAts: number | null;
  applied: number;
  pending: number;
  applyManually: number;
  errors: number;
  excluded: number;
  activePipeline: number;
}

export interface DailyVelocity {
  date: string;
  label: string;
  total: number;
  applied: number;
}

export interface StatusMix {
  status: string;
  count: number;
  color: string;
}

export interface FitTier {
  label: string;
  count: number;
  percent: number;
}

export interface DashboardData {
  summary: DashboardSummary;
  dailyVelocity: DailyVelocity[];
  statusMix: StatusMix[];
  fitTiers: FitTier[];
  recent: ApplicationRow[];
  lastUpdated: string;
  version: string;
  statuses: string[];
}

export interface ApplicationsData {
  headers: string[];
  statuses: string[];
  rows: ApplicationRow[];
  total: number;
  page: number;
  pageSize: number;
  totalPages: number;
  version: string;
}

export interface StatusUpdateResult {
  ok: boolean;
  version: string;
}

export interface AuthState {
  setupRequired: boolean;
  authenticated: boolean;
  username: string | null;
  profilePicture: string | null;
}

export type JobAction =
  | "LINKEDIN_SEARCH"
  | "LINKEDIN_APPLY"
  | "GOOGLE_JOBS"
  | "BUILD_RESUME"
  | "BUILD_RESUME_URL_JD"
  | "PREPARE_CSV_BATCH"
  | "LINKEDIN_LOGIN";

export interface JobTaskRequest {
  action: JobAction;
  keywords: string;
  url: string;
  jobData: string;
  location: string;
  limit: number | null;
  posted: string;
  dryRun: boolean;
  confirmSubmission: boolean;
  title: string;
  company: string;
  description: string;
}

export interface JobTask {
  id: string;
  action: JobAction;
  command: string;
  status: "QUEUED" | "STARTING" | "RUNNING" | "CANCELLING" | "CANCELLED" | "SUCCEEDED" | "FAILED";
  exitCode: number | null;
  startedAt: string | null;
  finishedAt: string | null;
  logs: string[];
}
