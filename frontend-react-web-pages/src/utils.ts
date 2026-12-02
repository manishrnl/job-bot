import type { ApplicationRow, CellValue } from "./types";

export function normalizeHeader(value: string): string {
  return value.trim().replace(/\s+/g, " ").toLowerCase();
}

export function findHeader(headers: string[], aliases: string[]): string | undefined {
  const wanted = new Set(aliases.map(normalizeHeader));
  return headers.find((header) => wanted.has(normalizeHeader(header)));
}

export function findRowHeader(row: ApplicationRow, aliases: string[]): string | undefined {
  return findHeader(Object.keys(row.values), aliases);
}

export function formatDate(value: CellValue, options?: Intl.DateTimeFormatOptions): string {
  if (!value) return "—";
  const parsed = new Date(String(value));
  if (Number.isNaN(parsed.getTime())) return String(value);
  return new Intl.DateTimeFormat(undefined, options ?? {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(parsed);
}

export function formatUpdated(value: string): string {
  return formatDate(value, { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "short" });
}

export function textValue(value: CellValue): string {
  return value === null || value === undefined || value === "" ? "—" : String(value);
}

export function isResumeHeader(header: string): boolean {
  return ["resume pdf", "resume", "cv"].includes(normalizeHeader(header));
}

export function isUrlHeader(header: string): boolean {
  return ["linkedin job", "job link", "job url", "url", "link"].includes(normalizeHeader(header));
}

export function resumeUrl(row: ApplicationRow): string {
  return `/api/resume?id=${encodeURIComponent(row.id)}`;
}
