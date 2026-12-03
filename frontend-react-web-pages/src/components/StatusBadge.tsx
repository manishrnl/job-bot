import type { CellValue } from "../types";

function normalized(value: CellValue): string {
  return String(value ?? "").trim().toLowerCase();
}

export function StatusBadge({ value }: { value: CellValue }) {
  const key = normalized(value);
  let style = "st-other";
  if (["applied", "submitted", "application submitted"].includes(key)) {
    style = "st-applied";
  } else if (["error", "login error", "invalid url"].includes(key)) {
    style = "st-error";
  } else if (key === "stuck") {
    style = "st-stuck";
  } else if (["interested", "to apply", "apply manually", "pending", "on hold", "draft", "draft-saved", "draft-local"].includes(key)) {
    style = "st-manual";
  } else if (["interview", "interviewing", "phone screen", "assessment", "in review"].includes(key)) {
    style = "st-interview";
  } else if (["offer", "offered"].includes(key)) {
    style = "st-offer";
  } else if (["rejected", "declined", "not selected", "needs 2+ years of experience"].includes(key)) {
    style = "st-rejected";
  } else if (["excluded", "low-fit", "low fit", "low-match", "low match"].includes(key)) {
    style = "st-excluded";
  } else if (["closed", "withdrawn", "archived"].includes(key)) {
    style = "st-closed";
  } else if (["external", "external application", "requires visa"].includes(key)) {
    style = "st-external";
  }
  return <span className={`status-badge ${style}`}>{String(value || "Unspecified")}</span>;
}

export function ScoreBadge({ value, kind }: { value: CellValue; kind: "ats" | "fit" }) {
  const numeric = Number(String(value ?? "").replace("%", ""));
  if (!Number.isFinite(numeric)) {
    return <span className="score-badge score-empty">{String(value || "—")}</span>;
  }
  const tone = numeric >= 75 ? "score-high" : numeric >= 50 ? "score-mid" : "score-low";
  const label = kind === "ats" ? `${numeric}%` : `${numeric}%`;
  return <span className={`score-badge ${tone}`}>{label}</span>;
}
