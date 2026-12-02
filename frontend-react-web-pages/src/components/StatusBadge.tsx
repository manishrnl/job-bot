import type { CellValue } from "../types";

function normalized(value: CellValue): string {
  return String(value ?? "").trim().toLowerCase();
}

export function StatusBadge({ value }: { value: CellValue }) {
  const key = normalized(value);
  let style = "st-other";
  if (key === "applied") style = "st-applied";
  else if (["apply manually", "pending", "draft-saved", "draft-local"].includes(key)) {
    style = "st-manual";
  } else if (["error", "stuck", "login error", "invalid url"].includes(key)) {
    style = "st-error";
  } else if (["excluded", "low-fit", "low fit", "low-match", "low match"].includes(key)) {
    style = "st-excluded";
  } else if (key === "closed" || key === "external") {
    style = "st-closed";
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
